"""FedSeq : recommandeur séquentiel léger entraîné par Federated Averaging (un étudiant = un client).

Modèle partagé : P (embeddings d'entrée), Q (embeddings de sortie), b (biais).
Représentation LOCALE de l'étudiant : u = somme_j w_j P_j, w_j proportionnel à 2^(-rang_j / demi_vie).
Score : s(u, i) = u . Q_i + b_i.
Le vecteur u et l'historique ne quittent jamais le client ; seul un delta (P, Q, b) borné est transmis.
"""
from dataclasses import dataclass, field
import numpy as np
import torch

JAMAIS = 10_000


@dataclass
class Config:
    dim: int = 32
    demi_vie: float = 10.0
    tours: int = 400
    clients: int = 256
    pas_locaux: int = 3
    lr_local: float = 0.5
    lr_serveur: float = 0.02
    horizon: int = 30
    clip: float = 1.0
    sigma: float = 0.0         # multiplicateur de bruit gaussien (DP client)
    coupe_min: int = 14
    biais_recent: float = 0.5  # part des coupes locales tirées dans les 45 derniers jours
    graine: int = 0
    journal: list = field(default_factory=list)


def poids_historique(premier, coupe, demi_vie):
    """w_j normalisés, du plus récent au plus ancien. premier: [B, I], coupe: [B, 1]."""
    vu = premier < coupe
    cle = np.where(vu, premier, -JAMAIS)
    rang = np.argsort(np.argsort(-cle, axis=1, kind="stable"), axis=1, kind="stable")
    w = np.where(vu, 2.0 ** (-rang / demi_vie), 0.0)
    return (w / np.maximum(w.sum(1, keepdims=True), 1e-9)).astype(np.float32)


def initialiser(nI, cfg):
    g = torch.Generator().manual_seed(cfg.graine)
    return [torch.randn(nI, cfg.dim, generator=g) * .1, torch.randn(nI, cfg.dim, generator=g) * .1,
            torch.zeros(nI)]


def maj_locales(theta, W, Y, M, cfg):
    """Entraînement local de B clients en parallèle : chacun part de theta et fait E pas de SGD."""
    P, Q, b = theta
    B = W.shape[0]
    Pc, Qc, bc = P.expand(B, *P.shape).clone(), Q.expand(B, *Q.shape).clone(), b.expand(B, -1).clone()
    cible = Y / Y.sum(1, keepdim=True)
    perte = 0
    for e in range(cfg.pas_locaux):
        u = torch.einsum("bi,bid->bd", W, Pc)
        s = torch.einsum("bd,bid->bi", u, Qc) + bc
        logp = torch.log_softmax(s.masked_fill(~M, -1e9), 1)
        if e == 0:
            perte = -(cible * logp.clamp(min=-50)).sum(1).mean().item()
        G = (logp.exp() - cible) * M
        du = torch.einsum("bi,bid->bd", G, Qc)
        Qc -= cfg.lr_local * G[:, :, None] * u[:, None, :]
        Pc -= cfg.lr_local * W[:, :, None] * du[:, None, :]
        bc -= cfg.lr_local * G
    return Pc - P, Qc - Q, bc - b, perte


def entrainer(premier, inscrit, modules, coupe, cfg, clients=None, suivi=None):
    """Boucle fédérée : tirage des clients, SGD local, écrêtage par client, agrégation bruitée, FedAdam."""
    r = np.random.default_rng(cfg.graine)
    gen = torch.Generator().manual_seed(cfg.graine + 1)
    nU, nI = premier.shape
    clients = np.arange(nU) if clients is None else np.asarray(clients)
    # Fuite impossible : tout ce qui dépasse la coupe est effacé avant l'entraînement.
    vis = np.where(premier < coupe, premier, JAMAIS)
    idx_mod = [np.flatnonzero(modules == m) for m in np.unique(modules)]
    theta = initialiser(nI, cfg)
    m1 = [torch.zeros_like(x) for x in theta]
    m2 = [torch.zeros_like(x) for x in theta]
    q = min(1.0, cfg.clients / len(clients))
    for t in range(1, cfg.tours + 1):
        choisis = clients[r.random(len(clients)) < q]          # échantillonnage de Poisson
        rec = r.random(len(choisis)) < cfg.biais_recent
        c = np.where(rec, r.integers(max(cfg.coupe_min, coupe - 45), coupe - 6, len(choisis)),
                     r.integers(cfg.coupe_min, coupe - 6, len(choisis)))
        somme = [torch.zeros_like(x) for x in theta]
        pertes = []
        for im in idx_mod:                                     # un client ne manipule que son module
            ok = inscrit[choisis][:, im[0]]
            us, cc = choisis[ok], c[ok][:, None]
            if not len(us):
                continue
            pr = vis[np.ix_(us, im)]
            Y = (pr >= cc) & (pr < cc + cfg.horizon)
            H = pr < cc
            ok = Y.any(1) & H.any(1)
            if not ok.any():
                continue
            pr, Y, H, cc = pr[ok], Y[ok], H[ok], cc[ok]
            W = torch.from_numpy(poids_historique(pr, cc, cfg.demi_vie))
            ii = torch.from_numpy(im)
            dP, dQ, db, l = maj_locales([x[ii] for x in theta], W, torch.from_numpy(Y.astype(np.float32)),
                                        torch.from_numpy(~H), cfg)
            norme = (dP.pow(2).sum((1, 2)) + dQ.pow(2).sum((1, 2)) + db.pow(2).sum(1)).sqrt()
            f = (cfg.clip / norme.clamp(min=1e-9)).clamp(max=1.0)
            for s, dx in zip(somme, (dP, dQ, db)):
                s[ii] += torch.einsum("b,b...->...", f, dx)
            pertes.append(l)
        for k, x in enumerate(theta):
            g = somme[k]
            if cfg.sigma > 0:
                g = g + torch.randn(g.shape, generator=gen) * cfg.sigma * cfg.clip
            g = g / (q * len(clients))
            m1[k] = .9 * m1[k] + .1 * g
            m2[k] = .99 * m2[k] + .01 * g * g
            lr = cfg.lr_serveur * min(1, 2 * (1 - t / (cfg.tours + 1)))
            theta[k] = x + lr * (m1[k] / (1 - .9 ** t)) / ((m2[k] / (1 - .99 ** t)).sqrt() + 1e-6)
        cfg.journal.append(float(np.mean(pertes)) if pertes else np.nan)
        if suivi and t % suivi[0] == 0:
            suivi[1](t, theta)
    return [x.numpy() for x in theta]


def scorer(theta, premier, coupe, demi_vie):
    """Inférence locale pour tous les étudiants (matrice complète, usage offline)."""
    P, Q, b = theta
    W = poids_historique(premier, np.full((len(premier), 1), coupe), demi_vie)
    return (W @ P) @ Q.T + b


# --------------------------------------------------------------------------- confidentialité
def epsilon_dp(sigma, q, tours, delta):
    """Budget (epsilon, delta) du mécanisme gaussien sous-échantillonné (comptable RDP, ordres entiers)."""
    from scipy.special import gammaln, logsumexp
    if sigma == 0:
        return float("inf")
    meilleur = np.inf
    for a in list(range(2, 64)) + [80, 128, 256]:
        k = np.arange(a + 1)
        lb = gammaln(a + 1) - gammaln(k + 1) - gammaln(a - k + 1)
        lq = np.where(k > 0, k * np.log(q), 0) + np.where(a - k > 0, (a - k) * np.log1p(-q) if q < 1 else -np.inf, 0)
        rdp = tours * logsumexp(lb + lq + (k * k - k) / (2 * sigma ** 2)) / (a - 1)
        eps = rdp + np.log1p(-1 / a) - (np.log(delta) + np.log(a)) / (a - 1)
        meilleur = min(meilleur, eps)
    return float(meilleur)


def agregation_securisee(deltas, graine=0):
    """Masques additifs par paires (principe de Bonawitz et al., 2017) : le serveur ne voit que des vecteurs masqués.

    Démonstration pédagogique sans gestion des abandons ni échange de clés Diffie-Hellman.
    """
    deltas = [np.asarray(x, float) for x in deltas]
    masques = [x.copy() for x in deltas]
    for i in range(len(deltas)):
        for j in range(i + 1, len(deltas)):
            m = np.random.default_rng([graine, i, j]).normal(0, 100, deltas[0].shape)
            masques[i] += m
            masques[j] -= m
    return masques, np.sum(masques, axis=0)
