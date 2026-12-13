// PCE 92 – S1 – Tests du décodeur (contrat v1.5). Lancer depuis la racine du dépôt :
//   node trame/decodeur/test_codec.js
// Aucun paquet à installer. Code de sortie 0 = tout est bon.
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const { decodeUplink } = require("./codec.js");

const CSV = path.join(__dirname, "..", "exemples", "exemples_trames.csv");
const toBytes = (hex) => hex.replace(/\s+/g, "").match(/../g).map((h) => parseInt(h, 16));
const decode = (hex) => decodeUplink({ bytes: toBytes(hex) });

let passed = 0, failed = 0;
function test(name, fn) {
  try { fn(); console.log("  OK     " + name); passed++; }
  catch (e) { console.log("  ÉCHEC  " + name + "\n         " + e.message); failed++; }
}

// --- 1. Trames partagées (trame/exemples/exemples_trames.csv) ----------------
// Les mêmes lignes servent aux tests de l'encodeur : les deux ne peuvent pas diverger.
console.log("Trames partagées (exemples_trames.csv)");
const [header, ...rows] = fs.readFileSync(CSV, "utf8").trim().split(/\r?\n/);
const cols = header.split(",");
for (const line of rows) {
  const row = Object.fromEntries(line.split(",").map((v, i) => [cols[i], v]));
  test(row.nom, () => {
    const res = decode(row.hex);
    assert.ok(!res.errors, "erreurs : " + res.errors);
    assert.deepStrictEqual(res.warnings, [], "avertissements inattendus");
    const d = res.data;
    assert.strictEqual(d.node_id, Number(row.node_id), "node_id");
    assert.strictEqual(d.water_mm, Number(row.water_mm), "water_mm");
    assert.strictEqual(d.batt_10mv, Number(row.batt_raw), "batt_10mv");
    assert.strictEqual(d.seq, Number(row.seq), "seq");
    assert.strictEqual(d.status, Number(row.status), "status");
    assert.strictEqual(d.next_min, row.next_min === "255" ? null : Number(row.next_min), "next_min");
  });
}

// --- 2. Interprétation des champs (contrat v1.5 = v1.4 de Brest) -------------
console.log("Interprétation des champs");
test("exemple v1.4 : 310 mm, 3,15 V, alerte, réveil 5 min", () => {
  const d = decode("000301369100 9D 01 05 000000").data;
  assert.deepStrictEqual([d.water_mm, d.water_valid, d.batt_v, d.alert, d.next_min], [310, true, 3.15, true, 5]);
});
test("batterie : relevés de test de la v1.4 (1,70 / 3,00 / 3,15 / 3,20 / 3,70 / 4,20 V)", () => {
  const v = { "00": 1.7, "82": 3.0, "91": 3.15, "96": 3.2, "C8": 3.7, "FA": 4.2 };
  for (const [o, t] of Object.entries(v)) assert.strictEqual(decode("0003002D" + o + "009E001E000000").data.batt_v, t, o);
});
test("batterie faible calculée (< 3,20 V), plus de bit", () => {
  assert.strictEqual(decode("0003002D91009E001E000000").data.batterie_faible, true);
  assert.strictEqual(decode("0003002D96009E001E000000").data.batterie_faible, false);
  assert.strictEqual(decode("0003002DFF009E001E000000").data.batterie_faible, false);
});
test("valeurs spéciales : water 0xFFFF invalide, batterie 0xFF et next_min 0xFF inconnus", () => {
  const d = decode("000CFFFFFFFFFF00FF000000").data;
  assert.deepStrictEqual([d.water_valid, d.batt_v, d.next_min], [false, null, null]);
});
test("status 0x00 -> pas d'alerte", () => {
  assert.strictEqual(decode("0003002DA0009E001E000000").data.alert, false);
});

// --- 2 bis. Bits de status (v1.4 §6 + rattrapage 0x40, extension Rennes) ------
console.log("Bits de status (contrat v1.5)");
const DRAPEAUX = ["seuil_capteur_actif", "indisponible", "mode_eco", "trame_groupee", "defaut_radio", "rattrapage", "defaut_sd"];
const drapeaux = (d) => DRAPEAUX.filter((k) => d[k]);
test("chaque bit se lit seul, par masque", () => {
  const cas = { 0x01: "seuil_capteur_actif", 0x08: "mode_eco", 0x20: "defaut_radio", 0x40: "rattrapage", 0x80: "defaut_sd" };
  for (const [m, nom] of Object.entries(cas)) {
    const hex = "0003002DA0009E" + Number(m).toString(16).padStart(2, "0") + "1E000000";
    assert.deepStrictEqual(drapeaux(decode(hex).data), [nom], hex);
  }
});
test("0x09 = alerte + mode éco (exemple v1.4 §6.1)", () => {
  const d = decode("0003002DA0009E091E000000").data;
  assert.deepStrictEqual(drapeaux(d), ["seuil_capteur_actif", "mode_eco"]);
  assert.strictEqual(d.alert, true);
});
test("bit 2 (libre) -> ignoré, avertissement", () => {
  const res = decode("0003002DA0009E041E000000");
  assert.deepStrictEqual(drapeaux(res.data), []);
  assert.ok(res.warnings.some((w) => w.includes("bit 2")));
});
test("mesure indisponible : 0xFFFF + bit 1 -> pas d'alerte, sans avertissement", () => {
  const res = decode("0003FFFF91009D02050000 00");
  assert.deepStrictEqual(res.warnings, []);
  assert.deepStrictEqual([res.data.water_valid, res.data.mesure_invalide, res.data.indisponible, res.data.alert], [false, true, true, false]);
});
test("bit 0 présent par erreur avec bit 1 -> pas d'alerte (v1.4 §10.3)", () => {
  const res = decode("0003FFFF91009D03050000 00");
  assert.strictEqual(res.data.alert, false);
  assert.ok(res.warnings.some((w) => w.includes("alerte ignorée")));
});
test("rattrapage 0x40 : bit lu, 0x20 = défaut radio (pas rattrapage)", () => {
  assert.strictEqual(decode("0003012C910096400500 0000").data.rattrapage, true);
  const d = decode("0003012C910096200500 0000").data;
  assert.deepStrictEqual([d.rattrapage, d.defaut_radio], [false, true]);
});
test("trame groupée v1.4 §7 : 980, 1010, 1050 puis 1100 mm", () => {
  const res = decode("0003044C9100A01805F4F7FB");
  assert.deepStrictEqual(res.warnings, []);
  const d = res.data;
  assert.strictEqual(d.trame_groupee, true);
  assert.strictEqual(d.water_mm, 1100);
  assert.deepStrictEqual(d.releves_precedents.map((r) => [r.seq, r.water_mm]), [[157, 980], [158, 1010], [159, 1050]]);
});
test("bit 4 sans mode éco -> groupement ignoré, avertissement", () => {
  const res = decode("0003044C9100A01005F4F7FB");
  assert.strictEqual(res.data.trame_groupee, false);
  assert.strictEqual(res.data.releves_precedents, null);
  assert.ok(res.warnings.some((w) => w.includes("groupement ignoré")));
});
test("octets 9-11 non nuls sans bit 4 -> ignorés", () => {
  const res = decode("0003002DA0009E001EABCDEF");
  assert.deepStrictEqual(res.warnings, []);
  assert.deepStrictEqual([res.data.water_mm, res.data.releves_precedents], [45, null]);
});

// --- 3. Trames rejetées ou suspectes -------------------------------------------
console.log("Trames rejetées ou suspectes");
test("trame de 4 octets -> erreur", () => {
  assert.ok(decode("00030136").errors[0].includes("taille de trame invalide"));
});
test("node_id = 0 -> trame rejetée (règle 1)", () => {
  assert.ok(decode("0000013691009D0105000000").errors[0].includes("node_id = 0"));
});
test("next_min = 0 -> avertissement", () => {
  assert.ok(decode("0003002DA0009E0000000000").warnings.some((w) => w.includes("next_min = 0")));
});

console.log(`\n${passed} réussi(s), ${failed} échec(s)`);
process.exit(failed ? 1 : 0);
