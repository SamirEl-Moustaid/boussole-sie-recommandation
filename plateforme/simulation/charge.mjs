// Test de charge. Usage : node simulation/charge.mjs http://127.0.0.1:8001 [secondes]. Latence mesurée côté CLIENT.
const [U, D = "12"] = process.argv.slice(2), sortie = [];
if ((await (await fetch(U + "/config")).json()).mode !== "simulation") { console.error("Refus : instance réelle."); process.exit(1); }
const q = (l, x) => l.sort((a, b) => a - b)[Math.min(l.length - 1, Math.floor(l.length * x))];
const us = []; for (let i = 0; i < 100; i++) us.push(await (await fetch(U + "/users", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ cohorte: i % 2 ? "TA" : "TN", themes: ["ml", "nlp"], langues: ["fr", "en"], niveau: 2, consentement: true }) })).json());
for (const cible of ["plateforme", "oulad"]) for (const V of [10, 30, 100]) {
  const L = []; let err = 0; const fin = Date.now() + D * 1000;
  await Promise.all(us.slice(0, V).map(async (u, k) => {
    await new Promise(r => setTimeout(r, Math.random() * 500));
    while (Date.now() < fin) {
      const ex = Array.from({ length: 6 }, () => Math.floor(Math.random() * 64)), t = performance.now();
      const r = await fetch(cible === "oulad" ? `${U}/benchmark/oulad/recommend/${Math.floor(Math.random() * 500)}` : `${U}/recommend/${u.user_id}`, cible === "oulad" ? {} : { method: "POST", headers: { "Content-Type": "application/json", "X-Jeton": u.jeton }, body: JSON.stringify({ exclure: ex }) });
      await r.text(); L.push(performance.now() - t); if (r.status >= 500) err++;
      await new Promise(r => setTimeout(r, 300 + Math.random() * 400));
    }
  }));
  const o = { cible, utilisateurs: V, requetes: L.length, req_s: +(L.length / D).toFixed(1), p50: +q(L, .5).toFixed(2), p95: +q(L, .95).toFixed(2), p99: +q(L, .99).toFixed(2), erreurs_5xx: err }; sortie.push(o); console.error(JSON.stringify(o));
}
console.log(JSON.stringify(sortie, null, 1));
