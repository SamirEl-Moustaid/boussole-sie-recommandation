# %% [markdown]
# # 04 — Agents synthétiques : résultats **simulés** et audit critique
# > ⚠️ Rien dans ce notebook ne vient d'étudiants réels. Ces chiffres ne doivent jamais être additionnés à ceux du terrain.
#
# **Protocole.** 40 agents **à règles probabilistes** (aucun LLM) utilisent la vraie API et le vrai moteur embarqué (`plateforme/simulation/agents.mjs`). Cinq personas ; chacun déclare un ou deux thèmes et possède un thème *caché* qu'il ne déclare pas. La probabilité d'ouvrir une ressource dépend du thème, de la langue, du niveau et de la position ; 12 % des ouvertures sont des « pièges du clic ».
#
# **Contrôle négatif.** Des agents *neutres* ignorent totalement le contenu : une évaluation saine ne doit alors trouver aucune différence entre A et B.
#
# Reproduire : `python scripts/campagne_simulation.py` (l'affectation A/B est tirée par le serveur : les chiffres varient légèrement d'une exécution à l'autre).
# %%
import json, numpy as np, pandas as pd, sys; sys.path.insert(0, "..")
from recsys_fed.experiences import style, BLEU, ORANGE
plt = style(); R = json.load(open("../resultats/simulation.json"))
nor = [r["metriques"] for r in R if not r["neutre"]]; neu = [r["metriques"] for r in R if r["neutre"]]
m = nor[0]; print(len(nor), "campagnes normales,", len(neu), "campagnes neutres"); m["objectif"]
# %% [markdown]
# ## 1. Classement préquentiel (moyenne des campagnes)
# %%
cl = lambda L: pd.DataFrame({k: pd.DataFrame([x["classement"]["modeles"][k] for x in L]).mean() for k in ("popularite", "cbf", "fedseq", "hybride")}).T
pd.concat({"agents normaux": cl(nor), "agents neutres": cl(neu)}).round(3)
# %% [markdown]
# ## 2. Test A/B et contrôle négatif
# %%
def resume(L):
    o = []
    for k in ("completion", "quiz", "satisfaction"):
        a = [x["ab"][k] for x in L]; d = np.array([x["moyB"]-x["moyA"] for x in a])
        o.append(dict(mesure=k, A=np.mean([x["moyA"] for x in a]), B=np.mean([x["moyB"] for x in a]), ecart=d.mean(), erreur_type=d.std(ddof=1)/len(d)**.5, d_cohen=np.mean([x["d"] for x in a]), rejets=f"{sum(x['p']<.05 for x in a)}/{len(a)}"))
    return pd.DataFrame(o)
res = pd.concat({"normaux": resume(nor), "neutres": resume(neu)}); res.round(4)
# %%
fig, ax = plt.subplots(figsize=(6.4, 3)); r = np.random.default_rng(0)
for y, L, c, t in ((1, nor, BLEU, "Agents normaux"), (0, neu, ORANGE, "Agents neutres")):
    d = [100*(x["ab"]["completion"]["moyB"]-x["ab"]["completion"]["moyA"]) for x in L]; ax.scatter(d, y+r.uniform(-.13, .13, len(d)), color=c, s=36, edgecolor="white")
ax.axvline(0, color="#888", lw=1); ax.set_yticks([0, 1], ["Agents neutres", "Agents normaux"]); ax.set_ylim(-.5, 1.5); ax.grid(axis="y", visible=False)
ax.set(title="Écart B − A du taux de complétion, par campagne simulée", xlabel="Points de pourcentage"); plt.savefig("../resultats/figures/simulation_ab.png"); plt.show()
# %% [markdown]
# **Lecture critique.** Avec des agents normaux, B gagne à chaque fois. Avec des agents neutres, l'écart disparaît. Le gain simulé démontre donc que *la chaîne fonctionne et détecte un effet quand il existe*, pas que de vrais étudiants en profiteraient : l'effet est **écrit dans les règles des agents** (ils aiment les thèmes qu'ils déclarent, et l'hybride recommande les thèmes déclarés). C'est le biais circulaire.
#
# ## 3. Une bulle de filtres que les agents révèlent
# %%
ex = pd.DataFrame([{t["nom"]: t["part"] for t in x["equite"]["theme"]} for x in nor]).mean().sort_values(); ex.round(3)
# %% [markdown]
# Les thèmes « Systèmes de recommandation » et « Langue & LLM » ne sont déclarés par aucun persona, alors que deux personas s'intéressent en secret au second. Ils sont presque invisibles : MMR diversifie **à l'intérieur** du vivier pertinent, il ne crée pas d'exposition pour un thème absent du profil. C'est une limite réelle du système.
#
# ## 4. Bilan de l'usage de données synthétiques
# | Apports constatés | Limites constatées |
# |---|---|
# | A révélé deux défauts corrigés : rangs hors vivier MMR ignorés (score de l'hybride gonflé) et ex æquo de popularité départagés par l'ordre du catalogue | Comportements homogènes : cinq personas, pas de fatigue, pas d'effet de groupe |
# | Test de charge et de bout en bout avant ouverture | Piège du clic *décrété* à 12 %, sans lien avec une vraie difficulté |
# | Contrôle négatif de la chaîne statistique | Biais circulaire sur toute mesure d'efficacité |
# %%
json.dump(dict(classement=cl(nor).to_dict("index"), classement_neutre=cl(neu).to_dict("index"), ab=resume(nor).to_dict("records"), ab_neutre=resume(neu).to_dict("records"), exposition=ex.to_dict(), n_normal=len(nor), n_neutre=len(neu),
    exemple=dict(objectif=m["objectif"], diversite=m["diversite"], ops={k: m["ops"][k] for k in ("p50", "p95", "local_p95")}, etl_ms=float(np.mean([c["ms"] for c in m["etl"]])))), open("../resultats/04_simulation.json", "w"), indent=1, default=float)
