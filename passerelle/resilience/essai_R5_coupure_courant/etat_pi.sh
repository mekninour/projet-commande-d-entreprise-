#!/bin/bash
# Usage : etat_pi.sh <etiquette>  -> écrit ~/essais/r5/etat_<etiquette>.txt et mesures_<etiquette>.csv
E=$1; O=~/essais/r5; mkdir -p $O
{
echo "== $E  $(date -u +%FT%TZ)  (heure locale $(date +%T))"
uptime; echo "boot: $(uptime -s)"
echo "docker enabled=$(systemctl is-enabled docker) active=$(systemctl is-active docker)"
sudo docker ps -a --format '{{.Names}} | {{.Status}}'
sudo docker inspect -f '{{.Name}} restart={{.HostConfig.RestartPolicy.Name}} running={{.State.Running}} started={{.State.StartedAt}} restarts={{.RestartCount}}' $(sudo docker ps -aq)
timedatectl status | grep -E 'Local time|Universal|synchronized|NTP'
python3 - <<'PY'
import sqlite3
c=sqlite3.connect("file:/home/opal/nodered/data/pce92.db?mode=ro",uri=True)
print("pce92.db quick_check:",c.execute("pragma quick_check").fetchone()[0])
for t in ("mesures","evenements"):
    print(t,c.execute(f"select count(*) from {t}").fetchone()[0])
print("mesures node 76:",c.execute("select count(*),min(seq),max(seq) from mesures where node_id=76").fetchone())
print("derniere mesure:",c.execute("select id,node_id,seq,received_at from mesures order by id desc limit 1").fetchone())
PY
cd ~/chirpstack-docker && sudo docker compose exec -T postgres psql -U chirpstack -d chirpstack -At -c "select 'device',count(*) from device union all select 'gateway',count(*) from gateway union all select 'application',count(*) from application union all select 'device_profile',count(*) from device_profile union all select 'device_keys',count(*) from device_keys" 2>&1
} > $O/etat_$E.txt 2>&1
python3 - "$O/mesures_$E.csv" <<'PY'
import sqlite3,csv,sys
c=sqlite3.connect("file:/home/opal/nodered/data/pce92.db?mode=ro",uri=True)
cur=c.execute("select * from mesures order by id")
w=csv.writer(open(sys.argv[1],"w",newline="")); w.writerow([d[0] for d in cur.description]); w.writerows(cur)
PY
cat $O/etat_$E.txt
