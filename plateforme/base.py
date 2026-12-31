"""Persistance : feature store versionné, journaux (sans identité), entrepôt analytique."""
import json, os, sqlite3, threading, time
from pathlib import Path

DOSSIER = Path(os.environ.get("DOSSIER_DONNEES", Path(__file__).parent / "donnees" / "terrain"))
DOSSIER.mkdir(parents=True, exist_ok=True)
verrou = threading.RLock()

SCHEMA = """
-- FEATURE STORE ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fs_utilisateur(id TEXT PRIMARY KEY, jeton TEXT, cohorte TEXT, groupe TEXT, themes TEXT, langues TEXT,
  niveau INT, federe INT, consentement TEXT, jour TEXT, version INT DEFAULT 1);
CREATE TABLE IF NOT EXISTS fs_item(version INT, item INT, descripteurs TEXT, popularite REAL, PRIMARY KEY(version, item));
CREATE TABLE IF NOT EXISTS fs_modele(version INT PRIMARY KEY, cree REAL, contributions INT, norme REAL, fichier TEXT);
CREATE TABLE IF NOT EXISTS parametre(cle TEXT PRIMARY KEY, valeur TEXT);
-- COMPTEURS PAR PSEUDONYME : aucun item, aucune heure ------------------------
CREATE TABLE IF NOT EXISTS compteur(id TEXT PRIMARY KEY, expositions INT DEFAULT 0, clics INT DEFAULT 0, clics_reco INT DEFAULT 0,
  completions INT DEFAULT 0, completions_reco INT DEFAULT 0, notes INT DEFAULT 0, notes_somme REAL DEFAULT 0, temps REAL DEFAULT 0,
  quiz INT DEFAULT 0, quiz_somme REAL DEFAULT 0, progres_n INT DEFAULT 0, progres_somme REAL DEFAULT 0,
  satisfaction_n INT DEFAULT 0, satisfaction_somme REAL DEFAULT 0, themes_distincts INT DEFAULT 0);
-- JOURNAUX : aucun identifiant d'étudiant --------------------------------------
CREATE TABLE IF NOT EXISTS evenement(id INTEGER PRIMARY KEY, t REAL, type TEXT, item INT, valeur REAL, cohorte TEXT, groupe TEXT, reco INT);
CREATE TABLE IF NOT EXISTS liste(id INTEGER PRIMARY KEY, t REAL, cohorte TEXT, groupe TEXT, branche TEXT, lieu TEXT, ild REAL, nouveaute REAL, lam REAL, ms REAL);
CREATE TABLE IF NOT EXISTS rang(id INTEGER PRIMARY KEY, t REAL, cohorte TEXT, groupe TEXT, branche TEXT, popularite INT, cbf INT, fedseq INT, hybride INT);
CREATE TABLE IF NOT EXISTS requete(id INTEGER PRIMARY KEY, t REAL, route TEXT, statut INT, ms REAL);
CREATE INDEX IF NOT EXISTS ix_requete ON requete(route, t);
"""
ENTREPOT = """
CREATE TABLE IF NOT EXISTS dim_item(item INT PRIMARY KEY, code TEXT, titre TEXT, theme TEXT, langue TEXT, niveau INT);
CREATE TABLE IF NOT EXISTS fait_evenement(id INT PRIMARY KEY, jour TEXT, item INT, type TEXT, valeur REAL, cohorte TEXT, groupe TEXT, reco INT);
CREATE TABLE IF NOT EXISTS agg_item_jour(jour TEXT, item INT, expositions INT, clics INT, completions INT, note REAL, PRIMARY KEY(jour, item));
CREATE TABLE IF NOT EXISTS cycle_etl(id INTEGER PRIMARY KEY, t REAL, declencheur TEXT, ms REAL, evenements INT, contributions INT, version INT, statut TEXT);
"""


def _ouvrir(nom, schema):
    c = sqlite3.connect(DOSSIER / nom, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL"); c.execute("PRAGMA synchronous=NORMAL"); c.execute("PRAGMA secure_delete=ON")
    c.executescript(schema)
    return c


db = _ouvrir("exploitation.db", SCHEMA)
dw = _ouvrir("entrepot.db", ENTREPOT)


def lire(sql, *a, base=None):
    with verrou:
        return [dict(r) for r in (base or db).execute(sql, a)]


def ecrire(sql, *a, base=None):
    with verrou:
        b = base or db
        b.execute(sql, a); b.commit()


def ecrire_lot(sql, lignes, base=None):
    with verrou:
        b = base or db
        b.executemany(sql, lignes); b.commit()


def parametre(cle, defaut):
    r = lire("SELECT valeur FROM parametre WHERE cle=?", cle)
    return json.loads(r[0]["valeur"]) if r else defaut


def fixer(cle, valeur):
    ecrire("INSERT INTO parametre VALUES(?,?) ON CONFLICT(cle) DO UPDATE SET valeur=excluded.valeur", cle, json.dumps(valeur))


def horodatage():
    """Heure arrondie à 5 minutes : assez fin pour le suivi, trop grossier pour rejouer une session."""
    return time.time() // 300 * 300
