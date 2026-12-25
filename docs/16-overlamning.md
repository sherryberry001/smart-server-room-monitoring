# Överlämning

> Dokumentet fylls i under sprint 3 och gås igenom med beställaren vid sprint
> review den 2 februari 2027. Fält inom hakparentes fylls i då. Det som står
> nu är läget före kursstart.

## Vad som lämnas över

| Del | Var | Status vid överlämning |
|---|---|---|
| Sensornoder | [antal] st, placerade [var] | [fylls i] |
| Server | Raspberry Pi Zero 2 W, adress [ip], värdnamn [namn] | [fylls i] |
| Programkod | GitHub: `smart-server-room-monitoring`, version [tagg] | [fylls i] |
| Dokumentation | `docs/` i repot | Se listan nedan |

## Dokumentation för beställaren

| Behov | Dokument |
|---|---|
| Förstå vad systemet gör | [README](../README.md), [07-systemarkitektur.md](07-systemarkitektur.md) |
| Installera om eller flytta servern | [13-installationsguide.md](13-installationsguide.md) |
| Användare, noder, säkerhetskopior, uppdateringar | [14-driftsattningsguide.md](14-driftsattningsguide.md) |
| Något fungerar inte | [15-felsokningsguide.md](15-felsokningsguide.md) |
| Vad betyder lampan | [15-felsokningsguide.md](15-felsokningsguide.md#lysdioden-på-noden) |
| Vilka krav som är uppfyllda | [18-sparbarhet.md](18-sparbarhet.md), [12-testprotokoll.md](12-testprotokoll.md) |

## Konton och hemligheter

Lösenord skrivs inte i det här dokumentet och inte i repot. De lämnas över
[på det sätt som avtalas med beställaren, till exempel i företagets lösenordshanterare].

| Vad | Var det finns | Lämnas till |
|---|---|---|
| Administratörskonto i dashboarden | Databasen på servern | [namn] |
| SSH-inloggning på Pi:n | Pi:n | [namn] |
| MQTT-lösenord för backend och noder | `/etc/ssrms/ssrms.env`, `/etc/mosquitto/ssrms/passwd`, `node_secrets.py` på varje nod | Stannar på enheterna |
| Wi-Fi-lösenord | `node_secrets.py` på varje nod | Beställarens eget |

Efter överlämningen bör beställaren byta administratörens lösenord och
SSH-lösenordet, och ta bort projektgruppens konton:
`sudo ssrms-cli delete-user <namn>`.

## Gränsvärden vid överlämning

| Storhet | Kritisk låg | Varning låg | Varning hög | Kritisk hög | Hysteres |
|---|---|---|---|---|---|
| Temperatur (°C) | [15] | [18] | [27] | [32] | [0,5] |
| Luftfuktighet (% RH) | [15] | [25] | [60] | [70] | [2] |

Startvärdena följer ASHRAE TC 9.9. Ändra efter hur rummet beter sig de första veckorna.

## Kända begränsningar

Listan uppdateras i sprint 3.

- Servern och brokern är en gemensam felpunkt. Om Pi:n slutar fungera kommer
  inga larm. Lysdioderna på noderna blinkar då.
- Avisering kräver internet. Det finns ingen SMS-avisering.
- Lösenord går okrypterat på nätet tills HTTPS och TLS för MQTT är
  uppsatta. Båda är förberedda men inte provade.
- Larmhistoriken visar den senaste nivån, inte den högsta (iakttagelse O-01).
- [Resultat från hårdvarutesterna HW-01 till HW-10]

## Förslag på nästa steg

1. Sätt upp HTTPS och TLS för MQTT (US-28).
2. Flytta säkerhetskopiorna automatiskt till företagets NAS.
3. CSV-export till försäkringsbolaget (US-26), om behovet finns kvar.
4. Fler sensorer: vattenläckage under AC:n, dörrkontakt.
5. Övervaka `/api/health` från företagets befintliga övervakning.

## Godkännande

| | Namn | Datum |
|---|---|---|
| Beställare | | |
| Projektgrupp | | |

Beställarens kommentarer vid överlämningen:

[fylls i]
