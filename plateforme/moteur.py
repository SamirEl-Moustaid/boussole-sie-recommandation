"""Couche modèle : modèle fédéré global sérialisé, branche froide, MMR et moteur de benchmark OULAD."""
import json, threading, time
from pathlib import Path
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
import base

ICI = Path(__file__).parent
CAT = json.load(open(ICI / "catalogue.json", encoding="utf8"))
ITEMS, THEMES = CAT["items"], CAT["themes"]
N, DIM, DEMI_VIE, TAU, DELTA = len(ITEMS), 16, 5.0, 3, 30
MODELES = base.DOSSIER / "modeles"
MODELES.mkdir(exist_ok=True)

_docs = [f"{i['mots']} {i['mots']} {THEMES[i['theme']]} {i['titre']} {i['description']}" for i in ITEMS]
V = TfidfVectorizer(strip_accents="unicode", sublinear_tf=True).fit_transform(_docs).toarray()
SIM = V @ V.T


class Etat:
    """Modèle global courant + tampon fédéré. Le tampon n'existe qu'en mémoire : un delta individuel n'est jamais écrit."""
    def __init__(self):
        self.verrou = threading.RLock()
        self.tampon, self.deja = [], set()
        r = base.lire("SELECT * FROM fs_modele ORDER BY version DESC LIMIT 1")
        if r:
            z = np.load(MODELES / r[0]["fichier"]); self.P, self.Q, self.b = z["P"], z["Q"], z["b"]; self.version = r[0]["version"]
        else:
            # Démarrage à chaud sémantique : P = Q = projection SVD du TF-IDF, donc FedSeq se comporte d'abord comme un CBF.
            u, s, _ = np.linalg.svd(V, full_matrices=False)
            E = u[:, :DIM] * s[:DIM]
            self.P = E / np.linalg.norm(E, axis=1, keepdims=True) * 1.5
            self.Q, self.b, self.version = self.P.copy(), np.zeros(N), 0
            self._sauver(0, 0.0)
        self.charger_pop()

    def charger_pop(self):
        r = base.lire("SELECT item, popularite FROM fs_item WHERE version=(SELECT MAX(version) FROM fs_item)")
        self.pop = np.zeros(N)
        for x in r:
            self.pop[x["item"]] = x["popularite"]
        # Départage des ex aequo par un ordre fixe mais mélangé : sinon l'ordre du catalogue favorise les premiers thèmes.
        self.pop = self.pop + 1e-3 * np.random.default_rng(0).permutation(N) / N
        self.paquet_json = None

    def _sauver(self, contributions, norme):
        f = f"fedseq_v{self.version}.npz"
        np.savez(MODELES / f, P=self.P, Q=self.Q, b=self.b)
        base.ecrire("INSERT OR REPLACE INTO fs_modele VALUES(?,?,?,?,?)", self.version, time.time(), contributions, norme, f)

    def deposer(self, delta, version, empreinte):
        d = np.asarray(delta, float)
        if d.shape != (N * (2 * DIM + 1),) or not np.isfinite(d).all():
            return "format"
        with self.verrou:
            if not 0 <= version <= self.version:
                return "version"
            if empreinte in self.deja:
                return "deja"
            # Second écrêtage côté serveur : un client malveillant ne peut pas dominer la moyenne.
            d *= min(1.0, 1.5 / max(np.linalg.norm(d), 1e-12))
            self.tampon.append(d / np.sqrt(1 + self.version - version)); self.deja.add(empreinte)
        return "ok"

    def agreger(self, k_min):
        """FedAvg tamponné : rien n'est appliqué tant que k_min étudiants distincts n'ont pas contribué."""
        with self.verrou:
            n = len(self.tampon)
            if n < k_min:
                return 0
            m = np.mean(self.tampon, 0); self.tampon, self.deja = [], set()
            c = N * DIM
            self.P = self.P + m[:c].reshape(N, DIM); self.Q = self.Q + m[c:2 * c].reshape(N, DIM); self.b = self.b + m[2 * c:]
            self.version += 1; self._sauver(n, float(np.linalg.norm(m))); self.paquet_json = None
            return n

    def paquet(self):
        """Tout ce qu'il faut pour recommander sur l'appareil, sans donnée personnelle."""
        if self.paquet_json is None:
            a = lambda x: np.round(x, 5).tolist()
            self.paquet_json = dict(version=self.version, dim=DIM, demi_vie=DEMI_VIE, tau=TAU, delta_jours=DELTA, themes=THEMES,
                                    items=ITEMS, P=a(self.P), Q=a(self.Q), b=a(self.b), S=a(SIM), pop=a(self.pop))
        return self.paquet_json


etat = Etat()


def scores_froids(themes, langues, niveau, pop):
    return np.array([0.6 * (i["theme"] in themes) + 0.15 * (1 - abs(i["niveau"] - niveau) / 2) + 0.15 * (i["langue"] in langues) for i in ITEMS]) + 0.1 * pop


def scores_fedseq(hist, P, Q, b):
    w = 2.0 ** (-np.arange(len(hist))[::-1] / DEMI_VIE)
    return Q @ ((w / w.sum()) @ P[hist]) + b


def mmr(s, sim, exclus, lam, k, vivier=40):
    masque = np.ones(len(s), bool); masque[list(exclus)] = False
    C = [int(i) for i in np.argsort(-s, kind="stable") if masque[i]][:vivier]
    if not C:
        return []
    C = np.array(C); rel = (s[C] - s[C[-1]]) / max(s[C[0]] - s[C[-1]], 1e-9)
    ms, pris, L = np.zeros(len(C)), np.zeros(len(C), bool), []
    for _ in range(min(k, len(C))):
        v = np.where(pris, -np.inf, lam * rel - (1 - lam) * ms)
        j = int(np.flatnonzero(v >= v.max() - 1e-12)[0]); L.append(int(C[j])); pris[j] = True
        ms = np.maximum(ms, sim[C[j], C]) if len(L) > 1 else sim[C[j], C].copy()
    return L


def raison(i, themes, langues, niveau):
    it, r = ITEMS[i], []
    if it["theme"] in themes: r.append(f"votre thème « {THEMES[it['theme']]} »")
    if it["niveau"] == niveau: r.append("votre niveau")
    if it["langue"] in langues: r.append("votre langue")
    return "Correspond à " + ", ".join(r) if r else "Appréciée dans la promotion"


def ild(l):
    if len(l) < 2: return 0.0
    s = SIM[np.ix_(l, l)]
    return float(1 - (s.sum() - np.trace(s)) / (len(l) * (len(l) - 1)))


class MoteurOulad:
    """Test de charge : modèle OULAD (1 649 ressources) servi par la même API, sur des profils anonymes du dataset."""
    def __init__(self, f):
        z = np.load(f); self.P, self.Q, self.b, self.V, self.pop = z["P"], z["Q"], z["b"], z["V"], z["pop7"]
        self.premier, self.inscrit = z["premier"], z["inscrit"]; self.sim = self.V @ self.V.T

    def recommander(self, u, lam, k):
        pr = self.premier[u]; vu = pr < 10_000; h = np.flatnonzero(vu); h = h[np.argsort(pr[h], kind="stable")]
        froid = len(h) < TAU or 150 - pr[h[-1]] > DELTA
        s = self.pop if froid else scores_fedseq(h, self.P, self.Q, self.b)
        return mmr(s, self.sim, np.flatnonzero(vu | ~self.inscrit[u]), lam, k), "froid" if froid else "federe"


_f = ICI / "modeles" / "oulad_fedseq.npz"
oulad = MoteurOulad(_f) if _f.exists() else None
