# Boussole SIE — Mini-projet Systèmes de Recommandation (Piste 4)
Samir El-Moustaid & Omar Mansouri, M2 SIE, ENS Meknès. Encadrant : Pr. Abdelaaziz Hessane.

Recommandation éducative hybride (*Switching*) : apprentissage fédéré, inférence dans le navigateur, historique jamais centralisé.

**En ligne :** https://plateforme-production-c3bad9d4.up.railway.app (administration : `/admin`)

| Livrable | Emplacement |
|---|---|
| Notebooks exécutés | `notebooks/01…05.ipynb` (sources éditables dans `notebooks/src/`) |
| Plateforme (FastAPI, frontend, tableau de bord, ETL) | `plateforme/` |
| Rapport | `rapport/Rapport_Piste4_ElMoustaid_Mansouri.docx` et `.pdf` |
| Présentation | `presentation/Presentation_Piste4_ElMoustaid_Mansouri.pptx` |
| Fiche d'enregistrement | `Fiche_enregistrement_binome.docx` |

## 1. Lancer la plateforme en local
```bash
cd plateforme
pip install -r requirements.txt
MOT_DE_PASSE_ADMIN=choisir CODE_PROMO=SIE2026 uvicorn app:app --port 8000 --no-access-log
```
Étudiant : http://localhost:8000 — Administration : http://localhost:8000/admin — API : http://localhost:8000/docs

Sous Windows (PowerShell) : `$env:MOT_DE_PASSE_ADMIN="choisir"; $env:CODE_PROMO="SIE2026"; uvicorn app:app --port 8000 --no-access-log`

| Variable | Défaut | Rôle |
|---|---|---|
| `MODE` | `terrain` | `simulation` affiche un bandeau et autorise les agents |
| `MOT_DE_PASSE_ADMIN` | aléatoire, affiché au démarrage | accès à `/admin` |
| `CODE_PROMO` | vide | réserve l'inscription à la promotion |
| `ETL_MINUTES` | 10 | période du cycle ETL et du ré-entraînement |
| `K_MIN_FEDERE` | 3 | contributions minimales avant agrégation |
| `DOSSIER_DONNEES` | `donnees/terrain` | bases SQLite et versions du modèle |

## 2. Mettre en ligne pour les étudiants TN et TA
1. `python plateforme/outils/verifier_liens.py` depuis votre ordinateur, et corriger les liens signalés dans `outils/construire_catalogue.py`.
2. Pousser le projet sur GitHub, puis sur Render : *New > Blueprint* (`render.yaml` est fourni). Avec Docker sur un serveur : `cd plateforme && MOT_DE_PASSE_ADMIN=… CODE_PROMO=… docker compose up -d`, derrière un proxy HTTPS.
   Avec Railway : *New Project > Deploy from GitHub repo*, puis dans le service : *Root Directory* = `/plateforme`, variables `MODE=terrain`, `MOT_DE_PASSE_ADMIN`, `CODE_PROMO` et `PORT=8000`, un volume monté sur `/data`, une seule réplique, *Healthcheck Path* = `/sante`, puis *Networking > Generate Domain* (port 8000).
3. **Garder un stockage persistant** (`/data`) et **un seul processus** : le tampon fédéré et le cache sont en mémoire.
4. Diffuser le lien et le code aux deux cohortes ; suivre l'objectif (20 à 30 étudiants, 150 à 250 interactions) dans le tableau de bord.

Mettre à jour l'instance Railway actuelle, depuis la racine du projet : `npx @railway/cli login`, `npx @railway/cli link`, puis `npx @railway/cli up`. Le volume `/data` conserve les données.

## 3. Reporter les résultats réels
1. Tableau de bord, bas de page : télécharger les 5 CSV dans `donnees/terrain_export/`.
2. `python scripts/construire_notebooks.py 05`
3. `python rapport/construire_rapport.py` : les tableaux 1 et 3 et la section 4.3 se remplissent. Ce script **réécrit** le .docx : faites vos retouches manuelles après. Les zones surlignées restantes se complètent à la main.
4. `npm install pptxgenjs && node presentation/construire_presentation.js` pour la diapositive terrain (ou la modifier directement dans PowerPoint).

## 4. Reproduire les expériences
Télécharger OULAD (https://archive.ics.uci.edu/dataset/349) et extraire les CSV dans `donnees/oulad/`, puis :
```bash
pip install -r requirements.txt
python scripts/construire_notebooks.py 01 02 03
python scripts/campagne_simulation.py
python scripts/construire_notebooks.py 04
```
Tests : `cd plateforme && python -m pytest -q` (Node.js requis). Test de charge, contre une instance `MODE=simulation` uniquement : `node simulation/charge.mjs http://127.0.0.1:8001`.

## 5. Démonstration
Instance de secours remplie de données synthétiques :
```bash
cd plateforme
MODE=simulation DOSSIER_DONNEES=donnees/simulation MOT_DE_PASSE_ADMIN=demo uvicorn app:app --port 8001 --no-access-log
node simulation/agents.mjs http://127.0.0.1:8001 demo 1
```
Pour montrer la bascule vers l'appareil, il faut être dans le groupe B : l'affectation étant aléatoire, préparez à l'avance un compte de chaque groupe. Ces comptes de démonstration comptent dans les statistiques : créez-les sur l'instance de simulation, pas sur celle du terrain.
