# Systemarkitektur

## Översikt

```mermaid
flowchart LR
  subgraph Rum["Serverrum"]
    N1["Sensornod rack-01<br/>Pico 2 W, DHT22, RGB-LED"]
    N2["Sensornod ac-01<br/>Pico 2 W, DHT22, RGB-LED"]
  end
  subgraph Pi["Raspberry Pi Zero 2 W"]
    M["Mosquitto<br/>port 1883 (8883 med TLS)"]
    subgraph B["ssrms-backend (Python)"]
      MB["MqttBridge<br/>paho-mqtt"]
      S["MonitorService<br/>larm, nodstatus"]
      DB[("SQLite<br/>ssrms.db")]
      API["FastAPI<br/>REST + WebSocket"]
      WH["WebhookNotifier"]
    end
  end
  Web["Webbläsare<br/>dashboard"]
  Ext["Teams, Slack, ntfy"]

  N1 -- "telemetri, status" --> M
  N2 -- "telemetri, status" --> M
  M -- "gränsvärden (retained)" --> N1
  M -- "gränsvärden (retained)" --> N2
  M <--> MB
  MB --> S
  S <--> DB
  S --> API
  API -- "HTTP :8080, WebSocket /api/ws" --> Web
  S -.-> WH -.-> Ext
```

Allt utom webhooken körs lokalt hos beställaren. Systemet fungerar utan internet.

## Komponenter

| Komponent | Var | Ansvar | Kod |
|---|---|---|---|
| Sensornod | Pico 2 W | Mäta, skicka, visa status med LED, återansluta | [firmware/](../firmware/) |
| MQTT-broker | Pi Zero 2 W | Förmedla meddelanden, kontrollera inloggning och behörighet, Last Will | [deployment/mosquitto/](../deployment/mosquitto/) |
| MqttBridge | backend | Prenumerera, skicka gränsvärden, återansluta mot brokern | [mqtt_bridge.py](../backend/ssrms/mqtt_bridge.py) |
| MonitorService | backend | Ta emot mätvärden, nodstatus, larm, rumsstatus | [service.py](../backend/ssrms/service.py) |
| AlarmEngine | backend | Larmnivåer med hysteres, livscykel för larm | [alarms.py](../backend/ssrms/alarms.py) |
| NodeRegistry | backend | Online, okänd, frånkopplad. Sekvensluckor och omstarter. | [nodes.py](../backend/ssrms/nodes.py) |
| Storage | backend | SQLite: mätvärden, larm, inställningar, användare, ändringslogg | [storage.py](../backend/ssrms/storage.py) |
| API | backend | REST, WebSocket, inloggning, säkerhetshuvuden | [api.py](../backend/ssrms/api.py) |
| EventHub | backend | För händelser från MQTT-tråden till WebSocket-klienterna | [events.py](../backend/ssrms/events.py) |
| Dashboard | webbläsare | Visa läget, grafer, larm, inställningar | [frontend/](../frontend/) |
| Simulator | utvecklardator | Simulerade noder med scenarier | [simulator/](../simulator/) |

## MQTT

### Ämnen

| Ämne | Riktning | QoS | Retained | Innehåll |
|---|---|---|---|---|
| `ssrms/v1/<nod-id>/telemetry` | nod till server | 0 | nej | JSON med mätvärden |
| `ssrms/v1/<nod-id>/status` | nod till server | 0 (online), 1 (Last Will) | ja | `online` eller `offline` |
| `ssrms/v1/config/thresholds` | server till noder | 1 | ja | JSON med gränsvärden |

`v1` i ämnet gör det möjligt att ändra formatet senare utan att gamla noder slutar fungera.

Nod-id består av små bokstäver, siffror och bindestreck, 2 till 32 tecken,
till exempel `rack-01`. `config` är reserverat. Id som börjar med `sim-`
räknas alltid som simulerade.

Telemetri skickas med QoS 0. Ett enstaka tappat mätvärde spelar ingen roll när
nästa kommer tio sekunder senare, och QoS 0 kräver minst arbete av Picon.
Tappade meddelanden syns ändå som sekvensluckor i sensorstatusen.

### Telemetri

```json
{"v": 1, "seq": 42, "uptime_s": 420, "fw": "0.1.0", "sim": false,
 "rssi_dbm": -61, "sensor_ok": true, "temp_c": 22.4, "rh_pct": 41.8}
```

Vid sensorfel:

```json
{"v": 1, "seq": 43, "uptime_s": 430, "fw": "0.1.0", "sim": false,
 "rssi_dbm": -61, "sensor_ok": false, "error": "timeout"}
```

| Fält | Betydelse | Kontroll i servern |
|---|---|---|
| `v` | Formatversion | måste vara 1 |
| `seq` | Löpnummer, börjar om vid omstart | heltal ≥ 0. Hopp framåt räknas som saknade meddelanden, nedåt som omstart. |
| `uptime_s` | Sekunder sedan nodens start | heltal ≥ 0 |
| `fw` | Firmwareversion | högst 32 tecken |
| `sim` | Simulerad data | true eller false |
| `rssi_dbm` | Wi-Fi-signal | -127 till 0 |
| `sensor_ok` | Gick sensorn att läsa | true eller false |
| `temp_c` | Temperatur | -40 till 80 |
| `rh_pct` | Relativ luftfuktighet | 0 till 100 |
| `error` | Felkod vid sensorfel | högst 64 tecken |

Meddelandet får vara högst 1 024 byte. Servern sätter tidsstämpeln när
meddelandet tas emot, eftersom Picon saknar batteriklocka.

### Gränsvärden

```json
{"v": 1,
 "temp_c": {"low_crit": 15.0, "low_warn": 18.0, "high_warn": 27.0, "high_crit": 32.0, "hysteresis": 0.5},
 "rh_pct": {"low_crit": 15.0, "low_warn": 25.0, "high_warn": 60.0, "high_crit": 70.0, "hysteresis": 2.0}}
```

Backend skickar meddelandet med retain när den ansluter och varje gång en
administratör ändrar gränserna. Brokern sparar det, så en nod som startar får
gällande gränser direkt.

### Behörigheter i brokern

Varje nod loggar in med sitt nod-id som användarnamn. ACL-filen använder
mönstret `%u` (användarnamnet), så en nod kan bara skriva till
`ssrms/v1/<sitt-id>/telemetry` och `.../status` och bara läsa gränsvärdena.
Backend har ett eget konto som får läsa alla noders ämnen och skriva
gränsvärden. Se [deployment/mosquitto/acl](../deployment/mosquitto/acl). Det
testas mot en riktig Mosquitto i `tests/integration/test_broker_acl.py`.

## Nodens tillstånd

```mermaid
stateDiagram-v2
  [*] --> Online: första mätvärdet
  Online --> Okänd: ingen data på 60 s
  Online --> Frånkopplad: Last Will "offline"
  Okänd --> Online: nytt mätvärde
  Frånkopplad --> Online: "online" eller nytt mätvärde
  Okänd --> Frånkopplad: Last Will "offline"
```

*Frånkopplad* betyder att brokern har sett anslutningen brytas. *Okänd*
betyder att servern inte vet: noden kan vara ansluten men ha slutat skicka,
eller så har brokern inte märkt avbrottet än. I båda fallen skapas ett
anslutningslarm och de senaste värdena visas som "senast kända", inte som aktuella.

Efter att backend har startats om väntar den en tidsgräns innan den larmar för
noder som inte har hört av sig, så att en omstart inte ger en våg av falska larm.

## Larm

```mermaid
stateDiagram-v2
  [*] --> Varning: värdet passerar varningsgränsen
  [*] --> Kritisk: värdet passerar kritisk gräns
  Varning --> Kritisk: eskalerat
  Kritisk --> Varning: nedgraderat (med hysteres)
  Varning --> Återställt: värdet normalt (med hysteres)
  Kritisk --> Återställt: värdet normalt
  Återställt --> [*]
```

- Ett larm per nod och storhet (temperatur, fukt, anslutning, sensor). Ett
  larm som ändrar nivå behåller sitt id, så historiken visar ett larm per händelse.
- Hysteres: ett aktivt varningslarm vid 27 °C med hysteres 0,5 ligger kvar tills
  temperaturen är under 26,5 °C.
- Kvittering ändrar inte larmet men visar vem som har sett det. Blir larmet
  värre tas kvitteringen bort.
- Aktiva larm sparas i databasen och läses in igen när backend startar.

Rumsstatus är det värsta aktiva larmet bland noderna. Om det finns minst en
riktig nod räknas bara riktiga noder, så att simulerad data aldrig påverkar
statusen för rummet. Svarar ingen nod är rumsstatusen *Okänd*.

## Flöden

### Mätvärde till dashboard

```mermaid
sequenceDiagram
  participant N as Nod
  participant M as Mosquitto
  participant B as MqttBridge (tråd)
  participant S as MonitorService
  participant D as SQLite
  participant H as EventHub
  participant W as Webbläsare
  N->>M: PUBLISH telemetry
  M->>B: PUBLISH telemetry
  B->>S: handle_telemetry()
  S->>S: kontrollera format, uppdatera nodstatus
  S->>D: spara mätvärde
  S->>S: AlarmEngine.evaluate_reading()
  S->>D: spara larm (om ändring)
  S->>H: publish(reading, alarm)
  H-->>W: WebSocket-meddelande
```

paho-mqtt kör i en egen tråd. EventHub lämnar över händelserna till FastAPI:s
asyncio-loop med `call_soon_threadsafe`, så att WebSocket-klienterna bara
används från en tråd.

### Nod tappar ström

```mermaid
sequenceDiagram
  participant N as Nod
  participant M as Mosquitto
  participant S as Backend
  participant W as Webbläsare
  N-xM: inga paket
  Note over M: keepalive 30 s × 1,5 passerar
  M->>S: PUBLISH status "offline" (Last Will)
  S->>S: nod Frånkopplad, anslutningslarm
  S->>W: node, alarm, room
```

## REST-API

All data kräver inloggning med sessionscookie. Interaktiv dokumentation finns
på `/api/docs` när `SSRMS_API_DOCS=true`.

| Metod och sökväg | Roll | Innehåll |
|---|---|---|
| `GET /api/health` | öppen | Status, version, databas och om MQTT är anslutet. Inga mätvärden. |
| `POST /api/auth/login` | öppen | Logga in, sätter cookie |
| `POST /api/auth/logout` | inloggad | Logga ut |
| `GET /api/auth/me` | läsare | Användarnamn och roll |
| `GET /api/overview` | läsare | Rumsstatus, noder, aktiva larm, gränsvärden |
| `GET /api/nodes` | läsare | Alla noder med status |
| `DELETE /api/nodes/{id}` | administratör | Ta bort nod (inte mätvärden) |
| `GET /api/readings?range=24h&node_id=` | läsare | Mätvärden grupperade per tidsintervall |
| `GET /api/readings.csv?range=24h&node_id=` | läsare | Alla enskilda mätvärden som CSV-fil (tid i UTC, daggpunkt med) |
| `GET /api/alarms?state=&limit=` | läsare | Larmhistorik |
| `POST /api/alarms/{id}/ack` | tekniker | Kvittera larm |
| `GET /api/thresholds` | läsare | Gränsvärden |
| `PUT /api/thresholds` | administratör | Ändra gränsvärden |
| `GET /api/audit` | administratör | Ändringslogg |
| `WS /api/ws` | läsare | Händelser i realtid |

`/api/readings` delar perioden i högst cirka 360 intervall och returnerar
medel och max per intervall. 30 dygn ger alltså punkter med två timmars
mellanrum, vilket räcker för en graf och håller svaren små.

### WebSocket-händelser

| `type` | När |
|---|---|
| `reading` | nytt mätvärde (med nodens nya status) |
| `node` | nod byter tillstånd |
| `node_removed` | nod borttagen |
| `alarm` | larm skapat, ändrat, kvitterat eller återställt |
| `room` | rumsstatus ändrad |
| `thresholds` | gränsvärden ändrade |
| `mqtt` | backend har tappat eller fått tillbaka kontakten med brokern |
| `ping` | var 25:e sekund, håller anslutningen vid liv genom proxyer |

## Databas

SQLite i WAL-läge, en fil.

| Tabell | Innehåll |
|---|---|
| `readings` | node_id, ts, temp_c, rh_pct, simulated. Index på (node_id, ts) och ts. |
| `nodes` | senaste status per nod, för att visa noder direkt efter omstart |
| `alarms` | alla larm, aktiva och historiska, med nuvarande och högsta nivå |
| `settings` | gränsvärden, med vem som ändrade och när |
| `users` | användarnamn, scrypt-hash, roll |
| `audit_log` | ändringslogg |

Med två noder och ett mätvärde var tionde sekund blir det cirka 17 000 rader per
dygn och cirka 520 000 rader på 30 dygn. Det är litet för SQLite.

## Säkerhet

| Hot | Skydd |
|---|---|
| Någon på nätet skickar falska mätvärden | Brokern kräver inloggning. ACL låser varje nod till sina egna ämnen. |
| Någon på nätet ändrar gränsvärden via MQTT | Bara backendens konto får skriva till `config/thresholds` |
| Lösenord avlyssnas på nätet | TLS förberett för MQTT (port 8883) och HTTPS via omvänd proxy. Inte provat än. |
| Gissning av lösenord | Spärr efter fem fel på fem minuter. scrypt gör varje försök långsamt. |
| Stöld av databasen | Lösenord lagras som saltad scrypt-hash |
| Stöld av sessionen via XSS | Cookien är HttpOnly. All text sätts med `textContent`. Strikt CSP utan inline-skript. |
| Förfalskade anrop från annan webbplats (CSRF) | SameSite=Strict och kontroll av Origin-huvudet på alla ändrande anrop och WebSocket |
| Hemligheter i Git | `.gitignore`, mallar med platshållare, servern vägrar starta med `byt-mig` som lösenord |

Säkerhetsbesluten motiveras i [10-tekniska-designbeslut.md](10-tekniska-designbeslut.md).
