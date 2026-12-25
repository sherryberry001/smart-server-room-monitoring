# Produktbacklog

Backloggen är sorterad efter prioritet, högst upp först. Den är ett utkast före
kursstart. Gruppen går igenom den med beställaren vid uppstarten och
uppskattar storlekarna på nytt med planning poker. Uppskattningarna nedan är
preliminära och i story points (1, 2, 3, 5, 8).

Det levande exemplaret är GitHub-tavlan. Varje rad här är ett issue där.
Ändras prioritet eller innehåll uppdateras både tavlan och den här filen vid
sprintens slut.

| Prio | Id | User story (kort) | Krav | Storlek | Planerad sprint | Kod före kursstart |
|---|---|---|---|---|---|---|
| 1 | US-01 | Noden mäter temperatur och fukt regelbundet | FR-01 | 3 | 1 | Prototyp |
| 2 | US-02 | Noden skickar mätvärden till servern över Wi-Fi och MQTT | FR-02 | 5 | 1 | Prototyp |
| 3 | US-08 | Servern tar emot, kontrollerar och sparar mätvärden | FR-02, FR-03 | 5 | 1 | Prototyp |
| 4 | US-06 | Brokern kräver inloggning och noder skriver bara till egna ämnen | NFR-01 | 3 | 1 | Prototyp |
| 5 | US-04 | Noden återansluter av sig själv efter avbrott | FR-11 | 3 | 1 | Prototyp |
| 6 | US-03 | Lysdioden på noden visar status | FR-09 | 2 | 1 | Prototyp |
| 7 | US-05 | Sensorfel upptäcks och rapporteras | FR-07, FR-16 | 2 | 1 | Prototyp |
| 8 | US-07 | Simulerade noder för utveckling och demo | FR-14 | 3 | 1 | Prototyp |
| 9 | US-11 | Larm när temperatur eller fukt går utanför gränserna | FR-07, NFR-03 | 5 | 2 | Prototyp |
| 10 | US-13 | Larm när en nod slutar höra av sig | FR-10 | 5 | 2 | Prototyp |
| 11 | US-09 | Översikt med aktuella värden och rumsstatus, även i mobilen | FR-04, NFR-05 | 5 | 2 | Prototyp |
| 12 | US-10 | Grafer över historiken | FR-03, FR-05 | 5 | 2 | Prototyp |
| 13 | US-12 | Larm slår inte av och på vid gränsen (hysteres) | FR-07 | 3 | 2 | Prototyp |
| 14 | US-14 | Administratören ändrar gränsvärden i dashboarden | FR-06 | 5 | 2 | Prototyp |
| 15 | US-15 | Värden och larm uppdateras i realtid | FR-12, FR-11 | 3 | 2 | Prototyp |
| 16 | US-16 | Larmhistorik och kvittering | FR-08 | 3 | 2 | Prototyp |
| 17 | US-17 | Sensorstatus med senaste kontakt och signal | FR-16 | 2 | 2 | Prototyp |
| 18 | US-18 | Mörkt läge | NFR-05, NFR-10 | 1 | 2 | Prototyp |
| 19 | US-19 | Inloggning och roller | FR-13, NFR-01, NFR-08 | 5 | 3 | Prototyp |
| 20 | US-21 | Allt startar av sig själv efter strömavbrott | NFR-02, FR-17 | 3 | 3 | Prototyp, ej provat |
| 21 | US-24 | Integrationstester mot riktig broker i CI | NFR-06 | 3 | 3 | Prototyp |
| 22 | US-23 | Installations- och driftsättningsguide | NFR-04, NFR-06, NFR-07 | 3 | 3 | Utkast |
| 23 | US-25 | Överlämning och felsökningsguide | NFR-06 | 3 | 3 | Utkast |
| 24 | US-20 | Larm i Teams via webhook | FR-15 | 2 | 3 | Prototyp |
| 25 | US-22 | Ändringslogg över vem som gjort vad | NFR-09 | 2 | 3 | Prototyp |
| 26 | US-28 | Krypterad MQTT (TLS) mellan nod och server | NFR-01 | 5 | Ej planerad | Förberett, ej provat |
| 27 | US-26 | Export av mätvärden till CSV | FR-18 | 2 | Ej planerad | Prototyp |
| 28 | US-27 | Daggpunkt i dashboarden | FR-19 | 1 | Ej planerad | Prototyp |

US-26 och US-27 är Could-krav som inte ingår i sprintarna men som finns byggda i prototypen, eftersom de var små.
Beställaren avgör om de ska vara med i leveransen.

Summa planerat: sprint 1 cirka 26 punkter, sprint 2 cirka 37, sprint 3 cirka 21.
Sprint 2 är tyngst. Om gruppen inte hinner flyttas US-17 och US-18 till sprint 3
först, eftersom de är minst viktiga för beställarens huvudproblem.

## Varför den här ordningen

Beställarens problem är att ingen fick veta att rummet blev varmt. Därför
kommer först det som behövs för att ett mätvärde ska ta sig från sensorn till
servern (US-01, US-02, US-08), sedan säkerheten i det flödet (US-06) eftersom den
är svår att lägga till i efterhand, och sedan larmen (US-11, US-13). Dashboarden
med grafer är viktig för beställaren men ger mindre nytta än larmen om det
bara finns tid för det ena.

Inloggning ligger i sprint 3 enligt kursplaneringen, som lägger säkerhet sist.
I prototypen fanns den med från början, eftersom det är enklare än att bygga in
den efteråt. Det är ett medvetet avsteg som gruppen bör diskutera, se
[19-reflektionsunderlag.md](19-reflektionsunderlag.md).

## Kandidater till senare etapp

- Fler typer av sensorer: vattenläckage under AC:n, dörrkontakt, strömförbrukning.
- Larm via e-post.
- Flera rum eller platser i samma installation.
- Sensorer som kör på batteri med djupsömn.
