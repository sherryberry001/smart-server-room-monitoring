# Beställarprofil

> **Fiktiv beställare.** Företaget och personerna nedan finns inte. Profilen är
> skriven så att utbildaren kan spela beställaren under sprintarna. Inga
> uppgifter kommer från en verklig kund eller arbetsplats.

## Företaget

**Nordgläntan Redovisning AB** (fiktivt) är en redovisningsbyrå med 35 anställda
på ett kontor i en mellanstor svensk stad. Byrån har kunder som lämnar
bokföring och lönefiler, och har krav på sig att data inte försvinner och att
systemen är uppe under bokslutsperioder.

## Serverrummet

- Ett före detta förråd på cirka 6 m² utan fönster.
- Ett 19-tums rack med två servrar, en NAS för säkerhetskopior, en switch,
  en brandvägg och en UPS.
- Kyls av en split-AC på väggen. Dörren är låst och ingen arbetar i rummet.
- Det finns Wi-Fi i hela kontoret, även i serverrummet. Rummet har ett eget nätuttag.

## Beställaren

**Maria**, IT-ansvarig (fiktiv person). Arbetar halvtid med IT och halvtid med
ekonomi. Har gått en kort IT-utbildning och sköter användare, skrivare och
backup. Anlitar en extern IT-konsult för större saker.

Maria vill ha något enkelt. Hon är inte intresserad av tekniska detaljer men
vill förstå vad hon ska göra när det larmar. Hon tittar mest i mobilen.

## Varför de vill ha systemet

En fredag förra sommaren slutade AC:n fungera. Rummet blev över 40 °C under
helgen och ena servern stängde av sig själv. På måndagen kom ingen åt
lönesystemet förrän på eftermiddagen. Ingen visste om att det hade hänt förrän
personalen ringde. VD:n vill att det inte ska kunna hända igen utan att någon
får veta det i tid.

## Vad Maria säger om hon får frågan

| Fråga | Svar |
|---|---|
| Vad är viktigast? | Att vi får veta när det blir för varmt. Och att det inte larmar i onödan. |
| Vem ska få larmen? | Jag, och vår IT-konsult. Helst i Teams, vi har inte SMS-tjänst. |
| Vilka gränser? | Vet inte. Vad rekommenderas? (Godtar 18-27 °C som normalt om gruppen förklarar varför.) |
| Luftfuktighet? | Har inte tänkt på det, men IT-konsulten sa att torr luft ger statisk elektricitet. |
| Hur länge ska historiken sparas? | En månad räcker. Kanske längre om det inte kostar något. |
| Hur många sensorer? | En vid racket räcker nog, men kanske en vid AC:n också. |
| Molntjänst? | Nej, helst inget med månadskostnad. Allt ska stå hos oss. |
| Vem ska kunna logga in? | Jag och konsulten. VD:n vill kanske kunna titta. |
| Mobil? | Ja, jag är sällan vid datorn när något händer. |
| Budget? | Några tusenlappar för hårdvara. Ingen löpande kostnad. |

## Saker Maria tar upp först när hon får frågan eller under projektet

Utbildaren kan använda dessa för att se hur gruppen hanterar ändrade krav.

- **I sprint 1:** "Kan lampan på sensorn visa om det är fel? Då ser jag det när jag går förbi."
- **I sprint 2:** "Vår IT-konsult undrar om larmen kan komma i Teams."
- **I sprint 2:** "VD:n ska bara titta. Han får inte ändra något."
- **I sprint 3:** "Kan vi få ut värdena i Excel till försäkringsbolaget?" (Gruppen
  behöver bedöma om det ryms eller ska läggas i backloggen till en senare etapp.)
- **I sprint 3:** "Vad händer om strömmen går? Kommer den igång av sig själv?"

## Öppna frågor att ställa till beställaren

Gruppen har gjort antaganden som beställaren behöver bekräfta. Svaren dokumenteras
i sprintmappen när de har getts.

1. **Larmnivå för frånkopplad sensor.** Prototypen ger en varning när en nod
   tappar kontakten, inte ett kritiskt larm. Är det rätt, eller ska tystnad ses
   som lika allvarligt som hög temperatur?
2. **Gränsvärden.** Är startvärdena 18-27 °C och 25-60 % RH för varning rimliga?
3. **Vem får larm, och när?** Dygnet runt, eller bara kontorstid för varningar?
4. **Kvittering.** Ska ett kvitterat larm försvinna från listan eller ligga kvar
   tills värdet är normalt igen? (Prototypen låter det ligga kvar, markerat som kvitterat.)
5. **Åtkomst utifrån.** Ska dashboarden gå att nå hemifrån? I så fall via VPN,
   vilket företaget redan har, eller inte alls.
6. **Lagringstid.** 30 dagar räcker enligt Maria. Är det bekräftat?

## Hur beställaren bedömer resultatet

Maria är nöjd om hon vid överlämningen kan

- se på mobilen hur varmt det är i rummet just nu och hur det har sett ut senaste veckan,
- få ett larm när AC:n slutar fungera, innan servrarna stänger av sig,
- förstå vad lampan på sensorn betyder,
- lägga till en användare eller ändra en gräns med hjälp av överlämningsdokumentet,
- veta vem hon ska ringa och vad hon ska kontrollera när något är fel.
