"""Convertit notebooks/src/*.py (cellules « # %% ») en .ipynb puis les exécute. Usage : python scripts/construire_notebooks.py [prefixe...]"""
import re, sys, time
from pathlib import Path
import nbformat as nbf
from nbclient import NotebookClient

R = Path(__file__).resolve().parents[1] / "notebooks"
for src in sorted((R / "src").glob("*.py")):
    if len(sys.argv) > 1 and not src.name.startswith(tuple(sys.argv[1:])):
        continue
    nb = nbf.v4.new_notebook(metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
    for bloc in re.split(r"^# %%", src.read_text("utf8"), flags=re.M)[1:]:
        tete, _, corps = bloc.partition("\n")
        corps = corps.strip("\n")
        if "[markdown]" in tete:
            nb.cells.append(nbf.v4.new_markdown_cell(re.sub(r"^# ?", "", corps, flags=re.M)))
        else:
            nb.cells.append(nbf.v4.new_code_cell(corps))
    t = time.time()
    NotebookClient(nb, timeout=900, resources={"metadata": {"path": str(R)}}).execute()
    nbf.write(nb, R / (src.stem + ".ipynb"))
    print(src.stem, f"{time.time() - t:.0f} s", flush=True)
