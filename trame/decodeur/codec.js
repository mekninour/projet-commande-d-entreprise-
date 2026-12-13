// =============================================================================
// PCE 92 – S1 – Décodeur de la trame capteur (12 octets) – contrat v1.5
// Binôme B1 – Nour Mekni
//
// Utilisable dans Node-RED (nœud function) ou dans ChirpStack v4 (codec JavaScript) :
// la fonction decodeUplink({ bytes: [...] }) est la même dans les deux cas.
//
// Format v1.5 (docs/contrat_interface.md, big-endian) = trame v1.4 de Brest + extensions Rennes :
//   octets 0-1  node_id   uint16  1 à 65535 ; 0 interdit -> trame rejetée
//   octets 2-3  water_mm  uint16  niveau d'eau au-dessus du sol ; 0xFFFF = mesure invalide
//   octet  4    batt_10mv uint8   V = 1,70 + n × 0,010 (1,70 à 4,25 V) ; 0xFF = tension inconnue
//   octets 5-6  seq       uint16  +1 par relevé ; saut de 4 normal sur une trame groupée
//   octet  7    status    uint8   0x01 alerte seuil (seuil du nœud), 0x02 mesure indisponible,
//                                 0x04 libre, 0x08 mode éco, 0x10 trame groupée, 0x20 défaut radio,
//                                 0x40 rattrapage (extension Rennes), 0x80 défaut SD
//   octet  8    next_min  uint8   délai de réveil du nœud (1 à 254 min) ; 0xFF = inconnu
//   octets 9-11 reserved  int8×3  0 en trame simple ; trame groupée : (Lk − L4) / 10 en cm
// L'horodatage n'est pas dans la trame : il est ajouté à la réception.
// =============================================================================

var CONFIG = {
  BATT_OFFSET_V: 1.7,       // tension pour n = 0
  BATT_STEP_V: 0.01,        // 10 mV par unité
  BATT_FAIBLE_V: 3.2,       // « batterie faible » calculée ici (plus de bit dans le contrat)
  ALERT_MASK: 1             // bit 0 du status (seuil du nœud atteint)
};

// Bits de status du contrat v1.5 (bits 2 et 6... : 0x04 libre ; 0x40 = rattrapage, extension Rennes).
var STATUS_BITS = [
  ["seuil_capteur_actif", 0x01],
  ["indisponible", 0x02],
  ["mode_eco", 0x08],
  ["trame_groupee", 0x10],
  ["defaut_radio", 0x20],
  ["rattrapage", 0x40],
  ["defaut_sd", 0x80]
];
var STATUS_LIBRE = 0x04;

var FRAME_SIZE = 12;
var WATER_INVALID = 65535; // 0xFFFF
var UNKNOWN_BYTE = 255;    // 0xFF

// 1er octet × 256 + 2e octet
function readUint16(b, i) {
  return b[i] * 256 + b[i + 1];
}

function int8(o) {
  return o > 127 ? o - 256 : o;
}

// Point d'entrée. input = { bytes: [12 nombres de 0 à 255], ... }
function decodeUplink(input) {
  var b = input.bytes;
  var warnings = [];

  // Règle : trame de longueur fixe.
  if (!b || b.length !== FRAME_SIZE) {
    return {
      errors: ["taille de trame invalide : " + (b ? b.length : 0) + " octets au lieu de " + FRAME_SIZE]
    };
  }

  var nodeId = readUint16(b, 0);
  var waterMm = readUint16(b, 2);
  var batt10mv = b[4];
  var seq = readUint16(b, 5);
  var status = b[7];
  var nextMin = b[8];

  // Règle 1 du contrat : node_id = 0 -> trame rejetée.
  if (nodeId === 0) {
    return { errors: ["node_id = 0 : trame rejetée (règle 1 du contrat)"] };
  }

  var waterValid = waterMm !== WATER_INVALID;
  var battV = null;
  if (batt10mv !== UNKNOWN_BYTE) {
    battV = Math.round((CONFIG.BATT_OFFSET_V + batt10mv * CONFIG.BATT_STEP_V) * 1000) / 1000;
  }

  // Chaque bit se lit indépendamment, par masque (v1.4 §6.1).
  var flags = {};
  for (var i = 0; i < STATUS_BITS.length; i++) {
    flags[STATUS_BITS[i][0]] = (status & STATUS_BITS[i][1]) !== 0;
  }
  if ((status & STATUS_LIBRE) !== 0) {
    warnings.push("status : bit 2 (libre) non nul, ignoré");
  }
  // alert = bit 0, gardé sous ce nom pour la chaîne (S2, S3, tableaux de bord). Règle v1.4 §10.3 :
  // mesure indisponible (bit 1 ou 0xFFFF) -> jamais d'alerte, même si le bit 0 est présent.
  var alert = flags.seuil_capteur_actif && !flags.indisponible && waterValid;
  if (flags.seuil_capteur_actif && !alert) {
    warnings.push("status : bit alerte avec une mesure indisponible, alerte ignorée");
  }
  if (flags.indisponible && waterValid) {
    warnings.push("status : bit mesure indisponible levé avec un niveau valide (" + waterMm + " mm)");
  }
  if (flags.defaut_radio) warnings.push("status : défaut radio signalé par le nœud");
  if (flags.defaut_sd) warnings.push("status : défaut carte SD signalé par le nœud");

  // Trame groupée (v1.4 §7) : les 3 relevés précédents, du plus ancien au plus récent.
  var releves = null;
  var groupee = flags.trame_groupee;
  if (groupee) {
    if (!flags.mode_eco || !waterValid || flags.rattrapage) {
      warnings.push("trame groupée incohérente (mode éco absent, mesure invalide ou rattrapage) : groupement ignoré");
      groupee = false;
    } else {
      releves = [];
      for (var k = 0; k < 3; k++) {
        var h = waterMm + int8(b[9 + k]) * 10;
        releves.push({ seq: (seq - 3 + k + 65536) % 65536, water_mm: Math.max(0, h), rang: k - 3 });
      }
    }
  }

  // next_min : 1 à 254, 0xFF = inconnu.
  if (nextMin === 0) {
    warnings.push("next_min = 0 (le contrat impose 1 à 254)");
  }

  return {
    data: {
      node_id: nodeId,
      water_mm: waterMm,
      water_valid: waterValid,
      batt_10mv: batt10mv,
      batt_v: battV,
      seq: seq,
      status: status,
      alert: alert,
      seuil_capteur_actif: flags.seuil_capteur_actif,
      indisponible: flags.indisponible,
      defaut_capteur: flags.indisponible,          // ancien nom (v1.3), même sens
      mesure_invalide: !waterValid,
      mode_eco: flags.mode_eco,
      batterie_faible: battV !== null && battV < CONFIG.BATT_FAIBLE_V,
      trame_groupee: groupee,
      releves_precedents: releves,                 // null hors trame groupée
      defaut_radio: flags.defaut_radio,
      defaut_sd: flags.defaut_sd,
      rattrapage: flags.rattrapage,
      next_min: nextMin === UNKNOWN_BYTE ? null : nextMin
    },
    warnings: warnings
  };
}

// Export pour les tests et pour Node.js (ignoré par ChirpStack).
if (typeof module !== "undefined" && module.exports) {
  module.exports = { decodeUplink: decodeUplink, CONFIG: CONFIG, STATUS_BITS: STATUS_BITS };
}
