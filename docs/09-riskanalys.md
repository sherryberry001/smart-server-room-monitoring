# Riskanalys

Sannolikhet (S) och konsekvens (K) bedöms 1 till 3. Riskvärdet är S × K.
Risker med värde 6 eller mer följs upp på varje sprintplanering. Kolumnen
*Status* uppdateras under projektet.

| Id | Risk | S | K | Värde | Åtgärd | Status |
|---|---|---|---|---|---|---|
| R-01 | Gruppen förstår inte prototypkoden och kan inte förklara eller ändra den | 2 | 3 | 6 | Kodgenomgång i sprint 1 där var och en går igenom en del och förklarar den för de andra. Varje del får en ansvarig. Alla ändringar via pull request med granskning. | Öppen |
| R-02 | Det blir svårt att visa den enskildes bidrag när mycket kod fanns före start | 3 | 2 | 6 | Ta upp med utbildaren vid uppstarten. Arbetsloggar per person, issues tilldelade per person, commits och pull requests i eget namn. | Öppen |
| R-03 | DHT22 fungerar inte stabilt med MicroPython på RP2350 | 2 | 3 | 6 | Prova första dagen i sprint 1. Firmware tål enstaka fel. Plan B är SHT31 eller SHT40 över I²C, se ADR-012. | Öppen |
| R-04 | Hårdvaran kommer sent eller går sönder | 2 | 2 | 4 | Simulatorn gör att backend och dashboard kan utvecklas utan hårdvara. Köp en extra sensor. | Öppen |
| R-05 | Skolans Wi-Fi blockerar MQTT eller isolerar klienter från varandra | 3 | 3 | 9 | Ta med en egen router eller använd mobil hotspot vid demo. Prova nätet i skolan i sprint 1. | Öppen |
| R-06 | Svag Wi-Fi-signal i serverrummet (metallrack, inga fönster) | 2 | 2 | 4 | Signalstyrkan visas i sensorstatusen. Flytta noden eller sätt en accesspunkt närmare. | Öppen |
| R-07 | microSD-kortet i Pi Zero 2 W slits ut eller blir korrupt | 2 | 3 | 6 | Nattlig säkerhetskopia (`ssrms-backup`), SQLite i WAL-läge, inga onödiga skrivningar. Rekommendera ett kort av industrikvalitet. | Öppen |
| R-08 | Lösenord eller nycklar hamnar på GitHub | 2 | 3 | 6 | `.gitignore`, mallar med platshållare, servern startar inte med standardlösenord. Granska varje pull request. Slå på GitHub secret scanning. | Öppen |
| R-09 | GitHub Actions startar inte på grund av kontots betalinställningar | 2 | 1 | 2 | Testerna går att köra lokalt med samma kommandon. Resultat förs in i testprotokollet. | Stängd |
| R-10 | Beställaren vill ha mer än som hinns (scope creep) | 3 | 2 | 6 | MoSCoW-prioritering, nya önskemål läggs i backloggen och prioriteras vid nästa sprintplanering, inte mitt i en sprint. | Öppen |
| R-11 | Många falsklarm gör att beställaren slutar bry sig om larmen | 2 | 3 | 6 | Hysteres, väntetid efter serveromstart, enstaka sensorfel ignoreras. Gränser stäms av med beställaren. | Öppen |
| R-12 | En gruppmedlem blir sjuk eller hoppar av | 2 | 2 | 4 | Allt arbete syns på tavlan och i repot. Ingen del har bara en person som förstår den. | Öppen |
| R-13 | Pi Zero 2 W orkar inte med backend och broker | 1 | 3 | 3 | Mät minne och CPU i HW-07. Backend är begränsad till 200 MB. Grafer räknas om till högst 360 punkter. | Öppen |
| R-14 | Strömavbrott slår ut både rummet och övervakningen | 2 | 2 | 4 | Allt startar av sig självt. Rekommendera att servern och noderna sitter på UPS:en. | Öppen |
| R-15 | Tre korta sprintar ger för lite tid för integration och test | 2 | 2 | 4 | Hela kedjan fungerar redan i simulering. Integrationstester körs vid varje push, inte bara i sprint 3. | Öppen |

## Riskmatris

| | K = 1 | K = 2 | K = 3 |
|---|---|---|---|
| **S = 3** | | R-02, R-10 | R-05 |
| **S = 2** | R-09 | R-04, R-06, R-12, R-14, R-15 | R-01, R-03, R-07, R-08, R-11 |
| **S = 1** | | | R-13 |

## Uppföljning

| Datum | Risk | Vad hände | Ny bedömning |
|---|---|---|---|
| 2026-12-25 | R-09 | Actions startade och gick igenom på det nya repot | Stängd |
| | | Fylls i under sprintarna | |
