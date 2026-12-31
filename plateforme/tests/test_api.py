"""Tests de bout en bout : python -m pytest -q (depuis plateforme/). Node est requis pour le test de parité JS/Python."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
os.environ.update(DOSSIER_DONNEES=tempfile.mkdtemp(), MOT_DE_PASSE_ADMIN="test", K_MIN_FEDERE="3")
import numpy as np, pytest
from fastapi.testclient import TestClient
import app as A, base, moteur

P = dict(cohorte="TN", themes=["ml", "recsys"], langues=["fr"], niveau=1, consentement=True, federe=True)


@pytest.fixture(scope="module")
def c():
    with TestClient(A.app) as c: yield c


def creer(c, groupe=None, **k):
    while True:
        r = c.post("/users", json=P | k).json()
        if groupe in (None, r["groupe"]): return r["user_id"], {"X-Jeton": r["jeton"]}


def test_consentement_obligatoire(c): assert c.post("/users", json=P | dict(consentement=False)).status_code == 422
def test_jeton(c): u, h = creer(c); assert c.get(f"/recommend/{u}", headers={"X-Jeton": "x"}).status_code == 401


def test_recommend_exclut_et_cache(c):
    for g in "AB":
        u, h = creer(c, g); r = c.get(f"/recommend/{u}", headers=h).json(); v = [i["index"] for i in r["items"]]
        assert len(set(v)) == 10 and not r["cache"]
        assert c.get(f"/recommend/{u}", headers=h).json()["cache"]
        w = [i["index"] for i in c.post(f"/recommend/{u}", headers=h, json=dict(exclure=v)).json()["items"]]
        assert not set(v) & set(w)


def test_journal_sans_identite(c):
    u, h = creer(c); assert c.post(f"/feedback/{u}", headers=h, json=dict(type="clic", item=3, reco=True)).status_code == 200
    for t in ("evenement", "liste", "rang", "requete"):
        assert u not in json.dumps(base.lire(f"SELECT * FROM {t}"))
    assert "item" not in base.lire("SELECT * FROM compteur LIMIT 1")[0]
    assert base.lire("SELECT t FROM evenement")[0]["t"] % 300 == 0


def test_validation_feedback(c):
    u, h = creer(c)
    for e in (dict(type="note", item=1, valeur=9), dict(type="clic"), dict(type="clic", item=999), dict(type="quiz", item=1, valeur=101)):
        assert c.post(f"/feedback/{u}", headers=h, json=e).status_code == 422


def test_suppression(c):
    u, h = creer(c); assert c.get(f"/users/{u}/donnees", headers=h).json()["profil"]["id"] == u
    c.delete(f"/users/{u}", headers=h)
    assert not base.lire("SELECT 1 FROM compteur WHERE id=?", u) and c.get(f"/recommend/{u}", headers=h).status_code == 401


def test_reinitialisation(c):
    u, h = creer(c); c.post(f"/feedback/{u}", headers=h, json=dict(type="clic", item=3)); c.post(f"/users/{u}/reinitialiser", headers=h)
    assert c.get(f"/users/{u}/donnees", headers=h).json()["compteurs"]["clics"] == 0


def test_federe_seuil_minimal(c):
    n = moteur.N * (2 * moteur.DIM + 1); v = moteur.etat.version; c.post("/admin/login", json=dict(mot_de_passe="test"))
    us = [creer(c) for _ in range(3)]; env = lambda u, d=.001: c.post(f"/federated/update/{u[0]}", headers=u[1], json=dict(version=v, delta=[d] * n))
    env(us[0]); assert env(us[0]).json()["statut"] == "deja"; env(us[1])
    assert c.post("/admin/etl").json()["version"] == v          # 2 < 3 : aucune agrégation
    env(us[2], 1e6); r = c.post("/admin/etl").json(); assert r["version"] == v + 1 and r["contributions"] == 3
    assert base.lire("SELECT norme FROM fs_modele ORDER BY version DESC LIMIT 1")[0]["norme"] < 1.5      # client hostile écrêté
    u, h = creer(c, federe=False); assert env((u, h)).status_code == 403


def test_rang_hors_vivier_compte_comme_echec():
    import indicateurs
    x = dict(popularite=1, cbf=11, fedseq=2, hybride=moteur.N); m = indicateurs.classement([x])
    assert m["hybride"]["HR@10"] == 0 and m["popularite"]["nDCG@10"] == 1 and m["cbf"]["HR@10"] == 0


def test_admin_protege():
    with TestClient(A.app) as x: assert x.get("/admin/metrics").status_code == 401 and x.put("/admin/lambda", json=dict(lam=.5)).status_code == 401


def test_lambda_change_la_diversite(c):
    c.post("/admin/login", json=dict(mot_de_passe="test"))
    d = {l: c.put("/admin/lambda", json=dict(lam=l)).json()["apercu"]["ild"] for l in (1, .3)}; assert d[.3] > d[1]
    c.put("/admin/lambda", json=dict(lam=.8)); json.dumps(c.get("/admin/metrics").json())


def test_parite_js_python(c):
    """Le navigateur et le serveur doivent produire les mêmes listes ; le gradient local JS est vérifié par différences finies."""
    f = Path(tempfile.mkdtemp()) / "m.json"; f.write_text(json.dumps(c.get("/model").json()))
    js = f"""import * as C from '{(R / 'static/core.js').as_uri()}';import fs from 'fs';const m=JSON.parse(fs.readFileSync('{f}'));m.lambda=.8;
    const h=[3,9,20,41].map((i,k)=>({{i,t:1e12+k,fini:true}})),p={{themes:['ml','nlp'],langues:['fr'],niveau:2}};
    const nll=mm=>{{let s=0;for(let t=1;t<4;t++){{const x=h.slice(0,t).map(a=>a.i),sc=C.scoresFedSeq(mm,x).map((v,i)=>x.includes(i)?-Infinity:v),z=Math.log(sc.reduce((a,v)=>a+Math.exp(v),0));s-=(sc[h[t].i]-z)/3;}}return s;}};
    const r=C.entrainementLocal(m,h,{{pas:1,lr:1e-1,clip:1e9}}),e=1e-4,num=(A,i,d)=>{{const a=structuredClone(m),b=structuredClone(m);a[A][i][d]+=e;b[A][i][d]-=e;return -.1*(nll(a)-nll(b))/(2*e);}};
    const N=m.b.length,D=m.dim;console.log(JSON.stringify({{chaud:C.recommander(m,h,p,{{maintenant:1e12+9}}),froid:C.recommander(m,[],p),perime:C.recommander(m,h,p,{{maintenant:1e12+40*864e5}}).branche,
      an:[r.delta[9*D+2],r.delta[N*D+20*D+1]],num:[num('P',9,2),num('Q',20,1)],norme:Math.hypot(...C.entrainementLocal(m,h,{{clip:.01}}).delta)}}))"""
    o = json.loads(subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, check=True).stdout); e = moteur.etat; h = [3, 9, 20, 41]
    P_, Q_, b_ = (np.round(x, 5) for x in (e.P, e.Q, e.b)); S = np.round(moteur.SIM, 5)
    assert o["chaud"] == dict(branche="federe", items=moteur.mmr(moteur.scores_fedseq(h, P_, Q_, b_), S, h, .8, 10))
    assert o["froid"]["items"] == moteur.mmr(moteur.scores_froids(["ml", "nlp"], ["fr"], 2, np.round(e.pop, 5)), S, [], .8, 10) and o["perime"] == "froid"
    assert np.allclose(o["an"], o["num"], atol=2e-6) and o["norme"] <= .01001
