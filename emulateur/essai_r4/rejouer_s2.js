// R4 sur PC : fait passer les trames de banc_r3 (--hex) dans les vraies fonctions du flux S2.
// usage : node rejouer_s2.js <s2_reception.json> <codec.js> <sortie_hex.txt>
const fs = require("fs");
const [flux, codecJs, trames] = process.argv.slice(2);
const noeuds = JSON.parse(fs.readFileSync(flux, "utf8"));
const codec = require(require("path").resolve(codecJs));
const fonction = (debut) => new Function("msg", "node", "flow", "global",
    noeuds.find(n => n.type === "function" && n.name.startsWith(debut)).func);
const decoder = fonction("1."), controler = fonction("2.");
const memoire = {};
const flow = { get: k => memoire[k], set: (k, v) => { memoire[k] = v; } };
const node = { warn() {}, error() {}, status() {} };
const glob = { get: () => codec };

let actuelles = 0, anciennesPrisesPourActuelles = 0, retards = 0, perdues = 0;
for (const ligne of fs.readFileSync(trames, "utf8").split("\n")) {
    const m = ligne.match(/t\+\s*(\d+)s (LIVE|RATTR\([^)]*\)) ((?:[0-9A-F]{2} ?){12})/);
    if (!m) continue;
    const recu = new Date(Date.UTC(2026, 11, 7) + Number(m[1]) * 1000).toISOString();
    const [mesure] = decoder({ payload: { received_at: recu, payload_hex: m[3] } }, node, flow, glob);
    const [ok, evt] = controler(mesure, node, flow, glob);
    if (ok) { actuelles++; if (m[2] !== "LIVE") anciennesPrisesPourActuelles++; }
    if (evt && evt.payload.type === "trames_perdues") perdues += evt.payload.nombre;
    if (evt && evt.payload.type === "trame_en_retard") retards++;
}
console.log(`mesures affichées comme actuelles          : ${actuelles}`);
console.log(`  dont anciennes (rattrapage) prises à tort : ${anciennesPrisesPourActuelles}`);
console.log(`trames comptées perdues                     : ${perdues}`);
console.log(`trames récupérées en retard                 : ${retards}`);
const reussi = perdues > 0 && retards === perdues && anciennesPrisesPourActuelles === 0;
console.log("RESULTAT : " + (reussi ? "REUSSI" : "ECHEC"));
process.exit(reussi ? 0 : 1);
