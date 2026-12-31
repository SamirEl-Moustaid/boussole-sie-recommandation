# %% [markdown]
# # 01 — OULAD : exploration, nettoyage et split temporel
# **Mini-projet Systèmes de Recommandation — Piste 4 (Federated Learning / On-device)** — Samir El-Moustaid & Omar Mansouri
#
# Objectifs : (1) décrire OULAD, (2) choisir un périmètre qui autorise un split temporel **strict**, (3) mesurer sparsité, longue traîne et cold-start.
#
# Source : Kuzilek, Hlosta & Zdrahal (2017), *Open University Learning Analytics Dataset*, licence CC-BY 4.0. Les CSV sont attendus dans `donnees/oulad/`.
# %%
import sys, json; sys.path.insert(0, "..")
import numpy as np, pandas as pd
from pathlib import Path
from recsys_fed import data
from recsys_fed.experiences import style, BLEU, ORANGE, AQUA
plt = style(); D = Path("../donnees/oulad"); R = Path("../resultats"); FIG = R / "figures"
# %% [markdown]
# ## 1. Vue d'ensemble du dataset complet
# %%
brut = pd.concat([b for b in pd.read_csv(D/"studentVle.csv", chunksize=2_000_000)], ignore_index=True)
info = pd.read_csv(D/"studentInfo.csv", na_values="?"); vle = pd.read_csv(D/"vle.csv", na_values="?")
vue = {"inscriptions": len(info), "etudiants": int(info.id_student.nunique()), "lignes_clics": len(brut), "clics": int(brut.sum_click.sum()),
       "ressources": int(vle.id_site.nunique()), "presentations": int(info.groupby(["code_module","code_presentation"]).ngroups)}
vue
# %%
pd.DataFrame({"valeurs manquantes info": info.isna().sum()}).query("`valeurs manquantes info`>0"), f"week_from manquant : {vle.week_from.isna().mean():.1%}", f"doublons exacts dans studentVle : {brut.duplicated().sum():,}"
# %% [markdown]
# ## 2. Pourquoi se limiter à la présentation 2014J ?
# Dans OULAD, les dates sont **relatives** au début de chaque présentation et les `id_site` changent d'une présentation à l'autre. Mélanger les présentations rendrait un « split temporel » trompeur : le jour 100 de 2013J précède le jour 0 de 2014J.
# Les 7 modules de **2014J** démarrent ensemble (octobre 2014) : un même jour relatif y correspond à la même période, et la coupe est la même pour tous les étudiants.
# %%
tr = brut[brut.code_presentation == "2014J"]
d = data.preparer(D, tr)
obs = int((d.premier < data.JAMAIS).sum())
print(f"|U|={d.nU:,}  |I|={d.nI:,}  lignes étudiant-ressource-jour={len(tr):,}  paires (u,i)={obs:,}")
print(f"Sparsité = 1 - {obs:,}/({d.nU:,} x {d.nI:,}) = {1-obs/(d.nU*d.nI):.2%}")
print(f"Sparsité restreinte aux modules suivis = {1-obs/d.inscrit.sum():.2%}")
# %% [markdown]
# **Nettoyage effectué** : les reclics quotidiens d'une même ressource sont repliés sur la *première consultation*. Une répétition peut traduire une difficulté plutôt qu'un intérêt (piège du clic, Ch. 1) : le nombre de clics n'est donc jamais utilisé comme poids. Les séquences sont ordonnées par jour de première consultation.
# %% [markdown]
# ## 3. Longue traîne, activité et arrivée des nouvelles ressources
# %%
pop = (d.premier < data.JAMAIS).sum(0); act = (d.premier < data.JAMAIS).sum(1)
arr = np.where(d.premier < data.JAMAIS, d.premier, 10**6).min(0)
fig, ax = plt.subplots(1, 3, figsize=(12, 3.2))
ax[0].plot(np.arange(1, d.nI+1), np.sort(pop)[::-1], color=BLEU); ax[0].set(yscale="log", title="Longue traîne", xlabel="Rang de la ressource", ylabel="Étudiants (log)")
ax[1].hist(act, bins=50, color=BLEU, edgecolor="white"); ax[1].set(title="Ressources vues par étudiant", xlabel="Ressources distinctes", ylabel="Étudiants")
ax[2].step(np.sort(arr), np.arange(1, d.nI+1)/d.nI*100, color=BLEU); ax[2].set(title="Apparition des ressources", xlabel="Jour du semestre", ylabel="% du catalogue déjà observé")
for c, t in ((120, "validation"), (150, "test")):
    ax[2].axvline(c, color="#888", lw=1, ls="--"); ax[2].text(c+3, 12 if c==120 else 4, t, fontsize=8, color="#444")
plt.tight_layout(); plt.savefig(FIG/"eda.png"); plt.show()
part20 = np.sort(pop)[::-1][:d.nI//5].sum()/pop.sum()
print(f"Les 20 % de ressources les plus vues concentrent {part20:.1%} des interactions ; médiane par étudiant : {np.median(act):.0f}")
# %% [markdown]
# ## 4. Split temporel strict
# | Bloc | Jours | Rôle |
# |---|---|---|
# | Entraînement | < 120 | apprentissage pendant le réglage |
# | Validation | [120, 150) | choix de **tous** les hyperparamètres |
# | Test | [150, 180) | évaluation finale unique, après réentraînement sur < 150 |
#
# La vérité terrain est l'ensemble des ressources consultées **pour la première fois** dans la fenêtre. Candidats : ressources des modules suivis, non encore consultées.
# %%
lignes = []
for nom, c in (("validation", 120), ("test", 150)):
    Y = data.fenetre(d, c, c+30); h = data.historique(d, c); C = data.candidats(d, c)
    assert not (Y & h).any(), "fuite de données"
    assert (Y <= C).all(), "vérité hors candidats"
    froid = h.sum(0) < 5
    lignes.append(dict(bloc=nom, interactions_avant=int(h.sum()), etudiants_evalues=int(Y.any(1).sum()), positifs=int(Y.sum()), positifs_par_etudiant=Y.sum()/Y.any(1).sum(),
                       items_froids=int(froid.sum()), part_positifs_froids=Y[:, froid].sum()/Y.sum(), candidats_par_etudiant=C[Y.any(1)].sum(1).mean()))
split = pd.DataFrame(lignes); split.round(3)
# %%
json.dump({**vue, "U": d.nU, "I": d.nI, "lignes_2014J": len(tr), "paires": obs, "sparsite": 1-obs/(d.nU*d.nI), "sparsite_modules": 1-obs/d.inscrit.sum(),
           "part20": part20, "mediane_activite": float(np.median(act)), "split": split.to_dict("records")}, open(R/"01_eda.json", "w"), indent=1, default=float)
pd.to_pickle(d, "../donnees/oulad_2014J.pkl")
# %% [markdown]
# **À retenir.** La matrice est très creuse, la longue traîne est marquée, et une part importante du catalogue n'apparaît qu'au fil du semestre : le problème est d'abord *temporel* et le cold-start item est structurel.
