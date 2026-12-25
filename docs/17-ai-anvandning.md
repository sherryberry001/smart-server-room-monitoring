# AI-användning

Kursen tillåter AI-verktyg, men den studerande ska förstå och kunna förklara
all kod och beskriva hur AI har använts. Det här dokumentet redovisar det.

## Före kursstart: prototyp, 25 december 2026

**Verktyg.** Claude Code från Anthropic (modell Claude Opus 5.5), i VS Code på
Shehryar Hassans dator.

**Underlag.** Shehryar gav verktyget kursens kunskapskontroll och
kursplanering samt en egen beskrivning av projektet: teknikval (Pico 2 W,
Pi Zero 2 W, MQTT, Python), funktioner i dashboarden, krav på GitHub-struktur,
sprintindelning, dokumentlista och arbetsprinciper. Bland principerna fanns att
inga testresultat, möten, arbetsloggar, kundåterkopplingar eller hårdvarutester
fick hittas på, och att inga riktiga kunduppgifter fick användas.

**Vad AI gjorde.**

| Del | Vad |
|---|---|
| Kod | Skrev backend, firmware, dashboard, simulator, installationsskript och automatiska tester |
| Test | Körde testerna på datorn och i Docker, startade Mosquitto i Docker, provade dashboarden i webbläsaren med simulerad data |
| Fel | Hittade och rättade felen A-01 till A-05 i testprotokollet |
| Dokument | Skrev utkasten i `docs/`, README, mallar och GitHub-mallar |
| Git | Gjorde de första commitarna i Shehryars namn och skapade repot på GitHub |

**Vad AI inte gjorde.** Inga hårdvarutester (det fanns ingen hårdvara), inga
möten, ingen kontakt med beställare eller utbildare, inga arbetsloggar och ingen
återkoppling. Beställaren i [02-bestallarprofil.md](02-bestallarprofil.md) är
påhittad och markerad som fiktiv. Testprotokollet innehåller bara det som
faktiskt kördes, med datum och miljö.

**Var AI hade fel.** Det här är exempel från prototyparbetet som visar varför
allt måste kontrolleras:

- De automatiska testerna gick igenom, men dashboarden fungerade ändå inte i
  webbläsaren eftersom ett paket saknades (A-01). Felet syntes först vid manuellt test.
- Ett integrationstest störde den simulator som redan körde, på grund av
  samma MQTT-klient-id (A-02). Det syntes som konstiga larm i larmhistoriken.
- CI på GitHub stoppade på filrättigheter som Docker Desktop på Mac döljer
  (A-05). Lokalt hade allt gått igenom.
- I ett nyskrivet test förväntade sig AI fel skiftläge på en text. Testet
  rättades, inte koden.
- Utkasten till user stories påstod att inloggningsspärren gällde per
  användarnamn och att larmhistoriken visade högsta värdet. Koden spärrade per
  användarnamn och adress, och historiken saknade kolumnen. Texten rättades och
  kolumnen lades till.

## Vad Shehryar behöver göra

AI-verktyget har gjort mycket av arbetet före kursstart. För att det ska vara
Shehryars och gruppens eget arbete behövs följande, och det redovisas i
arbetsloggen:

1. Läsa igenom koden och kunna förklara varje del: hur ett mätvärde går från
   sensorn till grafen, hur hysteresen fungerar, hur inloggningen fungerar,
   varför brokern har ACL.
2. Köra testerna själv och prova systemet på riktig hårdvara.
3. Gå igenom designbesluten i [10-tekniska-designbeslut.md](10-tekniska-designbeslut.md)
   och ändra dem som gruppen inte håller med om.
4. Berätta öppet för utbildaren vid uppstarten att det finns en prototyp och
   hur den togs fram, och fråga hur den får användas.
5. Fördela delarna i gruppen så att varje person äger och förbättrar en del.

## Under kursen

AI-användning under sprintarna förs in löpande i [mallar/ai-logg.md](mallar/ai-logg.md),
en tabell per person. Där står vad verktyget användes till, vad som
kontrollerades och vad som ändrades. Den sammanfattas här vid kursens slut.

| Sprint | Sammanfattning |
|---|---|
| 1 | [fylls i] |
| 2 | [fylls i] |
| 3 | [fylls i] |
