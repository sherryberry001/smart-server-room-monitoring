# Reflektionsunderlag

Underlag för den individuella rapporten. Här samlas iakttagelser och frågor
under projektets gång. Själva reflektionen skriver var och en i sin rapport
med egna ord och egna erfarenheter. Påståenden nedan om hur det gick fylls i
först när det har hänt.

## Arbetsmetod

**Vad vi gör.** Tre sprintar om en vecka med sprintplanering, daily stand-up,
sprint review med beställaren och retrospektiv. Backlog på GitHub-tavlan.
Prioritering med MoSCoW, storlek med story points.

**Frågor att reflektera över.**

- Fungerade veckolånga sprintar? Vad hann vi med i en sprint, och vad blev kvar?
- Höll uppskattningarna? Jämför planerade och färdiga story points per sprint.
- Ändrades prioriteringen efter sprint review? Vilka önskemål från beställaren
  kom in under projektet, och hur hanterades de?
- Vad hade skett med vattenfallsmodellen, där allt planeras först och
  levereras i slutet? Vilka fel hade då upptäckts sent? (Exempel: A-01, att
  dashboarden inte fungerade trots gröna tester, upptäcktes först när systemet
  kördes på riktigt.)
- Hade Kanban passat bättre för en så liten grupp och kort tid?

**Iakttagelse från prototypen.** Kursplaneringen lägger säkerhet i sprint 3.
I prototypen byggdes inloggning och brokerns behörigheter in från början,
eftersom säkerhet är svår att lägga till i efterhand. Det är ett avsteg från
planeringen. Var det rätt?

**Iakttagelse från prototypen.** Att mycket kod fanns före kursstart går emot
tanken i agilt arbete att lösningen växer fram i samarbete med beställaren.
Vad betydde det för hur beställarens önskemål kunde påverka lösningen? Vad
vann och förlorade gruppen på det?

## Verklig beställare jämfört med utbildaren

**Frågor.**

- Vad är skillnaden mellan en beställare som spelas och en som har ett eget
  problem, egen budget och egna kollegor att svara till?
- En verklig beställare som Maria har kanske inte tid för en sprint review
  varje vecka. Hur hade vi fått återkoppling då?
- En verklig kund har befintliga system (backup, övervakning, nätverk med
  regler). Vad i vår lösning hade behövt ändras? Till exempel hade
  IT-avdelningen kanske inte tillåtit nya enheter på nätet utan granskning.
- Avtal och ansvar: vem ansvarar om larmet inte kommer och servern går sönder?
  Det tas inte upp i en skolmiljö.

## Gruppstorlek

**Fakta.** Antalet kommunikationsvägar i en grupp med n personer är
n(n-1)/2: 3 för tre personer, 6 för fyra, 10 för fem.

**Frågor.**

- Hur fördelades arbetet? Fanns det delar som bara en person förstod?
- Hade det gått bättre eller sämre med två personer, eller med åtta?
  Med åtta hade det behövts flera team, en Scrum of Scrums eller tydligare
  gränssnitt mellan delarna. Med två hade det inte behövts daily stand-up.
- Hur påverkade det att arbetet kunde delas upp efter teknik (firmware,
  backend, dashboard, drift)? Gav det beroenden mellan personerna?

## Längre projekt

**Frågor.**

- Med ett halvår i stället för tre veckor: hade sprintarna varit två veckor?
  Hade vi haft releaser till beställaren under tiden?
- Vad hade behövts som vi hoppade över nu? Exempel: versionshantering av
  databasen (migreringar), övervakning av själva systemet, plan för
  uppdateringar på noderna, hantering av teknisk skuld.
- Vad i dokumentationen hade blivit inaktuellt först? Hur hålls den uppdaterad?
- Hur hade beställarens behov ändrats när systemet väl används? Iakttagelse
  O-01 (larmnivån i historiken) är ett exempel på något som märks först vid användning.

## AI som verktyg

**Frågor.**

- Vad sparade AI tid på, och vad tog extra tid (granskning, rättning)?
- Vilka fel gjorde AI som gruppen hittade? Se avvikelserna i
  [12-testprotokoll.md](12-testprotokoll.md).
- Hur visar man sin egen kunskap när ett verktyg har skrivit stora delar av koden?
- Vad bör ett företag tänka på innan AI-genererad kod går i drift?

## Iakttagelser under projektet

Fylls i löpande, med datum, av den som gjorde iakttagelsen.

| Datum | Vem | Iakttagelse |
|---|---|---|
| | | |
