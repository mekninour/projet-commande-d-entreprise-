// PCE 92 – M5 – Enregistreur de courant INA219 (sur une 2e carte, pas sur le nœud mesuré).
//
// Lit le courant consommé par le nœud (LoPy4) aussi vite que possible et l'envoie sur le port série
// (921600 bauds), une ligne par mesure :  I <micros> <courant_mA>
// À enregistrer et analyser avec profil.py.
//
// Câblage INA219 (calibre 16 V / 400 mA : résolution 0,1 mA, assez pour 20 à 250 mA) :
//   INA219 VCC -> 3V3 de cette carte, GND -> GND commun, SDA/SCL -> broches I2C de cette carte
//   Batterie + -> INA219 VIN+ ; INA219 VIN- -> entrée batterie (+) du nœud ; GND commun.
// Le sommeil profond (quelques µA) est sous la résolution de l'INA219 : le mesurer au multimètre.
//
// Bibliothèque : « Adafruit INA219 » (gestionnaire de bibliothèques Arduino).

#include <Wire.h>
#include <Adafruit_INA219.h>

Adafruit_INA219 ina219;

void setup() {
    Serial.begin(921600);
    Wire.begin();
    Wire.setClock(400000);              // I2C rapide : environ 1 000 mesures par seconde
    if (!ina219.begin()) {
        Serial.println("ERREUR : INA219 introuvable (câblage I2C ?)");
        while (true) delay(1000);
    }
    ina219.setCalibration_16V_400mA();
    Serial.println("INA219 prêt");
}

void loop() {
    float courant = ina219.getCurrent_mA();
    Serial.print("I ");
    Serial.print(micros());
    Serial.print(' ');
    Serial.println(courant, 2);
}
