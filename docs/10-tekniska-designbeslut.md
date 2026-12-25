# Tekniska designbeslut

Varje beslut skrivs som en kort ADR (Architecture Decision Record): vad som
skulle bestämmas, vilka alternativ som fanns, vad som valdes och vad det får
för följder. Besluten nedan togs under prototypen före kursstart och ska gås
igenom av gruppen i sprint 1. Ändras ett beslut skrivs en ny ADR som ersätter
den gamla, så att historiken finns kvar.

| Id | Beslut | Status |
|---|---|---|
| ADR-001 | MQTT mellan noder och server | Föreslaget |
| ADR-002 | Mosquitto lokalt på Pi Zero 2 W | Föreslaget |
| ADR-003 | MicroPython på noderna | Föreslaget |
| ADR-004 | Python och FastAPI i backend | Föreslaget |
| ADR-005 | SQLite för lagring | Föreslaget |
| ADR-006 | Dashboard utan ramverk och byggsteg | Föreslaget |
| ADR-007 | WebSocket för realtid | Föreslaget |
| ADR-008 | Larmen räknas i servern, noden bedömer lokalt för LED | Föreslaget |
| ADR-009 | Hysteres i stället för larmfördröjning | Föreslaget |
| ADR-010 | Last Will och tidsgräns för frånkopplade noder | Föreslaget |
| ADR-011 | Egen inloggning med signerad cookie | Föreslaget |
| ADR-012 | DHT22 som sensor | Föreslaget, provas först i sprint 1 |
| ADR-013 | Vakthund avstängd tills hårdvaran är provad | Föreslaget |
| ADR-014 | Simulerad data märks i hela kedjan | Föreslaget |
| ADR-015 | Servern sätter tidsstämplarna | Föreslaget |

---

## ADR-001 MQTT mellan noder och server

**Fråga.** Hur ska noderna skicka mätvärden till servern?

**Alternativ.**
- HTTP POST från noden till backend. Enkelt, inget extra program. Men servern
  märker inte att en nod har försvunnit förrän den har varit tyst länge, och
  servern kan inte skicka något till noden utan att noden frågar.
- CoAP. Litet och byggt för IoT, men få bibliotek för MicroPython och mindre känt.
- MQTT via en broker.

**Beslut.** MQTT.

**Skäl.** MQTT har funktioner som passar uppgiften direkt: *Last Will* talar om
att en nod har försvunnit, *retained* gör att en ny nod får gällande gränsvärden
direkt, och publicera och prenumerera gör att fler mottagare kan läggas till
utan att noderna ändras. Protokollet är standard i IoT och ingår i kursen.

**Följder.** Det krävs en broker som måste installeras, säkras och skötas.
`umqtt.simple` på Picon skickar inte keepalive själv, så firmware skickar PING
när det har varit tyst halva keepalive-tiden.

## ADR-002 Mosquitto lokalt på Pi Zero 2 W

**Alternativ.** Molnbroker (till exempel HiveMQ Cloud), EMQX lokalt, Mosquitto lokalt.

**Beslut.** Mosquitto på samma Pi som backend.

**Skäl.** Beställaren vill inte ha molntjänst eller löpande kostnad (NFR-07),
och övervakningen ska fungera även när internet ligger nere. Mosquitto är
litet, finns i Raspberry Pi OS och stöder lösenord, ACL och TLS. EMQX är
kraftfullare men behöver mer minne än Pi Zero 2 W har att avvara.

**Följder.** Brokern och backend är en gemensam felpunkt. Om Pi:n går sönder
slutar övervakningen. Det syns genom att lysdioderna på noderna börjar blinka,
och kan övervakas utifrån med `/api/health`.

## ADR-003 MicroPython på noderna

**Alternativ.** C/C++ med Pico SDK, Arduino-ramverket, MicroPython, CircuitPython.

**Beslut.** MicroPython.

**Skäl.** Gruppen kan Python. Koden blir kort och lätt att förklara. Logiken kan
skrivas så att den även går att köra med vanlig Python, vilket gör att 33
firmwaretester körs på datorn och i CI utan hårdvara. MicroPython har inbyggt
stöd för DHT22, Wi-Fi och PWM på Pico 2 W.

**Följder.** Mer minne och lägre fart än C, vilket inte spelar roll vid en
mätning var tionde sekund. Logiken skrivs med enkla konstruktioner som båda
Python-varianterna klarar. Det kontrolleras med `mpy-cross` i CI.

## ADR-004 Python och FastAPI i backend

**Alternativ.** Node-RED, Node.js med Express, Python med Flask, Python med FastAPI.

**Beslut.** Python med FastAPI, uvicorn och paho-mqtt.

**Skäl.** Node-RED går snabbast att komma igång med men flödena är svåra att
testa automatiskt och att granska i Git. Samma språk på nod och server gör att
gruppen kan arbeta i båda delarna. FastAPI ger kontroll av indata, inbyggd
API-dokumentation och WebSocket. Flask saknar inbyggt stöd för WebSocket.

**Följder.** Ett tiotal Python-paket måste installeras och hållas uppdaterade.
uvicorn behöver paketet `websockets` för att klara WebSocket, vilket upptäcktes
först i ett manuellt test (avvikelse A-01 i testprotokollet).

## ADR-005 SQLite för lagring

**Alternativ.** InfluxDB, PostgreSQL med TimescaleDB, SQLite, textfiler.

**Beslut.** SQLite i WAL-läge.

**Skäl.** Pi Zero 2 W har 512 MB minne. InfluxDB och PostgreSQL är byggda för
mycket större datamängder och tar en stor del av minnet bara för att köra.
Med två noder blir det cirka 520 000 rader på 30 dagar, vilket SQLite klarar
utan problem. Hela databasen är en fil som är lätt att säkerhetskopiera.

**Följder.** Bara en process kan skriva åt gången, vilket räcker här. Grafer
över långa perioder räknas om i SQL-frågan till högst cirka 360 punkter. Vid
många fler noder eller längre lagring bör beslutet omprövas.

## ADR-006 Dashboard utan ramverk och byggsteg

**Alternativ.** React eller Vue med byggverktyg, färdiga diagrambibliotek från CDN, ren HTML, CSS och JavaScript.

**Beslut.** Ren HTML, CSS och JavaScript med ES-moduler. Graferna ritas med
canvas i en egen liten modul.

**Skäl.** Systemet ska fungera utan internet, så inget får hämtas från CDN.
Utan byggsteg kan beställarens tekniker ändra en text direkt i filen. Sidan blir
liten och snabb på en svag server.

**Följder.** Mer egen kod för DOM och grafer. All text sätts med `textContent`
via hjälpfunktionen `h()`, vilket skyddar mot XSS utan ramverk.

## ADR-007 WebSocket för realtid

**Alternativ.** Fråga servern varannan sekund (polling), Server-Sent Events, WebSocket.

**Beslut.** WebSocket på `/api/ws`.

**Skäl.** Polling ger onödig last på Pi:n och upp till två sekunders fördröjning.
Server-Sent Events hade räckt eftersom data bara går åt ett håll, men FastAPI
har inbyggt stöd för WebSocket och det ingår i kursens innehåll.

**Följder.** Dashboarden måste ansluta igen själv efter avbrott, med växande
väntetid. Servern skickar ping var 25:e sekund så att proxyer inte stänger anslutningen.

## ADR-008 Larmen räknas i servern, noden bedömer lokalt för LED

**Fråga.** Var ska det avgöras om ett värde är för högt?

**Beslut.** Servern avgör larmen. Noden gör en egen enkel bedömning bara för lysdioden.

**Skäl.** Larm, historik och avisering ska ha en källa. Men lysdioden måste
visa rätt även när servern är nere, annars kan den inte varna lokalt just när
det behövs mest.

**Följder.** Två implementationer av nivålogiken som måste hållas lika. Noden
använder samma gränser och jämförelser men utan hysteres. Ett test
(`test_nodens_meddelande_godkänns_av_servern`) kontrollerar att nodens
meddelanden godkänns av servern.

## ADR-009 Hysteres i stället för larmfördröjning

**Alternativ.** Inget skydd, fördröjning (värdet måste ligga över gränsen i
till exempel fem minuter), hysteres.

**Beslut.** Hysteres, 0,5 °C och 2 % RH som standard, inställbart.

**Skäl.** En fördröjning gör att larmet kommer senare, vilket är fel när
temperaturen stiger snabbt vid kylfel. Hysteres larmar direkt men hindrar att
larmet slås av och på när värdet pendlar kring gränsen.

**Följder.** Ett larm ligger kvar en stund efter att värdet är nere under
gränsen. Det förklaras i dashboarden och i överlämningen. Fördröjning kan
läggas till senare om beställaren tycker att det larmar för ofta.

## ADR-010 Last Will och tidsgräns för frånkopplade noder

**Beslut.** Båda.

**Skäl.** Last Will märker när anslutningen bryts, inom cirka 45 sekunder
(1,5 gånger keepalive). Men en nod kan vara ansluten och ändå sluta skicka, till
exempel om sensorläsningen hänger sig. Tidsgränsen på 60 sekunder fångar det.

**Följder.** Två tillstånd att visa: *Frånkopplad* (brokern vet att anslutningen
bröts) och *Okänd* (servern har inte hört något). Efter omstart av servern
väntar den en tidsgräns innan den larmar, så att noderna hinner höra av sig.

## ADR-011 Egen inloggning med signerad cookie

**Alternativ.** HTTP Basic, JWT sparad i webbläsarens localStorage, inloggning
via Microsoft Entra ID eller annan OAuth-tjänst, sessionscookie.

**Beslut.** Användare i SQLite med lösenord hashade med scrypt. Efter
inloggning får webbläsaren en cookie med användarnamn och utgångstid, signerad
med HMAC-SHA256. Cookien är HttpOnly och SameSite=Strict.

**Skäl.** OAuth kräver internet och ett konto hos en extern tjänst. HTTP Basic
skickar lösenordet med varje anrop. En JWT i localStorage kan läsas av
JavaScript och stjälas vid XSS. scrypt finns i Pythons standardbibliotek och
gör varje gissning långsam.

**Följder.** Gruppen äger säkerhetskoden och måste testa den, vilket görs i
`test_auth.py` och `test_api.py`. Det går inte att logga ut en annan användares
session innan den går ut, förutom genom att byta `SSRMS_SECRET_KEY` vilket
loggar ut alla. Lösenordet går i klartext på nätet om inte HTTPS används, se
driftsättningsguiden.

## ADR-012 DHT22 som sensor

**Alternativ.**

| Sensor | Noggrannhet | Gränssnitt | Kommentar |
|---|---|---|---|
| DHT11 | ±2 °C, ±5 % RH | en tråd | billigast, klarar bara 20-80 % RH |
| DHT22 | ±0,5 °C, ±2-5 % RH | en tråd | vanlig i kit, stöd inbyggt i MicroPython |
| SHT31 / SHT40 | ±0,2-0,3 °C, ±1,5-2 % RH | I²C | noggrannare och stabilare, kräver drivrutin |
| BME280 | ±1 °C, ±3 % RH | I²C | mäter även lufttryck, värms upp lite av sig själv |

**Beslut.** DHT22, med SHT40 som reserv.

**Skäl.** Noggrannheten räcker för larmgränser med flera graders marginal.
Den finns i de flesta kit och kräver ingen extra drivrutin.

**Följder.** DHT22 kan läsas högst varannan sekund och är känslig för timing.
Enstaka fel ignoreras och tre fel i rad blir sensorlarm. Om sensorn visar sig
instabil på RP2350 byts den mot SHT40. Då ändras bara `ClimateSensor` i `hw.py`.

## ADR-013 Vakthund avstängd tills hårdvaran är provad

**Fråga.** Ska Picons hårdvaruvakthund användas?

**Beslut.** Ja, men avstängd som standard (`WATCHDOG = False`) tills noden har
körts på riktig hårdvara en längre tid.

**Skäl.** Vakthunden startar om Picon om huvudloopen hänger sig i mer än åtta
sekunder, vilket är bra i drift. Under utveckling gör den det svårt att komma åt
Picon, och den går inte att stänga av när den väl är startad. Wi-Fi-anslutningen
kan ta längre tid än åtta sekunder och måste först kontrolleras.

**Följder.** Firmware matar vakthunden i varje varv. Att slå på den är ett eget
testfall på hårdvaran.

## ADR-014 Simulerad data märks i hela kedjan

**Beslut.** Simulerad data har `"sim": true` i meddelandet, och nod-id som
börjar med `sim-` räknas alltid som simulerade. Servern sparar flaggan, visar
SIMULERAD i dashboarden, räknar inte simulerade noder i rumsstatusen när det
finns riktiga noder och vägrar ta emot simulerad data på en nod som har skickat
riktig data, eller tvärtom. Med `SSRMS_ALLOW_SIMULATED=false` kastas all simulerad data.

**Skäl.** Simulering behövs för utveckling och demo, men får aldrig kunna tas för riktiga mätningar.

**Följder.** Testprotokollet och skärmbilderna anger alltid om data är simulerad.

## ADR-015 Servern sätter tidsstämplarna

**Beslut.** Mätvärdets tid är när servern tog emot det.

**Skäl.** Picon har ingen batteriklocka. Den kan hämta tid via NTP, men det
kräver internet och ger en sak till som kan gå fel. Med ett mätvärde var tionde
sekund och en lokal broker är fördröjningen under en sekund.

**Följder.** Mätvärden som buffras under ett avbrott skulle få fel tid. Därför
buffrar noden inte, utan avbrottet syns som en lucka i grafen.
