# %% [markdown]
# # 02 — Baselines sous split temporel strict
# Popularité, Item-Based CF, SVD, CBF TF-IDF et NCF. Hyperparamètres choisis sur la **validation** uniquement ; le test (jours 150-180) n'est lu qu'une fois, dans la dernière section.
# %%
import sys, json; sys.path.insert(0, "..")
import numpy as np, pandas as pd
from pathlib import Path
from recsys_fed import data, baselines as B, metriques as M
R = Path("../resultats"); d = pd.read_pickle("../donnees/oulad_2014J.pkl")
V = B.tfidf(d.items); S = V @ V.T
def contexte(c):
    h = data.historique(d, c); return h, data.fenetre(d, c, c+30), data.candidats(d, c), h.sum(0)
h, Y, C, pop = contexte(120)
ev = lambda s: M.evaluer(M.top_k(s, C), Y, S, pop)
# %% [markdown]
# ## 1. Popularité : attention à la baseline trop faible
# Dans un LMS, l'intérêt suit le calendrier du cours. Une popularité *cumulée* recommande des contenus d'octobre en février. Nous testons donc aussi une popularité **récente**, nettement plus difficile à battre.
# %%
pd.DataFrame({"cumulée" if w is None else f"{w} derniers jours": ev(B.popularite(d, 120, w)) for w in (None, 28, 14, 7)}).T.round(4)
# %% [markdown]
# ## 2. Filtrage collaboratif : Item-CF et SVD
# %%
res = {f"Item-CF k={k}": ev(B.item_cf(h, voisins=k)) for k in (20, 50, 100)}
res |= {f"SVD rang={r}": ev(B.svd(h, r)) for r in (16, 32, 64)}
pd.DataFrame(res).T.round(4)
# %% [markdown]
# ## 3. Contenu : TF-IDF
# OULAD est anonymisé : ni titre ni texte. Le « document » d'une ressource se réduit au module, au type d'activité et à la semaine prévue (renseignée pour ~20 % des ressources). Le CBF est donc structurellement désavantagé ici ; ce ne sera pas le cas sur la plateforme, où les ressources ont un titre, une description et des mots-clés.
# %%
print(d.items.doc.sample(3, random_state=1).to_list()); pd.DataFrame({"CBF": ev(B.cbf(h, V))}).T.round(4)
# %% [markdown]
# ## 4. NCF (GMF + MLP), 4 négatifs par positif tirés dans les modules suivis
# %%
pd.DataFrame({f"NCF {e} époques": ev(B.ncf(d, h, epoques=e)) for e in (3, 8)}).T.round(4)
# %% [markdown]
# ## 5. Évaluation finale sur le test (réentraînement sur les jours < 150)
# %%
h, Y, C, pop = contexte(150)
scores = {"Popularité (cumulée)": B.popularite(d, 150), "Popularité récente (7 j)": B.popularite(d, 150, 7),
          "Item-CF": B.item_cf(h, voisins=20), "SVD": B.svd(h, 64), "CBF TF-IDF": B.cbf(h, V), "NCF": B.ncf(d, h, epoques=8)}
tab = pd.DataFrame({k: ev(s) for k, s in scores.items()}).T; tab.round(4)
# %%
json.dump(tab.to_dict("index"), open(R/"02_baselines.json", "w"), indent=1)
np.savez_compressed("../donnees/baselines_test_topk.npz", **{f"m{i}": M.top_k(s, C) for i, s in enumerate(scores.values())})
# %% [markdown]
# **Lecture.** Les modèles collaboratifs « statiques » (Item-CF, SVD, NCF) sont dominés par la popularité récente : ils ignorent l'ordre des consultations. C'est la référence que le modèle fédéré doit dépasser pour que le résultat ait un sens.
