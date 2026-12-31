// Moteur embarqué : s'exécute dans le navigateur de l'étudiant (et dans Node pour les tests / agents simulés).
// Aucune fonction de ce fichier ne fait d'appel réseau : l'historique ne peut pas en sortir par ici.
const dot = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) s += a[i] * b[i]; return s; };
const JOUR = 86400000;

// Un signal n'est « positif » que s'il traduit un intérêt réel (anti-piège du clic).
export function estPositif(h) {
  if (h.note && h.note <= 2) return false;
  if (h.fini || (h.note && h.note >= 4)) return true;
  return (h.temps || 0) >= 60 && (h.clics || 0) < 3;
}
export const estPiege = h => (h.clics || 0) >= 3 && !h.fini;
export const positifs = hist => hist.filter(estPositif).sort((a, b) => a.t - b.t);

export function poids(n, demiVie) {            // du plus ancien (0) au plus récent (n-1)
  const w = Array.from({ length: n }, (_, k) => 2 ** (-(n - 1 - k) / demiVie));
  const s = w.reduce((a, b) => a + b, 0) || 1;
  return w.map(x => x / s);
}
export function vecteur(m, idx) {              // représentation locale de l'étudiant : ne sort jamais de l'appareil
  const w = poids(idx.length, m.demi_vie), u = new Array(m.dim).fill(0);
  idx.forEach((j, k) => { for (let d = 0; d < m.dim; d++) u[d] += w[k] * m.P[j][d]; });
  return u;
}
export const scoresFedSeq = (m, idx) => { const u = vecteur(m, idx); return m.Q.map((q, i) => dot(u, q) + m.b[i]); };
export const scoresCBF = (m, idx) => m.S.map(l => idx.reduce((s, j) => s + l[j], 0) / Math.max(idx.length, 1));

export function scoresFroids(m, profil) {      // branche froide : profil déclaré + popularité agrégée
  return m.items.map((it, i) => 0.6 * profil.themes.includes(it.theme)
    + 0.15 * (1 - Math.abs(it.niveau - profil.niveau) / 2) + 0.15 * profil.langues.includes(it.langue) + 0.1 * m.pop[i]);
}
const trier = (s, exclus) => s.map((_, i) => i).filter(i => !exclus.has(i)).sort((a, b) => s[b] - s[a] || a - b);

export function mmr(s, S, exclus, lam, k, vivier = 40) {
  const C = trier(s, exclus).slice(0, vivier), L = [];
  if (!C.length) return L;
  const hi = s[C[0]], lo = s[C[C.length - 1]], e = Math.max(hi - lo, 1e-9);
  const rel = i => (s[i] - lo) / e;
  while (L.length < k && C.length) {
    let mj = 0, mv = -Infinity;
    C.forEach((i, j) => {
      const v = lam * rel(i) - (1 - lam) * (L.length ? Math.max(...L.map(x => S[i][x])) : 0);
      if (v > mv + 1e-12) { mv = v; mj = j; }
    });
    L.push(C.splice(mj, 1)[0]);
  }
  return L;
}

export function branche(m, hist, maintenant) { // règle de Switching : volume ET fraîcheur
  const p = positifs(hist);
  if (p.length < m.tau) return "froid";
  return maintenant - p[p.length - 1].t > m.delta_jours * JOUR ? "froid" : "federe";
}
export function recommander(m, hist, profil, { k = 10, maintenant = Date.now(), lam = m.lambda } = {}) {
  const br = branche(m, hist, maintenant), idx = positifs(hist).map(h => h.i);
  const s = br === "froid" ? scoresFroids(m, profil) : scoresFedSeq(m, idx);
  return { branche: br, items: mmr(s, m.S, new Set(hist.map(h => h.i)), lam, k) };
}

// Explication exacte : le score fédéré est linéaire, on lit directement la contribution de chaque ressource passée.
export function expliquer(m, hist, profil, i, br) {
  const it = m.items[i];
  if (br === "federe") {
    const idx = positifs(hist).map(h => h.i), w = poids(idx.length, m.demi_vie);
    const c = idx.map((j, k) => ({ j, v: w[k] * dot(m.P[j], m.Q[i]) })).filter(x => x.v > 0).sort((a, b) => b.v - a.v);
    if (c.length) {
      const tot = c.reduce((s, x) => s + x.v, 0);
      return { texte: `Parce que vous avez travaillé « ${m.items[c[0].j].titre} »`, part: c[0].v / tot };
    }
    return { texte: "Pour diversifier votre parcours", part: 0 };
  }
  const r = [];
  if (profil.themes.includes(it.theme)) r.push(`votre thème « ${m.themes[it.theme]} »`);
  if (it.niveau === profil.niveau) r.push("votre niveau");
  if (profil.langues.includes(it.langue)) r.push("votre langue");
  return { texte: r.length ? "Correspond à " + r.join(", ") : "Appréciée dans la promotion", part: null };
}

// ---------------------------------------------------------------- apprentissage fédéré (local)
// Pour chaque position t : contexte = positifs avant t, cible = positif t, softmax sur les ressources non vues.
export function entrainementLocal(m, hist, { pas = 5, lr = 0.5, clip = 1, sigma = 0, alea = Math.random } = {}) {
  const idx = positifs(hist).map(h => h.i);
  if (idx.length < 2) return null;
  const loc = { ...m, P: m.P.map(x => [...x]), Q: m.Q.map(x => [...x]), b: [...m.b] };
  const N = idx.length - 1, n = m.b.length;
  let perte = 0;
  for (let e = 0; e < pas; e++) {
    const gP = loc.P.map(x => new Array(m.dim).fill(0)), gQ = loc.Q.map(x => new Array(m.dim).fill(0)), gb = new Array(n).fill(0);
    perte = 0;
    for (let t = 1; t <= N; t++) {
      const ctx = idx.slice(0, t), vus = new Set(ctx), u = vecteur(loc, ctx), w = poids(t, m.demi_vie);
      const s = loc.Q.map((q, i) => vus.has(i) ? -Infinity : dot(u, q) + loc.b[i]), mx = Math.max(...s);
      const ex = s.map(x => Math.exp(x - mx)), Z = ex.reduce((a, b) => a + b, 0), du = new Array(m.dim).fill(0);
      perte -= Math.log(Math.max(ex[idx[t]] / Z, 1e-12)) / N;
      for (let i = 0; i < n; i++) {
        if (vus.has(i)) continue;
        const g = (ex[i] / Z - (i === idx[t] ? 1 : 0)) / N;
        gb[i] += g;
        for (let d = 0; d < m.dim; d++) { gQ[i][d] += g * u[d]; du[d] += g * loc.Q[i][d]; }
      }
      ctx.forEach((j, k) => { for (let d = 0; d < m.dim; d++) gP[j][d] += w[k] * du[d]; });
    }
    for (let i = 0; i < n; i++) {
      loc.b[i] -= lr * gb[i];
      for (let d = 0; d < m.dim; d++) { loc.P[i][d] -= lr * gP[i][d]; loc.Q[i][d] -= lr * gQ[i][d]; }
    }
  }
  const delta = [];
  for (let i = 0; i < n; i++) for (let d = 0; d < m.dim; d++) delta.push(loc.P[i][d] - m.P[i][d]);
  for (let i = 0; i < n; i++) for (let d = 0; d < m.dim; d++) delta.push(loc.Q[i][d] - m.Q[i][d]);
  for (let i = 0; i < n; i++) delta.push(loc.b[i] - m.b[i]);
  const f = Math.min(1, clip / Math.max(Math.sqrt(dot(delta, delta)), 1e-12));
  const gauss = () => Math.sqrt(-2 * Math.log(1 - alea())) * Math.cos(2 * Math.PI * alea());
  return { delta: delta.map(x => +(x * f + (sigma ? sigma * clip * gauss() : 0)).toFixed(6)), perte };
}

// ---------------------------------------------------------------- évaluation préquentielle (locale)
// Avant d'intégrer un nouveau positif, on mesure à quel rang chaque modèle l'aurait placé. Seul le rang est transmis.
export function rangs(m, hist, profil, cible, maintenant = Date.now()) {
  const avant = hist.filter(h => h.i !== cible), exclus = new Set(avant.map(h => h.i)), idx = positifs(avant).map(h => h.i);
  const n = m.b.length, r = l => { const p = l.indexOf(cible); return p < 0 ? n : p + 1; };  // hors du vivier MMR = échec, pas donnée manquante
  return { popularite: r(trier(m.pop, exclus)), cbf: r(trier(scoresCBF(m, idx), exclus)), fedseq: r(trier(scoresFedSeq(m, idx), exclus)),
           hybride: r(recommander(m, avant, profil, { k: n, maintenant }).items) };
}
