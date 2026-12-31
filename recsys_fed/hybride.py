"""Hybridation Switching (Chapitre 3) et re-ranking MMR."""
import numpy as np


def completer_items_froids(theta, V, compte, seuil=20, k=10):
    """Aiguillage niveau ITEM : un item trop peu observé emprunte l'embedding moyen de ses k voisins TF-IDF chauds."""
    P, Q, b = [x.copy() for x in theta]
    chaud = np.flatnonzero(compte >= seuil)
    froid = np.flatnonzero(compte < seuil)
    if not len(froid) or not len(chaud):
        return [P, Q, b], froid
    S = V[froid] @ V[chaud].T
    k = min(k, len(chaud))
    vois = np.argsort(-S, axis=1, kind="stable")[:, :k]
    w = np.take_along_axis(S, vois, 1) + 1e-6
    w /= w.sum(1, keepdims=True)
    P[froid] = np.einsum("fk,fkd->fd", w, P[chaud][vois])
    Q[froid] = np.einsum("fk,fkd->fd", w, Q[chaud][vois])
    b[froid] = (w * b[chaud][vois]).sum(1)
    return [P, Q, b], froid


def mmr(scores, masque, sim, lam=0.7, k=10, vivier=50):
    """MMR glouton vectorisé ; scores normalisés min-max sur le vivier de chaque étudiant."""
    U = len(scores)
    s = np.where(masque, scores, -np.inf)
    C = np.argsort(-s, axis=1, kind="stable")[:, :vivier]
    v = np.take_along_axis(s, C, 1)
    ok = np.isfinite(v)
    lo = np.where(ok, v, np.inf).min(1, keepdims=True)
    hi = np.where(ok, v, -np.inf).max(1, keepdims=True)
    with np.errstate(invalid="ignore"):
        rel = np.where(ok, (v - lo) / np.maximum(hi - lo, 1e-9), -np.inf)
    maxsim = np.zeros_like(rel)
    pris = ~ok
    out = np.full((U, k), -1)
    a = np.arange(U)
    for t in range(k):
        x = np.where(pris, -np.inf, lam * rel - (1 - lam) * maxsim)
        j = x.argmax(1)
        bon = np.isfinite(x[a, j])
        out[bon, t] = C[a, j][bon]
        pris[a, j] = True
        maxsim = np.maximum(maxsim, sim[C[a, j][:, None], C])
    return out
