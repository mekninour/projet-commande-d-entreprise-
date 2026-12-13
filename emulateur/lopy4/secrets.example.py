# Modèle des clés LoRaWAN du LoPy4 (OTAA).
# Copier ce fichier en secrets.py, le remplir avec les valeurs du device dans ChirpStack,
# puis le copier sur la carte dans /flash. secrets.py est ignoré par Git : ne jamais le commiter.
APP_EUI = '0000000000000000'                    # JoinEUI, 16 caractères hexadécimaux
APP_KEY = '00000000000000000000000000000000'    # AppKey, 32 caractères hexadécimaux
