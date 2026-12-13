# Configuration ChirpStack

Ce modèle fournit ChirpStack v4, le Gateway Bridge UDP, PostgreSQL 17, Redis et Mosquitto pour une nouvelle installation EU868. Il reprend l'organisation du [dépôt officiel](https://github.com/chirpstack/chirpstack-docker), révision consultée `91a7826adfc52beb3c0624adeaa8049a4645bd3a`.

Le fichier `configuration/chirpstack/region_eu868.toml` est repris du dépôt officiel avec ses conditions de licence, dans `LICENCE_AMONT`.

Sur le Pi déjà installé, conserver le compose et les volumes existants. Ce modèle n'est pas une migration de PostgreSQL 14 vers 17. Les scripts de sauvegarde utilisent les outils du conteneur PostgreSQL existant, quelle que soit sa version.

Pour repartir d'une carte SD vide : copier ce dossier dans `~/chirpstack-docker`, exécuter `bash initialiser.sh`, puis `docker compose up -d`. Le guide complet est dans [le README de la passerelle](../README.md).

Le broker est publié sur `127.0.0.1:1883` : les logiciels du Pi y accèdent, mais un injecteur situé sur un autre PC passe par un tunnel SSH. Les secrets PostgreSQL et API sont créés dans `.env`, ignoré par Git. Les clés des appareils restent dans ChirpStack et leurs fichiers privés.
