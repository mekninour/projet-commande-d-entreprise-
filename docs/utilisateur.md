# Manuel utilisateur du tableau de bord

**Projet 92 : surveillance des crues · OPALimpact** · Version 0.9 du 13/12/2026, rédigée à partir du code (`plateforme/dashboards/`, branche `recette/preparation` au 13/12). **Captures d'écran à ajouter** aux emplacements `[CAPTURE]`.

## 1. Ouvrir le tableau de bord

Sur un ordinateur ou un téléphone connecté au même réseau que la passerelle, ouvrir :

`http://<adresse de la passerelle>:1880/dashboard`

Le menu ☰, en haut à gauche, passe d'une page à l'autre. Il y a trois pages.

| Page | Adresse | Pour qui |
|---|---|---|
| Vue simple | `/dashboard/simple` | la mairie, sur téléphone |
| Vue technique | `/dashboard/technique` | l'équipe technique |
| Historique | `/dashboard/historique` | tous |

Le tableau de bord fonctionne **sans Internet** : il est servi par la passerelle elle-même.

## 2. Vue simple : « faut-il agir ? »

`[CAPTURE : vue simple avec un capteur en alerte et un capteur normal]`

Une carte par capteur, **la plus urgente en haut**.

| Sur la carte | Sens |
|---|---|
| **NORMAL** (vert) | niveau sous le seuil, rien à faire |
| **ALERTE** (rouge) | seuil dépassé ou montée rapide : suivre la consigne indiquée |
| **DONNÉES INDISPONIBLES** (gris) | le capteur n'envoie plus, ou sa mesure est invalide : on ne peut pas juger, il faut vérifier le capteur. Ce n'est **jamais** « normal » |
| Hauteur | niveau actuel, en cm |
| Tendance | montante, stable ou descendante |
| Seuil | hauteur d'alerte de ce site |
| Cause | « seuil dépassé » ou « montée rapide » |
| Dépassement prévu | affiché si le seuil risque d'être atteint dans moins de 2 h |
| Dernière mesure | heure de la dernière trame, dans le fuseau de l'appareil |

La consigne affichée pour chaque état est un texte **à valider par OPALimpact** Consigne actuelle en alerte : « Prévenir les zones à risque. » Elle se change dans `plateforme/dashboards/dashboard_mvp.json` (constante `ETATS`).

## 3. Vue technique : « que se passe-t-il ? »

`[CAPTURE : vue technique, tuiles + grandes courbes]`

| Zone | Contenu |
|---|---|
| Tuiles | une par capteur, triées par gravité : état, niveau, tendance, mini-courbe avec le seuil, trames perdues, âge de la dernière trame |
| Grandes courbes | niveau (avec le seuil) et batterie du capteur choisi, sur 48 h |
| Tableau des capteurs | dernière trame, prochaine attendue, vitesse en mm/h, temps avant dépassement, seuil du capteur atteint, défaut capteur, batterie faible, mode éco, signal radio, numéro de trame, taux de réception |
| Réception | trames perdues, doublons, rejets, trames reçues en retard ; 10 derniers événements |

**Quel capteur dans les grandes courbes ?** Le plus urgent par défaut. Un clic sur une tuile choisit un autre capteur. Un capteur qui passe en alerte reprend toujours la place, pour qu'une urgence ne passe pas inaperçue.

**Lire les courbes** : une courbe coupée signifie des trames perdues, une mesure invalide ou un capteur muet. Rien n'est inventé entre deux points.

## 4. Historique

`[CAPTURE : page Historique avec une crue]`

1. Choisir un capteur et une période (24 h, 48 h, 7 jours, 30 jours).
2. Lire la courbe, le résumé (mesures reçues, trames perdues, taux de réception, niveau maximal, mesures au-dessus du seuil) et les événements.
3. « Exporter en CSV » télécharge les mesures de la période.

Limite : le seuil tracé est le seuil **actuel**, pas celui en vigueur à l'époque.

## 5. Changer un seuil ou un réglage

Sans toucher au code ni redémarrer : modifier `plateforme/config/seuils.csv` (un capteur) ou `parametres_alerte.json` (tous les capteurs), puis enregistrer. La mesure suivante utilise la nouvelle valeur. Liste des réglages : `plateforme/config/PARAMETRES.md`.

## 6. En cas de problème

| Ce que je vois | Ce que je fais |
|---|---|
| Un capteur en DONNÉES INDISPONIBLES | vérifier le capteur sur place (batterie, antenne) ; la vue technique indique l'heure de la dernière trame |
| Tous les capteurs indisponibles | vérifier que la passerelle est allumée et son antenne branchée |
| Le tableau de bord ne s'ouvre pas | vérifier l'adresse de la passerelle et que l'appareil est sur le même réseau ; débrancher puis rebrancher la passerelle (elle redémarre seule en environ 1 min) |
| « calcul de secours (moteur absent) » dans la vue technique | le moteur d'alerte est arrêté : les vues comparent au seuil de secours de 300 mm. Redémarrer la passerelle |
| Heures fausses après une coupure de courant sans Internet | la passerelle n'a pas d'horloge sur pile ; l'heure se corrige au retour d'Internet |
