# Essai R5 : coupure de courant du Pi

**Date :** 09/12/2026, 22 h 02 – 22 h 16 (heure de Paris).
**Chaîne :** LoPy4 (EU868, SF7) → passerelle RAK5146 → ChirpStack v4 → Node-RED (S2, décodeur v1.3, S3 SQLite) → moteur d'alerte → tableaux de bord, tout sur le Pi du banc (« opal », 8 conteneurs Docker).
**Question posée :** après une coupure d'alimentation brutale, le Pi repart-il seul, sans perdre les données déjà enregistrées, et la réception reprend-elle ?

## Verdict

**Réussi.** Les 8 services sont repartis seuls, sans aucune commande, environ 40 s après la remise sous tension. La base SQLite est saine et les 343 mesures d'avant l'essai sont identiques ligne à ligne. La base ChirpStack est intacte et le nœud n'a pas eu à refaire son join. La réception a repris dès la première trame émise après le redémarrage.

Trois limites sont relevées plus bas : les trames émises pendant la panne sont perdues et **non signalées** par la plateforme, l'horloge du Pi est fausse au redémarrage, et les dernières écritures de fichiers ordinaires sont perdues.

## Protocole

| Étape | Heure (Paris) | Preuve |
|---|---|---|
| Sauvegarde à chaud, copiée sur le PC : `pce92.db` (API de sauvegarde SQLite, intégrité vérifiée, 343 mesures), `pg_dumpall` de ChirpStack, `flows.json`, `seuils.csv`, `parametres_alerte.json` | 21:58 | hors dépôt (données et clés du réseau) |
| Relevé « avant » : 8 conteneurs en marche, politique `unless-stopped`, Docker activé au démarrage, `quick_check` ok, comptes ChirpStack | 22:00:54 | `journaux/etat_avant1.txt`, `journaux/mesures_avant.csv` |
| Le LoPy4 rejoue l'extrait de la crue 08 en mode naïf (une trame toutes les 8 s, 97 trames), `node_id` 76 | 22:02:27 – 22:15:18 | `journaux/console_lopy4.txt`, `main_r5.py` |
| Sonde depuis le PC toutes les 2 s : ping, SSH, ChirpStack (8080), Node-RED (1880), tableau de bord | pendant tout l'essai | `journaux/sonde_pi.txt` (heures UTC) |
| Dernier relevé avant la coupure : 363 mesures | 22:05:05 | `journaux/etat_avant2_copie_ecran.txt` |
| **Coupure** : alimentation du Pi débranchée à la main | 22:05:26 environ | sonde : plus de ping ni de SSH à 22:05:27 |
| **Remise sous tension** | 22:07:47 environ | heure de démarrage du Pi (`uptime -s`, après resynchronisation) |
| Aucune intervention sur le Pi avant le relevé « après » | 22:08 – 22:09 | `journaux/etat_apres1.txt` |
| Route par défaut parasite via le câble du PC retirée, l'horloge se resynchronise | 22:09:04 | `journaux/reseau_reprise.txt` |
| Relevé final et captures | 22:16 | `journaux/etat_apres2.txt`, `journaux/mesures_apres.csv`, `captures/` |

Le relevé s'obtient avec `etat_pi.sh <étiquette>` sur le Pi, et la sonde avec `sonde_pi.ps1` sur le PC. Le Pi n'a pas la commande `sqlite3` : les contrôles passent par le module `sqlite3` de Python 3, en lecture seule.

## Résultats

| Mesure | Résultat |
|---|---|
| Durée réelle de la coupure | environ 2 min 20 s (22:05:26 → 22:07:47) |
| Reprise de SSH | 22:08:09, soit environ 22 s après la remise sous tension |
| Reprise du ping | 22:08:17 |
| Démarrage des conteneurs | les 8 lancés par Docker de 5 à 12 s après le démarrage du service Docker, sans aucun redémarrage en boucle (compteur `restarts` inchangé) |
| ChirpStack, Node-RED et tableau de bord en HTTP 200 | 22:08:28, soit environ 40 s après la remise sous tension |
| Moteur d'alerte | reparti seul, il traite de nouveau les mesures (journal brut du conteneur) |
| Politique de redémarrage | `unless-stopped` conservée pour les 8 conteneurs |
| Base SQLite | `quick_check` ok avant et après ; 343 lignes d'avant identiques (`comparer.py`) |
| Dernière trame avant la coupure enregistrée | seq 22, reçue 12 s avant la coupure |
| ChirpStack (PostgreSQL) | 1 équipement, 1 passerelle, 1 application, 1 profil, 1 jeu de clés, avant comme après ; pas de nouveau join du nœud |
| Trames émises par le LoPy4 | 97 |
| Trames reçues et enregistrées | 73 |
| Trames perdues | 24 (seq 23 à 46, émises de 22:05:25 à 22:08:29), toutes pendant l'arrêt ou le redémarrage |
| Première trame après la reprise | seq 47, à 22:08:38 ; aucune perte ensuite (47 à 97) |
| Historique et tableaux de bord | anciennes mesures visibles, nouvelles trames affichées (`captures/`) |

Bilan : `python comparer.py journaux/console_lopy4.txt journaux/mesures_avant.csv journaux/mesures_apres.csv`.

## Limites et constats

1. **Les trames émises pendant la panne sont perdues.** C'est attendu : la passerelle est éteinte, et le nœud ne garde pas ses mesures en mémoire. Leur récupération dépend d'un stockage côté nœud, qui n'est pas testé ici.
2. **Cette perte n'est pas signalée par la plateforme.** La trame seq 47 est enregistrée avec `lost_before = 0`, et aucun événement `trames_perdues` n'est publié. Le tableau de bord technique affiche pour le nœud 76 « 0 perdue(s) » et un taux de réception de 100 % (`captures/r5_apres_technique.png`). S2 garde en mémoire le dernier `seq` de chaque nœud, et cette mémoire est vidée au redémarrage de Node-RED. **Corrigé le 09/12** : au démarrage, S2 relit dans la base le dernier `seq` de chaque nœud (`plateforme/flows/README.md`, vérifié dans `correction_seq/`).
3. **L'horloge du Pi est fausse au redémarrage.** Le Pi n'a pas d'horloge sur pile. Il est reparti avec environ 4 minutes de retard, en reprenant la dernière heure enregistrée sur la carte SD. Les seq 47 à 50 ont été datées de 21:04 UTC au lieu de 21:08 ; dans la base, la ligne 366 est donc datée **avant** la ligne 365. Internet était aussi bloqué au redémarrage, parce que la route par défaut via le câble du PC (métrique 100) était revenue avant celle du Wi-Fi. Une fois cette route retirée, l'heure s'est corrigée aussitôt. Sans Internet, l'écart grandirait avec la durée de la panne. Pistes : module RTC, heure GPS de la passerelle, ou horodatage par le serveur de réseau.
4. **Les dernières écritures de fichiers ordinaires sont perdues.** Les fichiers du relevé écrits 20 s avant la coupure sont vides après le redémarrage. Le journal Docker du moteur d'alerte contient des octets nuls, et `docker logs moteur-alerte` s'arrête dessus (« invalid character '\x00' »). La base SQLite n'est pas touchée, car elle force l'écriture sur la carte à chaque transaction. Le journal système n'est pas conservé entre deux démarrages : la cause d'un arrêt n'est donc visible nulle part sur le Pi.
5. **Le moteur n'a pas de seuil pour le nœud 76.** Il répond « Capteur 76 introuvable dans seuils.csv », et le tableau de bord utilise le seuil de secours (300 mm). Cela ne change rien à la question posée. L'essai ne vérifie donc pas qu'une alerte du moteur reste correcte juste après le redémarrage.
6. **Une seule coupure, d'environ 2 minutes, a été faite.** Elle ne garantit pas qu'une coupure tombant pendant une écriture dans la base serait toujours sans dommage. La carte SD n'a pas été testée sur de nombreuses coupures. Pendant l'essai, une antenne a été légèrement déplacée, sans effet visible sur la réception.

## Fichiers

| Fichier | Rôle |
|---|---|
| `main_r5.py` | programme du LoPy4 (un passage, crue 08, mode naïf, `node_id` 76) |
| `etat_pi.sh` | relevé de l'état du Pi : conteneurs, horloge, base SQLite, comptes ChirpStack |
| `sonde_pi.ps1` | sonde de disponibilité lancée depuis le PC |
| `comparer.py` | bilan : lignes d'avant conservées, trames émises, reçues et perdues, ordre des dates |
| `journaux/console_lopy4.txt` | console du LoPy4 horodatée (heure de Paris) |
| `journaux/sonde_pi.txt` | changements d'état vus depuis le PC (UTC) |
| `journaux/etat_avant1.txt`, `etat_avant2_copie_ecran.txt`, `etat_apres1.txt`, `etat_apres2.txt` | relevés du Pi (`etat_apres1` a été pris avec l'horloge fausse) |
| `journaux/mesures_avant.csv`, `mesures_apres.csv` | export complet de la table `mesures` |
| `journaux/mqtt_r5_avant.log`, `mqtt_r5_apres.log` | messages ChirpStack, S2 et moteur sur le broker du Pi (UTC) |
| `journaux/nodered_apres.txt`, `moteur_apres.txt` | journaux des conteneurs après le redémarrage |
| `journaux/reseau_reprise.txt` | retrait de la route parasite et resynchronisation de l'horloge |
| `captures/r5_apres_technique.png` | vue technique après la reprise : nœud 76 avec « 0 perdue(s) » |
| `captures/r5_apres_historique.png` | page Historique après la reprise : les anciennes mesures restent consultables |
