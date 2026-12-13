# Résultats des essais de sauvegarde sur PC

Nouvelle exécution : 9 décembre 2026, après adaptation à l'installation Docker du projet PCE 92. Première préparation le 26 novembre.

Les huit essais d'intégration ont réussi. Le test complet utilise une vraie base SQLite et un serveur PostgreSQL 17.12 temporaire sur le PC. Il ne passe pas par Docker et ne se connecte pas au Raspberry Pi.

La base SQLite est créée avec `plateforme/flows/s3_schema.sql`. Les 21 mesures proviennent du scénario `montee` de l'injecteur et passent par le décodeur JavaScript du dépôt. Un événement est ajouté pour vérifier la seconde table. PostgreSQL contient une table de contrôle de trois lignes ; ce jeu valide l'export et l'import de la base, pas le fonctionnement de ChirpStack.

L'installation de test reproduit `nodered/data/pce92.db`, le Compose de `nodered/`, `codec/` et `moteur/plateforme/config/`. Les configurations actives du moteur sont différentes de l'ancienne copie placée dans le dépôt temporaire, pour vérifier que les bons fichiers sont sauvegardés et restaurés.

| Essai | Résultat |
|---|---|
| Sauvegarder une base WAL avec des écritures confirmées encore dans le journal, supprimer la base de test et la restaurer | Réussi : les 21 mesures et l'événement sont identiques |
| Exporter PostgreSQL, supprimer sa table de contrôle et restaurer l'archive | Réussi : les trois lignes sont revenues |
| Supprimer le Compose, le codec et le moteur avant restauration | Réussi : tous les fichiers reviennent à l'identique, y compris les réglages actifs |
| Produire neuf sauvegardes | Réussi : les sept dernières copies complètes sont conservées |
| Modifier un fichier d'une sauvegarde avant restauration | Réussi : la copie est refusée avant remplacement des données |
| Exiger un support absent | Réussi : aucune copie n'est publiée |
| Rendre PostgreSQL inaccessible | Réussi : l'opération échoue et la copie précédente reste disponible |
| Restaurer seulement les configurations Docker | Réussi : fichiers récupérés sans modifier les mesures |
| Restaurer sur une base existante | Réussi : une copie de l'état précédent est conservée |
| Pointer vers une base source absente | Réussi : arrêt sans créer de base vide |

Le premier test automatisé regroupe plusieurs vérifications (SQLite, PostgreSQL, fichiers Docker et permissions). Les chemins utilisés contiennent des espaces et une apostrophe. Les permissions du fichier TOML sont conservées après restauration ; la base, les identifiants Node-RED et leur fichier de chiffrement restent privés en mode 600.

Exécution observée : `Ran 8 tests in 4.693s` puis `OK`.

Vérifications statiques : syntaxe Bash des scripts et des commandes des guides, analyse Python, lecture des TOML et validation des trois fichiers Compose (ChirpStack, concentrateur et plateforme). Aucun conteneur du projet n'a été démarré sur le PC pendant cette vérification.

## Vérifications restant à faire

- Exécution des commandes Docker avec la véritable base ChirpStack et ses migrations.
- Sauvegarde sur la clé USB du projet et lancement nocturne par systemd.
- Restauration sur le Pi et réception d'un nouveau `up` après jonction OTAA.
- Essais matériels R2 et R5, avec journaux et captures.

Ces essais sont préparés dans les fiches correspondantes. Aucun résultat matériel n'est déclaré dans ce compte rendu.
