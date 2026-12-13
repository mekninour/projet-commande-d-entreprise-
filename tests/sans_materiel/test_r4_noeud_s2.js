// PCE 92 – Test sans matériel : R3/R4 de bout en bout, tampon du nœud (banc_r3) puis S2.
// Coupure radio de 5 h 30 au franchissement du seuil, sur les 11 crues, en modes fixe et S4.
// Les trames (actuelles et rattrapées) passent dans les vraies fonctions de S2
// (plateforme/flows/s2_reception.json). Réussi si : toutes les mesures mises en tampon arrivent
// (en événement trame_en_retard ou en mesure) et AUCUNE ancienne mesure n'est prise pour actuelle.
// Reprend le principe de emulateur/essai_r4/tester_pc.sh (07/12).
// Option --bit-rattrapage : simule un nœud qui lève le bit 6 (0x40, contrat v1.5) sur les trames
// rattrapées. Depuis la correction A7, banc_r3 lève ce bit lui-même : l'option ne change plus rien.
// Lancer depuis la racine du dépôt, après `make -C emulateur` :
//   node tests/sans_materiel/test_r4_noeud_s2.js [--bit-rattrapage]
const fs = require("fs");
const path = require("path");
const { spawnSync } = require("child_process");

const RACINE = path.join(__dirname, "..", "..");
const BANC = path.join(RACINE, "emulateur", "banc_r3");
const SCEN = path.join(RACINE, "donnees", "scenarios");
const BIT = process.argv.includes("--bit-rattrapage");
if (!fs.existsSync(BANC)) { console.log("Compiler d'abord le banc : make -C emulateur"); process.exit(1); }
const noeuds = JSON.parse(fs.readFileSync(path.join(RACINE, "plateforme", "flows", "s2_reception.json"), "utf8"));
const codec = require(path.join(RACINE, "trame", "decodeur", "codec.js"));
const fonction = (debut) => new Function("msg", "node", "flow", "global",
  noeuds.find((n) => n.type === "function" && n.name.startsWith(debut)).func);
const decoder = fonction("1."), controler = fonction("2.");
const node = { warn() {}, error() {}, status() {} };
const glob = { get: () => codec };

function debutCoupure(f) {
  const pts = fs.readFileSync(f, "utf8").trim().split(/\r?\n/).slice(1).map((l) => l.split(";").map(Number));
  let base = null;
  for (const [t, , h] of pts) {
    if (h === 65535) continue;
    base = base === null ? h : Math.min(base, h);
    if (h >= base + 500 && h - base < 1500) return t;
  }
  return pts[Math.floor(pts.length / 2)][0];
}

let ok = 0, ko = 0;
const fichiers = fs.readdirSync(SCEN).filter((f) => /^scenario_(0[1-9]|1[01])_.*\.csv$/.test(f)).sort();
for (const f of fichiers) {
  const d = debutCoupure(path.join(SCEN, f));
  for (const mode of ["fixe", "s4"]) {
    const r = spawnSync(BANC, [path.join(SCEN, f), mode, "--r3-coupure", `${d}:${d + 19800}`, "--hex"], { encoding: "utf8" });
    const memoire = {};
    const flow = { get: (k) => memoire[k], set: (k, v) => { memoire[k] = v; } };
    let tampon = 0, recuperees = 0, prisesPourActuelles = 0;
    const bilan = r.stderr.match(/ajoutes=(\d+)/);
    tampon = bilan ? Number(bilan[1]) : 0;
    for (const ligne of r.stderr.split("\n")) {
      const m = ligne.match(/t\+\s*(\d+)s (LIVE|RATTR\([^)]*\)) ((?:[0-9A-F]{2} ?){12})/);
      if (!m) continue;
      const rattr = m[2] !== "LIVE";
      const b = m[3].trim().split(/\s+/);
      if (rattr && BIT) b[7] = (parseInt(b[7], 16) | 0x40).toString(16).padStart(2, "0");
      const recu = new Date(Date.UTC(2026, 11, 13) + Number(m[1]) * 1000).toISOString();
      const [mesure] = decoder({ payload: { received_at: recu, payload_hex: b.join("") } }, node, flow, glob);
      const [actuelle, evt] = controler(mesure, node, flow, glob);
      if (rattr && actuelle) prisesPourActuelles++;
      if (rattr && (actuelle || (evt && evt.payload.type === "trame_en_retard"))) recuperees++;
    }
    const bon = tampon > 0 && recuperees === tampon && prisesPourActuelles === 0;
    ok += bon; ko += !bon;
    console.log(`  ${bon ? "OK   " : "ÉCHEC"}  ${f.slice(0, 11)} ${mode.padEnd(4)} : ${tampon} en tampon, `
      + `${recuperees} arrivée(s), ${prisesPourActuelles} ancienne(s) prise(s) pour actuelle(s)`);
  }
}
console.log(`\n${ok} réussi(s), ${ko} échec(s)${BIT ? " (avec le bit rattrapage simulé)" : ""}`);
process.exit(ko ? 1 : 0);
