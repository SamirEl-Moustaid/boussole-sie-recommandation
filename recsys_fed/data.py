"""Chargement d'OULAD, nettoyage et split temporel strict."""
from dataclasses import dataclass
from pathlib import Path
import numpy as np
import pandas as pd

JAMAIS = 10_000  # valeur « jamais consulté »


@dataclass
class Donnees:
    premier: np.ndarray      # [U, I] jour de première consultation (JAMAIS sinon)
    dernier: np.ndarray      # [U, I] jour de première consultation, -JAMAIS sinon (tri par récence)
    inscrit: np.ndarray      # [U, I] True si l'item appartient à un module suivi par l'étudiant
    items: pd.DataFrame      # id_site, code_module, activity_type, week_from, doc
    users: pd.DataFrame      # id_student + attributs démographiques (audit d'équité uniquement)

    @property
    def nU(self): return self.premier.shape[0]

    @property
    def nI(self): return self.premier.shape[1]


def charger_traces(dossier, presentation="2014J"):
    """Lit studentVle par blocs et ne garde que la présentation demandée."""
    morceaux = []
    for bloc in pd.read_csv(Path(dossier) / "studentVle.csv", chunksize=2_000_000):
        morceaux.append(bloc[bloc.code_presentation == presentation])
    return pd.concat(morceaux, ignore_index=True)


def preparer(dossier, traces, presentation="2014J"):
    dossier = Path(dossier)
    vle = pd.read_csv(dossier / "vle.csv", na_values="?")
    vle = vle[vle.code_presentation == presentation]
    info = pd.read_csv(dossier / "studentInfo.csv", na_values="?")
    info = info[info.code_presentation == presentation]

    # Première consultation de chaque ressource : les reclics quotidiens sont repliés.
    f = traces.groupby(["id_student", "id_site"], as_index=False).agg(jour=("date", "min"))
    items = vle[vle.id_site.isin(f.id_site.unique())].sort_values("id_site").reset_index(drop=True)
    users = (info[info.id_student.isin(f.id_student.unique())]
             .drop_duplicates("id_student").sort_values("id_student").reset_index(drop=True))
    iu = pd.Series(users.index, index=users.id_student)
    ii = pd.Series(items.index, index=items.id_site)
    f = f[f.id_student.isin(iu.index) & f.id_site.isin(ii.index)]

    premier = np.full((len(users), len(items)), JAMAIS, dtype=np.int32)
    u, i = iu[f.id_student].to_numpy(), ii[f.id_site].to_numpy()
    premier[u, i] = f.jour.to_numpy()
    dernier = np.where(premier == JAMAIS, -JAMAIS, premier)

    # Modules suivis = information d'inscription, connue avant toute recommandation.
    suivi = info[info.id_student.isin(iu.index)]
    inscrit = np.zeros_like(premier, dtype=bool)
    for m, g in suivi.groupby("code_module"):
        inscrit[np.ix_(iu[g.id_student].to_numpy(), np.flatnonzero(items.code_module == m))] = True

    def doc(r):
        t = [f"mod_{r.code_module}", f"type_{r.activity_type}", f"modtype_{r.code_module}_{r.activity_type}"]
        if not np.isnan(r.week_from):
            t += [f"sem_{int(r.week_from)}", f"modsem_{r.code_module}_{int(r.week_from)}"]
        return " ".join(t)
    items["doc"] = [doc(r) for r in items.itertuples()]
    return Donnees(premier, dernier, inscrit, items, users)


def fenetre(d, debut, fin):
    """Vérité terrain : ressources consultées pour la PREMIÈRE fois dans [debut, fin)."""
    return (d.premier >= debut) & (d.premier < fin) & d.inscrit


def historique(d, coupe):
    """Historique visible avant la coupe (aucune donnée future)."""
    return d.premier < coupe


def candidats(d, coupe):
    """Items des modules suivis, non déjà consultés."""
    return d.inscrit & ~historique(d, coupe)
