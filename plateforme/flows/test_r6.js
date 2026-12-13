// PCE 92 – R6 – Tests du flux « R6 – Seuil capteur à distance » (sans Node-RED ni broker MQTT).
//
// Lancer depuis ce dossier :  node test_r6.js
// Lit les fonctions de r6_seuil_capteur.json et les exécute comme Node-RED :
// annuaire des capteurs à partir d'un uplink ChirpStack, encodage de la commande
// (contrat v1.3 : 01 | seuil uint16 BE | flags, fPort 10, confirmed), refus des
// saisies invalides, puis suivi txack -> ack.

const fs = require("fs");
const path = require("path");

const flux = JSON.parse(fs.readFileSync(path.join(__dirname, "r6_seuil_capteur.json"), "utf8"));
const code = nom => flux.find(n => n.type === "function" && n.name === nom).func;
const fn = nom => new Function("msg", "node", "flow", "Buffer", code(nom));
const annuaire = fn("R6 · Annuaire des capteurs");
const encoder = fn("R6 · Encoder et mettre en file");
const suivi = fn("R6 · Suivi de la commande");
const vue = fn("R6 · Vue");

let reussis = 0, echecs = 0;
function verifier(nom, condition, detail) {
    if (condition) { reussis++; console.log("  OK     " + nom); }
    else { echecs++; console.log("  ÉCHEC  " + nom + (detail !== undefined ? "  " + JSON.stringify(detail) : "")); }
}

const memoire = {};
const flow = { get: k => memoire[k], set: (k, v) => { memoire[k] = v; } };
const node = { status() {}, warn() {}, error() {}, log() {} };
const APP = "3f2a9c1e-0000-4000-8000-000000000001", EUI = "70B3D57ED0000001";

function uplink(nodeId, water, status) {
    const b = Buffer.from([nodeId >> 8, nodeId & 255, water >> 8, water & 255, 0xFF, 0, 7, status, 1, 0, 0, 0]);
    return { topic: "application/" + APP + "/device/" + EUI.toLowerCase() + "/event/up",
             payload: { time: "2026-12-13T19:00:00Z", deviceInfo: { devEui: EUI, applicationId: APP, deviceName: "lopy4" },
                        fPort: 2, data: b.toString("base64") } };
}

console.log("Annuaire");
verifier("capteur inconnu refusé avant toute trame",
    (() => { const [a, b] = encoder({ payload: { node_id: 60, seuil_mm: 450 } }, node, flow, Buffer); return a === null && b && /inconnu/.test(memoire.r6_message); })());
annuaire(uplink(60, 420, 0), node, flow, Buffer);
const c = memoire.r6_capteurs[60];
verifier("node_id 60 lu dans la trame, devEui et applicationId retenus", c && c.dev_eui === EUI.toLowerCase() && c.application_id === APP, c);
verifier("hauteur et bit 0 retenus", c.water_mm === 420 && c.bit0 === false);
verifier("trame de mauvaise taille ignorée",
    annuaire({ topic: "application/x/device/y/event/up", payload: { deviceInfo: { devEui: "aa" }, data: "AQI=" } }, node, flow, Buffer) === null);

console.log("Encodage (contrat v1.3)");
let [down] = encoder({ payload: { node_id: 60, seuil_mm: 450, immediat: true } }, node, flow, Buffer);
verifier("topic command/down", down.topic === "application/" + APP + "/device/" + EUI.toLowerCase() + "/command/down", down.topic);
verifier("confirmed, fPort 10, devEui", down.payload.confirmed === true && down.payload.fPort === 10 && down.payload.devEui === EUI.toLowerCase());
verifier("450 mm -> 01 01 C2 01", Buffer.from(down.payload.data, "base64").toString("hex") === "0101c201", down.payload.data);
[down] = encoder({ payload: { node_id: 60, desactiver: true } }, node, flow, Buffer);
verifier("désactiver -> 01 FF FF 01", Buffer.from(down.payload.data, "base64").toString("hex") === "01ffff01");
[down] = encoder({ payload: { node_id: 60, seuil_mm: 1000, immediat: false } }, node, flow, Buffer);
verifier("sans « immédiat » -> 01 03 E8 00", Buffer.from(down.payload.data, "base64").toString("hex") === "0103e800");
for (const v of [-1, 65535, 12.5, "abc"]) {
    const [a] = encoder({ payload: { node_id: 60, seuil_mm: v } }, node, flow, Buffer);
    verifier("seuil " + JSON.stringify(v) + " refusé", a === null && /invalide/.test(memoire.r6_message));
}
verifier("3 commandes en file", memoire.r6_commandes.length === 3 && memoire.r6_commandes.every(x => x.etat === "en_file"));

console.log("Suivi txack -> ack");
const ev = (type, extra) => ({ topic: "application/" + APP + "/device/" + EUI.toLowerCase() + "/event/" + type,
    payload: Object.assign({ time: "2026-12-13T19:01:00Z", deviceInfo: { devEui: EUI } }, extra) });
verifier("txack sans queueItemId ignoré", suivi(ev("txack", {}), node, flow, Buffer) === null);
suivi(ev("txack", { queueItemId: "q1" }), node, flow, Buffer);
const plusAncienne = memoire.r6_commandes[memoire.r6_commandes.length - 1];
verifier("txack : la plus ancienne commande passe à « émis »", plusAncienne.hex === "0101C201" && plusAncienne.etat === "emis");
suivi(ev("ack", { queueItemId: "q1", acknowledged: true }), node, flow, Buffer);
verifier("ack : « accusé reçu »", plusAncienne.etat === "acquitte");
suivi(ev("txack", { queueItemId: "q2" }), node, flow, Buffer);
suivi(ev("ack", { queueItemId: "q2", acknowledged: false }), node, flow, Buffer);
verifier("ack négatif : « non acquitté »", memoire.r6_commandes[1].etat === "non_acquitte");
verifier("ack d'un autre capteur ignoré",
    suivi({ topic: "x/ack", payload: { deviceInfo: { devEui: "ffff" }, acknowledged: true } }, node, flow, Buffer) === null);

console.log("Vue");
const v = vue({}, node, flow, Buffer).payload;
verifier("vue : 1 capteur, 3 commandes", v.capteurs.length === 1 && v.commandes.length === 3);

console.log("\n" + reussis + " réussis, " + echecs + " échecs");
process.exit(echecs ? 1 : 0);
