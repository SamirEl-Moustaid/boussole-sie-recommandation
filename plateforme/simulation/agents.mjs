// Agents synthétiques À RÈGLES (aucun LLM) : personas probabilistes qui utilisent la vraie API et le vrai moteur embarqué.
// À lancer UNIQUEMENT contre une instance MODE=simulation. Usage : node simulation/agents.mjs http://127.0.0.1:8001 mot_de_passe [graine] [neutre]
import * as C from "../static/core.js";
const [URL_, MDP, G = "1", NEUTRE] = process.argv.slice(2);
let s = +G; const alea = () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const ch = l => l[Math.floor(alea() * l.length)], p = x => alea() < x, ent = (a, b) => a + Math.floor(alea() * (b - a + 1));
const cfg = await (await fetch(URL_ + "/config")).json(); if (cfg.mode !== "simulation") { console.error("Refus : cette instance n'est pas en MODE=simulation."); process.exit(1); }
const api = async (m, u, b, h = {}) => { const r = await fetch(URL_ + u, { method: m, headers: { "Content-Type": "application/json", ...h }, body: b && JSON.stringify(b) }); if (!r.ok) throw new Error(u + " " + r.status + " " + await r.text()); return r.json(); };
const rep = await fetch(URL_ + "/admin/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ mot_de_passe: MDP }) }), cookie = { Cookie: rep.headers.get("set-cookie").split(";")[0] };
// thème caché : intérêt réel NON déclaré à l'inscription, que seul l'historique local peut révéler
const PERSONAS = [
  { nom: "développeur IA", themes: ["ml", "dl"], cache: "nlp", niveau: 3, langues: ["en", "fr"] }, { nom: "enseignant en reprise", themes: ["pedago", "la"], cache: "ethique", niveau: 1, langues: ["fr", "ar"] },
  { nom: "data analyst", themes: ["la", "ml"], cache: "recsys", niveau: 2, langues: ["fr", "en"] }, { nom: "curieux blockchain", themes: ["blockchain"], cache: "ethique", niveau: 2, langues: ["en", "fr"] },
  { nom: "arabophone débutant", themes: ["ml", "pedago"], cache: "nlp", niveau: 1, langues: ["ar", "fr"] }];
async function creer(k) {
  const x = PERSONAS[k % 5], pr = { cohorte: k % 2 ? "TA" : "TN", themes: x.themes, langues: x.langues, niveau: Math.min(3, Math.max(1, x.niveau + (p(.2) ? ch([-1, 1]) : 0))) };
  const r = await api("POST", "/users", { ...pr, consentement: true, federe: p(.8) });
  return { ...r, h: { "X-Jeton": r.jeton }, x, profil: pr, hist: [], vus: new Set(), quiz: {}, contrib: 0, assidu: .5 + alea() * .5 - (k % 2 ? .1 : 0) };
}
// mode « neutre » : l'agent ignore le contenu. Contrôle négatif du biais circulaire.
const affinite = (a, it) => NEUTRE ? .4 : (a.x.themes.includes(it.theme) ? .6 : a.x.cache === it.theme ? .55 : .12) * (a.x.langues.includes(it.langue) ? 1 : .3) * (1 - .2 * Math.abs(it.niveau - a.profil.niveau));
async function session(a, M) {
  const t0 = performance.now(), br = C.branche(M, a.hist, Date.now()); let L, lieu = "serveur", b;
  if (a.groupe === "B" && br === "federe") { L = C.recommander(M, a.hist, a.profil).items; lieu = "appareil"; b = br; }
  else { const r = await api("POST", `/recommend/${a.user_id}`, { exclure: a.hist.map(h => h.i) }, a.h); L = r.items.map(i => i.index); b = r.branche; }
  const ms = performance.now() - t0, fb = e => api("POST", `/feedback/${a.user_id}`, e, a.h), nouveaux = L.filter(i => !a.vus.has(i)); nouveaux.forEach(i => a.vus.add(i));
  await fb({ type: "exposition", liste: L, nouveaux, branche: b, lieu, ms });
  for (let r = 0; r < L.length; r++) {
    const it = M.items[L[r]], af = affinite(a, it); if (!p(af * a.assidu / Math.log2(r + 2) ** .5)) continue;      // biais de position
    const h = { i: L[r], t: Date.now(), clics: 1, temps: 0, reco: true }; a.hist.push(h); await fb({ type: "clic", item: h.i, reco: true });
    if (p(.12)) { h.clics = 3; await fb({ type: "clic", item: h.i, reco: true }); await fb({ type: "clic", item: h.i, reco: true }); await fb({ type: "piege", item: h.i }); continue; }
    const avant = C.estPositif(h); h.temps = ent(10, 60 * it.duree / 2 | 0); await fb({ type: "temps", item: h.i, valeur: Math.min(1800, h.temps), reco: true });
    if (p(.35 + .5 * af)) {
      h.fini = true; const q = Math.round([0, 1, 2, 3][Math.min(3, ent(0, 2) + p(.4 + .4 * af))] / 3 * 100), pg = a.quiz[it.theme] === undefined ? null : q - a.quiz[it.theme]; a.quiz[it.theme] ??= q;
      await fb({ type: "completion", item: h.i, reco: true, themes_distincts: new Set(a.hist.filter(x => x.fini).map(x => M.items[x.i].theme)).size }); await fb({ type: "quiz", item: h.i, valeur: q, progres: pg, reco: true });
    }
    if (p(.5)) { h.note = Math.max(1, Math.min(5, Math.round(1.8 + 4 * af + alea() * 2 - 1))); await fb({ type: "note", item: h.i, valeur: h.note, reco: true }); }
    if (!avant && C.estPositif(h)) { const autres = a.hist.filter(x => x !== h); await api("POST", `/federated/evaluation/${a.user_id}`, { branche: C.branche(M, autres, Date.now()), ...C.rangs(M, a.hist, a.profil, h.i) }, a.h); }
    if (p(.3)) break;
  }
  const n = C.positifs(a.hist).length;
  if (a.volontaire && n >= 3 && n > a.contrib) { const r = C.entrainementLocal(M, a.hist, { ...M.federe, alea }); await api("POST", `/federated/update/${a.user_id}`, { version: M.version, delta: r.delta }, a.h); a.contrib = n; }
}
const A = []; for (let k = 0; k < 40; k++) { const a = await creer(k); a.volontaire = (await api("GET", `/users/${a.user_id}/donnees`, null, a.h)).profil.federe === 1; A.push(a); }
for (let v = 0; v < 6; v++) {
  const M = await api("GET", "/model"); await Promise.all(A.filter(() => p(.75)).map(a => session(a, M)));
  const e = await api("POST", "/admin/etl", {}, cookie); console.log(`vague ${v + 1}`, JSON.stringify(e));
}
const { items } = await api("GET", "/model");   // satisfaction finale : dépend de la pertinence moyenne des 10 dernières expositions
for (const a of A) if (p(.8)) { const l = [...a.vus].slice(-10), m = l.reduce((t, i) => t + affinite(a, items[i]), 0) / l.length; await api("POST", `/feedback/${a.user_id}`, { type: "satisfaction", valeur: Math.max(1, Math.min(5, Math.round(1.5 + 6 * m + alea() * 1.6 - .8))) }, a.h); }
