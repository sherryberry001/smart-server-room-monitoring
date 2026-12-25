# Spårbarhet

Matrisen visar den röda tråden för varje krav: från krav till user story,
sprint, kod, test, leverans och överlämning. Den uppdateras vid varje sprint
review. Kolumnen *Leverans* får datum när beställaren har godkänt kravet.

```mermaid
flowchart LR
  K["Krav<br/>FR, NFR"] --> U["User story<br/>US"] --> B["Backlog<br/>prio, storlek"] --> S["Sprint<br/>1, 2, 3"]
  S --> I["Kod<br/>pull request"] --> T["Test<br/>AT, MT, HW"] --> L["Leverans<br/>sprint review"] --> O["Överlämning<br/>dokument"]
```

| Krav | User story | Sprint | Kod | Test | Leverans | Överlämning |
|---|---|---|---|---|---|---|
| FR-01 Mätning | US-01 | 1 | `firmware/lib/ssrms_node/app.py`, `hw.py` (`ClimateSensor`) | AT-14, HW-01 | Prototyp | Firmware-README |
| FR-02 Trådlös överföring | US-02, US-08 | 1 | `logic.build_telemetry`, `backend/ssrms/domain.parse_telemetry`, `mqtt_bridge.py` | AT-01, AT-15, AT-16, HW-01 | Prototyp | Systemarkitektur: MQTT |
| FR-03 Lagring | US-08, US-10 | 1, 2 | `storage.py`, `service.purge_old_readings` | AT-06 | Prototyp | Driftsättning: inställningar |
| FR-04 Aktuella värden och rumsstatus | US-09 | 2 | `service.room_status`, `GET /api/overview`, `frontend/js/app.js` | AT-11, MT-01 | Prototyp | README |
| FR-05 Grafer | US-10 | 2 | `storage.query_series`, `GET /api/readings`, `frontend/js/chart.js` | AT-06, AT-11, MT-01 | Prototyp | README |
| FR-06 Gränsvärden | US-14 | 2 | `domain.Thresholds`, `service.set_thresholds`, `PUT /api/thresholds`, `logic.parse_thresholds` | AT-02, AT-08, AT-16 | Prototyp | Överlämning: gränsvärden |
| FR-07 Larm med hysteres | US-05, US-11, US-12 | 1, 2 | `alarms.py` (`classify`, `AlarmEngine`) | AT-03, AT-04, HW-08 | Prototyp | Felsökning: larm |
| FR-08 Larmhistorik och kvittering | US-16 | 2 | `GET /api/alarms`, `POST /api/alarms/{id}/ack`, `Alarm.peak_severity`, `app.js` | AT-04, AT-11, AT-22 | Prototyp | README |
| FR-09 Statuslampa | US-03 | 1 | `logic.led_pattern`, `hw.RgbLed` | AT-13, AT-14, HW-02 | Prototyp | Felsökning: lysdioden |
| FR-10 Frånkopplade noder | US-13 | 2 | `nodes.py` (`NodeInfo.state`), `service._sync_node_state`, Last Will i `app.py` | AT-05, AT-16, HW-04 | Prototyp | Felsökning: noden |
| FR-11 Återanslutning | US-04, US-15 | 1, 2 | `logic.Backoff`, `mqtt_bridge.py`, `connectSocket` i `app.js` | AT-12, AT-14, HW-03 | Prototyp | Felsökning |
| FR-12 Realtid | US-15 | 2 | `events.py`, `WS /api/ws`, `onEvent` i `app.js` | AT-12, MT-01 | Prototyp | Systemarkitektur: WebSocket |
| FR-13 Inloggning och roller | US-19 | 3 | `auth.py`, `require()` i `api.py`, `cli.py` | AT-09 | Prototyp | Installation: användare |
| FR-14 Simulering | US-07 | 1 | `simulator/`, `service._accept_source` | AT-07 | Prototyp | README |
| FR-15 Webhook | US-20 | 3 | `notify.py` | AT-19, MT-05 | Prototyp | Driftsättning: avisering |
| FR-16 Sensorstatus | US-05, US-17 | 1, 2 | `nodes.py` (sekvensluckor, omstarter), `app.js` | AT-05, MT-01 | Prototyp | Felsökning: saknade meddelanden |
| FR-17 Hälsokontroll | US-21 | 3 | `GET /api/health` | AT-11 | Prototyp | Driftsättning: övervaka övervakningen |
| FR-18 CSV-export | US-26 | ej planerad | `GET /api/readings.csv`, `storage.iter_readings`, `updateCsvLink` i `app.js` | AT-20, MT-06 | Prototyp | Driftsättning: exportera mätvärden |
| FR-19 Daggpunkt | US-27 | ej planerad | `domain.dew_point_c`, `NodeInfo.to_dict`, nodkorten i `app.js` | AT-21, MT-01 | Prototyp | README |
| NFR-01 Säkerhet | US-06, US-19, US-28 | 1, 3 | `auth.py`, säkerhetsmellanlagret i `api.py`, `deployment/mosquitto/acl`, `config.validate`, `.gitignore` | AT-09, AT-10, AT-17, AT-18 | Prototyp, TLS ej provat | Driftsättning: HTTPS, TLS |
| NFR-02 Tillförlitlighet | US-21 | 3 | `Restart=on-failure` i systemd, `AlarmEngine.load_active`, väntetid i `service.py` | AT-04, AT-08, HW-05 | Delvis | Felsökning |
| NFR-03 Prestanda | US-11, US-15 | 2 | mätintervall 10 s, `query_series` | HW-07, HW-08 | Ej verifierat | |
| NFR-04 Resurser | US-23 | 3 | `MemoryMax=200M` | HW-06, HW-07 | Ej verifierat | Installation |
| NFR-05 Användbarhet | US-09, US-18 | 2 | `frontend/css/app.css` | MT-02, MT-03 | Prototyp | |
| NFR-06 Underhållbarhet | US-23, US-24, US-25 | 3 | `tests/`, `.github/workflows/ci.yml`, `docs/` | AT-18 | Prototyp | Hela `docs/` |
| NFR-07 Kostnad | alla | | lokal broker, ingen molntjänst | granskning | Uppfyllt i design | Överlämning |
| NFR-08 Integritet | US-19, US-22 | 3 | tabellerna `users`, `audit_log` | granskning | Uppfyllt i design | Överlämning: konton |
| NFR-09 Spårbarhet i systemet | US-22 | 3 | `storage.audit`, `GET /api/audit` | AT-08 | Prototyp | Driftsättning: användare |
| NFR-10 Tillgänglighet | US-09, US-10, US-18 | 2 | tabellvy, ikon och text, `forced-colors` i CSS | MT-01, MT-03 | Delvis | |

## Omvänd kontroll

Varje user story ska höra till minst ett krav, och varje testfall till minst
en story. Det kontrolleras vid sprintplaneringen.

| Kontroll | Resultat 2026-12-25 |
|---|---|
| User story utan krav | Inga |
| Must-krav utan user story | Inga |
| Must-krav utan testfall | Inga |
| Testfall utan krav | Inga |
| Krav som bara verifieras på hårdvara som inte är provad | FR-01, FR-09, NFR-03, NFR-04 (delvis) |
