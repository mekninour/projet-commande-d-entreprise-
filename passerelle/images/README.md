# Captures de la passerelle

Les images `01`, `02`, `03`, `05` et `06` sont des relevés de commandes obtenus sur le Pi le 15 novembre 2026, remis en page à partir du journal fourni par Amine. Elles montrent une étape réellement observée ; ce ne sont pas des captures de la configuration EU868 proposée dans le nouveau guide. L'image `04` présente la validation des configurations sur PC le 26 novembre, sans démarrer les conteneurs.

Le concentrateur fonctionnait alors en CN470 et aucun paquet radio n'était reçu. Ce journal ne valide donc pas une liaison EU868.

À ajouter lors de la séance avec le Pi :

| Fichier | Capture à obtenir |
|---|---|
| `07_imager.png` | Système choisi, SSH activé, aucun mot de passe visible |
| `08_spi.png` | `ls -l /dev/spidev0.0` sur le Pi |
| `09_eu868.png` | Journaux du forwarder avec la bande EU868, matériel identifié |
| `10_passerelle_en_ligne.png` | Passerelle vue par ChirpStack |
| `11_evenement_up.png` | Première trame réelle dans Events, sans clé affichée |

Les commandes et critères de réussite sont déjà rédigés. La validation radio et la relecture par Nour ou Brahima restent à faire.
