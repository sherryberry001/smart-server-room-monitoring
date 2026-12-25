# User stories

Rollerna i berättelserna:

- **Maria**, IT-ansvarig hos beställaren. Huvudanvändare, inte tekniker.
- **Teknikern**, beställarens externa IT-konsult. Får larm och felsöker.
- **Administratören**, den som sköter systemet (Maria eller teknikern).
- **Utvecklaren**, någon i projektgruppen.

Acceptanskriterierna skrivs som *Givet, När, Så*. Under varje story står vilka
testfall som visar att kriterierna är uppfyllda (se [11-testplan.md](11-testplan.md)).

## Sprint 1: hårdvara, firmware, MQTT och första dataöverföring

### US-01 Mätning
Som tekniker vill jag att varje sensornod mäter temperatur och luftfuktighet
regelbundet så att rummet övervakas hela tiden.

- Givet en ansluten nod, när tio sekunder har gått, så har noden gjort en ny mätning.
- Givet att mätintervallet ändras i `config.py`, när noden startas om, så används det nya intervallet.
- Värdena stämmer med en referenstermometer inom ±1 °C och ±5 % RH.

Test: AT-14, HW-01. Krav: FR-01.

### US-02 Trådlös överföring
Som tekniker vill jag att noden skickar mätvärden trådlöst till servern så att jag inte behöver dra kabel i rummet.

- Givet en nod med rätt Wi-Fi- och MQTT-uppgifter, när den startar, så ansluter den och skickar `online` på sitt statusämne.
- När en mätning är gjord, så skickas ett JSON-meddelande till `ssrms/v1/<nod-id>/telemetry` med temperatur, fukt, sekvensnummer och signalstyrka.
- Formatet är dokumenterat i systemarkitekturen och samma format godkänns av servern.

Test: AT-13, AT-15, HW-01. Krav: FR-02.

### US-03 Statuslampa
Som Maria vill jag se på lampan på sensorn om allt är bra så att jag märker fel när jag går förbi rummet.

- Grönt när värdena är normala, gult vid varning, rött vid kritisk nivå, lila vid sensorfel.
- Lampan blinkar när noden saknar kontakt med servern.
- Lampan lyser blått under uppstart.
- När nya gränsvärden kommer från servern, så används de direkt för lampans färg.

Test: AT-13, AT-14, HW-02. Krav: FR-09.

### US-04 Återanslutning på noden
Som tekniker vill jag att noden ansluter igen av sig själv efter avbrott så att jag inte behöver gå till rummet.

- Givet att Wi-Fi försvinner, när det kommer tillbaka, så ansluter noden till Wi-Fi och MQTT igen utan omstart.
- Givet att brokern är nere, så väntar noden allt längre mellan försöken, högst 60 sekunder.
- Under avbrottet blinkar lampan och noden fortsätter bedöma värdena lokalt.

Test: AT-14, HW-03. Krav: FR-11.

### US-05 Sensorfel
Som tekniker vill jag få veta när sensorn slutar fungera så att ett trasigt mätvärde inte ser ut som ett bra.

- En enstaka misslyckad läsning ignoreras.
- Tre misslyckade läsningar i rad rapporteras som sensorfel till servern och lampan blir lila.
- Servern skapar ett larm för sensorfelet och återställer det när sensorn fungerar igen.

Test: AT-04, AT-13, AT-14. Krav: FR-07, FR-16.

### US-06 Säker broker
Som tekniker vill jag att bara våra egna noder och servern kan använda MQTT-brokern så att ingen kan skicka falska värden eller ändra gränser.

- Anonyma klienter och fel lösenord nekas.
- En nod kan bara skriva till sina egna ämnen och kan inte låtsas vara en annan nod.
- En nod kan läsa gränsvärden men inte ändra dem, och kan inte läsa andra noders data.

Test: AT-17. Krav: NFR-01.

### US-07 Simulator
Som utvecklare vill jag kunna köra simulerade noder så att vi kan utveckla och visa alla larmfall utan hårdvara.

- Simulatorn har scenarierna normal, kylfel, torrt, fuktigt, sensorfel och bortfall.
- All simulerad data är märkt och visas som SIMULERAD i dashboarden.
- Om det finns riktiga noder påverkar simulerade noder inte rumsstatusen.
- I drift kan simulerad data spärras helt.

Test: AT-07. Krav: FR-14.

### US-08 Mottagning och lagring
Som utvecklare vill jag att servern tar emot, kontrollerar och sparar mätvärden så att vi har en historik att bygga dashboard och larm på.

- Giltiga meddelanden sparas med serverns tid.
- Ogiltiga meddelanden (fel format, orimliga värden, fel nod-id) kastas och räknas.
- Mätvärden äldre än lagringstiden rensas automatiskt.

Test: AT-01, AT-06, AT-16. Krav: FR-02, FR-03.

## Sprint 2: backend, dashboard, lagring och larm

### US-09 Översikt
Som Maria vill jag se aktuell temperatur, luftfuktighet och rummets status på mobilen så att jag snabbt vet om allt är bra.

- Översikten visar en rumsstatus (OK, varning, kritisk, okänd) och ett kort per nod.
- Värden från en nod som inte svarar visas inte som aktuella.
- Sidan går att använda på en skärm som är 360 px bred.
- Status visas med ikon och text, inte bara färg.

Test: AT-11, MT-01, MT-02. Krav: FR-04, NFR-05.

### US-10 Grafer
Som Maria vill jag se hur temperatur och fukt har ändrats över tid så att jag kan visa vad som hände.

- Jag kan välja 1 h, 6 h, 24 h, 7 dygn och 30 dygn.
- Gränsvärdena syns som linjer i graferna.
- Tid utan data visas som ett avbrott i kurvan, inte som en rak linje.
- Värdena finns också som tabell.

Test: AT-06, AT-11, MT-01. Krav: FR-05, NFR-10.

### US-11 Larm vid gränsvärden
Som Maria vill jag få larm när det blir för varmt, för kallt, för fuktigt eller för torrt så att vi hinner göra något.

- När ett värde passerar varningsgränsen, så skapas ett varningslarm.
- När det passerar den kritiska gränsen, så höjs larmet till kritiskt.
- När värdet är normalt igen, så återställs larmet och det sparas i historiken.
- Temperatur och fukt larmar var för sig.

Test: AT-03, AT-04, HW-08. Krav: FR-07, NFR-03.

### US-12 Hysteres
Som tekniker vill jag att larm inte slås av och på hela tiden när värdet ligger nära gränsen så att jag inte slutar bry mig om larmen.

- Givet varning vid 27 °C och hysteres 0,5, när temperaturen går mellan 26,8 och 27,2, så blir det bara ett larm.
- Ett aktivt larm återställs först när värdet är på rätt sida gränsen med hysteresens marginal.

Test: AT-03. Krav: FR-07.

### US-13 Tyst nod
Som Maria vill jag få veta när en sensor slutar höra av sig så att tystnad inte ser ut som att allt är bra.

- När noden tappar anslutningen, så visas den direkt som *Frånkopplad* (via Last Will).
- När ingen data har kommit på 60 sekunder, så visas den som *Okänd*.
- I båda fallen skapas ett larm, som återställs när noden hör av sig igen.
- Direkt efter att servern startats om skapas inga larm förrän noderna har haft en tidsgräns på sig att höra av sig.

Test: AT-05, AT-16, HW-04. Krav: FR-10.

### US-14 Gränsvärden i dashboarden
Som administratör vill jag ändra gränsvärdena i dashboarden så att de passar vårt rum.

- Endast administratörer kan spara. Andra ser värdena men kan inte ändra.
- Gränserna måste ligga i ordning (kritisk låg < varning låg < varning hög < kritisk hög). Annars visas ett felmeddelande.
- Nya värden gäller direkt för larmen och skickas ut till noderna.
- Gränsvärdena finns kvar efter omstart.

Test: AT-02, AT-08, AT-16. Krav: FR-06.

### US-15 Realtid
Som Maria vill jag att nya värden och larm syns direkt så att jag inte behöver ladda om sidan.

- Ett nytt mätvärde eller larm syns i dashboarden inom 2 sekunder.
- Om anslutningen bryts visar dashboarden det och ansluter igen av sig själv.

Test: AT-12, MT-01. Krav: FR-12, FR-11.

### US-16 Larmhistorik och kvittering
Som tekniker vill jag se tidigare larm och kunna kvittera aktiva larm så att andra ser att någon tittar på saken.

- Larmhistoriken visar nod, orsak, nivå, start, slut och värsta värde under larmet.
- En tekniker eller administratör kan kvittera. Läsare kan inte.
- Kvitteringen visar vem och när. Om larmet blir värre tas kvitteringen bort.
- Historiken visar den högsta nivån larmet har nått, även om det har gått ner till varning innan det återställdes.

Test: AT-04, AT-09, AT-11, AT-22. Krav: FR-08.

### US-17 Sensorstatus
Som tekniker vill jag se status för varje sensor så att jag kan felsöka utan att gå till rummet.

- Tabellen visar status, senaste kontakt, signalstyrka, firmware, upptid, saknade meddelanden och omstarter.
- En administratör kan ta bort en nod som inte längre finns.

Test: AT-05, AT-11, MT-01. Krav: FR-16.

### US-18 Mörkt läge
Som Maria vill jag kunna välja mörkt läge så att skärmen inte bländar på kvällen.

- Dashboarden följer telefonens inställning och har en knapp för att byta.
- Valet sparas i webbläsaren.

Test: MT-03. Krav: NFR-05, NFR-10.

## Sprint 3: säkerhet, felhantering, integrationstester och överlämning

### US-19 Inloggning och roller
Som Maria vill jag att bara behöriga kommer åt systemet och att VD:n bara kan titta så att ingen ändrar något av misstag.

- All data kräver inloggning.
- Roller: läsare, tekniker, administratör.
- Efter fem misslyckade försök på fem minuter spärras inloggningen för det användarnamnet från samma adress i upp till fem minuter.
- Lösenord lagras inte i klartext.

Test: AT-09, AT-10. Krav: FR-13, NFR-01, NFR-08.

### US-20 Larm i Teams
Som tekniker vill jag få larmen i Teams så att jag ser dem även när jag inte har dashboarden öppen.

- När ett larm skapas, ändrar nivå eller återställs, så skickas ett meddelande till en webhook.
- Meddelandet innehåller nod, nivå, värde och gräns.
- Om mottagaren inte svarar påverkas inte övervakningen.

Test: AT-19, MT-05. Krav: FR-15.

### US-21 Start efter strömavbrott
Som Maria vill jag att systemet kommer igång av sig själv efter ett strömavbrott så att jag inte behöver göra något.

- När strömmen kommer tillbaka startar broker, backend och noder utan manuell åtgärd.
- Aktiva larm och gränsvärden finns kvar.
- `/api/health` visar om servern kör och om MQTT är anslutet.

Test: AT-04, AT-08, AT-11, HW-05. Krav: NFR-02, FR-17.

### US-22 Ändringslogg
Som administratör vill jag se vem som har ändrat gränser, kvitterat larm eller tagit bort noder så att vi kan reda ut vad som hänt.

- Varje ändring loggas med användare, tid och vad som ändrades.
- Loggen syns för administratörer i dashboarden.

Test: AT-08. Krav: NFR-09.

### US-23 Installation och drift
Som tekniker vill jag ha en guide för installation och drift så att jag kan sätta upp och sköta systemet själv.

- En person som inte varit med i projektet kan installera servern med guiden.
- Guiden beskriver nya noder, användare, säkerhetskopiering och uppdatering.

Test: Granskning, HW-06. Krav: NFR-04, NFR-06, NFR-07.

### US-24 Integrationstester i CI
Som utvecklare vill jag att hela flödet testas mot en riktig MQTT-broker vid varje ändring så att vi upptäcker fel innan demon.

- CI startar Mosquitto och kör tester för telemetri, larm, Last Will och gränsvärden.
- CI testar brokerns behörigheter med samma konfiguration som i drift.

Test: AT-16, AT-17, AT-18. Krav: NFR-06.

### US-25 Överlämning
Som Maria vill jag få en överlämning med felsökningsguide så att vi kan använda och sköta systemet när gruppen är klar.

- Överlämningsdokumentet beskriver vad som levereras, kända begränsningar och förslag på nästa steg.
- Felsökningsguiden täcker de vanligaste felen: nod svarar inte, inga värden, fel värden, kan inte logga in.

Test: Granskning vid sprint review 3. Krav: NFR-06.

## Utanför sprintplanen

US-26 och US-27 är Could-krav som finns byggda i prototypen. US-28 är förberedd men inte provad.

### US-26 CSV-export (Could)
Som Maria vill jag kunna ladda ner mätvärden som CSV så att jag kan visa dem för försäkringsbolaget.

- Under *Historik* finns en knapp som laddar ner mätvärdena för vald period och nod.
- Filen har en rad per mätvärde med tid i UTC, nod, om värdet är simulerat, temperatur, luftfuktighet och daggpunkt.
- Alla inloggade användare kan exportera. Utan inloggning får man inget.
- En export av 30 dygn hindrar inte att nya mätvärden tas emot.

Test: AT-20, MT-06. Krav: FR-18.

### US-27 Daggpunkt (Could)
Som tekniker vill jag se daggpunkten så att jag vet om det finns risk för kondens.

- Varje nodkort visar daggpunkten under temperatur och luftfuktighet.
- Daggpunkten visas inte när noden är frånkopplad eller har sensorfel, eftersom värdena då inte är aktuella.
- Beräkningen stämmer med referenstabeller för daggpunkt, till exempel 9,3 °C vid 20 °C och 50 % RH.

Test: AT-21, MT-01. Krav: FR-19.

### US-28 Krypterad MQTT (Should, ej planerad)
Som tekniker vill jag att trafiken mellan noder och server är krypterad så att lösenord inte går i klartext på nätet.

- Konfiguration för TLS finns förberedd i firmware, backend och Mosquitto men är inte provad.
