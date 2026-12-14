# R6 : changer le seuil capteur à distance (message descendant LoRaWAN)

Réalisation de la tâche R6 selon le contrat d'interface v1.3 (section « Trame downlink »). L'étude (principe, travail côté Brest, coût en énergie) est dans [`docs/documentation_r6.md`](../../docs/documentation_r6.md).

```
Node-RED, page « Seuil capteur (R6) »                        LoPy4 (classe A)
  formulaire : capteur, seuil, immédiat                        │
        │ 01 | seuil (2 o) | flags, fPort 10, confirmed        │
        ▼                                                      │
  MQTT application/<app>/device/<devEui>/command/down          │
        ▼                                                      │
  ChirpStack : file d'attente du nœud ── après le prochain uplink, RX1/RX2 ──► lit le port 10,
                                                               │  vérifie 4 octets, enregistre en NVS,
  Node-RED : txack (émis), puis ack (acquitté) ◄── ACK dans l'uplink suivant  applique le seuil (bit 0)
```

## Ce qui a été fait

| Côté | Fichier | Rôle |
|---|---|---|
| Nœud (LoPy4) | [`firmware/config_seuil.py`](firmware/config_seuil.py) | Décodage et vérification du message (port 10, 4 octets, `type_cmd` = 01), seuil appliqué, bit 0, enregistrement en NVS (repli : fichier), lecture sans attente |
| Nœud (LoPy4) | [`firmware/main_r6.py`](firmware/main_r6.py) | Firmware de démonstration : rejoue l'extrait de la crue 08, une mesure par cycle, cadence accélérée quand le seuil est atteint, écoute le descendant après chaque envoi |
| Node-RED | [`../../plateforme/flows/r6_seuil_capteur.json`](../../plateforme/flows/r6_seuil_capteur.json) | Onglet « R6 – Seuil capteur à distance » et page de tableau de bord `/dashboard/seuil-capteur` : saisie, envoi à ChirpStack, suivi de l'accusé |
| Tests | [`test_config_seuil.py`](test_config_seuil.py), [`test_main_r6_simule.py`](test_main_r6_simule.py), [`../../plateforme/flows/test_r6.js`](../../plateforme/flows/test_r6.js) | Encodage et décodage, refus, persistance, bit 0, firmware complet avec une radio simulée, fonctions du flux Node-RED |

Les programmes des essais déjà réalisés (`main_m2.py`, `modes_m2.py`, `main_r2.py`, `main_r5.py`) **n'ont pas été modifiés** : ce sont les traces de ces essais. Pour ajouter R6 à un autre firmware, il suffit de reprendre les trois appels de `main_r6.py` : `SeuilCapteur(...)` au démarrage, `seuil.bit_status(h)` pour l'octet `status`, `lire_descendant(s)` puis `seuil.traiter(port, data)` après chaque envoi. Dans `modes_m2.py`, le seuil capteur correspond au réglage `seuil_alerte_mm`.

## Message descendant (rappel du contrat v1.3)

| Octet | Champ | Valeur |
|---|---|---|
| 0 | `type_cmd` | `01` = seuil capteur (autres valeurs rejetées) |
| 1–2 | `valeur` | seuil en mm, big-endian (0–65534) ; `FFFF` = désactiver |
| 3 | `flags_cmd` | bit 0 = appliquer immédiatement ; bits 1–7 ignorés |

Exemple : 450 mm tout de suite → `01 01 C2 01`. fPort 10, confirmed downlink.

## Choix de l'équipe B (le contrat ne les précise pas)

À faire valider par Brest, comme les autres points ouverts du contrat :

1. **`FFFF` = désactiver** : le seuil capteur n'existe plus, le bit 0 reste à 0 et la cadence reste normale. Ce n'est pas un retour au seuil par défaut du firmware.
2. **Sans le drapeau « immédiat »** : le seuil est enregistré, mais appliqué seulement au prochain redémarrage du nœud.
3. **Bits réservés de `flags_cmd`** : ignorés (pas de rejet), pour rester compatible avec une future version.
4. **Écriture en mémoire** : seulement si la valeur change, pour ménager la flash.
5. **Confirmation** : l'accusé LoRaWAN (événement `ack` de ChirpStack). Le nœud n'envoie pas d'autre réponse. Le bit 0 des trames suivantes permet de vérifier que le nouveau seuil est pris en compte quand la hauteur le dépasse.

## Délais à connaître (classe A)

Le nœud n'écoute que juste après un envoi. Le message part donc **au prochain uplink** du nœud, et l'accusé n'arrive **qu'avec l'uplink suivant**. Compter jusqu'à deux périodes d'émission : 2 × 30 s avec `main_r6.py`, mais jusqu'à 2 h avec une cadence réelle d'une heure.

## Lancer les tests (PC, sans matériel)

```
python3 emulateur/r6_seuil_distance/test_config_seuil.py      # 34 vérifications
python3 emulateur/r6_seuil_distance/test_main_r6_simule.py    # firmware complet, radio simulée
cd plateforme/flows && node test_r6.js                        # flux Node-RED (20 vérifications)
```

Le flux a aussi été chargé dans un Node-RED 4 avec Dashboard 2 et un broker MQTT de test (13/12/2026) : un uplink simulé fait apparaître le capteur, le bouton publie bien `{"devEui":"…","confirmed":true,"fPort":10,"data":"AQHCAQ=="}` sur `command/down`, et des événements `txack` puis `ack` simulés passent la commande à « accusé reçu ». Capture : [`captures/nodered_seuil_capteur.png`](captures/nodered_seuil_capteur.png) (données simulées).

## Installer

**Node-RED (Pi)** : menu ☰ → *Importer* → choisir `plateforme/flows/r6_seuil_capteur.json` → *Importer* → **Deploy**. Le flux réutilise le broker « Mosquitto local » et le tableau de bord « PCE 92 » déjà installés par `tout-opal.json` ; il ajoute un onglet et une page, sans rien modifier d'autre. La page est `http://<IP du Pi>:1880/dashboard/seuil-capteur`. Après un redémarrage de Node-RED, la liste des capteurs se remplit à leur trame suivante.

**LoPy4** : copier dans `/flash` : `main_r6.py` (renommé `main.py`), `config_seuil.py`, `extrait_08.csv` et `secrets.py` (APP_EUI, APP_KEY, jamais dans Git). Le nœud émet sous `node_id` 60.

## Reste à tester sur le vrai matériel

**Fait le 14/12/2026 : les 6 essais sont réussis.** Résultats et preuves : [`essai_materiel/`](essai_materiel/README.md).

Rien de ce qui suit n'a pu être essayé sans la carte et la passerelle :

| # | Essai | Résultat attendu |
|---|---|---|
| 1 | `main_r6.py` sur le LoPy4 | Trames reçues dans ChirpStack et Node-RED (node 60), bit 0 à 0 tant que h < 800 mm |
| 2 | Envoyer 300 mm depuis la page R6 | Dans ChirpStack, événement `txack` après l'uplink suivant ; console LoPy4 : `descendant;port=10;01012c01;seuil;300;immediat` |
| 3 | Uplink suivant | Événement `ack` (acknowledged = true), la page passe à « accusé reçu » ; les trames ont le bit 0 à 1 dès que h ≥ 300 mm, cadence de 12 s |
| 4 | Débrancher puis rebrancher le LoPy4 | Console : `demarrage;seuil_mm=300;enregistre=300` (le seuil a survécu) |
| 5 | Envoyer « désactiver » | Bit 0 toujours à 0, cadence de 30 s |
| 6 | Aucun message pendant 10 min | Le cycle continue sans blocage |

Deux points de la pile Pycom sont à confirmer à l'essai 2 : que `s.recvfrom(64)` en mode non bloquant renvoie bien `(octets, port)` après les fenêtres RX1/RX2, et que l'accusé du confirmed downlink part bien tout seul dans l'uplink suivant. Si le message n'est lu qu'au cycle d'après, ce n'est pas grave : `main_r6.py` relit aussi le descendant juste avant chaque envoi.
