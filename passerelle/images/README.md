# Captures de la passerelle

État signalé par l'équipe le 9 décembre 2026 : la chaîne fonctionne de bout en bout à **très courte distance**. L'antenne disponible est une CN470 (470–510 MHz), inadaptée au 868 MHz ; la portée n'est pas validée. Les premiers journaux du 15 novembre ne décrivent donc pas l'état actuel de la réception.

## Preuves réelles à recueillir sur le Pi

Aucune des captures réelles suivantes n'a été transmise avec la liste de corrections. Les noms ci-dessous sont réservés aux futures captures ; les fichiers ne sont pas encore présents.

| Fichier prévu | Contenu attendu | État |
|---|---|---|
| `07_imager.png` | Raspberry Pi Imager : système choisi et SSH activé, aucun mot de passe visible | À recueillir |
| `08_spi.png` | Terminal du Pi : `ls -l /dev/spidev0.0 /dev/gpiochip0` | À recueillir |
| `09_radio.png` | Journaux réels du concentrateur : modèle, bande, démarrage et paquets reçus | À recueillir |
| `10_passerelle_en_ligne.png` | ChirpStack : passerelle en ligne, sans clé visible | À recueillir |
| `11_evenement_up.png` | Événement `up` réellement reçu et, si possible, la mesure correspondante dans le tableau de bord | À recueillir |

Demander ces captures à la personne qui dispose du matériel. Conserver la date, la bande, les références radio et la distance de l'essai. Masquer les clés et mots de passe avant de les ajouter. Insérer ensuite chaque capture à l'étape correspondante du guide et actualiser cette table. Une réception à très courte distance ne constitue pas un essai de portée.

## Anciens relevés

Les images `01`, `02`, `03`, `05` et `06` sont des extraits de journaux du 15 novembre remis en page, **pas des captures d'écran**. L'image `04` est un relevé de vérification statique sur PC du 26 novembre. Elles sont conservées comme archives, mais retirées de l'illustration du guide actuel. En particulier, `06_absence_trames.png` ne doit pas servir à décrire la situation actuelle.

## Relecture du guide

Faire relire la version corrigée par un autre membre de l'équipe avant fusion de la PR. Reporter ci-dessous le nom, la date et les remarques, puis les intégrer. Aucune relecture humaine n'est encore consignée.

- Relecteur : à renseigner.
- Date : à renseigner.
- Remarques et corrections intégrées : à renseigner.
