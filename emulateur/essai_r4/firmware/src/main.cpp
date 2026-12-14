// R4 : essai de perte radio. Une trame par minute, en uplink CONFIRMÉ : sans accusé de
// réception, la mesure est mise en tampon (R3) puis renvoyée avec son seq d'origine.
// Radio : mêmes réglages que emulateur/esp32. Niveau simulé (ce n'est pas le rejeu E4).
#include <Arduino.h>
#include <SPI.h>
#include <RadioLib.h>
#include "secrets.h"
#include "mesure.h"
#include "rattrapage_r3.h"
extern "C" {
#include "encodeur.h"
}

#define LORA_NSS 8
#define LORA_DIO1 14
#define LORA_RST 12
#define LORA_BUSY 13
#define FEM_VCTRL 7
#define FEM_CSD 2

static const uint16_t NODE_ID   = 3;
static const uint32_t PERIODE_S = 60;

SX1262 radio = new Module(LORA_NSS, LORA_DIO1, LORA_RST, LORA_BUSY);
LoRaWANNode node(&radio, &EU868);
uint8_t appKey[] = LORAWAN_APP_KEY;
EtatR3 r3;
uint16_t seq = 0;

// rattrapage = true pour une trame renvoyée depuis le tampon : bit 6 (0x40, contrat v1.5) du status,
// contrat v1.3, pour que la plateforme ne la prenne pas pour la mesure actuelle (anomalie A7).
static bool envoyer(const Mesure& m, uint16_t s, bool rattrapage = false) {
  uint8_t trame[12];
  uint8_t status = (uint8_t)((m.hauteur_mm >= 300 ? 0x01 : 0) | (rattrapage ? R3_STATUS_RATTRAPAGE : 0));
  encoder_trame(NODE_ID, m.hauteur_mm, 0xFF, s, status, PERIODE_S / 60, trame);
  int16_t st = node.sendReceive(trame, sizeof trame, 1, true);  // true = confirmé
  Serial.printf("t=%lu seq=%u niveau=%u code=%d %s\n", (unsigned long)(millis() / 1000),
                s, m.hauteur_mm, st, st > 0 ? "ACQUITTE" : "NON_ACQUITTE");
  return st > 0;
}

void setup() {
  Serial.begin(115200);
  delay(3000);
  pinMode(FEM_VCTRL, OUTPUT); digitalWrite(FEM_VCTRL, HIGH);
  pinMode(FEM_CSD, OUTPUT);   digitalWrite(FEM_CSD, HIGH);
  SPI.begin(9, 11, 10, LORA_NSS);
  int16_t st = radio.begin(868.1, 125.0, 9, 7, RADIOLIB_SX126X_SYNC_WORD_PRIVATE, 10, 8, 1.8);
  Serial.printf("radio.begin : %d\n", st);
  radio.setDio2AsRfSwitch(true);
  node.beginOTAA(LORAWAN_JOIN_EUI, LORAWAN_DEV_EUI, appKey, appKey);
  do {
    st = node.activateOTAA();
    Serial.printf("activateOTAA : %d\n", st);
    if (st != RADIOLIB_LORAWAN_NEW_SESSION) delay(30000);
  } while (st != RADIOLIB_LORAWAN_NEW_SESSION);
  ParamsR3 p;
  p.delai_min_s = PERIODE_S;
  r3_init(r3, p);
}

void loop() {
  uint32_t debut = millis();
  Mesure m;
  m.t_s = debut / 1000;
  m.horodatage = 0;
  m.hauteur_mm = 100 + (seq % 20) * 5;   // 100 à 195 mm, sous le seuil
  seq++;
  if (!envoyer(m, seq)) {
    r3_empiler(r3, m, seq);
  } else if (r3_peut_rattraper(r3, m.t_s, 0)) {
    delay(10000);                        // rattrapage étalé : 1 ancienne trame par minute
    EntreeR3 e;
    if (r3_depiler(r3, millis() / 1000, e) && !envoyer(e.mesure, e.seq_origine, true))
      r3_empiler(r3, e.mesure, e.seq_origine);
  }
  Serial.printf("tampon=%u\n", r3_taille(r3));
  uint32_t ecoule = millis() - debut;
  if (ecoule < PERIODE_S * 1000) delay(PERIODE_S * 1000 - ecoule);
}
