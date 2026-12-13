## 1. Trames émises par scénario (banc PC, SF10)

| Scénario | Rôle | Jours | Naïf | Fixe 30 min | S4 (L1) | S4 réglé | S4 / fixe | S4 réglé / fixe |
|---|---|---|---|---|---|---|---|---|
| scenario_01_V718401501 | crue | 6,0 | 1 729 | 289 | 411 | 214 | +42 % | -26 % |
| scenario_02_V717000901 | crue | 6,0 | 1 729 | 289 | 310 | 183 | +7 % | -37 % |
| scenario_03_Y346400501 | crue | 6,0 | 1 729 | 289 | 426 | 231 | +47 % | -20 % |
| scenario_04_Y344402001 | crue | 6,0 | 1 729 | 289 | 424 | 230 | +47 % | -20 % |
| scenario_05_V546401503 | crue | 6,0 | 1 729 | 289 | 401 | 209 | +39 % | -28 % |
| scenario_06_Y812000101 | crue | 6,0 | 1 729 | 289 | 327 | 201 | +13 % | -30 % |
| scenario_07_Y152401001 | calme | 10,0 | 2 881 | 481 | 241 | 121 | -50 % | -75 % |
| scenario_08_Y460402201 | crue | 6,0 | 1 729 | 289 | 224 | 88 | -22 % | -70 % |
| scenario_09_Y931000101 | crue | 6,0 | 1 729 | 289 | 387 | 140 | +34 % | -52 % |
| scenario_10_K138301001 | crue | 8,4 | 2 413 | 403 | 473 | 233 | +17 % | -42 % |
| scenario_11_V362000101 | défaillant | 7,0 | 1 976 | 330 | 165 | 137 | -50 % | -58 % |

## 2. Cumul par type de situation

| Situation | Mode | Trames | Trames / jour | Mesures / jour | Temps d'antenne (s) | vs naïf | vs fixe 30 min |
|---|---|---|---|---|---|---|---|
| crue (9 scén., 56 j) | Naïf (5 min) | 16 245 | 288,1 | 288,1 | 6 687 | +0 % | +498 % |
| crue (9 scén., 56 j) | Fixe 30 min | 2 715 | 48,2 | 48,2 | 1 118 | -83 % | +0 % |
| crue (9 scén., 56 j) | S4 (L1) | 3 383 | 60,0 | 191,6 | 1 393 | -79 % | +25 % |
| crue (9 scén., 56 j) | S4 réglé | 1 729 | 30,7 | 288,1 | 712 | -89 % | -36 % |
| calme (1 scén., 10 j) | Naïf (5 min) | 2 881 | 288,1 | 288,1 | 1 186 | +0 % | +499 % |
| calme (1 scén., 10 j) | Fixe 30 min | 481 | 48,1 | 48,1 | 198 | -83 % | +0 % |
| calme (1 scén., 10 j) | S4 (L1) | 241 | 24,1 | 96,1 | 99 | -92 % | -50 % |
| calme (1 scén., 10 j) | S4 réglé | 121 | 12,1 | 288,1 | 50 | -96 % | -75 % |
| défaillant (1 scén., 7 j) | Naïf (5 min) | 1 976 | 282,3 | 287,9 | 813 | +0 % | +499 % |
| défaillant (1 scén., 7 j) | Fixe 30 min | 330 | 47,1 | 52,4 | 136 | -83 % | +0 % |
| défaillant (1 scén., 7 j) | S4 (L1) | 165 | 23,6 | 96,0 | 68 | -92 % | -50 % |
| défaillant (1 scén., 7 j) | S4 réglé | 137 | 19,6 | 287,9 | 56 | -93 % | -58 % |
| tous (11 scén., 73 j) | Naïf (5 min) | 21 102 | 287,6 | 288,1 | 8 686 | +0 % | +498 % |
| tous (11 scén., 73 j) | Fixe 30 min | 3 526 | 48,1 | 48,6 | 1 451 | -83 % | +0 % |
| tous (11 scén., 73 j) | S4 (L1) | 3 789 | 51,6 | 169,4 | 1 560 | -82 % | +7 % |
| tous (11 scén., 73 j) | S4 réglé | 1 987 | 27,1 | 288,1 | 818 | -91 % | -44 % |

## 3. Alerte : retard et trames d'alerte

Retard = temps entre le franchissement du seuil (témoin commun, toutes les mesures à 5 min) et la première trame portant le bit d'alerte. « — » : aucune trame d'alerte.

| Scénario | Rôle | Naïf (5 min) retard (min) | Fixe 30 min retard (min) | S4 (L1) retard (min) | S4 réglé retard (min) | Naïf (5 min) trames d'alerte | Fixe 30 min trames d'alerte | S4 (L1) trames d'alerte | S4 réglé trames d'alerte |
|---|---|---|---|---|---|---|---|---|---|
| scenario_01_V718401501 | crue | 0 | 10 | 0 | 0 | 1 041 | 174 | 347 | 183 |
| scenario_02_V717000901 | crue | 0 | 10 | 0 | 0 | 649 | 108 | 217 | 135 |
| scenario_03_Y346400501 | crue | 0 | 0 | 0 | 0 | 1 099 | 184 | 367 | 203 |
| scenario_04_Y344402001 | crue | 0 | 20 | 0 | 0 | 1 103 | 184 | 368 | 202 |
| scenario_05_V546401503 | crue | 0 | 20 | 0 | 0 | 989 | 165 | 330 | 177 |
| scenario_06_Y812000101 | crue | 0 | 0 | 0 | 0 | 721 | 121 | 241 | 157 |
| scenario_07_Y152401001 | calme | — | — | — | — | 0 | 0 | 0 | 0 |
| scenario_08_Y460402201 | crue | 0 | 5 | 0 | 0 | 105 | 18 | 35 | 18 |
| scenario_09_Y931000101 | crue | 0 | 25 | 0 | 0 | 477 | 79 | 159 | 84 |
| scenario_10_K138301001 | crue | 0 | 25 | 0 | 0 | 1 050 | 175 | 350 | 175 |
| scenario_11_V362000101 | défaillant | 0 | 1 095 | — | 0 | 36 | 6 | 0 | 36 |

## 4. Autonomie estimée (modèle du L1, courants des fiches techniques)

Rythmes moyens observés sur le banc, appliqués au modèle `mesures/consommation/autonomie.py` (batterie, courants et durées du L1 ; aucune mesure réelle de consommation à ce jour).

| Situation | Mode | Mesures / jour | Trames / jour | Autonomie SF10 (j) | Autonomie SF12 (j) |
|---|---|---|---|---|---|
| crue | Naïf (5 min) | 288 | 288 | 132 | 86 |
| crue | Fixe 30 min | 48 | 48 | 399 | 313 |
| crue | S4 (L1) | 192 | 60 | 319 | 251 |
| crue | S4 réglé | 288 | 31 | 349 | 302 |
| calme | Naïf (5 min) | 288 | 288 | 132 | 86 |
| calme | Fixe 30 min | 48 | 48 | 399 | 313 |
| calme | S4 (L1) | 96 | 24 | 454 | 392 |
| calme | S4 réglé | 288 | 12 | 395 | 370 |

**Année type** (hypothèse : N jours de crue par an au rythme des 9 crues, le reste au rythme du scénario calme 07) :

| Jours de crue par an | SF | Naïf (5 min) | Fixe 30 min | S4 (L1) | S4 réglé |
|---|---|---|---|---|---|
| 10 | SF10 | 132 | 399 | 448 | 394 |
| 10 | SF12 | 86 | 313 | 386 | 368 |
| 30 | SF10 | 132 | 399 | 438 | 391 |
| 30 | SF12 | 86 | 313 | 375 | 363 |
| 60 | SF10 | 132 | 399 | 424 | 387 |
| 60 | SF12 | 86 | 313 | 359 | 357 |

Repères du L1 (annexe B) : S4 « jour calme » 96 mesures et 26 trames / jour ; S4 « jour de crue » 160 mesures et 52 trames / jour ; contrat 48 / 48 ; naïf 288 / 288.

## 5. Variante étudiée : S4 (L1) avec 1 trame / 30 min en vigilance et en alerte

Simulation avec le portage Python des modes (`emulateur/essai_m2_materiel/firmware/modes_m2.py`, identique au banc PC sur les 88 lignes), en changeant un seul réglage : `l1_trame_crue_s` = 1 800 s au lieu de 900 s. L'alerte reste immédiate. **Variante non implémentée dans le firmware.**

| Situation | Trames / jour | Mesures / jour | vs fixe 30 min | Retard d'alerte max | Autonomie SF10 / SF12 (j) |
|---|---|---|---|---|---|
| crue | 36,1 | 191 | -25 % | 0 min | 371 / 312 |
| calme | 24,1 | 96 | -50 % | — | 454 / 393 |
| défaillant | 23,6 | 96 | -50 % | — | 456 / 395 |
