"""Schéma de l'architecture réellement implémentée."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from recsys_fed.experiences import style
from matplotlib.patches import FancyBboxPatch
plt = style(); E, B, G, O = "#191919", "#1f6f8b", "#0f6b5c", "#c2541b"
fig, ax = plt.subplots(figsize=(11, 5.9)); ax.set(xlim=(0, 110), ylim=(0, 59)); ax.axis("off")
def zone(x, y, w, h, t, c, f): ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.5", fc=f, ec=c, lw=1.3)); ax.text(x+1.5, y+h-2.6, t, color=c, weight="bold", fontsize=11)
def bte(x, y, w, h, t, d): ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=.8", fc="white", ec="#9aa5a3", lw=1)); ax.text(x+w/2, y+h-2.2, t, ha="center", weight="bold", fontsize=9, color=E); ax.text(x+w/2, y+(h-3.4)/2, d, ha="center", va="center", fontsize=7.9, color="#444", linespacing=1.35)
def fl(a, b, t="", p=None, c="#555"): 
    ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", color=c, lw=1.5, shrinkA=0, shrinkB=0))
    if t: ax.text(*p, t, fontsize=7.8, color=c, ha="center", va="center", linespacing=1.25)
zone(1, 1, 33, 57, "Appareil de l'étudiant", G, "#eef7f5"); zone(54, 1, 55, 57, "Serveur (un conteneur Docker)", B, "#eef5f8")
bte(4, 42, 27, 11, "1. Frontend étudiant", "consentement, questionnaire, Top-10,\nexplications, notes, mini-quiz, droits"); bte(4, 28, 27, 10.5, "Moteur embarqué (core.js)", "aiguillage, FedSeq local, MMR,\nexplication exacte"); bte(4, 16, 27, 8.5, "Historique brut", "stockage local du navigateur,\njamais journalisé côté serveur"); bte(4, 4, 27, 8.5, "Entraînement local", "SGD, écrêtage (norme ≤ 1), bruit")
fl((17.5, 38.5), (17.5, 42)); fl((17.5, 24.5), (17.5, 28)); fl((17.5, 16), (17.5, 12.5))
bte(57, 42, 23, 11, "2. API REST FastAPI", "/recommend, /feedback, /model,\n/federated, /admin/metrics\ncache Top-K 60 s, exclusions"); bte(84, 42, 22, 11, "1 bis. Tableau de bord", "SSE toutes les 2 s, curseur λ,\nA/B, équité, dérives, cycle ETL")
bte(57, 27, 23, 10.5, "4. Couche modèle", "FedSeq vN sérialisé (.npz),\nbranche froide, MMR"); bte(84, 27, 22, 10.5, "5. Logs + monitoring", "événements sans identifiant,\nlatences, dérives (PSI)")
bte(57, 15, 23, 8.5, "3. Feature Store", "profils et items versionnés"); bte(84, 15, 22, 8.5, "6. Entrepôt analytique", "schéma en étoile (SQLite)"); bte(57, 4, 49, 7.5, "6 bis. Pipeline ETL et ré-entraînement fédéré", "popularité 7 j, agrégation si ≥ 3 contributions, nouvelle version")
fl((54+3, 50), (31, 50), "Top-K (froid, groupe A)", (43.8, 51.8), B); fl((57, 44.5), (31, 34.5), "modèle global\n+ λ", (46.5, 36.6), B); fl((31, 45), (57, 47.4), "événements\nminimisés", (40, 43.2), G); 
ax.plot([31, 50, 50], [8, 8, 8], color=O, lw=1.5); fl((50, 8), (57, 8), c=O); ax.text(43.8, 10.6, "delta borné et bruité\n(tampon en mémoire)", fontsize=7.8, color=O, ha="center")
fl((68.5, 37.5), (68.5, 42)); fl((95, 37.5), (95, 42)); fl((80, 44), (84, 36)); fl((95, 27), (95, 23.5)); fl((68.5, 23.5), (68.5, 27)); fl((95, 15), (95, 11.5)); fl((68.5, 11.5), (68.5, 15)); 
ax.plot([81.8, 81.8], [11.5, 31], color="#555", lw=1.5); fl((81.8, 31), (80, 31))
plt.savefig(__import__("pathlib").Path(__file__).resolve().parents[1]/"resultats/figures/architecture.png")
