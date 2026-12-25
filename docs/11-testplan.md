# Testplan

## Syfte

Visa att systemet uppfyller kraven i [04-kravspecifikation.md](04-kravspecifikation.md)
och hitta fel så tidigt som möjligt. Varje testfall har ett id som används i
kravspecifikationen, user stories och spårbarhetsmatrisen.

## Testnivåer

| Nivå | Vad | Hur | När |
|---|---|---|---|
| Enhetstest | Enskilda funktioner: tolkning, larmlogik, hysteres, nodstatus, inloggning, firmwarelogik | pytest, låtsasklocka, låtsashårdvara | Vid varje ändring, lokalt och i CI |
| Komponenttest | Backend som helhet via API och WebSocket, firmwarens huvudloop | pytest med FastAPI:s testklient, riktig uvicorn-server | Vid varje ändring |
| Integrationstest | Backend, simulator och firmware-format mot en riktig Mosquitto | pytest mot Mosquitto i Docker | I CI och före varje sprint review |
| Säkerhetstest | Brokerns inloggning och ACL med samma konfiguration som i drift | pytest mot Mosquitto i Docker | I CI |
| Statisk kontroll | Stil och vanliga fel, MicroPython-syntax, skalskript | ruff, mpy-cross, shellcheck | I CI |
| Systemtest manuellt | Dashboarden i webbläsare med simulator | Testfall MT nedan | Före varje sprint review |
| Hårdvarutest | Riktiga noder och server | Testfall HW nedan | Sprint 1 till 3 |
| Acceptanstest | Beställaren provar | Demo vid sprint review | Varje sprint review |

## Testmiljöer

| Miljö | Innehåll |
|---|---|
| Utvecklardator | Python 3.11 eller senare, Docker för Mosquitto, simulator |
| CI | GitHub Actions, Ubuntu, Python 3.11 och 3.13, Mosquitto 2 i Docker |
| Labb | Pi Zero 2 W med Raspberry Pi OS Lite, två Pico 2 W med DHT22, egen router |

## Automatiska testfall

Testfilerna ligger i [tests/](../tests/). Namnen på testfunktionerna är skrivna
som meningar så att de går att läsa som en specifikation.

| Id | Område | Testfil och funktioner | Krav |
|---|---|---|---|
| AT-01 | Tolkning och kontroll av telemetri | `backend/test_domain.py`: giltig, ogiltig, nod-id, sensorfel | FR-02 |
| AT-02 | Kontroll av gränsvärden | `backend/test_domain.py`: gränsvärden; `backend/test_api.py`: `test_ogiltiga_gränsvärden_ger_422_med_förklaring` | FR-06 |
| AT-03 | Larmnivå och hysteres | `backend/test_alarms.py`: rå nivå, hysteres, sidbyte, pendlande värde | FR-07 |
| AT-04 | Larmens livscykel | `backend/test_alarms.py`: skapas, eskaleras, återställs, sensorfel, kvittering, omstart | FR-07, FR-08, NFR-02 |
| AT-05 | Nodstatus och frånkoppling | `backend/test_nodes.py`; `backend/test_service.py`: tyst nod, Last Will, omstart, sekvensluckor | FR-10, FR-16 |
| AT-06 | Lagring och rensning | `backend/test_storage.py` | FR-03, FR-05 |
| AT-07 | Simulering hålls isär | `backend/test_service.py`: simulerad*; `backend/test_domain.py`: simuleringsflaggan; `simulator/test_simulator_scenarios.py` | FR-14 |
| AT-08 | Gränsvärden sparas, loggas och skickas ut | `backend/test_service.py`: `test_nya_gränsvärden_sparas_loggas_och_publiceras`, `test_gränsvärden_överlever_omstart`; `backend/test_api.py`: `test_admin_ändrar_gränsvärden` | FR-06, NFR-02, NFR-09 |
| AT-09 | Inloggning, session och roller | `backend/test_auth.py`; `backend/test_api.py`: inloggning, cookie, spärr, roller | FR-13, NFR-01 |
| AT-10 | Skydd i webben | `backend/test_api.py`: `test_anrop_från_annat_ursprung_stoppas`, `test_säkerhetshuvuden`, `test_websocket_kräver_inloggning` | NFR-01 |
| AT-11 | API för dashboarden | `backend/test_api.py`: översikt, historik, larmhistorik, hälsokontroll, borttagning, dashboarden serveras | FR-04, FR-05, FR-08, FR-16, FR-17 |
| AT-12 | Realtid | `backend/test_api.py`: `test_websocket_skickar_mätvärden_i_realtid`; `backend/test_server_smoke.py` | FR-11, FR-12 |
| AT-13 | Firmwarens logik | `firmware/test_firmware_logic.py` | FR-01, FR-09 |
| AT-14 | Firmwarens huvudloop med låtsashårdvara | `firmware/test_firmware_app.py` | FR-01, FR-09, FR-11 |
| AT-15 | Samma format i nod, simulator och server | `firmware/test_firmware_logic.py`: `test_nodens_meddelande_godkänns_av_servern`; `simulator/test_simulator_scenarios.py`: `test_simulerad_payload_godkänns_och_märks_av_servern` | FR-02 |
| AT-16 | Hela kedjan via riktig broker | `integration/test_mqtt_integration.py` | FR-02, FR-06, FR-07, FR-10, FR-14 |
| AT-17 | Brokerns inloggning och ACL | `integration/test_broker_acl.py` | NFR-01 |
| AT-18 | Statisk kontroll | `ruff check`, `ruff format --check`, `mpy-cross` på all firmware, `shellcheck` på skripten | NFR-06 |
| AT-19 | Avisering via webhook | `backend/test_notify.py`, mot en lokal HTTP-server | FR-15 |
| AT-20 | CSV-export | `backend/test_api.py`: `test_csv_export_*`; `backend/test_storage.py`: `test_export_läser_alla_mätvärden_i_ordning_över_flera_omgångar` | FR-18 |
| AT-21 | Daggpunkt | `backend/test_domain.py`: `test_daggpunkt_*` (referensvärden ur tabeller); `backend/test_nodes.py`; `backend/test_api.py` | FR-19 |
| AT-22 | Högsta larmnivå och uppgradering av gammal databas | `backend/test_alarms.py`: `test_larmet_minns_den_högsta_nivån_det_nått`; `backend/test_storage.py`: `test_databas_från_version_1_*` | FR-08 |

## Manuella testfall

| Id | Testfall | Steg | Förväntat resultat |
|---|---|---|---|
| MT-01 | Dashboarden med simulator | Starta broker, backend och `simulate.py --nodes 3`. Logga in. Gå igenom alla flikar. | Noder visas med värden, rumsstatus stämmer med larmen, grafer och tabell visar data, inga fel i webbläsarens konsol |
| MT-02 | Mobil | Samma som MT-01 i en smal webbläsare (360 till 500 px) eller i en telefon | Allt går att läsa och använda utan att scrolla i sidled |
| MT-03 | Ljust och mörkt läge | Byt läge med knappen. Ladda om. | Läget byts, graferna ritas om med rätt färger, valet finns kvar efter omladdning |
| MT-04 | Bortfall och återkomst | Kör simulatorn med en nod i scenariot `bortfall` | Noden blir Frånkopplad, larm skapas, noden blir Online och larmet återställs när den kommer tillbaka |
| MT-05 | Webhook mot riktig tjänst | Sätt `SSRMS_WEBHOOK_URL` till ett ntfy-ämne eller ett Teams-arbetsflöde. Skapa ett larm med simulatorn. | Meddelande kommer fram med nod, nivå, värde och gräns |
| MT-06 | CSV-export | Välj 1 h och en nod under *Historik*, klicka *Ladda ner CSV*. Öppna filen i en texteditor och i Excel (importguiden). | Rubrikrad och en rad per mätvärde. Kolumner och värden stämmer med dashboardens tabellvy. |

## Hårdvarutester

| Id | Testfall | Steg | Förväntat resultat |
|---|---|---|---|
| HW-01 | Mätning och överföring | Koppla enligt kopplingsschemat, flasha, starta. Jämför med en referenstermometer i 30 minuter. | Värden i dashboarden var tionde sekund. Avvikelse högst ±1 °C och ±5 % RH. |
| HW-02 | Lysdioden | Ändra gränserna så att nodens värde hamnar i varning, sedan kritisk. Dra ur sensorns datakabel. | Gult, rött, lila efter cirka 30 sekunder. Blått vid start. |
| HW-03 | Wi-Fi försvinner | Stäng av routerns Wi-Fi i två minuter, slå på igen | Lysdioden blinkar, noden ansluter igen inom en minut efter att Wi-Fi är tillbaka |
| HW-04 | Noden tappar ström | Dra ur nodens USB-kabel | Noden visas som Frånkopplad och larm skapas inom cirka 45 sekunder |
| HW-05 | Strömavbrott för allt | Bryt strömmen till server och noder samtidigt, slå på igen | Allt är igång inom fem minuter utan att någon gör något. Gränsvärden och aktiva larm finns kvar. |
| HW-06 | Installation | Kör `install.sh` på en nyinstallerad Pi Zero 2 W enligt installationsguiden | Installationen går igenom, hälsokontrollen svarar, dashboarden går att logga in på |
| HW-07 | Långtidstest | Kör två noder i 24 timmar. Mät minne och CPU med `systemctl status` och `top`. | Inga omstarter, minne under 200 MB, inga sekvensluckor utöver enstaka |
| HW-08 | Uppvärmning | Värm sensorn försiktigt med handen eller en hårtork på avstånd | Varningslarm inom 30 sekunder efter att värdet passerat gränsen, återställs när det svalnat |
| HW-09 | Signal i rummet | Placera noden där den ska sitta i drift | Signalstyrka bättre än -75 dBm |
| HW-10 | Vakthund | Slå på `WATCHDOG` och kör noden en timme. Avbryt sedan loopen med en avsiktlig oändlig loop. | Ingen omstart under normal drift. Omstart inom cirka åtta sekunder när loopen hänger sig. |

## Starta och sluta testa

**Testet får starta** när koden finns i en gren, kompilerar och CI är grön.

**En sprint är klar för review** när alla automatiska tester är gröna, de
manuella testfallen för sprintens stories är gjorda och resultatet är fört in
i testprotokollet.

**Ett fel** förs in som issue med etiketten `bugg` och som avvikelse i
testprotokollet. Fel som påverkar ett Must-krav ska vara rättade före sprint review.

## Så kör du testerna

```bash
.venv/bin/pytest                                   # allt som inte kräver broker
.venv/bin/ruff check . && .venv/bin/ruff format --check .

# Integration mot broker utan inloggning
docker run -d --rm --name ssrms-mqtt-dev -p 18830:1883 eclipse-mosquitto:2 \
  mosquitto -c /mosquitto-no-auth.conf
SSRMS_TEST_MQTT_HOST=localhost SSRMS_TEST_MQTT_PORT=18830 .venv/bin/pytest tests/integration

# Brokerns behörigheter med repots riktiga konfiguration
tests/integration/start_acl_broker.sh 18831
SSRMS_TEST_ACL_HOST=localhost SSRMS_TEST_ACL_PORT=18831 .venv/bin/pytest tests/integration/test_broker_acl.py
```

Utan miljövariablerna hoppas integrationstesterna över och visas som *skipped*.
