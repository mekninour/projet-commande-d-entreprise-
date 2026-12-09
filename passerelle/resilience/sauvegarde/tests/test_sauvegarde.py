#!/usr/bin/env python3
"""Essais d'intégration sur des bases jetables. Aucun accès au Pi.

Usage : python3 .../tests/test_sauvegarde.py [--sqlite-seule]
L'essai complet démarre un PostgreSQL local temporaire, sans Docker.
"""
import contextlib
import json
import os
from pathlib import Path
import shlex
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import unittest

SQLITE_SEULE = '--sqlite-seule' in sys.argv
if SQLITE_SEULE:
    sys.argv.remove('--sqlite-seule')
SCRIPTS = Path(__file__).resolve().parents[1]
DEPOT = SCRIPTS.parents[2]
sys.path.insert(0, str(DEPOT / 'plateforme/injecteur'))
from injecteur import encoder_trame, volts_vers_5mv  # noqa: E402
from scenarios import generer  # noqa: E402


def commande(args, env=None, check=True, **kwargs):
    r = subprocess.run(args, env=env, check=False, text=True,
                       capture_output=True, **kwargs)
    if check and r.returncode:
        raise RuntimeError(f'{args[0]} : {r.stdout}\n{r.stderr}')
    return r


class SauvegardeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        indispensables = ['sqlite3', 'node', 'bash', 'flock']
        if not SQLITE_SEULE:
            indispensables += ['initdb', 'pg_ctl', 'psql', 'pg_dump', 'pg_restore', 'pg_isready']
        manquants = [nom for nom in indispensables if not shutil.which(nom)]
        if manquants:
            raise RuntimeError('Commandes manquantes : ' + ', '.join(manquants))
        cls.espace = tempfile.TemporaryDirectory(prefix='pce92-tests-')
        cls.root = Path(cls.espace.name)
        cls.env_pg = dict(os.environ)
        cls.pg_actif = False
        if not SQLITE_SEULE:
            cls.pgdata, cls.sock = cls.root / 'postgres', cls.root / 'socket'
            cls.sock.mkdir(mode=0o700)
            with contextlib.closing(socket.socket()) as s:
                s.bind(('127.0.0.1', 0))
                port = s.getsockname()[1]
            cls.env_pg.update(PGHOST='127.0.0.1', PGPORT=str(port), PGUSER='chirpstack')
            init = ['initdb', '-D', str(cls.pgdata), '-U', 'chirpstack',
                    '-A', 'trust', '--no-locale', '--encoding=UTF8']
            if os.environ.get('PCE92_PG_SHARE'):
                init += ['-L', os.environ['PCE92_PG_SHARE']]
            commande(init)
            options = f"-k '' -p {port} -c listen_addresses='127.0.0.1'"
            try:
                commande(['pg_ctl', '-D', str(cls.pgdata), '-l', str(cls.root/'postgres.log'),
                          '-o', options, '-w', 'start'])
            except RuntimeError as e:
                raise RuntimeError(str(e)+'\n'+(cls.root/'postgres.log').read_text()) from e
            cls.pg_actif = True

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, 'pg_actif', False):
            commande(['pg_ctl', '-D', str(cls.pgdata), '-m', 'fast', '-w', 'stop'])
        if hasattr(cls, 'espace'):
            cls.espace.cleanup()

    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp(prefix="essai d'Amine ", dir=self.root))
        self.nodered = self.dossier / 'nodered'
        self.nr = self.nodered / 'data'
        self.moteur_config = self.nodered / 'moteur/plateforme/config'
        self.cs = self.dossier / 'chirpstack'
        self.fwd = self.dossier / 'forwarder'
        self.projet = self.dossier / 'projet'
        self.backups = self.dossier / 'copies'
        for d in [self.nr, self.cs/'configuration/chirpstack', self.fwd,
                  self.moteur_config, self.nodered/'codec', self.projet/'plateforme/config']:
            d.mkdir(parents=True)
        (self.cs/'configuration/chirpstack/chirpstack.toml').write_text('[network]\nnet_id="000000"\n')
        (self.cs/'configuration/chirpstack/chirpstack.toml').chmod(0o644)
        (self.cs/'compose.yaml').write_text('services: {}\n')
        (self.cs/'.env').write_text('VALEUR_DE_TEST=non_secret\n')
        (self.fwd/'compose.yaml').write_text('services: {}\n')
        (self.nr/'settings.js').write_text('module.exports = {};\n')
        (self.nr/'flows.json').write_text('[]\n')
        (self.nr/'flows_cred.json').write_text('{}\n')
        (self.nr/'.config.runtime.json').write_text('{}\n')
        shutil.copy(DEPOT/'plateforme/pi-nodered/docker-compose.yml', self.nodered/'docker-compose.yml')
        shutil.copy(DEPOT/'trame/decodeur/codec.js', self.nodered/'codec/codec.js')
        for f in ['Dockerfile', 'moteur_alerte.py']:
            shutil.copy(DEPOT/'plateforme/pi-nodered/moteur'/f, self.nodered/'moteur'/f)
        for f in ['seuils.csv', 'parametres_alerte.json']:
            shutil.copy(DEPOT/'plateforme/pi-nodered/moteur/plateforme/config'/f, self.moteur_config/f)
            # Une ancienne configuration du dépôt ne doit pas remplacer celle en service.
            (self.projet/'plateforme/config'/f).write_text('ancienne configuration du dépôt\n')
        self.fichiers_docker = {p.relative_to(self.nodered): p.read_bytes()
                               for p in self.nodered.rglob('*') if p.is_file()}
        self.base = self.nr / 'pce92.db'
        self.conn = sqlite3.connect(self.base)
        self.conn.executescript((DEPOT/'plateforme/flows/s3_schema.sql').read_text())
        self.conn.execute('PRAGMA wal_autocheckpoint=0')
        etapes = generer('montee', 300)
        trames = [list(encoder_trame(3, e['water_mm'], volts_vers_5mv(e['batt_v']),
                                    i+1, e['water_mm'] >= 300, 1)) for i,e in enumerate(etapes)]
        js = "const c=require(process.argv[1]);let s='';process.stdin.on('data',x=>s+=x).on('end',()=>console.log(JSON.stringify(JSON.parse(s).map(bytes=>c.decodeUplink({bytes}).data))));"
        mesures = json.loads(commande(['node', '-e', js, str(DEPOT/'trame/decodeur/codec.js')],
                                     input=json.dumps(trames)).stdout)
        for i,m in enumerate(mesures):
            self.conn.execute('INSERT INTO mesures (node_id,received_at,water_mm,water_valid,batt_v,seq,alert,next_min,source) VALUES (?,?,?,?,?,?,?,?,?)',
                              (3, f'2026-11-26T10:{i:02d}:00Z', m['water_mm'], 1,
                               m['batt_v'], m['seq'], int(m['alert']), m['next_min'], 'essai-PC'))
        self.conn.execute("INSERT INTO evenements (received_at,type,node_id,details) VALUES ('2026-11-26T10:00:00Z','essai',3,'{}')")
        self.conn.commit()
        self.attendues = self.conn.execute('SELECT * FROM mesures ORDER BY id').fetchall()
        self.evenements = self.conn.execute('SELECT * FROM evenements ORDER BY id').fetchall()
        self.env = dict(self.env_pg)
        self.db_pg = 'test_' + self.dossier.name.rsplit(' ',1)[-1].replace('-', '_')
        if not SQLITE_SEULE:
            commande(['psql', '-d', 'postgres', '-v', 'ON_ERROR_STOP=1', '-c', f'CREATE DATABASE "{self.db_pg}";'], env=self.env)
            commande(['psql', '-d', self.db_pg, '-v', 'ON_ERROR_STOP=1', '-c',
                      "CREATE TABLE controle (id integer PRIMARY KEY, nom text); INSERT INTO controle VALUES (1,'passerelle'),(2,'application'),(3,'noeud');"], env=self.env)
        self.config = self.dossier / 'sauvegarde.env'
        self.valeurs = dict(PROJECT_DIR=self.projet, NODE_RED_ROOT=self.nodered,
                            CHIRPSTACK_DIR=self.cs, FORWARDER_DIR=self.fwd, BACKUP_DIR=self.backups,
                            REQUIRE_MOUNT=0, KEEP=7, PG_MODE='none' if SQLITE_SEULE else 'local',
                            PG_USER='chirpstack', PG_DB=self.db_pg)
        self.ecrire_config()
        self.env['PCE92_BACKUP_CONFIG'] = str(self.config)

    def tearDown(self):
        if self.conn:
            self.conn.close()
        if not SQLITE_SEULE:
            commande(['psql', '-d', 'postgres', '-c', f'DROP DATABASE IF EXISTS "{self.db_pg}";'], env=self.env, check=False)

    def ecrire_config(self):
        self.config.write_text(''.join(f'{k}={shlex.quote(str(v))}\n' for k,v in self.valeurs.items()))

    def sauvegarder(self, check=True):
        return commande(['bash', str(SCRIPTS/'sauvegarder.sh')], env=self.env, check=check)

    def derniere(self):
        return sorted(self.backups.glob('sauvegarde_*'))[-1]

    def restaurer(self, copie, *options, check=True):
        return commande(['bash', str(SCRIPTS/'restaurer.sh'), str(copie), '--confirmer', *options],
                        env=self.env, check=check)

    def test_01_sauvegarde_wal_et_restauration_complete(self):
        self.assertGreater(Path(str(self.base)+'-wal').stat().st_size, 0)
        self.sauvegarder()
        copie = self.derniere()
        self.conn.close(); self.conn = None
        self.base.unlink()
        (self.nr/'settings.js').write_text('modifie\n')
        for p in ['docker-compose.yml', 'codec', 'moteur']:
            cible = self.nodered/p
            if cible.is_dir(): shutil.rmtree(cible)
            else: cible.unlink()
        if not SQLITE_SEULE:
            commande(['psql', '-d', self.db_pg, '-c', 'DROP TABLE controle;'], env=self.env)
        self.restaurer(copie)
        with sqlite3.connect(self.base) as c:
            self.assertEqual(c.execute('SELECT * FROM mesures ORDER BY id').fetchall(), self.attendues)
            self.assertEqual(c.execute('SELECT * FROM evenements ORDER BY id').fetchall(), self.evenements)
        self.assertEqual((self.nr/'settings.js').read_text(), 'module.exports = {};\n')
        for rel, contenu in self.fichiers_docker.items():
            self.assertEqual((self.nodered/rel).read_bytes(), contenu, str(rel))
        for rel in ['data/pce92.db', 'data/flows_cred.json', 'data/.config.runtime.json']:
            self.assertEqual((self.nodered/rel).stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.cs/'configuration/chirpstack/chirpstack.toml').stat().st_mode & 0o777, 0o644)
        if not SQLITE_SEULE:
            r=commande(['psql', '-d', self.db_pg, '-Atc', 'SELECT count(*) FROM controle;'], env=self.env)
            self.assertEqual(r.stdout.strip(), '3')

    def test_02_retenir_sept_copies(self):
        for _ in range(9): self.sauvegarder()
        copies=list(self.backups.glob('sauvegarde_*'))
        self.assertEqual(len(copies), 7)
        self.assertTrue(all((p/'TERMINE').exists() for p in copies))

    def test_03_refuser_une_sauvegarde_modifiee(self):
        self.sauvegarder(); copie=self.derniere()
        (copie/'config/node-red/settings.js').write_text('modification\n')
        r=self.restaurer(copie, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('endommagée', r.stderr)
        self.assertEqual(self.conn.execute('SELECT count(*) FROM mesures').fetchone()[0], 21)

    def test_04_support_absent(self):
        self.valeurs.update(REQUIRE_MOUNT=1, MOUNT_POINT=self.dossier/'absent')
        self.ecrire_config()
        r=self.sauvegarder(check=False)
        self.assertNotEqual(r.returncode,0)
        self.assertFalse(list(self.backups.glob('sauvegarde_*')))

    def test_05_echec_postgresql_ne_publie_pas_de_copie(self):
        if SQLITE_SEULE: self.skipTest('PostgreSQL non testé en mode partiel')
        self.sauvegarder(); copie=self.derniere()
        self.env['PGHOST']=str(self.dossier/'socket-absent')
        r=self.sauvegarder(check=False)
        self.assertNotEqual(r.returncode,0)
        self.assertEqual(list(self.backups.glob('sauvegarde_*')),[copie])

    def test_06_restauration_des_configurations_seules(self):
        self.sauvegarder(); copie=self.derniere()
        (self.nr/'settings.js').unlink()
        shutil.rmtree(self.nodered/'codec')
        shutil.rmtree(self.nodered/'moteur')
        (self.nodered/'docker-compose.yml').unlink()
        self.restaurer(copie, '--config-seule')
        for rel, contenu in self.fichiers_docker.items():
            self.assertEqual((self.nodered/rel).read_bytes(), contenu, str(rel))
        self.assertEqual(self.conn.execute('SELECT * FROM mesures ORDER BY id').fetchall(), self.attendues)

    def test_07_conserver_la_base_precedente(self):
        self.sauvegarder(); copie=self.derniere()
        self.conn.close(); self.conn=None
        self.restaurer(copie)
        precedentes=list(self.nr.glob('pce92.db.avant-restauration-*'))
        self.assertEqual(len(precedentes),1)
        with sqlite3.connect(precedentes[0]) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM mesures').fetchone()[0],21)

    def test_08_base_source_absente(self):
        self.valeurs['SQLITE_DB']=self.dossier/'inexistante.db'
        self.ecrire_config()
        r=self.sauvegarder(check=False)
        self.assertNotEqual(r.returncode,0)
        self.assertFalse((self.dossier/'inexistante.db').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
