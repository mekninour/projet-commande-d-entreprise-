// =============================================================================
// PCE 92 – S1 – Décodeur de la trame capteur (12 octets) – contrat v1.3
// Binôme B1 – Nour Mekni
//
// Utilisable dans Node-RED (nœud function) ou dans ChirpStack v4 (codec JavaScript) :
// la fonction decodeUplink({ bytes: [...] }) est la même dans les deux cas.
//
// Format v1.3 (docs/contrat_interface.md, big-endian), uplink inchangé depuis la v1.2
// sauf le sens des bits de status :
//   octets 0-1  node_id   uint16  1 à 65535 ; 0 interdit -> trame rejetée
//   octets 2-3  water_mm  uint16  niveau d'eau au-dessus du sol ; 0xFFFF = mesure invalide
//   octet  4    batt_5mv  uint8   V = 2,50 + n × 0,005 ; 0xFF = tension inconnue
//   octets 5-6  seq       uint16  compteur de trames, repasse à 0 après 65535
//   octet  7    status    uint8   bit 0 seuil_capteur_actif, bit 1 defaut_capteur,
//                                 bit 2 mode_eco, bit 3 batterie_faible, bit 4 mesure_invalide,
//                                 bit 5 rattrapage ; bits 6-7 réservés (0)
//   octet  8    next_min  uint8   minutes avant la prochaine trame (1 à 254) ; 0xFF = inconnue
//   octets 9-11 réservés          émis à 0x00, ignorés en réception (options A et B de la
//                                 v1.3 non activées : elles demandent l'accord de Brest)
// L'horodatage n'est pas dans la trame : il est ajouté à la réception (règle 4 du contrat).
// =============================================================================

var CONFIG = {
  BATT_OFFSET_V: 2.5,  // tension pour n = 0
  BATT_STEP_V: 0.005,  // 5 mV par unité
  ALERT_MASK: 1        // bit 0 du status (seuil capteur actif)
};

// Bits de status du contrat v1.3 (bits 6 et 7 réservés).
var STATUS_BITS = [
  ["seuil_capteur_actif", 0x01],
  ["defaut_capteur", 0x02],
  ["mode_eco", 0x04],
  ["batterie_faible", 0x08],
  ["mesure_invalide", 0x10],
  ["rattrapage", 0x20]
];
var STATUS_RESERVED = 0xC0;

var FRAME_SIZE = 12;
var WATER_INVALID = 65535; // 0xFFFF
var UNKNOWN_BYTE = 255;    // 0xFF

// 1er octet × 256 + 2e octet
function readUint16(b, i) {
  return b[i] * 256 + b[i + 1];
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
  var batt5mv = b[4];
  var seq = readUint16(b, 5);
  var status = b[7];
  var nextMin = b[8];

  // Règle 1 du contrat : node_id = 0 -> trame rejetée.
  if (nodeId === 0) {
    return { errors: ["node_id = 0 : trame rejetée (règle 1 du contrat)"] };
  }

  // Règle 2 : valeurs spéciales.
  var waterValid = waterMm !== WATER_INVALID;
  var battV = null;
  if (batt5mv !== UNKNOWN_BYTE) {
    battV = Math.round((CONFIG.BATT_OFFSET_V + batt5mv * CONFIG.BATT_STEP_V) * 1000) / 1000;
  }

  // Status v1.3 : chaque bit se lit indépendamment, par masque.
  var flags = {};
  for (var i = 0; i < STATUS_BITS.length; i++) {
    flags[STATUS_BITS[i][0]] = (status & STATUS_BITS[i][1]) !== 0;
  }
  // alert = bit 0, gardé sous ce nom pour la chaîne existante (S2, S3, tableaux de bord).
  // En v1.3 il signifie « seuil capteur atteint » ; l'alerte de crue est décidée par le moteur.
  var alert = (status & CONFIG.ALERT_MASK) !== 0;
  if ((status & STATUS_RESERVED) !== 0) {
    warnings.push("status : bits 6-7 réservés non nuls (0x" + status.toString(16) + "), ignorés");
  }
  // Bit mesure_invalide levé avec un niveau valide : incohérent. L'inverse (0xFFFF sans le
  // bit) reste accepté sans avertissement, car les encodeurs v1.2 n'émettent pas ce bit.
  if (flags.mesure_invalide && waterValid) {
    warnings.push("status : bit mesure_invalide levé avec un niveau valide (" + waterMm + " mm)");
  }

  // next_min : 1 à 254, 0xFF = inconnue.
  if (nextMin === 0) {
    warnings.push("next_min = 0 (le contrat impose 1 à 254)");
  }

  return {
    data: {
      node_id: nodeId,
      water_mm: waterMm,
      water_valid: waterValid,
      batt_5mv: batt5mv,
      batt_v: battV,
      seq: seq,
      status: status,
      alert: alert,
      seuil_capteur_actif: flags.seuil_capteur_actif,
      defaut_capteur: flags.defaut_capteur,
      mode_eco: flags.mode_eco,
      batterie_faible: flags.batterie_faible,
      mesure_invalide: flags.mesure_invalide,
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
