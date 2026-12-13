# Essai R2 : coupure d'Internet (continuité locale)

**Date :** 09/12/2026, 21 h 25 – 21 h 47 (heure de Paris).
**Chaîne :** LoPy4 (EU868, SF7) → passerelle RAK5146 → ChirpStack v4 → Node-RED (S2, décodeur v1.3, S3 SQLite) → moteur d'alerte → tableaux de bord, tout sur le Pi du banc.

## Ce que l'essai prouve, et ce qu'il ne prouve pas

- **Prouvé :** sans Internet, la chaîne locale continue. Les trames sont reçues, décodées et enregistrées, le moteur lève l'alerte, et les tableaux de bord restent à jour.
- **Prouvé ensuite (même soir, 23 h 16) :** le **rattrapage** vers l'extérieur, c'est-à-dire l'envoi, au retour d'Internet, des alertes produites pendant la coupure, par le relais OPAL, vers un serveur de test. Voir [`rattrapage/`](rattrapage/README.md).

## Protocole

| Étape | Heure (UTC) | Preuve |
|---|---|---|
| Avant : le Pi a Internet par le partage de connexion du téléphone (Wi-Fi) | 20:23 | `journaux/reseau_avant.txt` : route par `wlan0`, ping 1.1.1.1 OK, Vigicrues HTTP 200 |
| Coupure, depuis le Pi : connexion Wi-Fi désactivée (`nmcli con down`), aucune route par défaut | 20:25:14 | `journaux/reseau_coupe.txt` : « Network is unreachable », HTTP 000 |
| Le LoPy4 rejoue 8 h de la crue 08 en mode S4 v1 (`s4-regle`), accéléré ×37,5, `node_id` 75 | 20:25:29 – 20:38:54 | `journaux/console_lopy4.txt` (heure de Paris) |
| Captures des tableaux de bord, Internet toujours coupé | 20:43 | `captures/` |
| Retour d'Internet (`nmcli con up`) | 20:47:22 | `journaux/reseau_apres.txt` : ping OK, HTTP 200, horloge synchronisée, 8 services en marche |

Le seuil de test (766 mm, celui du banc PC pour cet extrait) a été ajouté dans `seuils.csv` du Pi pour le nœud 75 le temps de l'essai, puis retiré. Le programme du LoPy4 est `main_r2.py` : c'est le programme de l'essai M2 (`emulateur/essai_m2_materiel/`) réduit à un seul passage.

## Résultats

| Mesure | Résultat |
|---|---|
| Trames émises par le LoPy4 | 11 (identique au banc PC pour ce mode et cet extrait) |
| Trames reçues et décodées par S2 | 10 ; la trame n° 2 est perdue à la radio, et S2 publie l'événement `trames_perdues` |
| Trames enregistrées dans SQLite (`mesures`, nœud 75) | 10 sur 10 reçues |
| Alerte du nœud (bit 0) | au franchissement du seuil (t = 370 min simulées), 0 min de retard |
| Alerte du moteur, cause « seuil » | 20:35:32 UTC, à 786 mm, au franchissement, 0 min de retard |
| Tableau de bord technique | tuile « R2-CRUE08-S4V1 » en **ALERTE**, courbe et seuil à jour (`captures/r2_coupure_technique.png`) |
| Services après la coupure | les 8 conteneurs restent en marche, sans redémarrage |

Comme pour l'essai M2, le moteur lève aussi des alertes « montée rapide » trop tôt. Elles viennent de l'accélération ×37,5 : le moteur calcule la vitesse avec l'heure réelle de réception. Elles ne sont pas liées à la coupure.

## Bilan

**Critère de continuité locale : réussi.** Pendant 22 minutes sans Internet, aucune donnée reçue n'a été perdue côté Pi, et l'alerte est arrivée à l'heure. La seule perte (1 trame) vient de la radio et elle a été détectée. Le critère « puis rattrape » n'est pas évalué ici, faute de script d'envoi différé.

Un point à noter pour l'exploitation : pendant la coupure, le téléphone a désactivé son partage de connexion tout seul, faute d'appareil connecté. Il a fallu le réactiver à la main avant de reconnecter le Pi.

## Fichiers

| Fichier | Rôle |
|---|---|
| `main_r2.py` | programme du LoPy4 (un passage, `node_id` 75) |
| `journaux/console_lopy4.txt` | console du LoPy4 horodatée (heure de Paris) |
| `journaux/mqtt_pi.log` | messages S2 et moteur reçus sur le Pi (UTC) |
| `journaux/reseau_avant.txt`, `reseau_coupe.txt`, `reseau_apres.txt` | état du réseau du Pi aux trois moments |
| `captures/r2_coupure_technique.png` | vue technique pendant la coupure |

Tableau des trames et des alertes : `python ../../../emulateur/essai_m2_materiel/analyser.py journaux/console_lopy4.txt journaux/mqtt_pi.log` (script de l'essai M2).
