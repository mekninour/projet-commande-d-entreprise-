# Vidéo de démonstration : scénario de tournage (2 à 3 min)

**Projet 92 · OPALimpact** · Sert aussi de **plan B** si la radio ou la passerelle lâche pendant la recette.

> Version du 13/12/2026. À tourner sur le vrai matériel, avant la répétition générale. Rien n'est encore filmé.

## 1. Ce que la vidéo doit montrer

Une crue réelle rejouée par le capteur émulé, reçue par radio, jusqu'à l'alerte sur le tableau de bord, puis la résistance aux pannes.

## 2. Plan de tournage

| # | Durée | Image | Texte à l'écran ou voix off |
|---|---|---|---|
| 1 | 10 s | titre | « Chaîne de données et résilience pour la surveillance des crues · OPALimpact · IMT Atlantique » |
| 2 | 15 s | le matériel posé sur la table : carte capteur, passerelle Pi + RAK5146 + antenne | « Un capteur émulé rejoue une vraie crue. La passerelle reçoit ses messages radio. » |
| 3 | 15 s | schéma de la chaîne (capteur → radio 868 MHz → passerelle → serveur → alerte) | « Tout tourne sur la passerelle, même sans Internet. » |
| 4 | 30 s | écran partagé : console du capteur (trames émises) et vue technique (courbe qui monte) | « Au calme, le capteur envoie peu de messages. Quand l'eau monte, il accélère. » |
| 5 | 20 s | tuile qui passe en **ALERTE** au franchissement du seuil | « L'alerte part dès le franchissement du seuil, sans retard. » |
| 6 | 20 s | fichier `parametres_alerte.json` modifié, puis effet visible à la mesure suivante | « Tous les réglages se changent sans toucher au code ni redémarrer. » |
| 7 | 25 s | Wi-Fi du Pi coupé ; la tuile et la courbe continuent de se mettre à jour | « Internet coupé : réception, stockage, alerte et affichage continuent. Les alertes partent vers OPAL au retour de la connexion. » |
| 8 | 15 s | capteur arrêté ; « capteur muet » affiché, puis son retour | « Un capteur silencieux est signalé. » |
| 9 | 15 s | tableau des résultats (messages en moins, retard d'alerte) | chiffres finaux de l'analyse du gain `[À COMPLÉTER]` |
| 10 | 10 s | fin | « Code et documentation : [lien GitHub] » `[À COMPLÉTER]` |

## 3. À préparer

| Élément | État |
|---|---|
| Carte capteur utilisée (LoPy4 ou ESP32 Heltec) | `[À DÉCIDER]` |
| Extrait de crue et seuil de test (ex. crue 08, seuil 766 mm, comme l'essai M2 du 09/12) | à reprendre de `emulateur/essai_m2_materiel/` |
| Accélération du rejeu (×37,5 dans les essais) : la dire à l'écran | à faire |
| Enregistrement d'écran + caméra (ou téléphone) | à faire |
| Montage, sous-titres, export MP4 (< 100 Mo pour le partage) | à faire |
| Lien de partage lisible sans compte | à faire |

## 4. Ce qu'il ne faut pas dire

- Pas de portée en kilomètres : la portée n'est pas mesurée avec le récepteur actuel.
- Pas d'autonomie en jours tant que la consommation réelle n'est pas mesurée.
