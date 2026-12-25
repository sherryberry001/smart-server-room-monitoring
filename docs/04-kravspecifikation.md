# Kravspecifikation

Version 0.1, utkast före kursstart. Kraven bygger på beställarprofilen i
[02-bestallarprofil.md](02-bestallarprofil.md) och ska stämmas av med
beställaren vid uppstarten. Ändringar under projektet förs in här med datum
och skäl i ändringsloggen längst ner.

## Prioritering

Kraven prioriteras med MoSCoW:

| Nivå | Betydelse |
|---|---|
| **Must** | Utan detta är leveransen inte användbar för beställaren |
| **Should** | Viktigt, ska med om tiden räcker |
| **Could** | Trevligt att ha, tas om allt annat är klart |
| **Won't** | Inte i det här projektet, men noterat |

Kolumnen *Status* visar läget före kursstart. "Prototyp" betyder att det finns
kod och automatiska tester men att kravet inte är verifierat på riktig
hårdvara eller godkänt av beställaren.

## Funktionella krav

| Id | Krav | Prio | Verifieras genom | Status |
|---|---|---|---|---|
| FR-01 | Varje sensornod mäter temperatur (°C) och relativ luftfuktighet (% RH) minst var 30:e sekund. Standard är var 10:e sekund. | Must | AT-14, HW-01 | Prototyp |
| FR-02 | Mätvärdena skickas trådlöst till servern via Wi-Fi och MQTT. Servern kontrollerar formatet och kastar ogiltiga meddelanden. | Must | AT-01, AT-15, AT-16, HW-01 | Prototyp |
| FR-03 | Servern sparar alla giltiga mätvärden med serverns tidsstämpel. Mätvärden äldre än lagringstiden (standard 30 dagar) rensas automatiskt. | Must | AT-06 | Prototyp |
| FR-04 | Dashboarden visar aktuell temperatur och luftfuktighet per nod och en samlad rumsstatus (OK, varning, kritisk, okänd). | Must | AT-11, MT-01 | Prototyp |
| FR-05 | Dashboarden visar historiska grafer för temperatur och luftfuktighet över valbar period: 1 h, 6 h, 24 h, 7 dygn, 30 dygn. Gränsvärdena syns i graferna. | Must | AT-06, AT-11, MT-01 | Prototyp |
| FR-06 | En administratör kan ändra gränsvärden för varning och kritisk nivå, högt och lågt, för båda storheterna, samt hysteres. Ogiltiga värden avvisas med förklaring. Nya värden når noderna utan omstart. | Must | AT-02, AT-08, AT-16 | Prototyp |
| FR-07 | Servern skapar larm automatiskt när ett värde passerar en gräns, höjer nivån från varning till kritisk och återställer larmet när värdet är normalt igen. Hysteres hindrar att larm slås av och på när värdet ligger nära en gräns. Sensorfel ger eget larm. | Must | AT-03, AT-04, HW-08 | Prototyp |
| FR-08 | Aktiva larm och larmhistorik visas i dashboarden. Historiken visar den högsta nivån varje larm har nått, även om det sedan gått ner till varning. En tekniker kan kvittera ett larm. Kvitteringen visar vem och när. | Should | AT-04, AT-11, AT-22 | Prototyp |
| FR-09 | Varje nod visar status med en RGB-lysdiod: grönt OK, gult varning, rött kritiskt, lila sensorfel, blinkande när kontakten med servern saknas, blått vid uppstart. | Must | AT-13, AT-14, HW-02 | Prototyp |
| FR-10 | Servern upptäcker frånkopplade noder: direkt via MQTT Last Will när anslutningen bryts, och efter tidsgränsen (standard 60 s) när ingen data kommer. Noden visas då som *Frånkopplad* eller *Okänd* och ett larm skapas. Gamla värden visas inte som aktuella. | Must | AT-05, AT-16, HW-04 | Prototyp |
| FR-11 | Noder, backend och dashboard återansluter automatiskt efter avbrott i Wi-Fi, MQTT eller WebSocket, med växande väntetid mellan försöken. | Must | AT-14, AT-12, HW-03 | Prototyp |
| FR-12 | Nya mätvärden, larm och statusändringar syns i dashboarden utan omladdning, inom 2 sekunder efter att servern tagit emot dem. | Should | AT-12, MT-01 | Prototyp |
| FR-13 | Dashboarden kräver inloggning. Det finns tre roller: *läsare* (se), *tekniker* (se och kvittera), *administratör* (allt, inklusive gränsvärden och borttagning av noder). | Must | AT-09 | Prototyp |
| FR-14 | Ett simuleringsläge skapar mätvärden för utveckling och demo. Simulerad data märks i lagring och dashboard, påverkar inte rumsstatus när det finns riktiga noder och kan spärras helt i drift. | Should | AT-07 | Prototyp |
| FR-15 | Larm kan skickas vidare till ett externt system via webhook (Teams-arbetsflöde, Slack eller ntfy). | Should | AT-19, MT-05 | Prototyp |
| FR-16 | Dashboarden visar status per sensor: senaste kontakt, signalstyrka, firmwareversion, upptid, antal saknade meddelanden och omstarter. | Should | AT-05, MT-01 | Prototyp |
| FR-17 | Servern har en öppen hälsokontroll som visar om den kör och om MQTT är anslutet, för extern övervakning. | Could | AT-11 | Prototyp |
| FR-18 | Mätvärden kan exporteras som CSV för en vald period och nod. Filen innehåller varje enskilt mätvärde med tid i UTC, nod, om värdet är simulerat, temperatur, luftfuktighet och daggpunkt. | Could | AT-20, MT-06 | Prototyp |
| FR-19 | Dashboarden visar daggpunkt beräknad från temperatur och luftfuktighet (Magnus-formeln). Daggpunkten visas bara när noden ger aktuella värden. | Could | AT-21, MT-01 | Prototyp |

## Icke-funktionella krav

| Id | Område | Krav | Verifieras genom | Status |
|---|---|---|---|---|
| NFR-01 | Säkerhet | Inloggning krävs för all data utom hälsokontrollen. Lösenord lagras som saltad hash (scrypt). Inloggning spärras efter fem misslyckade försök på fem minuter. Sessionen är en signerad cookie som inte kan läsas av JavaScript. Anrop från andra webbplatser stoppas. MQTT-brokern kräver inloggning och varje nod får bara skriva till sina egna ämnen. Inga hemligheter finns i repot. | AT-09, AT-10, AT-17, AT-18 | Prototyp |
| NFR-02 | Tillförlitlighet | Efter strömavbrott startar server och noder igen utan manuell åtgärd. Backend startas om automatiskt om den kraschar. Aktiva larm och gränsvärden finns kvar efter omstart. | AT-04, AT-08, HW-05 | Delvis prototyp |
| NFR-03 | Prestanda | Ett larm skapas inom 30 sekunder efter att ett värde har passerat en gräns. Dashboarden visar 30 dygns historik utan att Pi Zero 2 W blir överbelastad. | AT-04, HW-07, HW-08 | Ej verifierat |
| NFR-04 | Resurser | Backend använder högst 200 MB minne och fungerar på Raspberry Pi Zero 2 W (512 MB). | HW-06, HW-07 | Ej verifierat |
| NFR-05 | Användbarhet | Gränssnittet är på svenska, fungerar i mobil från 360 px bredd och har ljust och mörkt läge. Status visas alltid med ikon och text, inte bara färg. | MT-02, MT-03 | Prototyp |
| NFR-06 | Underhållbarhet | Koden har automatiska tester som körs i CI vid varje ändring. Installation, drift och felsökning är dokumenterade så att någon utanför gruppen kan ta över. | AT-18, granskning | Prototyp |
| NFR-07 | Kostnad | Systemet har ingen löpande kostnad, kräver ingen molntjänst och fungerar utan internetanslutning. | Granskning | Uppfyllt i design |
| NFR-08 | Integritet | Systemet lagrar inga personuppgifter utöver användarnamn och vem som har gjort ändringar. All data lagras lokalt hos beställaren. | Granskning | Uppfyllt i design |
| NFR-09 | Spårbarhet | Ändringar av gränsvärden, kvitteringar, borttagning av noder och användarhantering loggas med användare och tid. | AT-08 | Prototyp |
| NFR-10 | Tillgänglighet | Dashboarden går att använda med tangentbord, har tillräcklig kontrast, fungerar i Windows kontrastläge och har tabellvy som alternativ till graferna. | MT-01, MT-03 | Delvis prototyp |

Testfallen (AT, MT, HW) beskrivs i [11-testplan.md](11-testplan.md).

## Won't i det här projektet

- Styrning av kylning eller annan utrustning.
- SMS eller telefonsamtal vid larm (kräver betaltjänst).
- Åtkomst från internet utan VPN.
- Mätning av el, vattenläckage eller dörr. Kan bli nästa etapp, se
  [16-overlamning.md](16-overlamning.md).

## Antaganden

| Id | Antagande | Bekräftas av |
|---|---|---|
| A-1 | Det finns Wi-Fi med WPA2 i serverrummet som noderna får ansluta till | Beställaren |
| A-2 | Servern står på kontorets interna nät och nås inte från internet | Beställaren |
| A-3 | Startvärden för gränser följer ASHRAE TC 9.9:s rekommendation för serverrum, 18-27 °C | Beställaren |
| A-4 | Frånkopplad nod ger varning, inte kritiskt larm | Beställaren, öppen fråga 1 |
| A-5 | Klockan på servern är rätt (NTP). Noderna behöver ingen egen klocka. | Gruppen |

## Ändringslogg

| Datum | Ändring | Skäl | Beslutat av |
|---|---|---|---|
| 2026-12-25 | Första utkast | Förberedelse före kursstart | Shehryar Hassan |
| 2026-12-25 | FR-18 och FR-19 byggda som prototyp. FR-08 preciserad: historiken visar högsta nivå. | Rättning av iakttagelse O-01 och komplettering av Could-kraven | Shehryar Hassan |
