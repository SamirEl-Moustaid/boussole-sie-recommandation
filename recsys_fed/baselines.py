"""Baselines des Chapitres 1 à 3. Toutes reçoivent la même matrice d'historique (avant la coupe)."""
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import svds
from sklearn.feature_extraction.text import TfidfVectorizer


def popularite(d, coupe, fenetre_jours=None):
    h = d.premier < coupe
    if fenetre_jours:
        h &= d.premier >= coupe - fenetre_jours
    return np.tile(h.sum(0).astype(np.float32), (d.nU, 1))


def item_cf(hist, shrink=20, voisins=50):
    """Item-Based CF : cosinus amorti entre colonnes, k plus proches voisins."""
    X = csr_matrix(hist.astype(np.float32))
    co = (X.T @ X).toarray()
    n = np.sqrt(np.diag(co))
    S = co / (np.outer(n, n) + shrink)
    np.fill_diagonal(S, 0)
    seuil = -np.sort(-S, axis=1)[:, voisins - 1:voisins]
    S[S < seuil] = 0
    return np.asarray(X @ S.T)


def svd(hist, rang=32, graine=0):
    X = csr_matrix(hist.astype(np.float32))
    u, s, vt = svds(X, k=rang, random_state=graine)
    return (u * s) @ vt


def tfidf(items):
    X = TfidfVectorizer(token_pattern=r"\S+").fit_transform(items.doc)
    return X.toarray().astype(np.float32)


def cbf(hist, V):
    """Profil = centroïde TF-IDF des ressources consultées ; score = cosinus."""
    P = hist.astype(np.float32) @ V
    P /= np.maximum(np.linalg.norm(P, axis=1, keepdims=True), 1e-9)
    return P @ V.T


def ncf(d, hist, dim=32, epoques=5, neg=4, lr=2e-3, graine=0):
    """Neural Collaborative Filtering (He et al., 2017) : GMF + MLP, négatifs tirés dans les modules suivis."""
    import torch
    from torch import nn
    torch.manual_seed(graine)
    r = np.random.default_rng(graine)

    class NCF(nn.Module):
        def __init__(s):
            super().__init__()
            s.ug, s.ig = nn.Embedding(d.nU, dim), nn.Embedding(d.nI, dim)
            s.um, s.im = nn.Embedding(d.nU, dim), nn.Embedding(d.nI, dim)
            for e in (s.ug, s.ig, s.um, s.im):
                nn.init.normal_(e.weight, std=.05)
            s.mlp = nn.Sequential(nn.Linear(2 * dim, 64), nn.ReLU(), nn.Linear(64, 32), nn.ReLU())
            s.out = nn.Linear(dim + 32, 1)

        def forward(s, u, i):
            return s.out(torch.cat([s.ug(u) * s.ig(i), s.mlp(torch.cat([s.um(u), s.im(i)], -1))], -1)).squeeze(-1)

    m = NCF()
    opt = torch.optim.Adam(m.parameters(), lr=lr, weight_decay=1e-6)
    pu, pi = np.nonzero(hist & d.inscrit)
    listes = [np.flatnonzero(x) for x in d.inscrit]
    tailles = np.array([len(l) for l in listes])
    M = np.zeros((d.nU, tailles.max()), int)
    for k, l in enumerate(listes):
        M[k, :len(l)] = l
    perte = nn.BCEWithLogitsLoss(reduction="none")
    for _ in range(epoques):
        nu = np.repeat(pu, neg)
        ni = M[nu, (r.random(len(nu)) * tailles[nu]).astype(int)]
        w = np.r_[np.ones(len(pu)), (~hist[nu, ni]).astype(float)]  # faux négatifs : poids nul
        U, I, Y = np.r_[pu, nu], np.r_[pi, ni], np.r_[np.ones(len(pu)), np.zeros(len(nu))]
        o = r.permutation(len(U))
        for b in np.array_split(o, len(o) // 8192 + 1):
            l = (perte(m(torch.as_tensor(U[b]), torch.as_tensor(I[b])), torch.as_tensor(Y[b], dtype=torch.float32))
                 * torch.as_tensor(w[b], dtype=torch.float32)).mean()
            opt.zero_grad(); l.backward(); opt.step()
    with torch.no_grad():
        it = torch.arange(d.nI)
        return np.stack([m(torch.full((d.nI,), u), it).numpy() for u in range(d.nU)])
