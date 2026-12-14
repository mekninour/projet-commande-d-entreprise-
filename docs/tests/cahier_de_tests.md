# Cahier de tests et de validation – Projet 92

**Version du 13/12/2026**, pour la recette du 17/12/2026. Chaîne de données LoRaWAN pour la surveillance des crues (OPALimpact).

Ce cahier rassemble **tous les tests du projet, réussis et échoués**, avec leur preuve et, pour chaque échec ou limite, une piste de résolution pour la reprise. Il distingue :

1. les tests **sans matériel**, automatisés et rejouables par n'importe qui sur un PC (§2) ;
2. les essais **sur le vrai matériel** déjà faits (§3) ;
3. les tests **sur matériel qui restent à faire** (§4).

## 1. Bilan

| | Réussis | Échoués | Pas faits |
|---|---|---|---|
| Tests sans matériel (17 suites, environ 30 800 vérifications) | toutes (après les corrections A1 et A7 du 13/12) | 0 (avant correction : TI5 2 cas sur 44, TI6 10 cas sur 22) | 0 |
| Chaîne complète sur PC (15 contrôles) | 15 | 0 | 0 |
| Essais sur matériel | 5 | 0 | voir §4 |

**Contrat v1.5 (13/12, soir)** : la chaîne est alignée sur la v1.4 de Brest (batterie, bits d'état, trames groupées) ; le rattrapage passe au bit `0x40`. Toutes les suites repassent, et les alertes des 11 crues (TI5) sont identiques à celles d'avant l'alignement. Chaîne complète sur PC : 14/14.

**À retenir** : la chaîne fonctionne de bout en bout ; le gain est mesuré et reproductible. Les tests du 13/12 ont révélé trois défauts. Deux sont corrigés et vérifiés sur PC le jour même : des mesures rattrapées après une coupure radio prises pour des mesures actuelles (A7), et une fausse alerte du moteur sur deux valeurs aberrantes consécutives (A1). Le troisième, une alerte critique envoyée à OPAL sur un pic isolé (A2), est devenu réglable, mais le comportement par défaut ne change pas. La correction A7 reste à valider sur la carte (§4, M4).

## 2. Tests sans matériel

### 2.1 Les relancer

Depuis la racine du dépôt (Linux ou macOS ; sous Windows, WSL) :

```bash
sh tests/sans_materiel/lancer_tests.sh            # ~1 min
sh tests/sans_materiel/lancer_tests.sh --chaine   # + chaîne complète sur PC, ~3 min
```

Prérequis : compilateur C/C++ et `make`, Node.js, Python 3. Pour `--chaine` : Mosquitto, `paho-mqtt<2`, `sqlite3` (Node-RED s'installe tout seul). Pour TU8 : PostgreSQL (`initdb`, `pg_ctl`), sans être root. Résumé dans `tests/sans_materiel/resultats/resume.txt`.

### 2.2 Tests unitaires (existants dans le dépôt)

| N° | Test | Objectif | Résultat | Preuve |
|---|---|---|---|---|
| TU1 | Encodeur C (`make -C emulateur test`) | la trame de référence du contrat est produite à l'octet près | ✅ réussi | `00 03 01 36 82 00 9D 01 05 00 00 00` identique au contrat |
| TU2 | Décodeur ChirpStack (`trame/decodeur/test_codec.js`) | décodage v1.5 (batterie 10 mV, bits de Brest, trame groupée, trames de test de la v1.4), valeurs spéciales, rejets | ✅ 23/23 | journal `TU2.txt` |
| TU3 | Node-RED S2 (`plateforme/flows/test_s2.js`) | contrôle des seq : pertes, doublons, trames en retard, redémarrages, uplinks ChirpStack ; trames groupées du mode éco (saut de 4, 4 relevés datés) | ✅ 53/53 | journal `TU3.txt` |
| TU4 | Injecteur (`plateforme/injecteur/test_injecteur.py`) | les 10 scénarios de test génèrent les bonnes trames | ✅ 24/24 | journal `TU4.txt` |
| TU5 | Réglages du moteur d'alerte (`test_parametres.py`) | tous les réglages AL4 se lisent du JSON ou de `seuils.csv`, sans redémarrage | ✅ réussi | journal `TU5.txt` |
| TU6 | Capteurs muets (`test_capteurs_muets.py`) | échéance 2 × next_min + 5 min (× 4 en mode éco, v1.5), objet « muet » publié une fois, retour du capteur | ✅ réussi (voir A3) | journal `TU6.txt` |
| TU7 | Relais OPAL (`test_relais_opal.py`) | format G2, transitions TRIGGERED / ACTIVE / RESOLVED, file d'attente | ✅ 12/12 | journal `TU7.txt` |
| TU8 | Sauvegarde et restauration (`passerelle/resilience/sauvegarde/tests`) | sauvegarde SQLite + PostgreSQL, 7 copies, refus d'une copie modifiée, restauration | ✅ 8/8 (sur PC) | journal `TU8.txt` |
| TU9 | Modèle d'autonomie (`autonomie.py --verifier`) | le modèle redonne les chiffres du L1 | ✅ 8/8 | journal `TU9.txt` |
| TU10 | Programme R6 du LoPy4 avec une radio simulée (`test_main_r6_simule.py`) | seuil reçu par message descendant appliqué à la trame suivante, message invalide ignoré | ✅ | journal `TU10.txt` |
| TU11 | Programme R4 du LoPy4 avec une radio simulée (`test_main_r4_simule.py`) | 10 trames perdues pendant la coupure, toutes renvoyées dans l'ordre avec leur seq d'origine et le bit 0x20, une par cycle | ✅ 7/7 | journal `TU11.txt` |

### 2.3 Tests d'intégration ajoutés le 13/12 (`tests/sans_materiel/`)

| N° | Test | Objectif | Résultat | Preuve |
|---|---|---|---|---|
| TI1 | Reproductibilité de la campagne M2 (`analyse_gain.py --verifier`) | le banc actuel redonne exactement les 88 lignes archivées (11 crues × 4 modes × 2 réglages) | ✅ 88/88 identiques | `mesures/analyse/` |
| TI2 | Parité LoPy4 / PC (`test_parite_lopy4.py`) | le code de la carte (`modes_m2.py`, MicroPython) donne les mêmes trames, retards et mesures que le banc C++ | ✅ 88/88 | journal `TI2.txt` |
| TI3 | Aller-retour encodeur → décodeur (`test_trames_banc_decodeur.js`) | toutes les trames du banc sur les 11 crues sont relues sans erreur : niveau, seq, bit d'alerte, next_min | ✅ 30 404 trames, 44/44 | journal `TI3.txt` |
| TI4 | R3, tampon du nœud seul (`test_r3_coupure_radio.py`) | coupure radio de 5 h 30 au moment de la crue : le nœud garde ses mesures et les renvoie toutes | ✅ 22/22 côté nœud (fixe : 11 sur 11 ; S4 : 22 sur 22) ; aucune écrasée. **Ne dit rien de la réception** : voir TI6 | journal `TI4.txt` |
| TI5 | Moteur d'alerte sur les 11 crues (`test_alertes_11_crues.py`) | chaque crue déclenche l'alerte du moteur dans les 4 modes, sans retard supérieur à une période d'émission, sans clignotement ; aucune alerte au calme ni sur le capteur défaillant | ✅ **44/44** après correction A1 (13/12). Avant : ❌ 42/44, 2 fausses alertes sur la crue 11 (modes naïf et S4 réglé) | `resultats/alertes_11_crues.csv` ; anomalie A1 |

| TI6 | R3 de bout en bout : tampon du nœud puis S2 (`test_r4_noeud_s2.js`) | les mesures rattrapées arrivent toutes, et aucune n'est prise pour une mesure actuelle (critère de l'essai R4 du 07/12) | ✅ **22/22** après correction A7 (13/12, bit `rattrapage` levé par le nœud). Avant : ❌ 12/22 : dans 10 cas, 1 à 3 anciennes mesures sont prises pour des mesures actuelles (8 crues en fixe, crues 07 et 11 en S4). Avec le bit `rattrapage` simulé sur les trames renvoyées : **22/22** | journal `TI6.txt` ; anomalie A7 |

Détail TI5 (retard de la 1re alerte du moteur par rapport au franchissement du seuil ; négatif = alerte anticipée) :

| Mode | 9 crues | Calme (07) | Capteur défaillant (11) |
|---|---|---|---|
| Naïf | −25 à 0 min | aucune alerte ✅ | **2 fausses alertes** ❌ |
| Fixe 30 min | −10 à +10 min | aucune alerte ✅ | aucune alerte ✅ |
| S4 (L1) | −15 à 0 min | aucune alerte ✅ | aucune alerte ✅ |
| S4 réglé | −5 à +30 min | aucune alerte ✅ | **2 fausses alertes** ❌ |

### 2.4 Chaîne complète sur PC (`tests/sans_materiel/chaine_pc/`)

Injecteur → Mosquitto → Node-RED avec **le flux du Pi** (`tout-opal.json` : S2, S3, tableaux de bord) → moteur d'alerte → relais OPAL → faux serveur OPAL. Seule la radio est remplacée (l'injecteur publie les trames, aussi au format ChirpStack). Lancé le 13/12 : **15/15**.

| N° | Contrôle | Résultat |
|---|---|---|
| C1 | Niveau normal : aucune alerte | ✅ |
| C2 | Montée lente : une alerte « seuil », puis retour à la normale | ✅ |
| C3 | Montée rapide : alerte anticipée avant le seuil | ✅ (6,9 min avant) |
| C4 | Pic isolé de 500 mm : une alerte isolée, comportement documenté de l'injecteur | ✅ conforme, mais voir anomalie A2 |
| C5 | Trames perdues : 3 événements `trames_perdues` | ✅ |
| C6 | Doublon en retard écarté | ✅ |
| C7 | Mesure invalide transmise, aucune alerte | ✅ |
| C8 | Retransmission différée (format ChirpStack) : 3 perdues, 1 doublon, 3 trames en retard | ✅ |
| C9-C10 | Stockage S3 : toutes les mesures et tous les événements en base | ✅ 100 mesures, 9 événements |
| C11-C12 | Export OPAL : TRIGGERED puis RESOLVED (montée), alerte anticipée transmise | ✅ |
| C13 | Export OPAL : rien pour les capteurs sans alerte | ✅ |
| C14 | Identifiants d'alerte uniques | ✅ |
| C15 | Serveur OPAL coupé pendant une alerte : alertes gardées puis renvoyées | ✅ 5 gardées, 5 renvoyées, file vide |

Non couvert par la chaîne sur PC : le capteur muet (l'échéance se compte en temps réel, 65 min ; couvert par TU6 et observé sur le Pi pendant l'essai M2) et les tableaux de bord à l'écran (servis en HTTP 200, non inspectés).

### 2.5 Analyse du gain

Voir [`mesures/analyse/README.md`](../../mesures/analyse/README.md) : 11 crues, 4 stratégies, retard d'alerte, autonomie estimée, recommandation.

## 3. Essais sur le vrai matériel (déjà faits)

| N° | Essai | Date | Objectif | Résultat | Preuve |
|---|---|---|---|---|---|
| TM1 | Bout en bout (LoPy4 → RAK5146 → ChirpStack → Node-RED → alerte) | 03/12 | une mesure traverse toute la vraie chaîne et produit l'alerte | ✅ testé (présentation du 03/12) | **compte rendu T1 à T7 absent du dépôt** : voir §4, M1 |
| TM2 | M2 sur LoPy4 : 4 modes, crues 04 et 08 | 09/12 | le matériel émet ce que le PC a calculé | ✅ mêmes nombres de trames que le PC dans les 8 passages ; 1 trame perdue sur 293, signalée ; alerte à 0 min (S4), 20 min (fixe) | `emulateur/essai_m2_materiel/README.md` |
| TM3 | R2 coupure d'Internet (continuité locale) | 09/12 | réception, stockage, alerte et affichage continuent sans Internet | ✅ 22 min de coupure, aucune donnée perdue côté Pi, alerte à 0 min | `passerelle/resilience/essai_R2_coupure_internet/README.md` |
| TM4 | R2 rattrapage vers OPAL (serveur de test) | 09/12 | les alertes produites sans destination partent au retour de la connexion | ✅ 57 alertes sur 57, dans l'ordre, sans doublon, en 3,5 s | `.../essai_R2_coupure_internet/rattrapage/README.md` |
| TM5 | R5 coupure de courant du Pi | 09/12 | la plateforme redémarre seule, sans perte de données | ✅ 8 services repartis seuls en ~40 s ; 343 mesures intactes ; pas de nouveau join | `passerelle/resilience/essai_R5_coupure_courant/README.md` |

Limites relevées pendant ces essais (déjà documentées dans le dépôt) : alertes « montée rapide » trop précoces quand les trames sont accélérées (×37,5) ; heure du Pi fausse au redémarrage sans Internet (pas d'horloge sur pile) ; pertes pendant la panne non signalées (corrigé depuis, `correction_seq/`, vérifié par TU3).

## 4. Tests sur matériel restant à faire

Par ordre de priorité pour la recette.

| N° | Test | Matériel | Objectif / critère | Durée estimée | Statut |
|---|---|---|---|---|---|
| M1 | Rédiger les résultats du bout en bout T1 à T7 du 03/12 (trame du contrat, extrait S4, continuité des seq, délai, mesure invalide, réglage à chaud, RSSI/SNR) | aucun si les notes existent ; sinon LoPy4 + Pi | un résultat réussi/échoué par cas, captures | 1 h (rédaction) | **compte rendu absent** |
| M2 | Répétition de la démonstration de recette, avec plan B (chaîne sur PC, §2.4) | LoPy4 + Pi + PC | la démo passe deux fois de suite dans le temps imparti | 1 h | à faire avant le 17/12 |
| M3 | R6 : changer le seuil du capteur à distance (message descendant v1.3) | LoPy4 + Pi + ChirpStack | le nœud applique le nouveau seuil à la trame suivante, le confirme | 1 h | programme prêt et testé sur PC (`emulateur/r6_seuil_distance/`, TU10) |
| M4 | R4 : coupure radio sur la carte (tampon R3 sur le LoPy4) | LoPy4 + Pi | mesures gardées puis renvoyées avec le bit `rattrapage`, reçues comme « trame en retard » | 1 h 30 | A7 corrigé (TI6 22/22) ; programme LoPy4 prêt et testé sur PC avec une radio simulée (`emulateur/essai_r4/lopy4/`, TU11) |
| M5 | Consommation réelle du LoPy4 (multimètre, `mesures/consommation/`) | LoPy4 + batterie + multimètre | courants des 5 états relevés, autonomies recalculées | 1 h 30 | **pas fait** (protocole prêt) |
| M6 | Mémoire du Pi en charge (`free -h`) | Pi | confirme la recommandation Pi 4 2 Go | 10 min | chiffre absent des documents |
| M7 | Alerte « montée rapide » en temps réel (sans accélération) | LoPy4 + Pi | la vitesse calculée par le moteur est juste ; pas d'alerte précoce | 2 h minimum (extrait de crue) | pas fait |
| M8 | Sauvegarde et restauration sur le vrai Pi | Pi + clé USB | restauration complète, chaîne fonctionnelle après | 1 h | testé sur PC seulement (TU8) |
| M9 | Portée radio avec l'antenne et le récepteur actuels | LoPy4 + Pi | distance maximale de réception, RSSI/SNR | 1 h | non mesurée (courte portée connue) |
| M10 | Raccordement du capteur de Brest | capteur de Brest + Pi | trames du capteur réel décodées et alertes | — | dépend de Brest |
| M11 | Export vers le vrai serveur OPAL | Pi + accès OPAL | mêmes résultats que TM4 avec l'adresse réelle | 30 min | adresse et identifiants d'OPAL non fournis |

## 5. Anomalies et pistes de résolution

| N° | Anomalie | Gravité | Constat | Piste |
|---|---|---|---|---|
| A1 | **Fausse alerte du moteur sur deux valeurs aberrantes consécutives** | moyenne | Crue 11 : 4 470 puis 2 328 mm au milieu de valeurs à 18 cm ; la persistance de 2 mesures est atteinte et l'alerte part (modes naïf et S4 réglé). Le filtre « saut > 1,5 m » du moteur n'agit que sur la vitesse, pas sur la persistance. | Dans `est_alerte`, ne pas compter pour la persistance une mesure qui fait un saut > `saut_max_mm` par rapport à la dernière mesure acceptée (comme le fait S4 côté nœud). Rejouer TI5 ensuite. **Corrigé le 13/12** (branche `corrections/recette`) : la mesure est mise de côté si elle s'écarte de plus de `saut_max_mm` de la dernière mesure crédible ; TI5 passe (44/44), tests ajoutés dans `test_parametres.py` §7. |
| A2 | **Alerte critique envoyée à OPAL sur un pic isolé** | moyenne | Pic de 500 mm sur une trame (scénario `pic`) : alerte « montée rapide » (936 mm/h) transmise à OPAL en TRIGGERED / CRITICAL, puis RESOLVED 30 min après. Le saut (470 mm) est sous le filtre de 1,5 m. | Exiger 2 mesures pour la montée rapide aussi, ou un filtre de saut relatif au rythme d'envoi. À discuter avec OPALimpact : une fausse alerte coûte-t-elle plus qu'un retard de 30 min ? **Rendu réglable le 13/12** : `montee_rapide_confirmations` (1 par défaut = comportement actuel ; 2 = pic isolé ignoré, une période de retard en plus sur une vraie montée rapide). Choix à valider avec OPALimpact ; tests dans `test_parametres.py` §8. |
| A3 | `test_capteurs_muets.py` échoue s'il est lancé depuis `plateforme/config/` | faible (test seulement) | Il lit alors le vrai `seuils.csv` au lieu de son fichier temporaire. Passe depuis la racine, comme indiqué dans son en-tête. | Passer les chemins de façon absolue dans le test. |
| A4 | `test_AL7.py` ne tourne que sous Windows | faible | Il lance l'injecteur avec `py` et demande Node-RED et Mosquitto déjà lancés ; son rapport date du 02/12. | Remplacé par la chaîne sur PC (§2.4), qui lance tout et vérifie automatiquement. |
| A5 | Crue 11 décrite comme une crue | faible (documentation) | C'est un capteur défaillant (pics isolés), pas une crue ; le « retard de 1 095 min » du fixe dans `m2_11_defaut.csv` est une fausse alerte. | Corriger `donnees/README.md` et le rapport. |
| A6 | S4 envoie 25 % de trames de plus que le fixe en crue | — (choix de conception) | Cadence de 15 min en vigilance et en alerte, pendant des jours de décrue lente. | Variante « 30 min en crue » : −25 % contre le fixe, sans retard (voir l'analyse du gain, §3). |
| A7 | **R3 : des mesures rattrapées sont prises pour des mesures actuelles** | **haute** (fausse courbe, alerte possible sur une ancienne mesure) | Après la coupure, le nœud renvoie ses mesures **sans lever le bit `rattrapage` (0x20)** du contrat v1.3. S2 ne peut alors les reconnaître que si elles arrivent après une trame actuelle ; sinon il les prend pour des mesures actuelles (TI6 : 10 cas sur 22 ; déjà vu à l'essai R4 sur PC du 07/12, `emulateur/essai_r4`, 3 sur 6 en S4). S2 sait déjà traiter ce bit. | Lever le bit 0x20 sur chaque trame renvoyée depuis le tampon (`banc_r3`, `rattrapage_r3.cpp`, firmware de la carte). Simulé dans TI6 avec `--bit-rattrapage` : 22/22. **Corrigé le 13/12** : `R3_STATUS_RATTRAPAGE` (0x20) levé dans `banc_r3` et dans le firmware d'essai R4 ; TI6 passe sans option (22/22). Reste à vérifier sur la carte (M4). |
