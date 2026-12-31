"""Pipeline ETL + ré-entraînement : journaux -> entrepôt -> popularité / feature store -> agrégation fédérée -> nouvelle version servie."""
import calendar, json, time
import numpy as np
import base
from moteur import ITEMS, N, etat


def executer(declencheur="planifie", k_min=3):
    t0 = time.perf_counter(); statut = "ok"; n = contrib = 0
    try:
        # 1. Extraction incrémentale
        der = base.lire("SELECT COALESCE(MAX(id),0) m FROM fait_evenement", base=base.dw)[0]["m"]
        ev = base.lire("SELECT * FROM evenement WHERE id>?", der); n = len(ev)
        # 2. Chargement dans l'entrepôt (schéma en étoile)
        base.ecrire_lot("INSERT OR REPLACE INTO dim_item VALUES(?,?,?,?,?,?)", [(k, i["id"], i["titre"], i["theme"], i["langue"], i["niveau"]) for k, i in enumerate(ITEMS)], base.dw)
        jour = lambda t: time.strftime("%Y-%m-%d", time.gmtime(t))
        base.ecrire_lot("INSERT OR IGNORE INTO fait_evenement VALUES(?,?,?,?,?,?,?,?)", [(e["id"], jour(e["t"]), e["item"], e["type"], e["valeur"], e["cohorte"], e["groupe"], e["reco"]) for e in ev], base.dw)
        base.ecrire("""INSERT OR REPLACE INTO agg_item_jour SELECT jour, item, SUM(type='exposition'), SUM(type='clic'), SUM(type='completion'),
            AVG(CASE WHEN type='note' THEN valeur END) FROM fait_evenement WHERE item IS NOT NULL GROUP BY jour, item""", base=base.dw)
        # 3. Popularité récente (demi-vie 7 jours) -> nouvelle version des descripteurs d'items
        pop = np.zeros(N); auj = time.time()
        for r in base.lire("SELECT jour, item, clics, completions, note FROM agg_item_jour", base=base.dw):
            age = max(0, (auj - calendar.timegm(time.strptime(r["jour"], "%Y-%m-%d"))) / 86400)
            pop[r["item"]] += 2 ** (-age / 7) * ((r["clics"] or 0) + 3 * (r["completions"] or 0) + 2 * ((r["note"] or 3) >= 4))
        pop = np.log1p(pop); pop /= max(pop.max(), 1e-9)
        if n or not base.lire("SELECT 1 FROM fs_item LIMIT 1"):
            v = base.lire("SELECT COALESCE(MAX(version),0)+1 v FROM fs_item")[0]["v"]
            base.ecrire_lot("INSERT INTO fs_item VALUES(?,?,?,?)", [(v, k, json.dumps({c: i[c] for c in ("theme", "langue", "niveau", "duree", "type")}), float(pop[k])) for k, i in enumerate(ITEMS)])
            base.ecrire("DELETE FROM fs_item WHERE version<?", v - 20)
        # 4. Ré-entraînement fédéré
        contrib = etat.agreger(k_min); etat.charger_pop()
    except Exception as e:
        statut = f"erreur : {type(e).__name__}"
    ms = (time.perf_counter() - t0) * 1000
    base.ecrire("INSERT INTO cycle_etl(t,declencheur,ms,evenements,contributions,version,statut) VALUES(?,?,?,?,?,?,?)", time.time(), declencheur, ms, n, contrib, etat.version, statut, base=base.dw)
    return dict(ms=round(ms, 1), evenements=n, contributions=contrib, version=etat.version, statut=statut)
