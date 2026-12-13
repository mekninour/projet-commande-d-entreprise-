// PCE 92 – Test sans matériel : aller-retour encodeur C (banc PC) -> décodeur ChirpStack.
// Toutes les trames émises par le banc sur les 11 crues, dans les 4 modes, sont relues par
// trame/decodeur/codec.js et comparées à ce que le banc a voulu envoyer (niveau, seq, bit 0).
// Lancer depuis la racine du dépôt, après `make -C emulateur` :
//   node tests/sans_materiel/test_trames_banc_decodeur.js
const fs = require("fs");
const path = require("path");
const { decodeUplink } = require("../../trame/decodeur/codec.js");

const RACINE = path.join(__dirname, "..", "..");
const BANC = path.join(RACINE, "emulateur", "banc");
const SCEN = path.join(RACINE, "donnees", "scenarios");
if (!fs.existsSync(BANC)) { console.log("Compiler d'abord le banc : make -C emulateur"); process.exit(1); }

const MODES = [["naif"], ["fixe"], ["s4"], ["s4v1", "--reglage", "s4-regle"]];
const fichiers = fs.readdirSync(SCEN).filter((f) => /^scenario_(0[1-9]|1[01])_.*\.csv$/.test(f)).sort();

let ok = 0, ko = 0, total = 0;
const { spawnSync } = require("child_process");
const erreurs = [];
for (const f of fichiers) {
  const hauteurs = new Map(fs.readFileSync(path.join(SCEN, f), "utf8").trim().split(/\r?\n/).slice(1)
    .map((l) => l.split(";")).map(([t, , h]) => [Number(t), Number(h)]));
  for (const mode of MODES) {
    const r = spawnSync(BANC, [path.join(SCEN, f), mode[0], "--hex", ...mode.slice(1)], { encoding: "utf8" });
    let seqAttendu = 0, nbMode = 0, okMode = true;
    for (const ligne of r.stderr.split("\n")) {
      const m = ligne.match(/t\+\s*(\d+)s\s+((?:[0-9A-F]{2}\s*){12})$/);
      if (!m) continue;
      total++; nbMode++;
      const t = Number(m[1]);
      const bytes = m[2].trim().split(/\s+/).map((h) => parseInt(h, 16));
      const d = decodeUplink({ bytes });
      seqAttendu = (seqAttendu + 1) % 65536;
      const pb = [];
      if (d.errors) pb.push("erreur " + d.errors);
      else {
        if (d.warnings.length) pb.push("avertissement " + d.warnings);
        if (d.data.water_mm !== hauteurs.get(t)) pb.push(`niveau ${d.data.water_mm} ≠ ${hauteurs.get(t)}`);
        if (d.data.water_valid !== (hauteurs.get(t) !== 65535)) pb.push("water_valid incohérent");
        if (d.data.seq !== seqAttendu) pb.push(`seq ${d.data.seq} ≠ ${seqAttendu}`);
        if (d.data.alert !== ((bytes[7] & 1) === 1)) pb.push("bit 0 mal relu");
        if (d.data.next_min === null || d.data.next_min < 1 || d.data.next_min > 254) pb.push("next_min hors 1..254");
      }
      if (pb.length) { okMode = false; if (erreurs.length < 10) erreurs.push(`${f} ${mode[0]} t=${t} : ${pb.join(", ")}`); }
    }
    if (okMode && nbMode > 0) ok++; else ko++;
    console.log(`  ${okMode && nbMode ? "OK   " : "ÉCHEC"}  ${f.slice(0, 11)} ${mode[0].padEnd(4)} : ${nbMode} trames relues`);
  }
}
erreurs.forEach((e) => console.log("         " + e));
console.log(`\n${total} trames décodées ; ${ok} réussi(s), ${ko} échec(s)`);
process.exit(ko ? 1 : 0);
