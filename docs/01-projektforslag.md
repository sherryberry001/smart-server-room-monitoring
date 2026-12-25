# Projektförslag: Smart Server Room Monitoring System

| | |
|---|---|
| Kurs | Projekt 2, IOT25M, JENSEN Yrkeshögskola |
| Alternativ | 2, eget projekt (kräver godkännande av utbildaren 13 januari 2027) |
| Beställare | Fiktiv, se [02-bestallarprofil.md](02-bestallarprofil.md). Utbildaren spelar beställaren. |
| Period | 13 januari till 2 februari 2027, tre sprintar om en vecka |
| Status | Förslag. Ska kompletteras med skolans uppstartsmall och gruppens namn. |

## Bakgrund

Små och medelstora företag har ofta sina servrar, switchar och brandväggar i ett
litet rum eller ett skåp. Rummet kyls av en enkel split-AC eller av
ventilationen. När kylningen slutar fungera märks det först när utrustningen
stängs av av sig själv eller går sönder. Ingen tittar in i rummet varje dag.

Stora datacenter har övervakning inbyggd. För ett litet rum är kommersiella
system ofta dyra, kräver molntjänst med månadsavgift eller är svåra att
underhålla för en IT-avdelning på en eller två personer.

## Mål

Ett system som

1. mäter temperatur och luftfuktighet på en eller flera platser i rummet,
2. larmar i tid när värdena går utanför gränser som beställaren bestämmer,
3. larmar när en sensor slutar höra av sig, så att tystnad inte tolkas som att allt är bra,
4. visar läget och historiken i en webbläsare, även i mobilen,
5. går att installera, förstå och lämna över till beställarens IT-personal,
6. körs lokalt utan molntjänst och utan löpande kostnad.

## Avgränsning

Med i projektet: sensornoder, server, dashboard, larm, inloggning, dokumentation
och överlämning.

Inte med: styrning av kylning eller annan utrustning, SMS-gateway, mätning av el
eller fuktläckage, integration mot beställarens befintliga övervakning (kan bli
en senare etapp), molnlagring.

## Teknik i korthet

| Del | Val |
|---|---|
| Sensornod | Raspberry Pi Pico 2 W, DHT22, RGB-lysdiod, MicroPython |
| Kommunikation | Wi-Fi och MQTT via Mosquitto |
| Server | Raspberry Pi Zero 2 W, Raspberry Pi OS Lite |
| Backend | Python, FastAPI, paho-mqtt, SQLite |
| Dashboard | HTML, CSS, JavaScript utan ramverk, WebSocket för realtid |
| Test | pytest, simulator, GitHub Actions |

Valen motiveras i [10-tekniska-designbeslut.md](10-tekniska-designbeslut.md).

## Varför projektet passar kursen

Kursen handlar om att arbeta agilt mot en beställare och leverera något som går
att överlämna. Projektet har tydliga krav som beställaren kan prioritera om,
består av flera delar som kan fördelas i en grupp (firmware, backend, dashboard,
drift och test) och kan demonstreras live med riktig hårdvara och med simulator.

Det skiljer sig från Projekt 1 (ange gruppens tidigare projekt här) genom att
fokus ligger på helheten från krav till överlämning, inte på en enskild teknik.

## Förberedelse före kursstart

En prototyp av koden och ett utkast till dokumentationen togs fram i december 2026
som förberedelse, med hjälp av AI-verktyget Claude Code. Det redovisas öppet i
[17-ai-anvandning.md](17-ai-anvandning.md). Prototypen är tänkt som underlag för
sprintplaneringen. Gruppen ska gå igenom, testa på riktig hårdvara, ändra och
äga koden under sprintarna. Om utbildaren hellre vill att gruppen börjar från
noll går det att använda kravspecifikationen och backloggen utan koden.

## Resurser

| Resurs | Antal | Ungefärligt pris |
|---|---|---|
| Raspberry Pi Pico 2 WH | 2 | 90 kr styck |
| DHT22 (AM2302), gärna på kort med motstånd | 2 | 60 till 100 kr styck |
| RGB-lysdiod gemensam katod + 3 motstånd 220 Ω | 2 | några kronor |
| Raspberry Pi Zero 2 W + nätdel + microSD 16 GB | 1 | 400 kr |
| Kopplingsdäck och kablar | | finns i kursens kit |

Priserna är ungefärliga och ska kontrolleras mot leverantör.

## Öppna frågor till utbildaren

1. Godkänns ett eget projekt med fiktiv beställare som utbildaren spelar?
2. Får gruppen använda prototypen som startpunkt, eller ska den räknas som referens?
3. Hur stor grupp blir det, och hur vill utbildaren se den enskildes bidrag?
