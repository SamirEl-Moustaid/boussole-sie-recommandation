"""Exécution parallèle d'entraînements FedSeq (un processus par configuration) et style des figures."""
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import numpy as np

BLEU, ORANGE, AQUA, JAUNE, MAGENTA, VERT = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"
_D = None


def _init(d):
    global _D
    import torch
    torch.set_num_threads(1)
    _D = d


def _un(args):
    from . import federe as F
    coupe, kw, clients = args
    cfg = F.Config(**kw)
    th = F.entrainer(_D.premier, _D.inscrit, _D.items.code_module.to_numpy(), coupe, cfg, clients)
    return th, cfg


def lancer(d, taches, processus=4):
    """taches : liste de (coupe, dict de config, clients ou None)."""
    with ProcessPoolExecutor(processus, mp_context=mp.get_context("spawn"), initializer=_init, initargs=(d,)) as ex:
        return list(ex.map(_un, taches))


def style():
    import matplotlib.pyplot as plt
    plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 200, "savefig.bbox": "tight", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#b5b5b5",
                         "axes.grid": True, "grid.color": "#e8e8e8", "axes.axisbelow": True, "lines.linewidth": 2,
                         "text.color": "#191919", "axes.labelcolor": "#444444", "xtick.color": "#666666",
                         "ytick.color": "#666666", "legend.frameon": False})
    return plt
