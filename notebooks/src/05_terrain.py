# %% [markdown]
# # 05 — Terrain M2 SIE (TN / TA) : interactions **réelles**
# Ce notebook lit les cinq CSV exportés depuis le tableau de bord de l'instance *terrain* (bas de page, « Exporter »), à déposer dans `donnees/terrain_export/`. **Tant que ces fichiers sont absents, aucun chiffre de terrain n'est produit.** Puis `python rapport/construire_rapport.py` reporte les valeurs dans les tableaux 1 et 3 et la section 4.3.
# %%
import sys, json, os; sys.path.insert(0, "..")
import numpy as np, pandas as pd
from pathlib import Path
from recsys_fed.metriques import welch
D = Path(os.environ.get("TERRAIN_EXPORT", "../donnees/terrain_export")); SORTIE = Path(os.environ.get("TERRAIN_SORTIE", "../resultats/05_terrain.json"))
noms = ("evenement", "liste", "rang", "compteur", "requete")
T = {n: pd.read_csv(D/f"{n}.csv") for n in noms if (D/f"{n}.csv").exists() and (D/f"{n}.csv").stat().st_size > 5}
ok = {"evenement", "compteur", "requete"} <= set(T); print("Fichiers trouvés :", sorted(T) or "aucun", "| analyse possible :", ok)
# %% [markdown]
# ## 1. Volumes par cohorte (tableau 1) et objectif de l'énoncé
# Les événements ne portent aucun identifiant : la sparsité exacte par paire (u, i) est **volontairement incalculable**. On donne une borne inférieure, $1-\text{clics}/(|U||I|)$.
# %%
res = dict(disponible=ok)
if ok:
    e, c = T["evenement"], T["compteur"]; inter = e[e.type.isin(["clic", "temps", "completion", "note", "quiz", "satisfaction"])]
    for co in ("TN", "TA"):
        u = int(((c.cohorte == co) & (c.clics > 0)).sum()); x = inter[inter.cohorte == co]; k = int((x.type == "clic").sum())
        res[co] = dict(U=u, I=int(x.item.nunique()), interactions=len(x), sparsite_min=1-k/(u*64) if u else None, types=x.type.value_counts().to_dict())
    U, n = res["TN"]["U"]+res["TA"]["U"], len(inter)
    print(f"{U} étudiants actifs (objectif 20-30 : {'atteint' if U >= 20 else 'NON atteint'}), {n} interactions (objectif 150-250 : {'atteint' if n >= 150 else 'NON atteint'})")
pd.DataFrame({k: res[k] for k in ("TN", "TA") if k in res})
# %% [markdown]
# ## 2. Test A/B : t de Student, p-value, d de Cohen
# Unité statistique : l'étudiant. Critère principal fixé à l'avance : taux de complétion des ressources recommandées.
# %%
if ok:
    res["ab"] = {}
    for nom, a, b in (("completion", "completions_reco", "expositions"), ("quiz", "quiz_somme", "quiz"), ("satisfaction", "satisfaction_somme", "satisfaction_n")):
        x = c[c[b] > 0]; g = {k: (x[a]/x[b])[x.groupe == k].to_numpy() for k in "AB"}
        t, p, d = welch(g["A"], g["B"]) if min(map(len, g.values())) >= 2 and x[a].div(x[b]).std() > 0 else (None,)*3
        res["ab"][nom] = dict(nA=len(g["A"]), nB=len(g["B"]), A=float(g["A"].mean()) if len(g["A"]) else None, B=float(g["B"].mean()) if len(g["B"]) else None, t=t, p=p, d=d)
pd.DataFrame(res.get("ab", {})).T
# %% [markdown]
# ## 3. Classement en ligne et latence de service
# %%
if ok:
    q = T["requete"]; l = q[q.route.str.endswith("/recommend/{user_id}")].ms
    res["ops"] = dict(p50=float(l.quantile(.5)), p95=float(l.quantile(.95)), n=len(l), erreurs=float((q.statut >= 500).mean()))
    if "rang" in T: res["ndcg"] = {m: float(np.where(T["rang"][m] <= 10, 1/np.log2(T["rang"][m]+1), 0).mean()) for m in ("popularite", "cbf", "fedseq", "hybride")}; res["n_rangs"] = len(T["rang"])
json.dump(res, open(SORTIE, "w"), indent=1, default=float); res if ok else "En attente des données de terrain."
