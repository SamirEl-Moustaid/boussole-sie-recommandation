"""5 graines « normales » + 25 graines « neutres » d'agents, chacune sur une instance neuve. Résultats : resultats/simulation.json"""
import json, os, shutil, subprocess, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
R = Path(__file__).resolve().parents[1]; PF = R / "plateforme"


def une(a):
    k, graine, neutre = a; port = 8100 + k
    dos = PF / "donnees" / ("simulation" if (graine == 1 and not neutre) else f"tmp_sim_{k}"); shutil.rmtree(dos, ignore_errors=True)
    env = os.environ | dict(MODE="simulation", DOSSIER_DONNEES=str(dos), MOT_DE_PASSE_ADMIN="demo", ETL_MINUTES="999", OMP_NUM_THREADS="1")
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--port", str(port), "--no-access-log", "--log-level", "error"], cwd=PF, env=env)
    u = f"http://127.0.0.1:{port}"
    try:
        for _ in range(60):
            try: urllib.request.urlopen(u + "/sante"); break
            except OSError: time.sleep(.25)
        subprocess.run(["node", "simulation/agents.mjs", u, "demo", str(graine)] + (["neutre"] if neutre else []), cwd=PF, check=True, capture_output=True)
        r = urllib.request.urlopen(urllib.request.Request(u + "/admin/login", b'{"mot_de_passe":"demo"}', {"Content-Type": "application/json"})); ck = r.headers["set-cookie"].split(";")[0]
        time.sleep(1.6); m = json.load(urllib.request.urlopen(urllib.request.Request(u + "/admin/metrics", headers={"Cookie": ck})))
        return dict(graine=graine, neutre=neutre, metriques=m)
    finally:
        p.terminate(); p.wait()
        if "tmp_sim" in dos.name: shutil.rmtree(dos, ignore_errors=True)


T = [(k, g, n) for k, (g, n) in enumerate([(g, False) for g in range(1, 6)] + [(g, True) for g in range(1, 26)])]
with ThreadPoolExecutor(3) as ex: res = list(ex.map(une, T))
json.dump(res, open(R / "resultats" / "simulation.json", "w"), indent=1)
for r in res:
    m = r["metriques"]; a = m["ab"]["completion"]
    print("neutre" if r["neutre"] else "normal", r["graine"], m["objectif"]["interactions"], {k: round(v["nDCG@10"], 3) for k, v in m["classement"]["modeles"].items()}, "A %.3f B %.3f t %.2f p %.4f d %.2f" % (a["moyA"], a["moyB"], a["t"], a["p"], a["d"]))
