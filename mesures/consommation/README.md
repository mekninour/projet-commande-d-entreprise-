# M5 – Mesure de consommation réelle du nœud

**Responsable :** Nour Mekni (B1). Tâche en option, pendant une séance commune avec le nœud de l'équipe : le **LoPy4** (Pycom, ESP32 + radio LoRa SX1276, MicroPython), sur sa carte d'extension.

**État :** protocole et outils prêts, mesures pas encore faites.

## En bref

Le Livrable 1 calcule l'autonomie du nœud (combien de jours il tient sur batterie) avec des courants **tirés de fiches techniques** : 24 µA en sommeil, 90 mA éveillé, 230 mA en émission, 8 mA pour le capteur (L1, annexe B, § 3). Il annonce que ces valeurs seront mesurées au livrable 2. C'est cette tâche.

On met un appareil de mesure **en série** entre la batterie et la carte : tout le courant passe par lui. On lit le courant dans chaque état, on reporte les valeurs dans `releves.csv`, et `autonomie.py` recalcule l'autonomie avec le même modèle que le L1. Résultat : un tableau « L1 / mesuré / écart », qui sert à M3 (écart au modèle L1).

| Fichier | Rôle |
|---|---|
| `lopy4/mesure_conso.py` | Programme à mettre sur le LoPy4 : le place dans un état à la fois (éveil, réception, émission, trames, sommeil), en boucle |
| `releves.csv` | Les valeurs à mesurer, avec celles du L1 à côté. On remplit la colonne `valeur_mesuree` |
| `autonomie.py` | Recalcule coûts et autonomies avec les valeurs mesurées ; `--verifier` contrôle qu'il redonne les chiffres du L1 |
| `logger_ina219/logger_ina219.ino` | Partie B (si INA219) : programme de la 2e carte (Arduino ou ESP32) qui enregistre le courant |
| `profil.py` | Partie B : enregistre le courant de l'INA219 et calcule le coût réel d'une mesure et d'une trame |
| `releves/` | Données brutes de la séance (photos, CSV). **Jamais retouchées** après coup |

## 1. Matériel

- [ ] **Le LoPy4** et sa carte d'extension, comme pour l'essai M2 (`emulateur/essai_m2_materiel/`).
- [ ] **Son antenne LoRa, vissée** : ne jamais émettre sans antenne, ça peut abîmer la radio.
- [ ] **Une batterie** (LiPo 3,7 V) ou une alimentation de laboratoire réglée à 3,7 V.
- [ ] **Un multimètre** avec un calibre **µA** (200 µA ou 2 mA) et un calibre **mA** (200 mA ou 10 A), et ses deux cordons.
- [ ] **Un fil de dérivation** (un câble Dupont mâle-mâle) pour court-circuiter le multimètre (voir section 3).
- [ ] Des câbles Dupont, si possible une plaque d'essai (breadboard).
- [ ] Le câble USB et un PC avec l'outil habituel pour copier des fichiers sur le LoPy4 (Pymakr dans VS Code, ou FTP).
- [ ] Partie B seulement : un **module INA219** et une **2e carte** (Arduino ou ESP32) pour le lire, avec l'IDE Arduino et la bibliothèque *Adafruit INA219*.
- [ ] Facultatif : le capteur à ultrasons **JSN-SR04T**, pour mesurer sa consommation.

## 2. À préparer avant la séance (sur le PC, 15 min)

1. Vérifier le modèle :
   ```
   cd mesures\consommation
   python autonomie.py --verifier
   ```
   Il doit afficher `8 réussi(s), 0 échec(s)`.
2. Partie B seulement : `pip install pyserial`, et téléverser `logger_ina219/logger_ina219.ino` sur la 2e carte (moniteur série à 921600 bauds : `INA219 prêt`).
3. Partie B avec trames LoRaWAN : récupérer `secrets.py` (APP_EUI, APP_KEY du LoPy4, **jamais dans Git**), le même que pour l'essai M2. Sans ce fichier, l'état 4 émet en LoRa simple, ce qui suffit pour la Partie A.

## 3. Mettre le programme sur le LoPy4, puis le montage

**Programme :**
1. Brancher le LoPy4 en USB. Avec Pymakr (ou FTP), **renommer** `/flash/main.py` en `/flash/main_avant_m5.py` s'il existe : c'est le programme de l'équipe, on le remet à la fin.
2. Copier `lopy4/mesure_conso.py` sur la carte sous le nom **`/flash/main.py`** (et `secrets.py` pour la Partie B).
3. Redémarrer la carte (bouton RST) avec l'USB branché : la console affiche `ETAT eveil`, puis les états suivants. La LED bleue clignote 1, 2, 3… fois avant chaque état. Cela vérifie le programme sans montage.

**Montage :**
```
   Batterie (+) ──► multimètre (COM ... mA ou µA) ──► entrée batterie (+) de la carte
   Batterie (−) ─────────────────────────────────────► entrée batterie (−) de la carte

   Fil de dérivation : branché aux deux bornes du multimètre = le courant le contourne.
```

- **Câble USB débranché pendant les mesures.** Sinon la carte est alimentée par l'USB et le multimètre ne voit presque rien. Le programme démarre seul à la mise sous tension (`main.py`).
- **Où brancher la batterie :** de préférence directement sur le LoPy4 (broches `Vin` et `GND`), pour ne mesurer que le module. Par le connecteur batterie de la carte d'extension, on mesure aussi son chargeur et sa puce USB : le sommeil sera plus élevé. Noter le choix dans les résultats.
- **Calibre mA** pour les états 1 à 4 (environ 30 à 150 mA). Cordon rouge sur la borne **mA** (ou 10 A), pas sur V.
- **Calibre µA** pour le sommeil (état 5) uniquement, avec le **fil de dérivation** : au réveil, la carte tire d'un coup plus de 50 mA. Sur le calibre µA, le multimètre l'en empêche : la carte redémarre en boucle, ou le fusible du multimètre saute. Donc : fil de dérivation **en place**, la carte s'endort (5 clignotements, puis LED éteinte), on **retire** le fil, on lit, on **remet** le fil avant la fin des 60 s.

## 4. Jour J – Partie A : les courants, au multimètre (45 min)

1. Faire le montage, fil de dérivation en place, multimètre sur le calibre **mA**, USB débranché.
2. Brancher la batterie. La carte attend 5 s, puis enchaîne les états. Avant chaque état, la LED clignote autant de fois que son numéro :

   | Clignotements | État | Durée | Ce qu'on lit | Ligne de `releves.csv` |
   |---|---|---|---|---|
   | 1 | éveil, radio au repos | 20 s | valeur stable en mA | `i_eveil` |
   | 2 | réception radio continue | 20 s | valeur stable en mA | `i_reception` |
   | 3 | émission : 3 trames SF12 à la suite (14 dBm) | environ 4,5 s | valeur la plus stable en mA | `i_emission` |
   | 4 | 3 trames SF7 (LoRaWAN si `secrets.py`) | environ 35 s | rien à noter (sert à la Partie B) | — |
   | 5 | sommeil profond | 60 s | calibre **µA**, sans le fil de dérivation | `i_sommeil` (en mA : 25 µA = 0,025) |

3. Le cycle recommence tout seul après le sommeil. **Faire 3 cycles** et noter les 3 lectures de chaque état ; on garde la moyenne. Les états 3 et 4 ne reviennent qu'environ 3 fois par heure (règle des 1 % de temps d'émission) : c'est normal, les états 1, 2 et 5 continuent.
4. **Photographier** l'écran du multimètre à chaque lecture, ranger les photos dans `releves/AAAA-MM-JJ/`.
5. Capteur (facultatif) : alimenter le JSN-SR04T seul à travers le multimètre (calibre mA) pendant qu'il mesure. Ligne `i_capteur`.
6. **À la fin** : rebrancher l'USB, supprimer `/flash/main.py`, et renommer `/flash/main_avant_m5.py` en `/flash/main.py`.

Fiche à remplir pendant la séance :

| État | Lecture 1 | Lecture 2 | Lecture 3 | Moyenne |
|---|---|---|---|---|
| 1 éveil (mA) | | | | |
| 2 réception (mA) | | | | |
| 3 émission (mA) | | | | |
| 5 sommeil (µA) | | | | |
| capteur (mA) | | | | |

## 5. Jour J – Partie B : le coût réel d'une trame (INA219, 30 min, facultatif)

La Partie A donne les courants, pas **combien de temps** le nœud reste éveillé autour d'une trame : le L1 suppose 2,46 s (préparation, émission, fenêtres de réception RX1 et RX2). L'INA219 mesure le courant environ 1 000 fois par seconde et donne directement la charge d'une trame.

1. Câblage : batterie (+) → INA219 **VIN+** ; INA219 **VIN−** → entrée batterie (+) du LoPy4 ; masses reliées. L'INA219 est lu en I2C par la **2e carte**, branchée au PC en USB.
2. Sur le LoPy4 (USB débranché) : le même programme, avec `secrets.py` pour que l'état 4 envoie de vraies trames LoRaWAN. Ou, pour le vrai cycle du nœud, le programme de l'essai M2 (`emulateur/essai_m2_materiel/firmware/`).
3. Enregistrer au moins 10 trames (port COM de la 2e carte dans le Gestionnaire de périphériques) :
   ```
   python profil.py enregistrer --ina COM6 --sortie releves/AAAA-MM-JJ/profil_SF7.csv
   ```
   Ctrl+C pour arrêter.
4. Analyser :
   ```
   python profil.py analyser releves/AAAA-MM-JJ/profil_SF7.csv --sf 7
   ```
   Il découpe l'enregistrement en réveils et donne la charge moyenne d'une **mesure** et d'une **trame**, en mA·s et en mAh, avec l'écart au L1. Reporter les mA·s dans `charge_mesure` et `charge_trame_sf7` de `releves.csv`.

## 6. Après la séance (20 min)

1. Remplir la colonne `valeur_mesuree` de `releves.csv` (moyenne des lectures, bonne unité).
2. Calculer :
   ```
   python autonomie.py > resultats.md
   ```
   `resultats.md` contient le tableau des paramètres (L1, mesuré, écart), le coût d'une mesure et d'une trame, et l'autonomie de chaque scénario (contrat, naïf, S4 calme, S4 crue) en SF7, SF10 et SF12.
3. Ajouter en haut de `resultats.md` : la date, la carte, où la batterie était branchée, le multimètre, et ce qui n'a pas pu être mesuré.
4. Commit sur une branche : `[mesures] Ajouter les mesures de consommation réelle (M5)`, puis PR.

## Pièges connus

- **Wi-Fi du LoPy4** : il démarre souvent tout seul (point d'accès Pycom) et consomme environ 100 mA. Le programme le coupe, ainsi que le Bluetooth. Si une valeur d'éveil paraît très haute, vérifier dans la console qu'aucune erreur n'a empêché cette coupure.
- **Carte de développement, pas nœud final** : la carte d'extension (chargeur, puce USB, LED) consomme aussi, surtout en sommeil. Le dire dans les résultats.
- **Puissance d'émission** : 14 dBm, la limite légale en Europe. Le L1 supposait 22 dBm (230 mA). Un courant d'émission plus faible est donc attendu : le signaler, sans le compter comme une erreur du L1.
- **État 3** : entre deux trames SF12, la radio s'arrête quelques millisecondes ; le multimètre affiche une moyenne un peu sous le vrai courant d'émission. L'INA219 (Partie B) donne la valeur exacte.
- **Firmware Pycom 1.18** : `time.ticks_diff` y prend ses arguments dans l'ordre inverse ; le programme ne s'en sert pas (voir l'incident du premier essai M2).
- **Autodécharge et capacité de la batterie** : non mesurées ici, on garde les valeurs du L1.
- **Ne jamais émettre sans antenne.**
