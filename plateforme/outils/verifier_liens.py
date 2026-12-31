"""À lancer depuis votre ordinateur avant l'ouverture aux étudiants : vérifie chaque URL du catalogue."""
import json, urllib.parse, urllib.request
from pathlib import Path
for i in json.load(open(Path(__file__).resolve().parents[1]/"catalogue.json", encoding="utf8"))["items"]:
    u = urllib.parse.quote(i["url"], safe=":/?&=+%#()'")
    try:
        c = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=15).status
    except Exception as e:
        c = e
    if c != 200:
        print(i["id"], i["url"], "->", c)
print("terminé")
