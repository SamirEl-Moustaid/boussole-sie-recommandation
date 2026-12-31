"""Métriques du Chapitre 5 : classement, diversité, couverture, nouveauté, significativité."""
import numpy as np


def top_k(scores, masque, k=10):
    s = np.where(masque, scores, -np.inf)
    # départage stable et identique pour tous les modèles (tri stable sur l'indice)
    t = np.argsort(-s, axis=1, kind="stable")[:, :k]
    ok = np.take_along_axis(np.isfinite(s), t, 1)
    return np.where(ok, t, -1)


def par_utilisateur(topk, verite, k=10):
    """Precision, Recall, nDCG, HR, MRR par utilisateur (pertinence binaire : 2^rel-1 = rel)."""
    U = np.arange(len(topk))[:, None]
    rel = np.where(topk >= 0, verite[U, np.maximum(topk, 0)], False).astype(float)
    n = verite.sum(1)
    w = 1 / np.log2(np.arange(2, k + 2))
    idcg = np.array([w[:min(int(x), k)].sum() for x in n])
    rang = np.where(rel.any(1), rel.argmax(1) + 1, np.inf)
    return {"Prec@10": rel.sum(1) / k, "Recall@10": rel.sum(1) / np.maximum(n, 1),
            "nDCG@10": (rel * w).sum(1) / np.maximum(idcg, 1e-9),
            "HR@10": rel.any(1).astype(float), "MRR": 1 / rang}


def ild(topk, sim):
    """Diversité intra-liste moyenne, d(i,j) = 1 - cosinus TF-IDF."""
    vals = []
    for l in topk:
        l = l[l >= 0]
        if len(l) > 1:
            s = sim[np.ix_(l, l)]
            n = len(l)
            vals.append(1 - (s.sum() - np.trace(s)) / (n * (n - 1)))
    return float(np.mean(vals)) if vals else 0.0


def couverture(topk, nI):
    return len(np.unique(topk[topk >= 0])) / nI


def nouveaute(topk, pop, nU):
    p = np.maximum(pop, 1) / nU
    return float(np.mean(-np.log2(p[topk[topk >= 0]])))


def evaluer(topk, verite, sim, pop):
    ev = verite.any(1)
    m = {k: float(v[ev].mean()) for k, v in par_utilisateur(topk, verite).items()}
    m["ILD"] = ild(topk[ev], sim)
    m["Coverage"] = couverture(topk[ev], verite.shape[1])
    m["Novelty"] = nouveaute(topk[ev], pop, len(verite))
    return m


def bootstrap_diff(a, b, n=2000, graine=0):
    """IC 95 % bootstrap apparié de la moyenne de (a-b)."""
    r = np.random.default_rng(graine)
    d = a - b
    m = np.array([d[r.integers(0, len(d), len(d))].mean() for _ in range(n)])
    return float(d.mean()), float(np.quantile(m, .025)), float(np.quantile(m, .975))


def welch(a, b):
    """t de Student (variances inégales), p-value bilatérale et d de Cohen (B - A)."""
    from scipy import stats
    a, b = np.asarray(a, float), np.asarray(b, float)
    t, p = stats.ttest_ind(b, a, equal_var=False)
    s = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    return float(t), float(p), float((b.mean() - a.mean()) / s)
