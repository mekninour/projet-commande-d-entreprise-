# M3 / M4 – Analyse du gain : S4 contre envoi fixe

**État au 13/12/2026.** Chiffres tirés de la campagne M2 du banc PC (`emulateur/resultats/m2_*.csv`, 11 crues réelles Vigicrues, 4 stratégies), recalculés et vérifiés. **Aucune consommation n'a été mesurée** : les autonomies viennent du modèle du Livrable 1 (courants des fiches techniques).

```bash
make -C emulateur                                  # compile le banc PC
python3 mesures/analyse/analyse_gain.py --verifier # la campagne archivée est-elle reproductible ?
python3 mesures/analyse/analyse_gain.py            # tableaux + graphiques dans resultats/
```

| Fichier | Contenu |
|---|---|
| `analyse_gain.py` | le script (lit les CSV de la campagne, n'y touche jamais) |
| `resultats/tableaux.md` | tous les tableaux, par scénario et cumulés |
| `resultats/synthese_m2.csv` | une ligne par crue et par stratégie |
| `resultats/g1_trames_par_jour.png`, `g2_ecart_vs_fixe.png`, `g3_crue03_emissions.png` | graphiques |

## 1. Ce qui est comparé

| Stratégie | Mesure | Trame | Référence |
|---|---|---|---|
| Naïf | 5 min | à chaque mesure | S0b du L1 |
| **Fixe 30 min** | 30 min | à chaque mesure | S0 du L1, rythme du contrat, **demande du client (12/10)** |
| **S4 (L1)** | 15 min au calme, 5 min en crue | 1 / h en veille, 1 / 15 min en vigilance et alerte, **alerte immédiate** | S4 du L1, §3.4 |
| S4 réglé (`s4-regle`) | 5 min | 1 / 2 h au calme, 1 / 30 min en alerte, envoi si l'eau varie de 10 cm | réglage présenté le 16/11 |

Les 11 crues : 9 vraies crues (01 à 06, 08 à 10), un cours d'eau calme (07, témoin « aucune alerte ») et la crue 11, qui est en fait un **capteur défaillant** : niveau d'environ 7 cm avec 36 pics isolés à 4,5 m (voir §4). Seuil de démonstration : plus basse hauteur + 500 mm.

## 2. Résultats

**Trames envoyées par jour** (cumul des scénarios, SF10) :

| Situation | Naïf | Fixe 30 min | S4 (L1) | S4 réglé |
|---|---|---|---|---|
| Crues (9 scénarios, 56 jours) | 288 | 48,2 | **60,0 (+25 %)** | 30,7 (−36 %) |
| Calme (scénario 07, 10 jours) | 288 | 48,1 | **24,1 (−50 %)** | 12,1 (−75 %) |
| Capteur défaillant (11, 7 jours) | 282 | 47,1 | 23,6 (−50 %) | 19,6 (−58 %) |
| **Tout (11 scénarios, 73 jours)** | 287,6 | 48,1 | **51,6 (+7 %)** | 27,1 (−44 %) |

Les pourcentages sont comparés à l'envoi fixe. Les chiffres annoncés dans la présentation du 03/12 sont confirmés : −87 à −92 % contre le naïf, +7 à +47 % contre le fixe en crue, −22 à −50 % au calme.

![Trames par jour](resultats/g1_trames_par_jour.png)

![Écart au fixe, par crue](resultats/g2_ecart_vs_fixe.png)

**Retard de l'alerte** (première trame portant le bit d'alerte après le franchissement du seuil) :

| | Naïf | Fixe 30 min | S4 (L1) | S4 réglé |
|---|---|---|---|---|
| Retard, 9 crues | 0 | **0 à 25 min** | **0** | 0 |
| Fausses alertes du nœud, cours d'eau calme (07) | 0 | 0 | 0 | 0 |
| Trames d'alerte du nœud, capteur défaillant (11) | 36 | 6 | **0** | 36 |

Le moteur d'alerte du Pi rattrape une partie du retard du mode fixe grâce à sa prévision de dépassement (voir le cahier de tests, TI5).

**Autonomie estimée** (modèle du L1) pour une **année type** : N jours de crue, le reste au calme.

| Jours de crue par an | SF | Naïf | Fixe 30 min | S4 (L1) | S4 réglé |
|---|---|---|---|---|---|
| 10 | SF12 | 86 | 313 | **386** | 368 |
| 30 | SF12 | 86 | 313 | **375** | 363 |
| 60 | SF12 | 86 | 313 | **359** | 357 |
| 30 | SF10 | 132 | 399 | **438** | 391 |

En crue seule, S4 coûte plus que le fixe (251 jours contre 313 en SF12) ; au calme, il coûte moins (392 contre 313). Comme un capteur passe l'essentiel de l'année au calme, **S4 donne la meilleure autonomie sur l'année**. S4 réglé envoie moins de trames mais mesure toutes les 5 min : il perd son avance sur la mesure.

## 3. Pourquoi S4 envoie plus que le fixe pendant une crue

En vigilance et en alerte, S4 envoie une trame toutes les 15 min, deux fois plus que le fixe. Or dans nos crues, l'eau reste au-dessus du seuil pendant des jours (37 à 64 % du temps pour les crues 01 à 06) : la décrue est lente (graphique ci-dessous, crue 03). Le surcoût vient de cette longue phase, pas de la détection.

![Crue 03 et instants d'émission](resultats/g3_crue03_emissions.png)

**Variante étudiée** (simulation, pas dans le firmware) : garder S4 tel quel, mais envoyer **une trame toutes les 30 min** en vigilance et en alerte (le rythme du contrat), l'alerte restant immédiate.

| Situation | Trames / jour | vs fixe | Retard d'alerte | Autonomie SF12, crue seule |
|---|---|---|---|---|
| Crues | 36,1 | **−25 %** | 0 | 312 j (fixe : 313) |
| Calme | 24,1 | −50 % | — | 393 j |

Cette variante bat le fixe dans toutes les situations, sans retard d'alerte ni fausse alerte, et garde une donnée au moins toutes les 30 min, condition posée par Mehdi Mikou pour l'agrégation (12/10).

## 4. Points d'attention

- **Crue 11 = capteur défaillant.** Le niveau reste vers 7 cm, avec 36 valeurs isolées à 4,5 m (et deux fois deux valeurs à la suite). Le « retard de 1 095 min » du mode fixe dans les CSV n'est pas un retard : c'est une fausse alerte, quand le fixe tombe sur un pic. Seul S4 (L1) ignore ces pics (filtre « saut impossible » de 1,5 m). Le moteur du Pi les ignore si elles sont isolées, mais lève une fausse alerte quand **deux valeurs aberrantes se suivent** (TI5, cahier de tests).
- **Crue 07** ne franchit jamais le seuil : c'est voulu (témoin), pas un défaut.
- Le seuil de vigilance de S4 (seuil − 250 mm) est une hypothèse de l'équipe : le L1 ne le chiffre pas.
- Écart au L1 : le L1 prévoyait 52 trames et 160 mesures pour un « jour de crue » S4 ; le banc donne **60 trames (+15 %) et 192 mesures (+20 %)** sur nos crues, parce qu'elles restent longtemps au-dessus du seuil. Au calme, le L1 prévoyait 26 trames et 96 mesures ; le banc donne **24 et 96**.

## 5. Limites

Simulation sur PC (le banc compte exactement les trames ; le passage sur le LoPy4 a donné les mêmes nombres, essai M2 du 09/12). Aucune mesure réelle de consommation (M5 non faite). Seuils de démonstration, pas hydrologiques. Neuf crues françaises de novembre 2026, pas de données de Thiès.

## 6. Recommandation de l'équipe (M4, à valider avec OPALimpact)

| Critère | Fixe 30 min | S4 (L1) | S4 + 30 min en crue (variante) |
|---|---|---|---|
| Simplicité côté nœud | **la plus simple** : pas de seuil, pas de message descendant | seuil dans le nœud, à changer à distance (R6) | idem S4 |
| Retard d'alerte | 0 à 25 min | **0** | **0** |
| Trames en crue | référence | +25 % | **−25 %** |
| Trames au calme | référence | −50 % | −50 % |
| Autonomie sur l'année (SF12) | 313 j | **359 à 386 j** | du même ordre que S4 |
| Capteur défaillant | fausses alertes possibles | **aucune** | **aucune** |

Proposition, **indicative** : garder **S4** pour son alerte sans retard et son autonomie sur l'année, avec la variante « 1 trame / 30 min en vigilance et en alerte », à implémenter et à valider sur le banc avant toute décision. Si OPALimpact privilégie la simplicité (pas de seuil dans le capteur), l'envoi fixe reste acceptable, à condition d'accepter jusqu'à 30 min de retard et de compter sur le moteur du Pi pour anticiper.
