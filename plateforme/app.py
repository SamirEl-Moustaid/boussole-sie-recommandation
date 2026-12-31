"""API REST FastAPI — recommandation éducative hybride, fédérée et embarquée (Piste 4)."""
import asyncio, csv, hashlib, hmac, io, json, os, secrets, threading, time
from collections import OrderedDict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
import numpy as np
from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import base, etl, indicateurs, moteur
from moteur import ITEMS, N, THEMES, etat

MODE = os.environ.get("MODE", "terrain")                     # terrain | simulation : deux instances, deux bases
CODE_PROMO = os.environ.get("CODE_PROMO", "")
MDP_ADMIN = os.environ.get("MOT_DE_PASSE_ADMIN") or secrets.token_urlsafe(9)
ETL_MINUTES = float(os.environ.get("ETL_MINUTES", "10"))
K_MIN = int(os.environ.get("K_MIN_FEDERE", "3"))             # contributions minimales avant toute agrégation
SIGMA = float(os.environ.get("SIGMA_LOCAL", "0.01"))
SESSIONS, SEL = set(), secrets.token_bytes(16)
TAMPON_REQUETES, arret = deque(), threading.Event()


def _vider_requetes():
    l = []
    while TAMPON_REQUETES:
        l.append(TAMPON_REQUETES.popleft())
    if l:
        base.ecrire_lot("INSERT INTO requete(t,route,statut,ms) VALUES(?,?,?,?)", l)


def _boucle():
    prochain = time.time() + ETL_MINUTES * 60
    while not arret.wait(1):
        _vider_requetes()
        if time.time() >= prochain:
            etl.executer("planifie", K_MIN); CACHE.clear(); prochain = time.time() + ETL_MINUTES * 60


@asynccontextmanager
async def vie(app):
    if not os.environ.get("MOT_DE_PASSE_ADMIN"):
        print(f"Mot de passe admin généré pour cette exécution : {MDP_ADMIN}", flush=True)
    if not base.lire("SELECT 1 FROM fs_item LIMIT 1"):
        etl.executer("initialisation", K_MIN)
    f = threading.Thread(target=_boucle, daemon=True); f.start()
    yield
    arret.set(); f.join(3); _vider_requetes()


app = FastAPI(title="Boussole SIE", description="Recommandation éducative fédérée et embarquée", lifespan=vie)


class Chrono:
    """Mesure de latence côté serveur ; journalise le GABARIT de route, jamais l'identifiant ni le corps."""
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http": return await self.app(scope, receive, send)
        t, st = time.perf_counter(), [500]
        async def envoyer(m):
            if m["type"] == "http.response.start":
                st[0] = m["status"]
                m["headers"] = list(m["headers"]) + [(b"x-content-type-options", b"nosniff"), (b"referrer-policy", b"no-referrer"), (b"x-frame-options", b"DENY")]
            await send(m)
        try:
            await self.app(scope, receive, envoyer)
        finally:
            r = scope.get("route"); p = getattr(r, "path", None)
            if p and not p.startswith(("/admin", "/static")) :
                TAMPON_REQUETES.append((time.time(), p, st[0], (time.perf_counter() - t) * 1000))


app.add_middleware(Chrono)


# ------------------------------------------------------------------ comptes, consentement, droits
class Inscription(BaseModel):
    cohorte: Literal["TN", "TA"]
    themes: list[str] = Field(min_length=1, max_length=5)
    langues: list[Literal["fr", "en", "ar"]] = Field(min_length=1, max_length=3)
    niveau: int = Field(ge=1, le=3)
    consentement: bool
    federe: bool = False
    code: str = ""


def etudiant(user_id: str, x_jeton: str = Header()):
    r = base.lire("SELECT * FROM fs_utilisateur WHERE id=?", user_id)
    if not r or not hmac.compare_digest(r[0]["jeton"], hashlib.sha256(x_jeton.encode()).hexdigest()):
        raise HTTPException(401, "Identifiant ou jeton invalide")
    return r[0]


@app.post("/users", status_code=201)
def inscrire(i: Inscription):
    if not i.consentement: raise HTTPException(422, "Le consentement est nécessaire")
    if CODE_PROMO and not hmac.compare_digest(i.code.strip().encode(), CODE_PROMO.encode()): raise HTTPException(403, "Code de promotion incorrect")
    if any(t not in THEMES for t in i.themes): raise HTTPException(422, "Thème inconnu")
    uid, jeton = "sie-" + secrets.token_hex(4), secrets.token_urlsafe(24)
    with base.verrou:
        # Randomisation équilibrée par cohorte, affectation persistante
        n = {r["groupe"]: r["n"] for r in base.lire("SELECT groupe, COUNT(*) n FROM fs_utilisateur WHERE cohorte=? GROUP BY groupe", i.cohorte)}
        a, b = n.get("A", 0), n.get("B", 0)
        g = secrets.choice("AB") if a == b else ("A" if a < b else "B")
        base.ecrire("INSERT INTO fs_utilisateur(id,jeton,cohorte,groupe,themes,langues,niveau,federe,consentement,jour) VALUES(?,?,?,?,?,?,?,?,?,?)", uid,
                    hashlib.sha256(jeton.encode()).hexdigest(), i.cohorte, g, ",".join(sorted(set(i.themes))), ",".join(sorted(set(i.langues))), i.niveau, int(i.federe), "v1", time.strftime("%Y-%m-%d", time.gmtime()))
        base.ecrire("INSERT INTO compteur(id) VALUES(?)", uid)
    return dict(user_id=uid, jeton=jeton, groupe=g)


@app.get("/users/{user_id}/donnees")
def mes_donnees(u=Depends(etudiant)):
    """Droit d'accès : l'intégralité de ce que le serveur sait de ce pseudonyme."""
    return dict(profil={k: v for k, v in u.items() if k != "jeton"}, compteurs=base.lire("SELECT * FROM compteur WHERE id=?", u["id"])[0])


@app.post("/users/{user_id}/reinitialiser")
def reinitialiser(u=Depends(etudiant)):
    with base.verrou:
        base.ecrire("DELETE FROM compteur WHERE id=?", u["id"]); base.ecrire("INSERT INTO compteur(id) VALUES(?)", u["id"])
    _oublier(u["id"]); return dict(ok=True)


@app.delete("/users/{user_id}")
def supprimer(u=Depends(etudiant)):
    base.ecrire("DELETE FROM compteur WHERE id=?", u["id"]); base.ecrire("DELETE FROM fs_utilisateur WHERE id=?", u["id"])
    _oublier(u["id"]); return dict(ok=True)


# ------------------------------------------------------------------ recommandation
CACHE, TTL, vc = OrderedDict(), 60, threading.Lock()


def _oublier(uid):
    with vc:
        for k in [k for k in CACHE if k[0] == uid]: del CACHE[k]


class Contexte(BaseModel):
    exclure: list[int] = Field(default=[], max_length=N)
    k: int = Field(default=10, ge=1, le=20)


def _recommander(u, exclure, k):
    """Exécutée sur le serveur : groupe A (popularité) et branche froide du groupe B. `exclure` reste en mémoire vive."""
    ex = frozenset(e for e in exclure if 0 <= e < N); lam = base_lambda()
    cle = (u["id"], u["version"], etat.version, id(etat.pop), lam, k, ex)
    with vc:
        c = CACHE.get(cle)
        if c and time.time() - c[0] < TTL: CACHE.move_to_end(cle); return dict(c[1], cache=True)
    th, la = u["themes"].split(","), u["langues"].split(",")
    if u["groupe"] == "A":
        l = [int(i) for i in np.argsort(-etat.pop, kind="stable") if i not in ex][:k]; br = "popularite"; why = lambda i: "Populaire dans la promotion"
    else:
        l = moteur.mmr(moteur.scores_froids(th, la, u["niveau"], etat.pop), moteur.SIM, ex, lam, k); br = "froid"; why = lambda i: moteur.raison(i, th, la, u["niveau"])
    r = dict(user_id=u["id"], groupe=u["groupe"], branche=br, version_modele=etat.version, lam=lam, cache=False,
             items=[dict(ITEMS[i], index=i, explication=why(i)) for i in l])
    with vc:
        CACHE[cle] = (time.time(), r)
        while len(CACHE) > 2000: CACHE.popitem(last=False)
    return r


_lam = [None]
def base_lambda():
    if _lam[0] is None: _lam[0] = base.parametre("lambda", 0.8)
    return _lam[0]


@app.get("/recommend/{user_id}")
def recommander_get(k: int = 10, exclure: str = "", u=Depends(etudiant)):
    """Top-K. `exclure` : indices déjà consultés, séparés par des virgules (l'historique n'est connu que de l'appareil)."""
    try: ex = [int(x) for x in exclure.split(",") if x]
    except ValueError: raise HTTPException(422, "exclure : entiers séparés par des virgules")
    return _recommander(u, ex, min(max(k, 1), 20))


@app.post("/recommend/{user_id}")
def recommander_post(c: Contexte, u=Depends(etudiant)):
    """Même service, exclusions dans le corps : c'est la voie utilisée par l'interface (rien dans l'URL)."""
    return _recommander(u, c.exclure, c.k)


@app.get("/benchmark/oulad/recommend/{user_id}")
def benchmark(user_id: int, k: int = 10):
    if moteur.oulad is None: raise HTTPException(503, "Modèle OULAD absent")
    l, br = moteur.oulad.recommander(user_id % 500, base_lambda(), min(max(k, 1), 20)); return dict(items=l, branche=br)


@app.get("/config")
def config():
    return dict(lam=base_lambda(), version=etat.version, mode=MODE, code_requis=bool(CODE_PROMO), themes=THEMES)


@app.get("/model")
def modele():
    return dict(etat.paquet(), **{"lambda": base_lambda()}, federe=dict(clip=1.0, sigma=SIGMA))


@app.get("/quiz/{theme}")
def quiz(theme: str):
    if theme not in QUIZ: raise HTTPException(404)
    r = secrets.SystemRandom(); out = []
    for q in r.sample(QUIZ[theme], 3):
        ch = [q["bonne"], *q["autres"]]; r.shuffle(ch); out.append(dict(q=q["q"], choix=ch, bonne=ch.index(q["bonne"])))
    return out


QUIZ = json.load(open(moteur.ICI / "quiz.json", encoding="utf8"))


# ------------------------------------------------------------------ feedback minimisé
class Evenement(BaseModel):
    type: Literal["exposition", "clic", "temps", "completion", "note", "quiz", "satisfaction", "piege"]
    item: int | None = Field(default=None, ge=0, lt=N)
    valeur: float | None = Field(default=None, ge=0, le=3600)
    reco: bool = False
    # exposition
    liste: list[int] = Field(default=[], max_length=20)
    nouveaux: list[int] = Field(default=[], max_length=20)
    branche: Literal["popularite", "froid", "federe"] | None = None
    lieu: Literal["serveur", "appareil"] | None = None
    ms: float | None = Field(default=None, ge=0, le=60000)
    # quiz / complétion : agrégats calculés sur l'appareil
    progres: float | None = Field(default=None, ge=-100, le=100)
    themes_distincts: int | None = Field(default=None, ge=0, le=8)


INC = {"clic": "clics=clics+1, clics_reco=clics_reco+:r", "temps": "temps=temps+:v", "completion": "completions=completions+1, completions_reco=completions_reco+:r, themes_distincts=COALESCE(:td,themes_distincts)",
       "note": "notes=notes+1, notes_somme=notes_somme+:v", "satisfaction": "satisfaction_n=satisfaction_n+1, satisfaction_somme=satisfaction_somme+:v",
       "quiz": "quiz=quiz+1, quiz_somme=quiz_somme+:v, progres_n=progres_n+(:p IS NOT NULL), progres_somme=progres_somme+COALESCE(:p,0)"}


@app.post("/feedback/{user_id}")
def feedback(e: Evenement, u=Depends(etudiant)):
    """L'événement est scindé en deux traces non reliées : un compteur sans item et un journal sans identité."""
    if e.type in ("note", "satisfaction") and not (e.valeur and 1 <= e.valeur <= 5): raise HTTPException(422, "Note entre 1 et 5")
    if e.type == "quiz" and (e.valeur is None or e.valeur > 100): raise HTTPException(422, "Score entre 0 et 100")
    if e.type not in ("exposition", "satisfaction") and e.item is None: raise HTTPException(422, "Item manquant")
    t = base.horodatage()
    if e.type == "exposition":
        l = [i for i in e.liste if 0 <= i < N]; nv = [i for i in e.nouveaux if i in l]
        if l:
            p = np.maximum(etat.pop[l], 1 / N); p = p / max(etat.pop.sum(), 1)
            base.ecrire("INSERT INTO liste(t,cohorte,groupe,branche,lieu,ild,nouveaute,lam,ms) VALUES(?,?,?,?,?,?,?,?,?)", t, u["cohorte"], u["groupe"], e.branche, e.lieu, moteur.ild(l), float(-np.log2(p).mean()), base_lambda(), e.ms)
            base.ecrire_lot("INSERT INTO evenement(t,type,item,cohorte,groupe,reco) VALUES(?,'exposition',?,?,?,1)", [(t, i, u["cohorte"], u["groupe"]) for i in nv])
            base.ecrire("UPDATE compteur SET expositions=expositions+? WHERE id=?", len(nv), u["id"])
    else:
        base.ecrire("INSERT INTO evenement(t,type,item,valeur,cohorte,groupe,reco) VALUES(?,?,?,?,?,?,?)", t, e.type, e.item, e.valeur, u["cohorte"], u["groupe"], int(e.reco))
        if e.type in INC:
            with base.verrou:
                base.db.execute(f"UPDATE compteur SET {INC[e.type]} WHERE id=:id", dict(r=int(e.reco), v=e.valeur or 0, p=e.progres, td=e.themes_distincts, id=u["id"])); base.db.commit()
    return dict(ok=True)


class Rangs(BaseModel):
    branche: Literal["froid", "federe"]
    popularite: int = Field(ge=1, le=N)
    cbf: int = Field(ge=1, le=N)
    fedseq: int = Field(ge=1, le=N)
    hybride: int = Field(ge=1, le=N)


@app.post("/federated/evaluation/{user_id}")
def evaluation(r: Rangs, u=Depends(etudiant)):
    """Évaluation fédérée : l'appareil n'envoie que des rangs, ni l'item ni l'historique."""
    base.ecrire("INSERT INTO rang(t,cohorte,groupe,branche,popularite,cbf,fedseq,hybride) VALUES(?,?,?,?,?,?,?,?)", base.horodatage(), u["cohorte"], u["groupe"], r.branche, r.popularite, r.cbf, r.fedseq, r.hybride)
    return dict(ok=True)


class MiseAJour(BaseModel):
    version: int
    delta: list[float] = Field(max_length=N * 40)


@app.post("/federated/update/{user_id}")
def mise_a_jour(m: MiseAJour, u=Depends(etudiant)):
    if not u["federe"]: raise HTTPException(403, "Participation fédérée non consentie")
    # L'empreinte salée (sel en mémoire) empêche seulement de contribuer deux fois au même tour.
    r = etat.deposer(m.delta, m.version, hashlib.sha256(SEL + u["id"].encode()).digest())
    if r in ("format", "version"): raise HTTPException(422, f"Contribution refusée : {r}")
    return dict(statut=r, en_attente=len(etat.tampon), minimum=K_MIN)


# ------------------------------------------------------------------ administration
class Connexion(BaseModel):
    mot_de_passe: str


echecs = deque(maxlen=20)


@app.post("/admin/login")
def connexion(c: Connexion, req: Request, rep: Response):
    if sum(time.time() - t < 60 for t in echecs) >= 10: raise HTTPException(429, "Trop d'essais, patientez une minute")
    if not hmac.compare_digest(c.mot_de_passe.encode(), MDP_ADMIN.encode()): echecs.append(time.time()); raise HTTPException(401, "Mot de passe incorrect")
    s = secrets.token_urlsafe(24); SESSIONS.add(s)
    rep.set_cookie("admin", s, httponly=True, samesite="strict", max_age=43200, secure=req.headers.get("x-forwarded-proto") == "https"); return dict(ok=True)


def admin(admin: str = Cookie(default="")):
    if admin not in SESSIONS: raise HTTPException(401, "Connexion administrateur requise")


_m = [0, None]; vm = threading.Lock()
def metriques():
    with vm:
        if time.time() - _m[0] > 1.5: _vider_requetes(); _m[1] = dict(indicateurs.tout(), lam=base_lambda(), mode=MODE, k_min=K_MIN); _m[0] = time.time()
        return _m[1]


@app.get("/admin/metrics", dependencies=[Depends(admin)])
def metrics(): return metriques()


@app.get("/admin/flux", dependencies=[Depends(admin)])
async def flux(req: Request):
    """Server-Sent Events : un instantané complet toutes les 2 secondes."""
    async def g():
        while not arret.is_set() and not await req.is_disconnected():
            yield "data: " + json.dumps(await asyncio.to_thread(metriques), default=float) + "\n\n"; await asyncio.sleep(2)
    return StreamingResponse(g(), media_type="text/event-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


class Lambda(BaseModel):
    lam: float = Field(ge=0, le=1)


@app.put("/admin/lambda", dependencies=[Depends(admin)])
def regler(l: Lambda):
    base.fixer("lambda", l.lam); _lam[0] = l.lam; _m[0] = 0
    # Aperçu immédiat de l'effet sur un profil type
    s = moteur.scores_froids(["recsys", "ml"], ["fr", "en"], 2, etat.pop); L = moteur.mmr(s, moteur.SIM, [], l.lam, 10)
    return dict(lam=l.lam, apercu=dict(ild=moteur.ild(L), themes=len({ITEMS[i]["theme"] for i in L}), titres=[ITEMS[i]["titre"] for i in L]))


@app.post("/admin/etl", dependencies=[Depends(admin)])
def lancer_etl():
    r = etl.executer("manuel", K_MIN); CACHE.clear(); _m[0] = 0; return r


@app.get("/admin/export/{table}.csv", dependencies=[Depends(admin)])
def exporter(table: Literal["evenement", "liste", "rang", "compteur", "requete"]):
    c = "*" if table != "compteur" else "(SELECT cohorte FROM fs_utilisateur f WHERE f.id=c.id) cohorte,(SELECT groupe FROM fs_utilisateur f WHERE f.id=c.id) groupe,c.*"
    l = base.lire(f"SELECT {c} FROM {table} c"); s = io.StringIO()
    if l:
        if table == "compteur":
            for k, r in enumerate(l): r["id"] = k + 1       # l'export ne contient pas les pseudonymes
        w = csv.DictWriter(s, l[0].keys()); w.writeheader(); w.writerows(l)
    return Response(s.getvalue(), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={table}.csv"})


STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")
@app.get("/", include_in_schema=False)
def accueil(): return FileResponse(STATIC / "index.html")
@app.get("/admin", include_in_schema=False)
def page_admin(): return FileResponse(STATIC / "admin.html")
@app.get("/sante")
def sante(): return dict(ok=True, version=etat.version)
