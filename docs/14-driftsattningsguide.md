# Driftsättningsguide

Hur systemet sköts efter installationen. Installationen beskrivs i
[13-installationsguide.md](13-installationsguide.md).

I vardagen behöver systemet ingen skötsel. Det som behövs är att någon tar
emot larmen, att säkerhetskopior tas och att systemet uppdateras ibland.

> Avsnitten om HTTPS, TLS för MQTT och webhook mot Teams är inte provade.
> De är markerade med *Ej provat*.

## Inställningar

Alla inställningar finns i `/etc/ssrms/ssrms.env`. Efter en ändring:

```bash
sudo systemctl restart ssrms-backend
```

| Inställning | Standard | Betydelse |
|---|---|---|
| `SSRMS_NODE_TIMEOUT_S` | 60 | Sekunder utan data innan en nod räknas som Okänd och larmar |
| `SSRMS_RETENTION_DAYS` | 30 | Hur länge mätvärden sparas. Larm och ändringslogg sparas längre. |
| `SSRMS_ALLOW_SIMULATED` | false | Ska alltid vara false i drift |
| `SSRMS_WEBHOOK_URL` | tom | Adress för avisering, se nedan |
| `SSRMS_WEBHOOK_FORMAT` | json | `json` eller `text` |
| `SSRMS_SESSION_HOURS` | 12 | Hur länge en inloggning gäller |
| `SSRMS_COOKIE_SECURE` | false | Sätt true när dashboarden nås via HTTPS |
| `SSRMS_API_DOCS` | true | Visar API-dokumentationen på `/api/docs` |
| `SSRMS_LOG_LEVEL` | INFO | DEBUG ger mer i loggen |

Gränsvärden ställs in i dashboarden under *Inställningar*, inte i filen.

## Användare

```bash
sudo ssrms-cli create-user anna --role operator   # ny användare, eller byt lösenord och roll
sudo ssrms-cli list-users
sudo ssrms-cli delete-user anna
```

Alla ändringar syns i ändringsloggen. Om du misstänker att någon har kommit
åt en inloggning: byt lösenordet och byt `SSRMS_SECRET_KEY` (skapa en ny med
`sudo ssrms-cli gen-secret`). Det loggar ut alla.

## Sensornoder

**Lägga till:** `sudo ssrms-add-node <nod-id>`, sedan enligt [firmware/README.md](../firmware/README.md).

**Byta lösenord:** kör `ssrms-add-node` igen med samma id och ladda upp ny `node_secrets.py`.

**Ta bort:**

```bash
sudo mosquitto_passwd -D /etc/mosquitto/ssrms/passwd rack-02
sudo systemctl reload mosquitto
```

Ta sedan bort noden i dashboarden under *Sensorer* (kräver administratör).
Mätvärdena finns kvar i historiken tills lagringstiden har gått ut.

## Avisering

Larmen kan skickas till en webbadress när de skapas, ändrar nivå och återställs.
Kvitteringar skickas inte.

**ntfy** (enklast, fungerar med mobilappen ntfy):

```
SSRMS_WEBHOOK_URL=https://ntfy.sh/<ett-svårgissat-ämne>
SSRMS_WEBHOOK_FORMAT=text
```

Tänk på att alla som känner till ämnets namn kan läsa meddelandena på ntfy.sh.
ntfy går också att köra på en egen server.

**Slack:** skapa en *Incoming Webhook* och använd formatet `json`. Slack läser fältet `text`.

**Teams** (*Ej provat*): skapa ett arbetsflöde i Teams som startar *när en
webhook-begäran tas emot* och postar fältet `text` i en kanal. Standardmallen i
Teams väntar sig ett Adaptive Card, så flödet måste läsa `text` ur
`triggerBody()`. Använd formatet `json`.

Avisering kräver att Pi:n når internet. Övervakningen i övrigt fungerar utan.

## Exportera mätvärden

I dashboarden under *Historik*: välj period och nod och klicka *Ladda ner CSV*.
Filen har en rad per mätvärde med kolumnerna `tid_utc`, `nod`, `simulerad`,
`temperatur_c`, `luftfuktighet_pct` och `daggpunkt_c`. Tiden är UTC (Sverige är
en eller två timmar före). Decimaler skrivs med punkt och fälten skiljs med komma.
I Excel öppnar du filen via *Data*, *Från text/CSV*, så tolkas den rätt.

Samma fil går att hämta med skript: `GET /api/readings.csv?range=7d&node_id=rack-01`
(kräver inloggning).

## Säkerhetskopiering

```bash
sudo ssrms-backup                    # till /var/backups/ssrms, sparar 14 dagar
sudo ssrms-backup /mnt/usb/ssrms     # till en annan katalog
```

Schemalägg varje natt med `sudo crontab -e`:

```
15 3 * * * /usr/local/bin/ssrms-backup
```

Kopiorna ligger på samma minneskort som originalet. Flytta dem regelbundet
till en annan plats, till exempel företagets NAS.

Spara också `/etc/ssrms/ssrms.env` och `/etc/mosquitto/ssrms/passwd` på ett
säkert ställe. De innehåller hemligheter.

**Återställa:**

```bash
sudo systemctl stop ssrms-backend
sudo cp /var/backups/ssrms/ssrms-<datum>.db /var/lib/ssrms/ssrms.db
sudo chown ssrms:ssrms /var/lib/ssrms/ssrms.db
sudo rm -f /var/lib/ssrms/ssrms.db-wal /var/lib/ssrms/ssrms.db-shm
sudo systemctl start ssrms-backend
```

## Uppdatera

```bash
cd ~/smart-server-room-monitoring
git pull
sudo ./deployment/install.sh
```

Konfiguration och databas lämnas orörda. Uppdatera operativsystemet med
`sudo apt update && sudo apt full-upgrade` ungefär en gång i månaden.

## Loggar

```bash
journalctl -u ssrms-backend -f              # backend i realtid
journalctl -u ssrms-backend --since today   # dagens logg
sudo tail -f /var/log/mosquitto/mosquitto.log
```

## Övervaka övervakningen

Om servern slutar fungera kommer inga larm. Det märks på två sätt:

- Lysdioderna på noderna blinkar när de inte når servern.
- `http://<pi>:8080/api/health` svarar inte, eller svarar med `"mqtt_connected": false`.

Lägg gärna in hälsokontrollen i den övervakning företaget redan har, så att
någon får veta om Pi:n slutar svara.

## HTTPS för dashboarden (*Ej provat*)

Utan HTTPS går lösenordet okrypterat över nätet. På ett internt kontorsnät
kan det vara godtagbart, men det är bättre med HTTPS. Enklast är en omvänd
proxy framför backend, till exempel nginx:

```nginx
server {
    listen 443 ssl;
    server_name ssrms.local;
    ssl_certificate     /etc/ssl/ssrms/server.crt;
    ssl_certificate_key /etc/ssl/ssrms/server.key;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
    location /api/ws {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_read_timeout 120s;
    }
}
```

Sätt sedan i `ssrms.env`: `SSRMS_HTTP_HOST=127.0.0.1` (så att port 8080 inte
nås direkt) och `SSRMS_COOKIE_SECURE=true`.

## TLS för MQTT (*Ej provat*)

Lösenorden för noderna går i klartext med vanlig MQTT. Med TLS krypteras trafiken.

1. Skapa en egen certifikatutfärdare och ett servercertifikat:

   ```bash
   sudo install -d -m 750 -o root -g mosquitto /etc/mosquitto/certs
   cd /etc/mosquitto/certs
   sudo openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -keyout ca.key -out ca.crt -subj "/CN=SSRMS CA"
   sudo openssl req -newkey rsa:2048 -nodes -keyout server.key -out server.csr -subj "/CN=ssrms.local"
   sudo openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 825 -out server.crt \
     -extfile <(printf "subjectAltName=DNS:ssrms.local,IP:<pi:ns adress>")
   sudo chgrp mosquitto server.key && sudo chmod 640 server.key
   ```

2. Ta bort kommentartecknen för `listener 8883` och raderna under i
   `/etc/mosquitto/conf.d/ssrms.conf` och starta om Mosquitto.
3. Backend: `SSRMS_MQTT_PORT=8883`, `SSRMS_MQTT_TLS=true`,
   `SSRMS_MQTT_CA_FILE=/etc/mosquitto/certs/ca.crt`.
4. Noderna: ladda upp `ca.crt` till Picon, sätt `MQTT_TLS = True` och
   `MQTT_CA_FILE = "ca.crt"` i `config.py` och `MQTT_PORT = 8883` i `node_secrets.py`.
5. När allt fungerar: ta bort `listener 1883` så att okrypterad MQTT inte går att använda.

TLS kräver mer minne på Picon. Det måste provas att anslutningen fungerar och
håller (backloggens US-28).

## Klockan

Mätvärdena får serverns tid. Kontrollera att klockan går rätt med `timedatectl`.
Raspberry Pi OS hämtar tid från internet. Utan internet behöver Pi:n en lokal
tidsserver, till exempel routern eller företagets domänkontrollant.
