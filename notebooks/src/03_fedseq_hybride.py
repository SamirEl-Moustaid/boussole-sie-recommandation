# %% [markdown]
# # 03 — FedSeq (apprentissage fédéré) et hybride *Switching* + MMR
# **Principe.** Un étudiant = un client. L'historique et le vecteur de préférence $u=\sum_j w_j P_j$, $w_j\propto 2^{-\mathrm{rang}_j/H}$, restent locaux ; le score est $s(u,i)=u^\top Q_i+b_i$. Seul un delta $(\Delta P,\Delta Q,\Delta b)$ de norme bornée est transmis, puis agrégé (FedAvg + Adam côté serveur).
#
# Les clients sont ici **simulés** à partir d'OULAD ; sur la plateforme, le même calcul s'exécute dans le navigateur (`plateforme/static/core.js`).
# %%
import sys, json; sys.path.insert(0, "..")
import numpy as np, pandas as pd
from pathlib import Path
from recsys_fed import data, baselines as B, federe as F, hybride as H, metriques as M
from recsys_fed.experiences import lancer, style, BLEU, ORANGE, AQUA, JAUNE
plt = style(); R = Path("../resultats"); FIG = R/"figures"
d = pd.read_pickle("../donnees/oulad_2014J.pkl"); V = B.tfidf(d.items); S = V @ V.T
def ctx(c):
    h = data.historique(d, c); return h, data.fenetre(d, c, c+30), data.candidats(d, c), h.sum(0)
hv, Yv, Cv, popv = ctx(120)
nd = lambda s, C, Y: M.par_utilisateur(M.top_k(s, C), Y)["nDCG@10"][Y.any(1)].mean()
# %% [markdown]
# ## 1. Réglage sur la validation (jours 120-150)
# Négatifs : softmax sur tous les candidats du module non consultés avant la coupe locale (pas d'échantillonnage, donc pas de biais de tirage).
# %%
grille = [dict(demi_vie=3.), dict(demi_vie=5.), dict(demi_vie=10.), dict(demi_vie=5., pas_locaux=5), dict(demi_vie=5., lr_serveur=.05), dict(demi_vie=5., dim=64)]
grille = [dict(tours=600) | g for g in grille]
sorties = lancer(d, [(120, g, None) for g in grille])
val = pd.DataFrame([g | {"nDCG@10 (val)": nd(F.scorer(t, d.premier, 120, c.demi_vie), Cv, Yv)} for g, (t, c) in zip(grille, sorties)]); val.round(4)
# %% [markdown]
# La dimension 64 gagne moins de 0,01 mais doublerait la taille du modèle téléchargé et du delta transmis : on garde 32. Configuration retenue : dimension 32, demi-vie 5, 5 pas locaux, 1 000 tours, 256 clients attendus par tour, norme bornée à 1.
#
# ## 2. Quand le modèle fédéré est-il fiable ? Cold-start étudiant et choix de l'aiguillage
# On retire **10 % des étudiants de l'entraînement** et on ne révèle au modèle que leurs *n* dernières consultations.
# %%
RET = dict(tours=1000, demi_vie=5., pas_locaux=5)
r = np.random.default_rng(0); nouv = r.random(d.nU) < .1
(th_h, _), (th_v, _) = lancer(d, [(120, RET, np.flatnonzero(~nouv)), (120, RET, None)])
e = nouv & Yv.any(1) & (hv.sum(1) >= 30); p7 = B.popularite(d, 120, 7)
def tronquer(premier, h, n):
    cle = np.where(h, -premier, 10**6); rg = np.argsort(np.argsort(cle, 1, kind="stable"), 1)
    return np.where(h & (rg < n), premier, data.JAMAIS)
ns = [0, 1, 2, 3, 5, 8, 12, 20, 30]; courbe = []
for n in ns:
    pr = tronquer(d.premier[e], hv[e], n)
    courbe.append(dict(n=n, FedSeq=nd(F.scorer(th_h, pr, 120, 5.), Cv[e], Yv[e]), CBF=nd(B.cbf(pr < 120, V), Cv[e], Yv[e]), Popularite7j=nd(p7[e], Cv[e], Yv[e])))
courbe = pd.DataFrame(courbe); print(e.sum(), "étudiants inconnus du modèle"); courbe.round(4)
# %%
anc = 120 - np.where(hv, d.premier, -999).max(1); fv = F.scorer(th_v, d.premier, 120, 5.)
a = M.par_utilisateur(M.top_k(p7, Cv), Yv)["nDCG@10"]; b = M.par_utilisateur(M.top_k(fv, Cv), Yv)["nDCG@10"]
bornes = [0, 7, 14, 30, 60, 999]; et = ["≤7 j", "8-14 j", "15-30 j", "31-60 j", ">60 j"]
anciennete = pd.DataFrame([dict(anciennete=t, n=int(m.sum()), Popularite7j=a[m].mean(), FedSeq=b[m].mean()) for t, lo, hi in zip(et, bornes, bornes[1:]) for m in [Yv.any(1) & (anc > lo) & (anc <= hi)]])
fig, ax = plt.subplots(1, 2, figsize=(11, 3.4))
for c, k, nom in ((BLEU, "FedSeq", "FedSeq (local)"), (ORANGE, "Popularite7j", "Popularité 7 j"), (AQUA, "CBF", "CBF")):
    ax[0].plot(courbe.n, courbe[k], color=c, marker="o", ms=5, label=nom)
ax[0].axvline(3, color="#888", lw=1, ls="--"); ax[0].text(3.4, .2, "τ = 3", color="#444"); ax[0].legend(loc="center right", fontsize=8, bbox_to_anchor=(1, .45))
ax[0].set(title="Nouvel étudiant : nDCG@10 selon l'historique local", xlabel="Consultations récentes connues (n)", ylabel="nDCG@10", ylim=(0, .6))
x = np.arange(5); ax[1].bar(x-.2, anciennete.FedSeq, .38, color=BLEU, label="FedSeq"); ax[1].bar(x+.2, anciennete.Popularite7j, .38, color=ORANGE, label="Popularité 7 j")
ax[1].set_xticks(x, et); ax[1].legend(fontsize=8); ax[1].set(title="Selon l'ancienneté de la dernière activité", xlabel="Dernière nouvelle consultation", ylabel="nDCG@10")
plt.tight_layout(); plt.savefig(FIG/"switching.png"); plt.show(); anciennete.round(4)
# %% [markdown]
# **Règle d'aiguillage déduite des données de validation** : branche *froide* (popularité récente agrégée) si $n<\tau=3$ **ou** si la dernière activité date de plus de $\delta=30$ jours ; branche *fédérée locale* sinon.
# %% [markdown]
# À $n=2$, FedSeq reste légèrement sous la popularité récente ; à $n=3$ il la dépasse. Dans la population de validation presque tous les étudiants ont un long historique : $\tau$ y change peu le score global (tableau ci-dessous), c'est la courbe précédente qui le fixe.
# %%
def hybride(theta, premier, c, h, tau=3, delta=30):
    n = h.sum(1); der = c - np.where(h, premier, -999).max(1)
    froid = (n < tau) | (der > delta)
    return np.where(froid[:, None], B.popularite(d, c, 7), F.scorer(theta, premier, c, 5.)), froid
pd.DataFrame([dict(tau=t, delta=x, ndcg=nd(hybride(th_v, d.premier, 120, hv, t, x)[0], Cv, Yv)) for t in (1, 3, 5) for x in (7, 14, 30, 60, 9999)]).pivot(index="tau", columns="delta", values="ndcg").round(4)
# %% [markdown]
# ### Aiguillage au niveau item (ressources froides)
# Une ressource observée moins de *s* fois peut emprunter l'embedding moyen de ses voisins TF-IDF.
# %%
froids = []
for s in (0, 1, 5, 20):
    t2, fr = (th_v, []) if s == 0 else H.completer_items_froids(th_v, V, popv, s)
    froids.append(dict(seuil=s, items_concernes=len(fr), ndcg=nd(F.scorer(t2, d.premier, 120, 5.), Cv, Yv)))
froids = pd.DataFrame(froids); froids.round(4)
# %% [markdown]
# **Résultat négatif assumé** : avec les métadonnées pauvres d'OULAD, cet emprunt n'améliore pas la précision et la dégrade quand le seuil monte. Il n'est donc pas activé dans l'hybride évalué ici ; il reste utilisé sur la plateforme, où une ressource sans aucune trace n'a pas d'autre représentation possible.
#
# ## 3. Diversification MMR : choix de λ sur la validation
# %%
hyv, _ = hybride(th_v, d.premier, 120, hv)
lam = pd.DataFrame([dict(lam=l, **M.evaluer(H.mmr(hyv, Cv, S, l), Yv, S, popv)) for l in (1, .9, .8, .7, .6, .5, .3)])
fig, ax = plt.subplots(figsize=(5.6, 3.4)); ax.plot(lam.ILD, lam["nDCG@10"], color=BLEU, marker="o", ms=6)
for _, q in lam.iterrows(): ax.annotate(f"λ={q.lam:g}", (q.ILD, q["nDCG@10"]), xytext=(5, 6), textcoords="offset points", fontsize=8)
ax.set(title="Compromis précision / diversité (validation)", xlabel="ILD", ylabel="nDCG@10"); ax.margins(.12); plt.savefig(FIG/"mmr.png"); plt.show()
lam.round(4)
# %% [markdown]
# λ = 0,8 : diversité nettement supérieure pour une perte de nDCG inférieure à 0,01.
#
# ## 4. Évaluation finale sur le test (jours 150-180) et ablation
# Réentraînement sur les jours < 150. Trois graines pour FedSeq ; l'équivalent centralisé (mêmes équations, un seul pas, sans écrêtage) donne un ordre de grandeur du coût de la fédération (il n'a pas reçu de réglage propre) ; les variantes bruitées mesurent le coût de la confidentialité différentielle au niveau client.
# %%
ht, Yt, Ct, popt = ctx(150); et_ = Yt.any(1)
DP = dict(tours=400, demi_vie=5., pas_locaux=5, clients=1024)
taches = [RET | dict(graine=g) for g in (0, 1, 2)] + [dict(tours=2000, demi_vie=5., pas_locaux=1, clip=1e9)] + [DP | dict(sigma=s) for s in (0, .5, 1., 2.)]
ent = lancer(d, [(150, k, None) for k in taches])
evt = lambda tk: M.evaluer(tk, Yt, S, popt)
fs = [F.scorer(t, d.premier, 150, 5.) for t, _ in ent]
hy, froid_t = hybride(ent[0][0], d.premier, 150, ht)
tops = {"FedSeq seul": M.top_k(fs[0], Ct), "Hybride (sans MMR)": M.top_k(hy, Ct), "Hybride + MMR (λ=0,8)": H.mmr(hy, Ct, S, .8)}
tab = pd.DataFrame({k: evt(v) for k, v in tops.items()}).T
base = pd.DataFrame(json.load(open(R/"02_baselines.json"))).T
print(f"Étudiants évalués : {et_.sum()} ; aiguillés vers la branche froide : {(froid_t & et_).sum()}")
pd.concat([base, tab]).round(4)
# %%
gr = np.array([evt(M.top_k(s, Ct))["nDCG@10"] for s in fs[:3]]); cen = evt(M.top_k(fs[3], Ct))
print(f"FedSeq, 3 graines : {gr.mean():.4f} ± {gr.std(ddof=1):.4f} | équivalent centralisé : {cen['nDCG@10']:.4f}")
pr7 = M.par_utilisateur(np.load("../donnees/baselines_test_topk.npz")["m1"], Yt)["nDCG@10"][et_]
u = {k: M.par_utilisateur(v, Yt)["nDCG@10"][et_] for k, v in tops.items()}
ic = {"FedSeq - Pop. 7 j": M.bootstrap_diff(u["FedSeq seul"], pr7), "Hybride - FedSeq": M.bootstrap_diff(u["Hybride (sans MMR)"], u["FedSeq seul"]), "MMR - sans MMR": M.bootstrap_diff(u["Hybride + MMR (λ=0,8)"], u["Hybride (sans MMR)"])}
pd.DataFrame(ic, index=["différence nDCG@10", "IC95 bas", "IC95 haut"]).T.round(4)
# %% [markdown]
# ### Coût de la confidentialité différentielle
# Garantie au niveau **client** (tout l'historique d'un étudiant), δ = 1/|U|, comptable RDP du mécanisme gaussien sous-échantillonné.
# %%
q = 1024/d.nU
dp = pd.DataFrame([dict(sigma=k["sigma"], epsilon=F.epsilon_dp(k["sigma"], q, 400, 1/d.nU), ndcg=evt(M.top_k(s, Ct))["nDCG@10"]) for k, s in zip(taches[4:], fs[4:])]); dp.round(4)
# %% [markdown]
# ### Scénario cold-start sur le test : que gagne l'aiguillage ?
# **Lecture du tableau principal** : l'hybride et FedSeq seul sont statistiquement indiscernables en moyenne, car 94 % des étudiants testés ont un historique suffisant. L'intérêt du *Switching* se voit en cold-start :
#
# Mêmes étudiants (présents à l'entraînement : scénario légèrement optimiste pour FedSeq), historique tronqué aux *n* dernières consultations.
# %%
cold = []
for n in (0, 1, 2, 3, 5):
    pr = tronquer(d.premier, ht, n); hh = pr < 150
    s1 = F.scorer(ent[0][0], pr, 150, 5.); s2, _ = hybride(ent[0][0], pr, 150, hh)
    cold.append(dict(n=n, FedSeq=nd(s1, Ct, Yt), Hybride=nd(s2, Ct, Yt)))
cold = pd.DataFrame(cold); cold.round(4)
# %% [markdown]
# ## 5. Agrégation sécurisée : le serveur ne voit pas les deltas individuels
# %%
vrais = [np.random.default_rng(k).normal(0, .01, 200) for k in range(8)]
masq, somme = F.agregation_securisee(vrais)
print("corrélation delta réel / delta masqué :", round(float(np.corrcoef(vrais[0], masq[0])[0, 1]), 3)); print("erreur max sur la somme :", np.abs(somme-np.sum(vrais, 0)).max())
# %% [markdown]
# ## 6. Audit : longue traîne et équité entre sous-groupes (OULAD)
# Les attributs démographiques servent **uniquement** à l'audit, jamais à la recommandation. Égalité des chances : écart de Recall@10 entre groupes.
# %%
queue = np.argsort(-popt, kind="stable")[d.nI//5:]
expo = {k: float(np.isin(v[et_][v[et_] >= 0], queue).mean()) for k, v in (tops | {"Popularité (cumulée)": np.load("../donnees/baselines_test_topk.npz")["m0"], "Popularité récente (7 j)": np.load("../donnees/baselines_test_topk.npz")["m1"]}).items()}
print("Part des recommandations hors des 20 % de ressources les plus populaires :", {k: round(v, 3) for k, v in expo.items()})
rec = M.par_utilisateur(tops["Hybride + MMR (λ=0,8)"], Yt)["Recall@10"]; eq = []
for col in ("gender", "disability", "age_band", "highest_education"):
    for g, ix in d.users.groupby(col).groups.items():
        m = np.zeros(d.nU, bool); m[ix] = True; m &= et_
        if m.sum() >= 50: eq.append(dict(attribut=col, groupe=g, n=int(m.sum()), recall=rec[m].mean()))
eq = pd.DataFrame(eq); eq.round(4)
# %%
eq.groupby("attribut").recall.agg(lambda x: x.max()-x.min()).rename("écart de Recall@10").round(4)
# %% [markdown]
# ## 7. Inspection qualitative : quels étudiants le modèle sert-il mal ?
# %%
un = M.par_utilisateur(tops["Hybride + MMR (λ=0,8)"], Yt)["nDCG@10"]
mod = d.items.code_module.to_numpy(); prem = np.array([mod[x][0] if x.any() else "" for x in d.inscrit])
qual = pd.DataFrame([dict(module=m, n=int(k.sum()), nDCG=un[k].mean(), sans_succes=(un[k] == 0).mean(), part_positifs_froids=Yt[k][:, popt < 5].sum()/Yt[k].sum()) for m in np.unique(mod) for k in [et_ & (prem == m)]]); qual.round(3)
# %% [markdown]
# ## 8. Export du modèle sérialisé et des résultats
# %%
th = ent[0][0]
np.savez_compressed("../plateforme/modeles/oulad_fedseq.npz", P=th[0].astype(np.float32), Q=th[1].astype(np.float32), b=th[2].astype(np.float32), V=V, module=mod.astype(str),
    pop7=B.popularite(d, 150, 7)[0], premier=np.where(ht, d.premier, data.JAMAIS)[et_][:500], inscrit=d.inscrit[et_][:500])
json.dump(dict(test=tab.to_dict("index"), graines=gr.tolist(), centralise=cen, ic=ic, dp=dp.to_dict("records"), courbe=courbe.to_dict("records"), anciennete=anciennete.to_dict("records"), lam=lam.to_dict("records"),
    cold=cold.to_dict("records"), froids=froids.to_dict("records"), expo=expo, equite=eq.to_dict("records"), qual=qual.to_dict("records"), n_test=int(et_.sum()), n_froid=int((froid_t & et_).sum()), val=val.to_dict("records")), open(R/"03_fedseq.json", "w"), indent=1, default=float)
