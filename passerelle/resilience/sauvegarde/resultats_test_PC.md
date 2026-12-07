# Résultats des essais de sauvegarde sur PC

Date : 26 novembre 2026. Préparation du rendu d'Amine, projet PCE 92.

Les huit essais d'intégration ont réussi. Le test complet utilise une vraie base SQLite et un serveur PostgreSQL 17.12 temporaire sur le PC. Il ne passe pas par Docker et ne se connecte pas au Raspberry Pi.

La base SQLite est créée avec `plateforme/flows/s3_schema.sql`. Les 21 mesures proviennent du scénario `montee` de l'injecteur et passent par le décodeur JavaScript du dépôt. Un événement est ajouté pour vérifier la seconde table. PostgreSQL contient une table de contrôle de trois lignes ; ce jeu valide l'export et l'import de la base, pas le fonctionnement de ChirpStack.

| Essai | Résultat |
|---|---|
| Sauvegarder une base WAL avec des écritures confirmées encore dans le journal, supprimer la base de test et la restaurer | Réussi : les 21 mesures et l'événement sont identiques |
| Exporter PostgreSQL, supprimer sa table de contrôle et restaurer l'archive | Réussi : les trois lignes sont revenues |
| Produire neuf sauvegardes | Réussi : les sept dernières copies complètes sont conservées |
| Modifier un fichier d'une sauvegarde avant restauration | Réussi : la copie est refusée avant remplacement des données |
| Exiger un support absent | Réussi : aucune copie n'est publiée |
| Rendre PostgreSQL inaccessible | Réussi : l'opération échoue et la copie précédente reste disponible |
| Restaurer seulement les configurations | Réussi |
| Restaurer sur une base existante | Réussi : une copie de l'état précédent est conservée |
| Pointer vers une base source absente | Réussi : arrêt sans créer de base vide |

Le premier test automatisé regroupe l'essai SQLite et l'essai PostgreSQL, d'où huit tests pour neuf vérifications dans ce tableau. Les chemins utilisés contiennent des espaces et une apostrophe. Les permissions du fichier TOML sont conservées après restauration.

Exécution observée : `Ran 8 tests in 4.270s` puis `OK`.

## Vérifications restant à faire

- Exécution des commandes Docker avec la véritable base ChirpStack et ses migrations.
- Sauvegarde sur la clé USB du projet et lancement nocturne par systemd.
- Restauration sur le Pi et réception d'un nouveau `up` après jonction OTAA.
- Essais matériels R2 et R5, avec journaux et captures.

Ces essais sont préparés dans les fiches correspondantes. Aucun résultat matériel n'est déclaré dans ce compte rendu.
