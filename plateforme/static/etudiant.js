import * as C from "/static/core.js";
const $ = s => document.querySelector(s), app = $("#app"), dlg = $("#dlg"), CLE = "boussole-sie";
const ech = s => String(s).replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
let e = JSON.parse(localStorage.getItem(CLE) || "null"), M = null, cfg = null, onglet = "reco", liste = null;
const sauver = () => localStorage.setItem(CLE, JSON.stringify(e));       // l'historique vit ICI, et seulement ici
const H = { "Content-Type": "application/json" };
async function api(m, url, corps) {
  const r = await fetch(url, { method: m, headers: { ...H, ...(e ? { "X-Jeton": e.jeton } : {}) }, body: corps ? JSON.stringify(corps) : undefined });
  if (!r.ok) throw Object.assign(new Error((await r.json().catch(() => ({}))).detail || "Erreur réseau"), { code: r.status });
  return r.json();
}
const dire = t => { $("#msg").innerHTML = `<span class="carte">${ech(t)}</span>`; setTimeout(() => $("#msg").textContent = "", 3500); };
const signaler = x => api("POST", `/feedback/${e.id}`, x).catch(() => dire("Hors ligne : votre action est gardée sur cet appareil."));
const LG = { fr: "Français", en: "Anglais", ar: "Arabe" }, NV = ["", "Débutant", "Intermédiaire", "Avancé"];

// ------------------------------------------------------------------ consentement + questionnaire
function accueil() {
  $("#nav").hidden = true;
  app.innerHTML = `<form class="pile" id="f"><h1>Trouvez quoi apprendre ensuite, sans livrer votre historique</h1>
  <section class="carte pile"><h2>Ce que devient chaque donnée</h2><ul>
   <li><b>Conservé seulement sur votre appareil :</b> votre historique, c'est-à-dire la liste des ressources que vous ouvrez, terminez ou notez.</li>
   <li><b>Envoyé au serveur sous pseudonyme :</b> vos réponses ci-dessous et des totaux (nombre de clics, score moyen aux quiz, satisfaction).</li>
   <li><b>Envoyé sans pseudonyme :</b> « une personne de TN a terminé la ressource X », à cinq minutes près.</li>
   <li><b>Vu un instant, jamais enregistré :</b> pour certaines listes, le serveur reçoit les ressources à écarter, répond, puis les oublie en une minute au plus.</li></ul>
   <p>Finalité : mini-projet du M2 SIE (ENS Meknès), encadré par le Pr. Abdelaaziz Hessane ; responsables : Samir El-Moustaid et Omar Mansouri. Deux versions des recommandations sont comparées ; vous êtes affecté(e) à l'une d'elles au hasard. Participation libre, sans effet sur votre note.</p>
   <p>Hébergement : les données envoyées au serveur sont stockées hors du Maroc, en Europe de l'Ouest, chez l'hébergeur Railway (société américaine).</p>
   <p>Loi 09-08 : dans « Mes données », vous pouvez à tout moment consulter, réinitialiser ou supprimer vos données. Les événements envoyés sans pseudonyme ne peuvent pas être retrouvés, donc pas effacés un par un.</p>
   <label class="case"><input type="checkbox" id="ok" required><span>J'ai compris et j'accepte de participer. <span class="gris">(obligatoire)</span></span></label>
   <label class="case"><input type="checkbox" id="fed"><span>J'accepte aussi que mon appareil aide à améliorer le modèle commun, en envoyant une mise à jour numérique, bornée et bruitée, jamais mon historique. <span class="gris">(facultatif)</span></span></label></section>
  <section class="carte pile"><h2>Quatre questions pour démarrer</h2>
   <fieldset><legend>1. Votre cohorte</legend><div class="choix"><label><input type="radio" name="co" value="TN" required>Temps normal (TN)</label><label><input type="radio" name="co" value="TA">Temps aménagé (TA)</label></div></fieldset>
   <fieldset><legend>2. Les thèmes qui vous intéressent (1 à 5)</legend><div class="choix">${Object.entries(cfg.themes).map(([k, v]) => `<label><input type="checkbox" name="th" value="${k}">${v}</label>`).join("")}</div></fieldset>
   <fieldset><legend>3. Les langues dans lesquelles vous lisez</legend><div class="choix">${Object.entries(LG).map(([k, v]) => `<label><input type="checkbox" name="la" value="${k}">${v}</label>`).join("")}</div></fieldset>
   <fieldset><legend>4. Votre niveau général sur ces thèmes</legend><div class="choix">${[1, 2, 3].map(n => `<label><input type="radio" name="nv" value="${n}" required>${NV[n]}</label>`).join("")}</div></fieldset>
   ${cfg.code_requis ? `<label style="display:block">Code de la promotion<br><input id="code" style="padding:.5rem" required autocomplete="off"></label>` : ""}</section>
  <p id="err" class="alerte" role="alert"></p><button class="p">Voir mes recommandations</button></form>`;
  $("#f").onsubmit = async ev => {
    ev.preventDefault(); const v = n => [...document.querySelectorAll(`[name=${n}]:checked`)].map(x => x.value), themes = v("th"), langues = v("la");
    if (!themes.length || themes.length > 5) return $("#err").textContent = "Choisissez entre 1 et 5 thèmes.";
    if (!langues.length) return $("#err").textContent = "Choisissez au moins une langue.";
    try {
      const p = { cohorte: v("co")[0], themes, langues, niveau: +v("nv")[0] };
      const r = await api("POST", "/users", { ...p, consentement: $("#ok").checked, federe: $("#fed").checked, code: $("#code")?.value || "" });
      e = { id: r.user_id, jeton: r.jeton, groupe: r.groupe, profil: p, federe: $("#fed").checked, hist: [], vus: [], quiz: {}, contrib: 0 }; sauver(); demarrer();
    } catch (x) { $("#err").textContent = x.message; }
  };
}

// ------------------------------------------------------------------ recommandations : serveur (A, démarrage à froid) ou appareil
async function calculer() {
  const t0 = performance.now(), vus = e.hist.map(h => h.i);
  let r;
  if (e.groupe === "B" && C.branche(M, e.hist, Date.now()) === "federe") {
    const x = C.recommander(M, e.hist, e.profil, { lam: cfg.lam });
    r = { lieu: "appareil", branche: x.branche, items: x.items.map(i => ({ i, ...C.expliquer(M, e.hist, e.profil, i, x.branche) })) };
  } else {
    const x = await api("POST", `/recommend/${e.id}`, { exclure: vus, k: 10 });
    r = { lieu: "serveur", branche: x.branche, items: x.items.map(y => ({ i: y.index, texte: y.explication, part: null })) };
  }
  const ms = performance.now() - t0, nouveaux = r.items.map(x => x.i).filter(i => !e.vus.includes(i));
  e.vus.push(...nouveaux); sauver();
  signaler({ type: "exposition", liste: r.items.map(x => x.i), nouveaux, branche: r.branche, lieu: r.lieu, ms });
  liste = r;
}
const fiche = (i, expl, reco) => {
  const it = M.items[i], h = e.hist.find(x => x.i === i);
  return `<article class="res"><div dir="auto"><h3>${ech(it.titre)}</h3><p>${ech(it.description)}</p>
   <p class="petit" dir="ltr"><span class="etiq">${ech(M.themes[it.theme])}</span><span class="etiq">${LG[it.langue]}</span><span class="etiq">${NV[it.niveau]}</span><span class="etiq">${it.duree} min</span></p>
   ${expl ? `<p class="petit gris" dir="ltr">${ech(expl.texte)}${expl.part ? ` (${Math.round(expl.part * 100)} % du score personnalisé)` : ""}</p>` : ""}</div>
   <div class="act"><button class="p" data-ouvrir="${i}" data-reco="${+reco}">Ouvrir</button>${h && !h.fini ? `<button data-fini="${i}">J'ai terminé</button>` : ""}${h ? `<div class="etoiles" role="group" aria-label="Noter">${[1, 2, 3, 4, 5].map(n => `<button data-note="${n}" data-i="${i}" class="${h.note >= n ? "on" : ""}" aria-label="${n} sur 5">★</button>`).join("")}</div>` : ""}</div></article>`;
};
async function afficher(recalcul = false) {
  $("#nav").hidden = false;
  if (onglet === "reco" && (recalcul || !liste)) { try { await calculer(); } catch (x) { if (x.code === 401) { localStorage.removeItem(CLE); e = null; return accueil(); } app.innerHTML = `<p class="alerte">${ech(x.message)}</p>`; return; } }
  const enc = e.hist.filter(h => !h.fini), fin = e.hist.filter(h => h.fini);
  const T = { reco: "Pour vous", cours: `En cours (${enc.length})`, fini: `Terminées (${fin.length})`, tout: "Tout le catalogue" };
  let c = "";
  if (onglet === "reco") c = `<p class="gris petit">${liste.lieu === "appareil" ? "Calculées sur votre appareil, à partir de l'historique qui y est conservé." : liste.branche === "popularite" ? "Les ressources les plus utiles à la promotion." : "Basées sur vos réponses. Elles s'affineront après trois ressources terminées ou appréciées."}</p>
    <div class="carte">${liste.items.map(x => fiche(x.i, x, true)).join("") || "Vous avez tout vu !"}</div>
    <section class="carte" style="margin-top:1rem"><h2>Ces recommandations vous sont-elles utiles ?</h2><div class="etoiles" role="group">${[1, 2, 3, 4, 5].map(n => `<button data-sat="${n}" class="${e.sat >= n ? "on" : ""}" aria-label="${n} sur 5">★</button>`).join("")}</div></section>`;
  else { const l = onglet === "cours" ? enc.map(h => h.i) : onglet === "fini" ? fin.map(h => h.i) : M.items.map((_, i) => i); c = `<div class="carte">${l.map(i => fiche(i, null, false)).join("") || "<p>Rien ici pour l'instant. Ouvrez une ressource depuis « Pour vous ».</p>"}</div>`; }
  app.innerHTML = `<div class="onglets" role="tablist">${Object.entries(T).map(([k, v]) => `<button role="tab" data-onglet="${k}" aria-selected="${k === onglet}">${v}</button>`).join("")}</div>${c}`;
}

// ------------------------------------------------------------------ interactions
let ouvert = null;
document.addEventListener("click", async ev => {
  const b = ev.target.closest("button"); if (!b) return; const d = b.dataset;
  if (d.onglet) { onglet = d.onglet; afficher(d.onglet === "reco"); }
  if (d.ouvrir) {
    const i = +d.ouvrir, reco = d.reco === "1"; let h = e.hist.find(x => x.i === i);
    window.open(M.items[i].url, "_blank", "noopener");
    if (!h) { h = { i, t: Date.now(), clics: 0, temps: 0, reco }; e.hist.push(h); }
    const piege = C.estPiege(h); h.clics++; sauver(); signaler({ type: "clic", item: i, reco: h.reco });
    if (!piege && C.estPiege(h)) signaler({ type: "piege", item: i });
    ouvert = { i, t: Date.now() }; afficher();
  }
  if (d.fini) quiz(+d.fini);
  if (d.note) { const h = e.hist.find(x => x.i === +d.i); if (h.note) { h.note = +d.note; sauver(); return afficher(); } modifier(h, () => h.note = +d.note); signaler({ type: "note", item: h.i, valeur: +d.note, reco: h.reco }); afficher(); }
  if (d.sat) { if (!e.sat) signaler({ type: "satisfaction", valeur: +d.sat }); e.sat = +d.sat; sauver(); dire("Merci pour votre avis."); afficher(); }
  if (b.id === "btn-vie") donnees();
  if (d.fermer !== undefined) dlg.close();
});
document.addEventListener("visibilitychange", () => {      // temps de consultation : du départ au retour, plafonné à 30 min
  if (document.visibilityState !== "visible" || !ouvert) return;
  const h = e.hist.find(x => x.i === ouvert.i), s = Math.min(1800, Math.round((Date.now() - ouvert.t) / 1000)); ouvert = null;
  if (h && s >= 5) { modifier(h, () => h.temps += s); signaler({ type: "temps", item: h.i, valeur: s, reco: h.reco }); }
});
function modifier(h, f) {   // évaluation préquentielle au moment exact où la ressource devient un signal positif
  const avant = C.estPositif(h); f();
  if (!avant && C.estPositif(h)) {
    const m = { ...M, lambda: cfg.lam }, autres = e.hist.filter(x => x !== h);
    api("POST", `/federated/evaluation/${e.id}`, { branche: C.branche(m, autres, Date.now()), ...C.rangs(m, e.hist, e.profil, h.i) }).catch(() => {});
    h.t = Date.now(); sauver(); contribuer();
  } else sauver();
}
async function contribuer() {
  const n = C.positifs(e.hist).length; if (!e.federe || n < 3 || n < e.contrib + 1) return;
  const r = C.entrainementLocal(M, e.hist, M.federe); if (!r) return;
  try { const x = await api("POST", `/federated/update/${e.id}`, { version: M.version, delta: r.delta }); if (x.statut === "ok") { e.contrib = n; sauver(); } } catch { /* prochaine occasion */ }
}
async function quiz(i) {
  const it = M.items[i], Q = await api("GET", `/quiz/${it.theme}`);
  dlg.innerHTML = `<form class="pile" id="q"><h2>Mini-quiz : ${ech(M.themes[it.theme])}</h2>${Q.map((q, k) => `<fieldset><legend>${ech(q.q)}</legend>${q.choix.map((c, j) => `<label class="case"><input type="radio" name="q${k}" value="${j}" required><span>${ech(c)}</span></label>`).join("")}</fieldset>`).join("")}<button class="p">Valider</button> <button type="button" data-fermer>Plus tard</button></form>`;
  dlg.showModal();
  $("#q").onsubmit = ev => {
    ev.preventDefault(); const h = e.hist.find(x => x.i === i), bon = Q.filter((q, k) => +$(`[name=q${k}]:checked`).value === q.bonne).length, s = Math.round(bon / Q.length * 100);
    const prec = e.quiz[it.theme], progres = prec === undefined ? null : s - prec; if (prec === undefined) e.quiz[it.theme] = s;
    modifier(h, () => { h.fini = true; h.quiz = s; });
    const themes_distincts = new Set(e.hist.filter(x => x.fini).map(x => M.items[x.i].theme)).size;
    signaler({ type: "completion", item: i, reco: h.reco, themes_distincts }); signaler({ type: "quiz", item: i, valeur: s, progres, reco: h.reco });
    dlg.innerHTML = `<div class="pile"><h2>${bon} sur ${Q.length}</h2>${Q.map(q => `<p>${ech(q.q)}<br><b>${ech(q.choix[q.bonne])}</b></p>`).join("")}<button class="p" data-fermer>Continuer</button></div>`; afficher(true);
  };
}
async function donnees() {
  const s = await api("GET", `/users/${e.id}/donnees`).catch(() => null);
  dlg.innerHTML = `<div class="pile"><h2>Mes données</h2><p>Pseudonyme : <b>${e.id}</b></p><p><b>Sur cet appareil :</b> ${e.hist.length} ressource(s) dans l'historique.</p>
   <details><summary>Tout ce que le serveur associe à ce pseudonyme</summary><pre class="petit" style="overflow:auto">${ech(JSON.stringify(s, null, 1))}</pre></details>
   <button id="dl">Télécharger une copie</button> <button id="rz">Réinitialiser mon historique</button> <button id="sup" class="alerte">Supprimer mon compte et mes données</button> <button data-fermer>Fermer</button></div>`;
  if (!dlg.open) dlg.showModal();
  $("#dl").onclick = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify({ appareil: { ...e, jeton: undefined }, serveur: s }, null, 1)])); a.download = "mes-donnees.json"; a.click(); };
  $("#rz").onclick = async () => { if (!confirm("Effacer votre historique local et vos totaux sur le serveur ?")) return; await api("POST", `/users/${e.id}/reinitialiser`); Object.assign(e, { hist: [], vus: [], quiz: {}, contrib: 0, sat: 0 }); sauver(); dlg.close(); onglet = "reco"; afficher(true); dire("Historique réinitialisé."); };
  $("#sup").onclick = async () => { if (!confirm("Supprimer définitivement votre profil et vos données ?")) return; await api("DELETE", `/users/${e.id}`); localStorage.removeItem(CLE); e = null; dlg.close(); accueil(); dire("Compte supprimé."); };
}

async function demarrer() { M = await api("GET", "/model"); cfg = await api("GET", "/config"); afficher(true); }
(async () => {
  cfg = await api("GET", "/config"); $("#sim").hidden = cfg.mode !== "simulation";
  if (e) await demarrer(); else accueil();
  setInterval(async () => {   // nouveau λ ou nouveau modèle : la liste est recalculée sans recharger la page
    if (!e || dlg.open || document.hidden) return; const c = await fetch("/config").then(r => r.json()).catch(() => null); if (!c) return;
    const neuf = c.version !== cfg.version, l = c.lam !== cfg.lam; cfg = c; if (neuf) M = await api("GET", "/model"); if ((neuf || l) && onglet === "reco") afficher(true);
  }, 4000);
})();
