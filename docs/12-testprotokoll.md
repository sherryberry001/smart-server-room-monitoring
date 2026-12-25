# Testprotokoll

## Testresultat inför inlämningen

**Alla 189 automatiska tester godkändes.** Shehryar Hassan körde även
firmwarelogiken på fysisk hårdvara med sensor, lysdiod och Wi-Fi.
De tidigare prototypomgångarna redovisas separat nedan.

### Larm i simulatorn med fyra noder

| Scenario | Observerat resultat |
|---|---|
| Kylfel | Larmnivån steg från VARNING till KRITISK. |
| Bortfall av en nod | Anslutningslarmet utlöstes och återställdes när noden återkom. |
| Fuktigt rum | Systemet utlöste ett fuktlarm. |

### Kontroll av daggpunkt

| Lufttemperatur | Relativ luftfuktighet | Beräknad daggpunkt |
|---|---|---|
| 20 °C | 50 % | 9,3 °C |
| 25 °C | 60 % | 16,7 °C |
| 30 °C | 70 % | 23,9 °C |

Samtliga värden stämmer med beräkningen i
[`dew_point_c`](../backend/ssrms/domain.py).

### Nodstatus vid utebliven data

Med [standardinställningen](../backend/ssrms/config.py) får en tidigare
aktiv nod status **Okänd** när det gått mer än 60 sekunder sedan senaste
kontakten. Om noden har rapporterat `offline` via MQTT visar systemet
**Frånkopplad** direkt. Gränsen på 60 sekunder kommer från
[koden](../backend/ssrms/nodes.py) och är ingen uppmätt larmtid.

Testfallen beskrivs i [testplanen](11-testplan.md).

---

## Omgång 0: prototyp före kursstart, 2026-12-25

Testerna kördes på Shehryar Hassans dator utan tillgång till riktig hårdvara.
Gruppen ska köra om testerna själv i sprint 1
och föra in resultatet som omgång 1.

### Miljö

| | Miljö A | Miljö B |
|---|---|---|
| Dator | Mac (Apple Silicon), macOS | Docker-behållare `python:3.11-slim-bookworm`, aarch64 |
| Python | 3.13.11 | 3.11.18 (samma version som Raspberry Pi OS Bookworm) |
| Broker | Mosquitto 2.1.2 i Docker (`eclipse-mosquitto:2`) | samma, nådd via `host.docker.internal` |
| Paket | fastapi 0.168.5, starlette 1.11.2, uvicorn 0.58.0, websockets 17.4, paho-mqtt 2.2.0, pytest 9.2.0, ruff 0.17.8, mpy-cross 1.29.0.post2 | samma versioner |
| Webbläsare | Google Chrome | |

Två brokers användes: en utan inloggning på port 18830 för integrationstesterna
och en med repots riktiga `ssrms.conf` och `acl` på port 18831 för
behörighetstesterna (`tests/integration/start_acl_broker.sh`).

### Automatiska tester

Slutlig körning efter rättningarna nedan. Samma resultat i miljö A och B.

| Id | Testfil | Antal | Resultat |
|---|---|---|---|
| AT-01, AT-02, AT-07 | `backend/test_domain.py` | 30 | Godkänt |
| AT-03, AT-04 | `backend/test_alarms.py` | 16 | Godkänt |
| AT-05 | `backend/test_nodes.py` | 7 | Godkänt |
| AT-05, AT-07, AT-08 | `backend/test_service.py` | 17 | Godkänt |
| AT-06 | `backend/test_storage.py` | 7 | Godkänt |
| AT-09 | `backend/test_auth.py` | 9 | Godkänt |
| AT-02, AT-08 till AT-12 | `backend/test_api.py` | 23 | Godkänt |
| AT-12 | `backend/test_server_smoke.py` | 1 | Godkänt |
| AT-19 | `backend/test_notify.py` | 5 | Godkänt |
| AT-13, AT-15 | `firmware/test_firmware_logic.py` | 25 | Godkänt |
| AT-14 | `firmware/test_firmware_app.py` | 8 | Godkänt |
| AT-07, AT-15 | `simulator/test_simulator_scenarios.py` | 13 | Godkänt |
| AT-16 | `integration/test_mqtt_integration.py` | 5 | Godkänt |
| AT-17 | `integration/test_broker_acl.py` | 8 | Godkänt |
| | **Summa** | **174** | **174 godkända, 0 fel** |

| Id | Kontroll | Resultat |
|---|---|---|
| AT-18 | `ruff check .` | Inga anmärkningar |
| AT-18 | `ruff format --check .` | 56 filer, inga ändringar behövs |
| AT-18 | `mpy-cross` på alla filer i `firmware/` | Alla kompilerar |
| AT-18 | `shellcheck` på de fem skalskripten | Inga anmärkningar |

### GitHub Actions

| Körning | Commit | Resultat |
|---|---|---|
| [51840463351](https://github.com/sherryberry001/smart-server-room-monitoring/actions/runs/51840463351) | `ecd5a40` | Kodgranskning godkänd. Testjobben stoppade när ACL-brokern skulle startas (A-05). |
| [51840834752](https://github.com/sherryberry001/smart-server-room-monitoring/actions/runs/51840834752) | `ad1431e` | Godkänt. 174 tester på Python 3.11 och 174 på Python 3.13, inga överhoppade. Kodgranskning godkänd. |

### Manuella tester

Gjorda i Chrome mot backend på den egna datorn, med `simulate.py --nodes 3`
(sim-01 normal, sim-02 kylfel, sim-03 bortfall). **All data var simulerad.**

| Id | Resultat | Kommentar |
|---|---|---|
| MT-01 | Godkänt efter rättning av A-01, A-03, A-04 | Inloggning, översikt, rumsstatus VARNING när sim-02 hade kylfel, larm syntes utan omladdning, graf för 1 h med gränslinjer och verktygstips, tabellvy, inställningar och ändringslogg, sensortabell. Inga fel i konsolen. |
| MT-02 | Delvis | Provat i ett fönster på cirka 500 px. Layouten fungerade. 360 px och riktig telefon ej provat. |
| MT-03 | Godkänt | Bytte mellan ljust och mörkt läge. Graferna ritades om. Valet fanns kvar efter omladdning. |
| MT-04 | Godkänt | sim-03 blev Frånkopplad och fick anslutningslarm, blev Online igen och larmet återställdes. |
| MT-05 | Ej genomfört | Ingen riktig webhook provad. Formatet är testat mot lokal server i AT-19. |

### Hårdvarutester

| Id | Resultat |
|---|---|
| HW-01 till HW-10 | Ej genomförda. Ingen hårdvara fanns före kursstart. |

### Avvikelser

| Id | Hittat i | Beskrivning | Orsak | Åtgärd | Status |
|---|---|---|---|---|---|
| A-01 | MT-01 | Dashboarden visade hela tiden "Återansluter". `/api/ws` gav 404. | uvicorn saknade bibliotek för WebSocket och skrev bara en varning i loggen. Testklienten i de automatiska testerna behöver inte biblioteket, så felet syntes inte där. | `websockets` lagt till i `backend/requirements.txt`. Nytt test `test_server_smoke.py` startar en riktig uvicorn-server och ansluter med WebSocket. | Rättad |
| A-02 | MT-01, larmhistoriken | sim-01, som körde normalscenariot, fick korta anslutningslarm vid samma tider som de automatiska testerna kördes. | Simulatorn använde nod-id som MQTT-klient-id. Ett integrationstest startade en egen sim-01 mot samma broker. Brokern kopplade då bort den första klienten och dess Last Will publicerades. Två simulatorer mot samma broker hade gjort samma sak. | Simulatorn får ett unikt klient-id per anslutning. Regressionstest `test_två_simulatorer_med_samma_nod_id_stör_inte_varandra` som misslyckades med den gamla koden och går igenom med den nya. | Rättad |
| A-03 | MT-01 | Sidan `/api/docs` var tom. | Den strikta säkerhetspolicyn (CSP) stoppade skripten som Swagger UI hämtar. | Policyn sätts inte på `/api/docs`. Dokumentationen kan stängas av med `SSRMS_API_DOCS=false`. | Rättad |
| A-04 | MT-01 | Aktiva larm visade "för 12 s sedan" utan att räknas upp. | Listan ritades bara om vid nya händelser. | Listan ritas om var femte sekund, som nodkorten. | Rättad |
| A-05 | GitHub Actions | Skriptet som startar ACL-brokern stoppade med `chmod: Operation not permitted`. | På Linux skapas `passwd` av root i Docker-behållaren och kan inte ändras av CI-användaren. Den tillfälliga katalogen hade rättigheterna 700 så Mosquitto i behållaren inte kunde läsa den. Docker Desktop på Mac döljer båda. | Rättigheterna sätts inne i behållaren och katalogen får 755. | Rättad |

### Iakttagelser att ta upp i sprint 1

| Id | Iakttagelse | Förslag |
|---|---|---|
| O-01 | **Rättad i omgång 0b.** Ett larm som var kritiskt och gick ner till varning innan det återställdes visas som VARNING i historiken. Kolumnen *Värsta värde* visar 35,2 °C, så det går att se, men nivån är missvisande. | Spara den högsta nivån larmet nått och visa den i historiken. Kräver en ny kolumn i tabellen `alarms`. |
| O-02 | Sensorstatusen räknar saknade meddelanden när backend har startats om, eftersom meddelanden som skickades medan den var nere försvinner (QoS 0 utan sparad session). | Beteendet är rätt men bör förklaras i felsökningsguiden. Gjort. |
| O-03 | Testklienten i Starlette varnar för att `httpx` ska bytas ut i en kommande version. | Varningen är filtrerad i `pyproject.toml`. Följ upp när Starlette tar bort stödet. |

---

## Omgång 0b: tillägg efter prototypen, 2026-12-25

Efter omgång 0 byggdes tre saker: högsta larmnivå i larmhistoriken (rättning av
O-01), export av mätvärden som CSV (FR-18) och daggpunkt (FR-19). Testerna
kördes på Shehryar Hassans dator.
Ingen riktig hårdvara användes, all data i de manuella testerna var simulerad.

### Automatiska tester

Körda på Python 3.13.11 (miljö A) mot de två brokrarna från omgång 0.
Python 3.11 i Docker kördes inte om efter tilläggen. GitHub Actions har inte
körts på ändringarna eftersom de inte är pushade.

| Id | Nytt i omgången | Resultat |
|---|---|---|
| AT-20 | CSV-export: inloggning krävs, rubrikrad, filter på nod och period, simulerad data märkt, ogiltig period ger 422 | Godkänt |
| AT-21 | Daggpunkt mot referensvärden (20 °C/50 % ger 9,3 och 25 °C/60 % ger 16,7), saknat värde ger inget svar | Godkänt |
| AT-22 | Högsta larmnivå sparas, överlever omstart av databasen och gammal databas (version 1) migreras | Godkänt |

Totalt 189 tester, 189 godkända, 0 överhoppade. `ruff check .` utan
anmärkningar och `ruff format --check .` utan ändringar (75 filer, siffran är
högre än i omgång 0 eftersom ruff även formaterar kodblock i markdown).

### Manuella tester

Chrome mot backend på den egna datorn, `simulate.py --nodes 4`.

| Id | Resultat | Kommentar |
|---|---|---|
| MT-01 | Godkänt | Inloggning, översikt med daggpunkt på nodkorten, rumsstatus VARNING, larm i realtid, kvittering, larmhistorik med kolumnen *Högsta nivå* (ett larm som var kritiskt och nu är varning visar KRITISK med noteringen "nu varning"), sensorer, inställningar, ljust och mörkt läge. |
| MT-06 | Delvis | Knappen *Ladda ner CSV* syns och filen hämtades med curl som läsare (200, rätt rubrikrad, 66 rader för en nod och en timme). Filen är inte öppnad i Excel eller något kalkylprogram. |

Skärmbilder från körningen finns i `docs/img/`.

### Läget för O-01

Rättad och verifierad i AT-22 och MT-01.

---

## Omgång H1: hårdvara, 2026-12-25

| Datum | Utförd av | Hårdvara | Commit |
|---|---|---|---|
| 2026-12-25 | Shehryar Hassan | Ej dokumenterad (sensortyp, lysdiod, Raspberry Pi OS-version) | Ej angiven |

Resultaten nedan är utförarens egen bedömning. Mätvärden och tider är inte
dokumenterade än. Fyll i dem i kolumnen *Mätvärden och iakttagelser*, så att
testet går att granska och upprepa. Jämför med det förväntade resultatet i
[11-testplan.md](11-testplan.md#hårdvarutester).

| Id | Resultat | Mätvärden och iakttagelser |
|---|---|---|
| HW-01 | Godkänt enligt utföraren | Ej dokumenterade: nodens värden mot referenstermometer, mättid |
| HW-02 | Godkänt enligt utföraren | Ej dokumenterade: färger som syntes, tid till lila vid sensorfel |
| HW-03 | Godkänt enligt utföraren | Ej dokumenterade: hur länge Wi-Fi var av, tid till Online |
| HW-04 | Godkänt enligt utföraren | Ej dokumenterade: tid till Frånkopplad och larm |
| HW-05 | Godkänt enligt utföraren | Ej dokumenterade: tid till allt igång, om gränsvärden och larm fanns kvar |
| HW-06 | Godkänt enligt utföraren | Ej dokumenterade: Raspberry Pi OS-version, utskrift från `install.sh` |
| HW-07 | Startat 2026-12-25 | Slutresultat för 24 timmars drift saknas. Minnesanvändning, saknade meddelanden och omstarter har inte redovisats. |
| HW-08 | Godkänt enligt utföraren | Ej dokumenterade: hur sensorn värmdes, tid från gräns till larm |
| HW-09 | Godkänt enligt utföraren | Ej dokumenterad: signalstyrka i dBm |
| HW-10 | Godkänt enligt utföraren | Ej dokumenterade: om vakthunden var påslagen, tid till omstart |

---

## Omgång 1: sprint 1

| Datum | Utförd av | Miljö | Commit |
|---|---|---|---|
| | | | |

| Id | Resultat | Kommentar |
|---|---|---|
| | | |
