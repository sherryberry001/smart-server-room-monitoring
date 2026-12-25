# Smart Server Room Monitoring System (SSRMS)

Övervakning av temperatur och luftfuktighet i ett litet serverrum. Sensornoder
med Raspberry Pi Pico 2 W mäter och skickar värden över Wi-Fi och MQTT till en
Raspberry Pi Zero 2 W. Där sparas historiken, larm räknas fram och en
webbdashboard visar läget i realtid.

Projektet görs i kursen Projekt 2 (IOT25M) på JENSEN Yrkeshögskola, vintern 2027.
Koden i repot före kursstart den 12 januari 2027 är en prototyp som gjordes som
förberedelse. Se [docs/12-testprotokoll.md](docs/12-testprotokoll.md) för vad
som faktiskt är testat.

![Dashboardens översikt i mörkt läge, med simulerade sensorer](docs/img/dashboard-oversikt.jpg)

Kort inspelning av dashboarden mot simulatorn (all data är simulerad):

![Rundtur i dashboarden: inloggning, larm, kvittering, larmhistorik, sensorer](docs/img/ssrms-demo.gif)

Fler bilder, tagna mot simulatorn (all data är simulerad, ingen hårdvara):
[larmhistorik med högsta nivå](docs/img/larmhistorik.jpg),
[sensorer](docs/img/sensorer.jpg) och
[översikt med daggpunkt och CSV-knapp](docs/img/oversikt.jpg).

*Bilden visar simulerad data. Simulerade noder är märkta SIMULERAD i dashboarden.*

## Vad systemet gör

- Mäter temperatur och relativ luftfuktighet var tionde sekund per nod (DHT22).
- Visar aktuellt läge, rumsstatus, daggpunkt, grafer över 1 timme till 30 dagar och sensorstatus.
- Exporterar mätvärdena som CSV för vald period och nod.
- Larmar på varning och kritisk nivå, både för höga och låga värden, med hysteres
  så att larm inte slår av och på kring en gräns.
- Larmar när en nod tappar kontakten eller när sensorn slutar svara.
- Visar status lokalt på varje nod med en RGB-lysdiod.
- Återansluter av sig själv efter avbrott i Wi-Fi, MQTT eller webbläsarens anslutning.
- Gränsvärden ställs in i dashboarden och skickas ut till noderna.
- Inloggning med tre roller (läsare, tekniker, administratör) och ändringslogg.
- Simulator för utveckling och demo. Simulerad data märks och hålls isär från riktig.
- Kan skicka larm vidare till Teams, Slack eller ntfy via webhook.

## Översikt

```mermaid
flowchart LR
  subgraph Rack["Serverrum"]
    N1["Pico 2 W<br/>DHT22 + RGB-LED"]
    N2["Pico 2 W<br/>DHT22 + RGB-LED"]
  end
  subgraph Pi["Raspberry Pi Zero 2 W"]
    M["Mosquitto<br/>MQTT-broker"]
    B["Backend<br/>Python, FastAPI"]
    D[("SQLite")]
  end
  W["Webbläsare<br/>dashboard"]
  H["Webhook<br/>Teams, Slack, ntfy"]
  N1 -- "MQTT telemetri, status" --> M
  N2 --> M
  M -- "gränsvärden" --> N1
  M <--> B
  B <--> D
  B -- "HTTP + WebSocket" --> W
  B -. "larm" .-> H
```

Mer om arkitekturen i [docs/07-systemarkitektur.md](docs/07-systemarkitektur.md).

## Kom igång på din dator

Du behöver Python 3.11 eller senare och Docker (för MQTT-brokern).

```bash
git clone https://github.com/sherryberry001/smart-server-room-monitoring.git
cd smart-server-room-monitoring
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt

# 1. MQTT-broker utan inloggning, bara för utveckling
docker run -d --rm --name ssrms-mqtt-dev -p 1883:1883 eclipse-mosquitto:2 \
  mosquitto -c /mosquitto-no-auth.conf

# 2. Backend
cd backend
cp .env.example .env
../.venv/bin/python -m ssrms.cli create-user admin --role admin   # frågar efter lösenord
../.venv/bin/python -m ssrms                                       # http://127.0.0.1:8080

# 3. Simulerade sensorer, i ett nytt terminalfönster från repots rot
.venv/bin/python simulator/simulate.py --nodes 3
```

Öppna http://127.0.0.1:8080 och logga in. I demoläget får varje simulerad nod
ett eget scenario: den första går normalt, den andra får kylfel, den tredje
tappar kontakten, och med `--nodes 6` kommer även hög fukt, sensorfel och torr
luft. Varje scenario upprepas var tolfte minut. Kör `simulator/simulate.py --help`
för fler val.

Om port 1883 redan används, starta brokern på en annan port och sätt samma port
i `backend/.env` (`SSRMS_MQTT_PORT`) och till simulatorn (`--port`).

## Tester

Alla 189 automatiska tester godkändes. Firmwarelogiken kördes på fysisk
hårdvara med sensor, lysdiod och Wi-Fi. I simulatorn med fyra noder
utlöstes larm för kylfel, nodbortfall och hög luftfuktighet.
Se [testprotokollet](docs/12-testprotokoll.md) för resultat och mätvärden.

```bash
.venv/bin/pytest                      # enhetstester och API-tester
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```

Integrationstester mot riktig broker och test av brokerns behörigheter beskrivs
i [docs/11-testplan.md](docs/11-testplan.md). GitHub Actions kör allt vid varje
push och pull request.

## Riktig hårdvara

- Kopplingsschema: [docs/08-kopplingsschema.md](docs/08-kopplingsschema.md)
- Flasha noden: [firmware/README.md](firmware/README.md)
- Installera servern på Pi Zero 2 W: [docs/13-installationsguide.md](docs/13-installationsguide.md)

## Struktur

| Katalog | Innehåll |
|---|---|
| [firmware/](firmware/) | MicroPython för Pico 2 W. Logiken i `lib/ssrms_node` testas på datorn. |
| [backend/](backend/) | Python-tjänsten: MQTT, larm, lagring, API, WebSocket, inloggning |
| [frontend/](frontend/) | Dashboarden. Ren HTML, CSS och JavaScript utan byggsteg. |
| [simulator/](simulator/) | Simulerade noder med scenarier |
| [tests/](tests/) | Automatiska tester för alla delar |
| [deployment/](deployment/) | Installationsskript, Mosquitto, systemd, verktyg för drift |
| [docs/](docs/) | Projektdokumentation, krav, tester, guider, mallar |
| [.github/](.github/) | CI, mallar för issues och pull requests |

## Dokumentation

| Planering | Teknik | Test och drift |
|---|---|---|
| [Projektförslag](docs/01-projektforslag.md) | [Systemarkitektur](docs/07-systemarkitektur.md) | [Testplan](docs/11-testplan.md) |
| [Beställarprofil](docs/02-bestallarprofil.md) | [Kopplingsschema](docs/08-kopplingsschema.md) | [Testprotokoll](docs/12-testprotokoll.md) |
| [Intressentanalys](docs/03-intressentanalys.md) | [Riskanalys](docs/09-riskanalys.md) | [Installationsguide](docs/13-installationsguide.md) |
| [Kravspecifikation](docs/04-kravspecifikation.md) | [Tekniska designbeslut](docs/10-tekniska-designbeslut.md) | [Driftsättningsguide](docs/14-driftsattningsguide.md) |
| [Produktbacklog](docs/05-produktbacklog.md) | [Spårbarhet](docs/18-sparbarhet.md) | [Felsökningsguide](docs/15-felsokningsguide.md) |
| [User stories](docs/06-user-stories.md) | | [Överlämning](docs/16-overlamning.md) |
| [Sprintar](docs/sprintar/) | [Reflektionsunderlag](docs/19-reflektionsunderlag.md) | [Mallar](docs/mallar/) |

Arbetssätt, grenar och commit-meddelanden: [CONTRIBUTING.md](CONTRIBUTING.md).

## Säkerhet

Inga lösenord eller nycklar finns i repot. Brokern kräver inloggning och varje
nod får bara skriva till sina egna ämnen. Dashboardens lösenord lagras som
scrypt-hash och sessionen är en signerad cookie. Detaljer i
[docs/10-tekniska-designbeslut.md](docs/10-tekniska-designbeslut.md).

## Licens

MIT, se [LICENSE](LICENSE).
