"""Calcul des indicateurs du tableau de bord. Tout vient de tables sans identité ou de compteurs pseudonymes."""
import math, time
from collections import Counter
import numpy as np
import base
from moteur import ITEMS, N, THEMES, etat

ROUTES_RECO = "route LIKE '%/recommend/{user_id}'"


def welch(a, b):
    """t de Student à variances inégales, p-value bilatérale, d de Cohen (B - A), IC 95 % de l'écart."""
    from scipy import stats
    a, b = np.asarray(a, float), np.asarray(b, float)
    r = dict(nA=len(a), nB=len(b), moyA=float(a.mean()) if len(a) else None, moyB=float(b.mean()) if len(b) else None, t=None, p=None, d=None, ic=None)
    if len(a) >= 2 and len(b) >= 2:
        va, vb = a.var(ddof=1), b.var(ddof=1); se = math.sqrt(va / len(a) + vb / len(b))
        if se > 0:
            x = stats.ttest_ind(b, a, equal_var=False); ic = x.confidence_interval()
            sp = math.sqrt(((len(a) - 1) * va + (len(b) - 1) * vb) / (len(a) + len(b) - 2))
            r.update(t=float(x.statistic), p=float(x.pvalue), d=float((b.mean() - a.mean()) / sp), ic=[float(ic.low), float(ic.high)])
    return r


def classement(lignes):
    """Un seul item pertinent par évaluation préquentielle : Recall=HR, Precision=HR/K, IDCG=1."""
    out = {}
    for m in ("popularite", "cbf", "fedseq", "hybride"):
        r = np.array([x[m] for x in lignes], float)
        if not len(r): out[m] = None; continue
        h = r <= 10
        out[m] = {"Precision@10": h.mean() / 10, "Recall@10": h.mean(), "nDCG@10": float(np.where(h, 1 / np.log2(r + 1), 0).mean()), "HR@10": h.mean(), "MRR": float((1 / r).mean())}
        out[m] = {k: float(v) for k, v in out[m].items()}
    return out


def psi(ref, act, cles):
    a, b = Counter(ref), Counter(act)
    p = np.array([a[c] + .5 for c in cles]); q = np.array([b[c] + .5 for c in cles]); p /= p.sum(); q /= q.sum()
    return float(((q - p) * np.log(q / p)).sum())


def _derive(valeur, seuil, n, mini):
    if n < mini: return dict(valeur=None, statut="insuffisant", n=n, mini=mini)
    return dict(valeur=valeur, statut="alerte" if valeur > seuil else "ok", seuil=seuil, n=n)


def tout():
    maintenant = time.time()
    U = base.lire("SELECT id,cohorte,groupe,themes FROM fs_utilisateur ORDER BY rowid"); C = {c["id"]: c for c in base.lire("SELECT * FROM compteur")}
    ev = base.lire("SELECT t,type,item,valeur,cohorte,groupe,reco FROM evenement"); rg = base.lire("SELECT * FROM rang ORDER BY id"); li = base.lire("SELECT * FROM liste ORDER BY id")
    inter = [e for e in ev if e["type"] in ("clic", "temps", "completion", "note", "quiz", "satisfaction")]
    moy = lambda l: float(np.mean(l)) if len(l) else None
    # -- éducation par cohorte
    edu = {}
    for co in ("TN", "TA"):
        c = [C[u["id"]] for u in U if u["cohorte"] == co and u["id"] in C]; s = lambda k: sum(x[k] for x in c)
        edu[co] = dict(etudiants=len(c), actifs=sum(x["clics"] > 0 for x in c), interactions=sum(e["cohorte"] == co for e in inter),
            completion=s("completions_reco") / s("clics_reco") if s("clics_reco") else None, quiz=s("quiz_somme") / s("quiz") if s("quiz") else None,
            progres=s("progres_somme") / s("progres_n") if s("progres_n") else None, satisfaction=s("satisfaction_somme") / s("satisfaction_n") if s("satisfaction_n") else None,
            themes=moy([x["themes_distincts"] for x in c if x["completions"]]))
    # -- A/B : l'unité statistique est l'étudiant
    ab, defs = {}, {"completion": ("Taux de complétion (complétions / ressources recommandées distinctes)", "completions_reco", "expositions"),
        "quiz": ("Score moyen aux mini-quiz (%)", "quiz_somme", "quiz"), "satisfaction": ("Satisfaction déclarée (1-5)", "satisfaction_somme", "satisfaction_n")}
    for k, (nom, a, b) in defs.items():
        g = {x: [C[u["id"]][a] / C[u["id"]][b] for u in U if u["groupe"] == x and u["id"] in C and C[u["id"]][b] > 0] for x in "AB"}
        ab[k] = dict(nom=nom, **welch(g["A"], g["B"]))
    # -- équité et exposition
    ex = [e for e in ev if e["type"] == "exposition"]; rang_pop = set(np.argsort(-etat.pop, kind="stable")[:N // 5].tolist())
    queue = {co: moy([e["item"] not in rang_pop for e in ex if e["cohorte"] == co]) for co in ("TN", "TA")}
    hr = {co: moy([r["hybride"] <= 10 for r in rg if r["cohorte"] == co]) for co in ("TN", "TA")}
    ec = lambda d: abs(d["TN"] - d["TA"]) if None not in d.values() else None
    def expo(cle, vals):
        n = Counter(ITEMS[e["item"]][cle] for e in ex); c = Counter(i[cle] for i in ITEMS); T = sum(n.values())
        return [dict(cle=v, nom=THEMES.get(v, v), part=n[v] / T if T else 0, catalogue=c[v] / N) for v in vals]
    # -- piège du clic
    pieges = Counter(e["item"] for e in ev if e["type"] == "piege")
    # -- dérives
    th = [ITEMS[e["item"]]["theme"] for e in ev if e["type"] in ("clic", "completion")]; cles = list(THEMES); m = len(th) // 2
    pf = [t for u in U for t in u["themes"].split(",") if t]; mp = len(pf) // 2
    h = [r["hybride"] <= 10 for r in rg]; mh = len(h) // 2
    derive = {"Data drift": dict(quoi="PSI des thèmes consultés (1re vs 2de moitié)", **_derive(psi(th[:m], th[m:], cles) if m else None, .25, len(th), 60)),
              "Feature drift": dict(quoi="PSI des thèmes déclarés à l'inscription", **_derive(psi(pf[:mp], pf[mp:], cles) if mp else None, .25, len(pf), 40)),
              "Concept drift": dict(quoi="Baisse du HR@10 de l'hybride", **_derive(float(np.mean(h[:mh]) - np.mean(h[mh:])) if mh else None, .10, len(h), 40))}
    # -- opérations
    rq = base.lire(f"SELECT t,ms,statut FROM requete WHERE {ROUTES_RECO} ORDER BY id DESC LIMIT 2000"); lat = [r["ms"] for r in rq]
    nb = base.lire("SELECT COUNT(*) n, COALESCE(SUM(statut>=500),0) e FROM requete")[0]; loc = [l["ms"] for l in li if l["lieu"] == "appareil"]
    pc = lambda l, q: float(np.percentile(l, q)) if len(l) else None
    serie = [dict(p50=pc(b, 50), p95=pc(b, 95)) for b in [lat[::-1][i:i + 25] for i in range(0, min(len(lat), 1000), 25)] if len(b) >= 5][-30:]
    cyc = base.lire("SELECT * FROM cycle_etl ORDER BY id DESC LIMIT 8", base=base.dw)
    vol = Counter(int((maintenant - e["t"]) // 300) for e in inter if maintenant - e["t"] < 7200)
    rec = li[-300:]; par = lambda g: [l for l in rec if l["groupe"] == g]
    div = {g: dict(ild=moy([l["ild"] for l in par(g)]), nouveaute=moy([l["nouveaute"] for l in par(g)]), couverture=len({e["item"] for e in ex if e["groupe"] == g}) / N, listes=len(par(g))) for g in "AB"}
    return dict(t=maintenant, objectif=dict(etudiants=sum(1 for u in U if C.get(u["id"], {}).get("clics", 0) > 0), inscrits=len(U), interactions=len(inter), TN=edu["TN"]["interactions"], TA=edu["TA"]["interactions"]),
        classement=dict(n=len(rg), modeles=classement(rg)), diversite=div, education=edu, ab=ab,
        equite=dict(parite=dict(ecart=ec(queue), **queue), chances=dict(ecart=ec(hr), **hr), langue=expo("langue", ["fr", "en", "ar"]), theme=expo("theme", list(THEMES))),
        piege=[dict(titre=ITEMS[i]["titre"], n=n) for i, n in pieges.most_common(5)], derive=derive,
        ops=dict(n=len(lat), p50=pc(lat, 50), p95=pc(lat, 95), moyenne=moy(lat), requetes=nb["n"], erreurs=nb["e"], taux_erreur=nb["e"] / nb["n"] if nb["n"] else 0, local_n=len(loc), local_p50=pc(loc, 50), local_p95=pc(loc, 95),
                 serie=serie, volume=[vol.get(i, 0) for i in range(23, -1, -1)]),
        etl=cyc, federe=dict(version=etat.version, tampon=len(etat.tampon), participants=base.lire("SELECT COUNT(*) n FROM fs_utilisateur WHERE federe=1")[0]["n"],
                             versions=base.lire("SELECT version,contributions,norme,cree FROM fs_modele ORDER BY version DESC LIMIT 8")))
