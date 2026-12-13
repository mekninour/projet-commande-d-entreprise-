// PCE 92 – S2 – Tests du flux de réception (sans Node-RED ni broker MQTT).
//
// Lancer depuis ce dossier :  node test_s2.js
// Le test lit les deux fonctions du flux s2_reception.json (« 1. Décoder » et
// « 2. Contrôler seq ») et les exécute comme Node-RED, sur des suites de trames :
// pertes, doublon immédiat, doublon en retard, trames en retard, redémarrage du nœud.
// Il lit aussi « 0. Lire ChirpStack » et vérifie qu'un uplink LoRaWAN donne la même mesure,
// et « Démarrage : recharger la mémoire seq » (redémarrage de Node-RED ou du Pi).

const fs = require("fs");
const path = require("path");
const codec = require(path.join(__dirname, "..", "..", "trame", "decodeur", "codec.js"));

const flux = JSON.parse(fs.readFileSync(path.join(__dirname, "s2_reception.json"), "utf8"));
const code = nom => flux.find(n => n.type === "function" && n.name.startsWith(nom)).func;
const decoder = new Function("msg", "node", "flow", "global", code("1."));
const controler = new Function("msg", "node", "flow", "global", code("2."));
const lireChirpstack = new Function("msg", "node", "flow", "global", "Buffer", code("0."));
const recharger = new Function("msg", "node", "flow", "global", code("Démarrage"));

let reussis = 0, echecs = 0;
function verifier(nom, condition, detail) {
    if (condition) { reussis++; console.log("  OK     " + nom); }
    else { echecs++; console.log("  ÉCHEC  " + nom + (detail ? "  " + detail : "")); }
}

// Contexte Node-RED minimal : mémoire « flow » partagée entre les trames d'une même suite.
function nouveauFlux() {
    const memoire = {};
    const flow = { get: k => memoire[k], set: (k, v) => { memoire[k] = v; } };
    const global = { get: k => (k === "codec" ? codec : undefined) };
    const node = { status() {}, warn() {}, error() {}, log() {} };
    function recevoir(seq, water_mm, minute, status = 0, reserve = [0, 0, 0]) {
        const octets = [0, 3, water_mm >> 8, water_mm & 255, 0xA0, seq >> 8, seq & 255, status, 30].concat(reserve);
        const hex = octets.map(o => o.toString(16).padStart(2, "0")).join("").toUpperCase();
        const recu = new Date(Date.UTC(2026, 10, 19, 0, 0) + minute * 60000).toISOString();
        const [mesure] = decoder({ payload: { received_at: recu, payload_hex: hex, source: "test" } }, node, flow, global);
        const [acceptee, evenement] = controler(mesure, node, flow, global);
        // Sortie 2 : un événement, ou plusieurs (tableau) ; evt = le dernier, evts = tous.
        const evts = evenement ? (Array.isArray(evenement) ? evenement : [evenement]).map(e => e.payload) : [];
        // Sortie 1 : une mesure, ou plusieurs (trame groupée : relevés précédents puis mesure actuelle).
        const mesures = acceptee ? (Array.isArray(acceptee) ? acceptee : [acceptee]).map(m => m.payload) : [];
        return { mesure: mesures.length ? mesures[mesures.length - 1] : null, mesures: mesures,
                 evt: evts.length ? evts[evts.length - 1] : null, evts: evts };
    }
    // Simule le démarrage de Node-RED : la fonction de rechargement reçoit les lignes de la base.
    recevoir.recharger = lignes => recharger({ payload: lignes }, node, flow, global);
    recevoir.memoire = memoire;
    return recevoir;
}

// Trame hexadécimale telle que S3 l'enregistre (payload_hex), pour construire la « base ».
function hexTrame(noeud, seq, water_mm) {
    return [0, noeud, water_mm >> 8, water_mm & 255, 0xA0, seq >> 8, seq & 255, 0, 30, 0, 0, 0]
        .map(o => o.toString(16).padStart(2, "0")).join("").toUpperCase();
}
// Lignes de la base renvoyées par « Lire les dernières trames » : [seq, water_mm, lost_before].
function lignesBase(noeud, trames) {
    return trames.map(([seq, water, perdues], i) => ({
        sorte: "mesure", id: i + 1, node_id: noeud, seq: seq, next_min: 30, lost_before: perdues || 0,
        received_at: new Date(Date.UTC(2026, 10, 18, 0, 0) + i * 30 * 60000).toISOString(),
        payload_hex: hexTrame(noeud, seq, water)
    }));
}

// Envoie une suite [seq, water_mm] (une trame toutes les 30 min) et renvoie les sorties.
function suite(trames) {
    const recevoir = nouveauFlux();
    return trames.map(([seq, water], i) => recevoir(seq, water, i * 30));
}

console.log("Cas déjà gérés");
let r = suite([[1, 30], [2, 31], [3, 32]]);
verifier("trames normales : 3 mesures, aucun événement", r.every(x => x.mesure && !x.evt));
r = suite([[1, 30], [2, 31], [5, 32]]);
verifier("seq 2 puis 5 : mesure gardée, 2 trames perdues",
         r[2].mesure && r[2].mesure.lost_before === 2 && r[2].evt.type === "trames_perdues" && r[2].evt.nombre === 2);
r = suite([[1, 30], [2, 31], [2, 31]]);
verifier("doublon immédiat : écarté, événement doublon (pas en retard)",
         !r[2].mesure && r[2].evt.type === "doublon" && r[2].evt.en_retard === false);

console.log("Doublon en retard (scénario doublon)");
r = suite([[1, 30], [2, 31], [3, 32], [4, 33], [5, 34], [6, 35], [7, 36], [4, 33], [8, 37]]);
verifier("seq 4 revient après la 7, identique : écartée, événement doublon en retard",
         !r[7].mesure && r[7].evt.type === "doublon" && r[7].evt.en_retard === true && r[7].evt.retard_trames === 3);
verifier("la seq 8 suivante est normale (pas de fausses pertes)", r[8].mesure && !r[8].evt && r[8].mesure.lost_before === 0);

console.log("Trames en retard (scénario retransmission_differee)");
r = suite([[1, 30], [2, 31], [3, 32], [4, 33], [8, 37], [9, 38], [4, 33], [5, 34], [6, 35], [7, 36], [10, 39]]);
verifier("seq 4 puis 8 : 3 trames perdues (5, 6, 7)", r[4].evt.type === "trames_perdues" && r[4].evt.nombre === 3);
verifier("renvoi de la seq 4, déjà reçue : doublon en retard", !r[6].mesure && r[6].evt.type === "doublon" && r[6].evt.en_retard);
const retards = r.slice(7, 10);
verifier("seq 5, 6, 7 renvoyées : pas publiées comme mesures actuelles", retards.every(x => !x.mesure));
verifier("seq 5, 6, 7 renvoyées : événement trame_en_retard avec la mesure",
         retards.every((x, i) => x.evt.type === "trame_en_retard" && x.evt.seq === 5 + i && x.evt.water_mm === 34 + i));
verifier("heure de mesure estimée de la seq 5 = seq 9 − 4 × 30 min",
         retards[0].evt.mesure_estimee_a === new Date(Date.UTC(2026, 10, 19, 2, 30) - 4 * 30 * 60000).toISOString(),
         retards[0].evt.mesure_estimee_a);
verifier("la seq 10 suivante est normale", r[10].mesure && !r[10].evt);

console.log("Même trame en retard reçue deux fois");
r = suite([[1, 30], [3, 32], [2, 31], [2, 31]]);
verifier("1re fois : trame en retard ; 2e fois : doublon en retard",
         r[2].evt.type === "trame_en_retard" && r[3].evt.type === "doublon" && r[3].evt.en_retard);

console.log("Redémarrage du nœud");
r = suite([[1, 30], [2, 31], [3, 32], [4, 33], [1, 50], [2, 51]]);
verifier("seq 4 puis 1 avec une autre mesure : retour de seq, mesure gardée",
         r[4].mesure && r[4].evt.type === "retour_seq" && r[4].evt.seq_precedent === 4);
verifier("après le redémarrage, la seq 2 est normale (mémoire repartie de zéro)", r[5].mesure && !r[5].evt);
r = suite([[1, 30], [2, 31], [3, 32], [1, 30]]);
verifier("seq 1 identique qui revient : doublon en retard (pas un redémarrage)",
         !r[3].mesure && r[3].evt.type === "doublon" && r[3].evt.en_retard);

console.log("Mémoire limitée aux 64 dernières trames");
const longue = [];
for (let s = 1; s <= 80; s++) longue.push([s, 30]);
longue.push([5, 30]);
r = suite(longue);
verifier("seq 5 qui revient 75 trames plus tard : trop ancienne, traitée comme un redémarrage",
         r[80].mesure && r[80].evt.type === "retour_seq");

console.log("Redémarrage de Node-RED ou du Pi (mémoire relue dans la base)");
{
    // Essai R5 : dernière trame enregistrée seq 22, coupure, première trame après la reprise seq 47.
    let recevoir = nouveauFlux();
    recevoir.recharger(lignesBase(3, [[20, 30], [21, 31], [22, 32]]));
    let x = recevoir(47, 33, 0);
    verifier("seq 22 en base puis seq 47 : 24 trames perdues signalées",
             x.mesure && x.mesure.lost_before === 24 && x.evt && x.evt.type === "trames_perdues"
             && x.evt.nombre === 24 && x.evt.seq_precedent === 22, JSON.stringify(x.evt));
    verifier("puis la seq 48 est normale", (x = recevoir(48, 34, 30)) && x.mesure && !x.evt && x.mesure.lost_before === 0);

    recevoir = nouveauFlux();
    recevoir.recharger(lignesBase(3, [[20, 30], [21, 31], [22, 32]]));
    x = recevoir(23, 33, 0);
    verifier("seq 22 en base puis seq 23 : aucune perte", x.mesure && !x.evt && x.mesure.lost_before === 0);

    recevoir = nouveauFlux();
    recevoir.recharger(lignesBase(3, [[20, 30], [21, 31], [22, 32]]));
    x = recevoir(22, 32, 0);
    verifier("la seq 22 déjà en base revient : doublon écarté", !x.mesure && x.evt.type === "doublon" && !x.evt.en_retard);
    x = recevoir(21, 31, 1);
    verifier("la seq 21 déjà en base revient : doublon en retard", !x.mesure && x.evt.type === "doublon" && x.evt.en_retard);

    recevoir = nouveauFlux();
    recevoir.recharger(lignesBase(3, [[1, 30], [2, 31], [6, 35, 3], [7, 36]]));
    x = recevoir(4, 33, 0);
    verifier("pertes 3 à 5 relues dans la base : la seq 4 renvoyée est une trame en retard",
             !x.mesure && x.evt.type === "trame_en_retard" && x.evt.seq === 4, JSON.stringify(x.evt));

    recevoir = nouveauFlux();
    const lignes = lignesBase(3, [[1, 30], [2, 31], [6, 35, 3], [7, 36]]);
    lignes.push({ sorte: "retard", id: 9, node_id: 3, seq: 4, received_at: "2026-11-18T03:00:00.000Z",
                  next_min: null, lost_before: 0, payload_hex: hexTrame(3, 4, 33) });
    recevoir.recharger(lignes);
    verifier("seq 4 reçue en retard avant l'arrêt : plus comptée comme perdue (3 et 5 le restent)",
             JSON.stringify(recevoir.memoire.seq_3.perdus.slice().sort()) === "[3,5]", JSON.stringify(recevoir.memoire.seq_3.perdus));
    x = recevoir(4, 33, 0);
    verifier("puis la seq 4 revient encore : doublon en retard", !x.mesure && x.evt.type === "doublon" && x.evt.en_retard,
             JSON.stringify(x.evt));

    recevoir = nouveauFlux();
    recevoir.recharger(lignesBase(3, [[20, 30], [21, 31], [22, 32]]));
    x = recevoir(2, 50, 0);
    verifier("le nœud a aussi redémarré (seq 2 après 22) : retour de seq, mesure gardée",
             x.mesure && x.evt.type === "retour_seq" && x.evt.seq_precedent === 22);

    recevoir = nouveauFlux();
    recevoir(30, 40, 0);                                   // trame arrivée avant la lecture de la base
    recevoir.recharger(lignesBase(3, [[20, 30], [21, 31], [22, 32]]));
    verifier("un nœud déjà vu depuis le démarrage n'est pas écrasé", recevoir.memoire.seq_3.dernier === 30);

    recevoir = nouveauFlux();
    recevoir.recharger(lignesBase(3, Array.from({ length: 64 }, (_, i) => [100 + i, 30])));
    verifier("64 trames en base : mémoire de 64 trames, dernier seq 163",
             recevoir.memoire.seq_3.ordre.length === 64 && recevoir.memoire.seq_3.dernier === 163);

    recevoir = nouveauFlux();
    recevoir.recharger([]);
    x = recevoir(47, 33, 0);
    verifier("base vide : première trame acceptée sans contrôle (comme avant)", x.mesure && !x.evt && x.mesure.lost_before === 0);
    recevoir = nouveauFlux();
    recevoir.recharger(lignesBase(5, [[10, 30]]).concat(lignesBase(3, [[22, 32]])));
    x = recevoir(25, 33, 0);
    verifier("plusieurs nœuds : chacun garde son propre dernier seq",
             x.mesure.lost_before === 2 && recevoir.memoire.seq_5.dernier === 10);
}

console.log("Contrat v1.5 : bits du status et rattrapage");
{
    const recevoir = nouveauFlux();
    let x = recevoir(1, 30, 0, 0x08 | 0x01);
    verifier("bits du status transmis dans la mesure (mode éco, seuil capteur ; batterie 3,30 V non faible)",
             x.mesure.mode_eco === true && x.mesure.seuil_capteur_actif === true && x.mesure.defaut_capteur === false
             && x.mesure.batterie_faible === false && x.mesure.status === 0x09);
    recevoir(2, 31, 30); recevoir(3, 32, 60);
    x = recevoir(2, 31, 70, 0x40);
    verifier("seq 2 réémise avec le bit rattrapage : reconnue comme doublon en retard",
             !x.mesure && x.evt.type === "doublon" && x.evt.en_retard === true);
    recevoir(6, 35, 90);                       // seq 4 et 5 perdues
    x = recevoir(4, 33, 95, 0x40);
    verifier("seq 4 perdue puis réémise avec le bit rattrapage : trame reçue en retard",
             !x.mesure && x.evt.type === "trame_en_retard" && x.evt.rattrapage === true);
}
{
    const recevoir = nouveauFlux();
    recevoir(10, 30, 0); recevoir(11, 31, 30);
    // Le nœud a gardé la seq 12 pendant une coupure radio, puis l'envoie avec le bit rattrapage.
    let x = recevoir(12, 32, 200, 0x40);
    verifier("seq 12 qui suit, avec le bit rattrapage : pas publiée comme mesure actuelle",
             !x.mesure && x.evt.type === "trame_en_retard" && x.evt.mesure_estimee_a === null);
    x = recevoir(14, 34, 210, 0x40);
    verifier("seq 14 avec rattrapage : la perte de la seq 13 est signalée, puis la trame en retard",
             !x.mesure && x.evts.length === 2 && x.evts[0].type === "trames_perdues" && x.evts[0].nombre === 1
             && x.evts[1].type === "trame_en_retard");
    x = recevoir(15, 35, 220);
    verifier("seq 15 sans rattrapage : mesure actuelle normale", x.mesure && !x.evt && x.mesure.lost_before === 0);
    x = recevoir(13, 33, 225, 0x40);
    verifier("seq 13 enfin reçue (rattrapage) : trame en retard, retirée des pertes",
             !x.mesure && x.evt.type === "trame_en_retard" && x.evt.retard_trames === 2);
}
{
    const recevoir = nouveauFlux();
    recevoir(1, 30, 0); recevoir(2, 31, 30); recevoir(3, 32, 60);
    const x = recevoir(1, 50, 90);
    verifier("sans bit rattrapage, seq ancienne et autre mesure : toujours un redémarrage du nœud",
             x.mesure && x.evt.type === "retour_seq");
}

console.log("Uplinks ChirpStack (LoRaWAN privé)");
{
    const memoire = {};
    const flow = { get: k => memoire[k], set: (k, v) => { memoire[k] = v; } };
    const global = { get: k => (k === "codec" ? codec : undefined) };
    const node = { status() {}, warn() {}, error() {} };
    // Trame officielle du contrat v1.2 : nœud 3, 268 mm, 3,30 V, seq 4660, alerte levée, 30 min.
    const octets = Buffer.from("0003010CA0123401001E0000", "hex");
    const up = {
        deduplicationId: "x", time: "2026-11-20T10:00:00.000Z",
        deviceInfo: { devEui: "0000000000000001", deviceName: "noeud-3" },
        fPort: 1, fCnt: 17, data: octets.toString("base64"),
        object: { water_mm: 9999 },
        rxInfo: [{ rssi: -110, snr: 2.5 }, { rssi: -95, snr: 6.0 }]
    };
    const entree = lireChirpstack({ payload: up }, node, flow, global, Buffer).payload;
    verifier("data (base64) -> payload_hex", entree.payload_hex === "0003010CA0123401001E0000", entree.payload_hex);
    verifier("meilleure réception gardée (RSSI −95, SNR 6)", entree.rssi === -95 && entree.snr === 6);
    verifier("heure de réception = time de ChirpStack", entree.received_at === "2026-11-20T10:00:00.000Z");
    verifier("source chirpstack, devEui et fCnt gardés",
             entree.source === "chirpstack" && entree.dev_eui === "0000000000000001" && entree.fcnt === 17);
    const [mesure] = decoder({ payload: entree }, node, flow, global);
    verifier("décodée par le codec S1, pas par « object » : 268 mm, nœud 3, seq 4660",
             mesure && mesure.payload.water_mm === 268 && mesure.payload.node_id === 3 && mesure.payload.seq === 4660
             && mesure.topic === "pce92/mesures/3");
    const [acceptee] = controler(mesure, node, flow, global);
    verifier("puis contrôlée comme une trame point à point", acceptee && acceptee.payload.seq === 4660);

    const sansHeure = lireChirpstack({ payload: Object.assign({}, up, { time: undefined,
        rxInfo: [{ rssi: -100, snr: 1, nsTime: "2026-11-20T10:00:01.000Z" }] }) }, node, flow, global, Buffer).payload;
    verifier("sans time : heure du serveur ChirpStack (nsTime)", sansHeure.received_at === "2026-11-20T10:00:01.000Z");
    const vide = lireChirpstack({ payload: Object.assign({}, up, { data: undefined }) }, node, flow, global, Buffer).payload;
    const [m2, rejet] = decoder({ payload: vide }, node, flow, global);
    verifier("uplink sans données : rejeté (événement rejet)", !m2 && rejet.payload.type === "rejet"
             && rejet.payload.source === "chirpstack");
}

console.log("Contrat v1.5 : trames groupées du mode éco (v1.4 §7)");
{
    const recevoir = nouveauFlux();
    const ECO = 0x08, GROUPEE = 0x10;
    recevoir(156, 1000, 0, ECO);
    // L1 = 980, L2 = 1010, L3 = 1050, L4 = 1100 mm (exemple v1.4) ; réveil toutes les 30 min.
    let x = recevoir(160, 1100, 120, ECO | GROUPEE, [0xF4, 0xF7, 0xFB]);
    verifier("trame groupée : 4 mesures publiées (157 à 160), dans l'ordre",
             x.mesures.map(m => m.seq).join() === "157,158,159,160"
             && x.mesures.map(m => m.water_mm).join() === "980,1010,1050,1100");
    verifier("trame groupée : saut de seq de 4 sans perte signalée", x.mesure.lost_before === 0 && !x.evt);
    verifier("relevés groupés datés à −3, −2, −1 × next_min",
             x.mesures[0].received_at === "2026-11-19T00:30:00.000Z" && x.mesures[2].received_at === "2026-11-19T01:30:00.000Z"
             && x.mesures.slice(0, 3).every(m => m.releve_groupe && !m.alert));
    verifier("mode éco : prochaine trame attendue après 4 × next_min",
             x.mesure.expected_next_at === "2026-11-19T04:00:00.000Z");
    x = recevoir(170, 1100, 300, ECO | GROUPEE, [0, 0, 0]);
    verifier("trame groupée après une coupure : seules les vraies pertes comptent (161 à 166)",
             x.mesure.lost_before === 6 && x.evt && x.evt.type === "trames_perdues" && x.mesures.length === 4);
    x = recevoir(160, 1100, 310, ECO | GROUPEE, [0xF4, 0xF7, 0xFB]);
    verifier("trame groupée reçue deux fois (en retard) : doublon écarté", !x.mesure && x.evt.type === "doublon" && x.evt.en_retard);
    x = recevoir(171, 1200, 330, ECO | 0x01);
    verifier("alerte en mode éco : trame simple immédiate, mesure normale", x.mesure && x.mesure.alert && x.mesure.lost_before === 0);
    x = recevoir(172, 0xFFFF, 340, ECO | 0x02 | 0x01);
    verifier("mesure indisponible avec bit alerte par erreur : aucune alerte", x.mesure && x.mesure.alert === false && x.mesure.water_mm === null);
}

console.log("\n" + reussis + " réussi(s), " + echecs + " échec(s)");
process.exit(echecs ? 1 : 0);
