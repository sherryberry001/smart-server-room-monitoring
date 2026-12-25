# Installationsguide

Den här guiden tar dig från en tom Raspberry Pi Zero 2 W till ett system med
en sensornod som syns i dashboarden. Räkna med en timme första gången.

> Guiden är skriven före kursstart och installationen är inte provad på en
> riktig Pi Zero 2 W än (testfall HW-06). Skriptet är kontrollerat med
> shellcheck. Notera allt som inte stämmer och för in det i testprotokollet.

## Det här behöver du

- Raspberry Pi Zero 2 W, nätdel 5 V 2,5 A, microSD-kort på minst 16 GB
- En dator med Raspberry Pi Imager
- Wi-Fi-nätets namn och lösenord
- En eller flera färdigkopplade sensornoder, se [08-kopplingsschema.md](08-kopplingsschema.md)

## 1. Förbered microSD-kortet

1. Starta Raspberry Pi Imager. Välj *Raspberry Pi Zero 2 W*, *Raspberry Pi OS
   Lite (64-bit)* och ditt minneskort.
2. Under inställningarna:
   - Värdnamn: `ssrms`
   - Användare: valfritt namn och ett starkt lösenord
   - Wi-Fi: nätets namn och lösenord, land SE
   - Tjänster: slå på SSH, helst med nyckel i stället för lösenord
3. Skriv kortet, sätt det i Pi:n och starta. Första starten tar några minuter.

## 2. Logga in och uppdatera

```bash
ssh <användare>@ssrms.local
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y git
```

Ge Pi:n en fast adress. Det enklaste är en DHCP-reservation i routern. Noderna
ansluter till den adressen.

## 3. Hämta och installera

```bash
git clone https://github.com/sherryberry001/smart-server-room-monitoring.git
cd smart-server-room-monitoring
sudo ./deployment/install.sh
```

Skriptet gör sju steg och skriver ut vart det har kommit:

| Steg | Vad som händer |
|---|---|
| 1 | Installerar Mosquitto, Python venv och rsync |
| 2 | Skapar systemanvändaren `ssrms` som tjänsten körs som |
| 3 | Kopierar programmet till `/opt/ssrms` och installerar Python-paketen |
| 4 | Skapar `/etc/ssrms/ssrms.env` med slumpade lösenord och nycklar |
| 5 | Installerar Mosquittos konfiguration och behörigheter, skapar backendens MQTT-konto |
| 6 | Installerar och startar tjänsten `ssrms-backend` och verktygen `ssrms-cli`, `ssrms-add-node`, `ssrms-backup` |
| 7 | Kontrollerar att backend svarar |

Skriptet går att köra igen. Befintlig konfiguration och databas lämnas orörda.

## 4. Skapa den första administratören

```bash
sudo ssrms-cli create-user maria --role admin
```

Du får skriva lösenordet två gånger. Det måste vara minst tio tecken. Skapa
gärna en användare per person, så syns det i ändringsloggen vem som gjort vad.

| Roll | Får |
|---|---|
| `viewer` (läsare) | se allt |
| `operator` (tekniker) | se och kvittera larm |
| `admin` (administratör) | allt, även gränsvärden och borttagning av noder |

## 5. Öppna dashboarden

Gå till `http://ssrms.local:8080` eller `http://<pi:ns adress>:8080` och logga in.
Rumsstatusen är *Okänd* tills en nod har skickat data.

## 6. Lägg till en sensornod

På Pi:n:

```bash
sudo ssrms-add-node rack-01
```

Skriptet skapar ett MQTT-konto och skriver ut lösenordet en gång. Fyll i
`firmware/node_secrets.py` på din dator och ladda upp till Picon enligt
[firmware/README.md](../firmware/README.md). `MQTT_HOST` är Pi:ns adress.

När noden startar lyser den blått, sedan grönt. Inom tio sekunder syns den i
dashboarden som *Online*.

## 7. Kontrollera

```bash
curl -s http://localhost:8080/api/health        # "status": "ok" och "mqtt_connected": true
systemctl status ssrms-backend mosquitto       # båda ska vara active (running)
mosquitto_sub -h localhost -v -t 'ssrms/v1/+/telemetry' -t 'ssrms/v1/+/status' \
  -u ssrms-backend -P "$(sudo grep ^SSRMS_MQTT_PASSWORD /etc/ssrms/ssrms.env | cut -d= -f2)"
```

Det sista kommandot visar meddelandena från noderna med backendens konto,
eftersom brokern inte släpper in någon utan inloggning. Avsluta med Ctrl+C.

## Var saker finns

| Sökväg | Innehåll |
|---|---|
| `/opt/ssrms` | Programmet |
| `/etc/ssrms/ssrms.env` | Inställningar och hemligheter (root:ssrms, 640) |
| `/var/lib/ssrms/ssrms.db` | Databasen |
| `/etc/mosquitto/conf.d/ssrms.conf` | Mosquittos inställningar |
| `/etc/mosquitto/ssrms/passwd`, `acl` | MQTT-konton och behörigheter |
| `/var/backups/ssrms` | Säkerhetskopior |

Fortsätt med [14-driftsattningsguide.md](14-driftsattningsguide.md) för
säkerhetskopiering, avisering och uppdateringar.
