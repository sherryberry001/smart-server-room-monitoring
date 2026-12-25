# Felsökningsguide

Börja med det du ser och följ tabellen. Kommandon körs på Pi:n via SSH om
inget annat står.

## Lysdioden på noden

| Lysdioden | Betyder | Gör så här |
|---|---|---|
| Fast grön | Allt bra | |
| Fast gul | Varning: värde utanför normalområdet | Titta i dashboarden vilket värde. Kontrollera AC:n. |
| Fast röd | Kritiskt värde | Agera direkt. Kontrollera AC:n och dörren. |
| Fast lila | Sensorn går inte att läsa | Kontrollera sensorns kablar. Se *Sensorfel* nedan. |
| Blinkar (någon färg) | Noden når inte servern. Färgen är nodens egen bedömning. | Se *Noden är Frånkopplad eller Okänd*. |
| Fast blå | Noden startar | Ska bara synas några sekunder. Lyser den länge: se *Noden startar inte*. |
| Släckt | Ingen ström eller fel på lysdioden | Kontrollera USB-kabeln och nätdelen. |

## Dashboarden

### Sidan går inte att öppna

1. Är Pi:n igång? `ping ssrms.local` från din dator.
2. Kör backend? `systemctl status ssrms-backend`. Om den inte kör:
   `journalctl -u ssrms-backend -n 50` visar varför.
3. Vanliga orsaker i loggen:
   - `SSRMS_SECRET_KEY måste vara minst 32 tecken` eller ett meddelande om
     `byt-mig`: inställningsfilen har inte fått riktiga värden. Kör `install.sh`
     igen eller skapa nya med `sudo ssrms-cli gen-secret`.
   - `Address already in use`: något annat använder port 8080. Byt `SSRMS_HTTP_PORT`.
   - `database is locked` eller `disk I/O error`: minneskortet kan vara på väg
     att gå sönder. Ta en säkerhetskopia direkt och byt kort.

### Det går inte att logga in

- *Fel användarnamn eller lösenord:* kontrollera med `sudo ssrms-cli list-users`.
  Sätt ett nytt lösenord med `sudo ssrms-cli create-user <namn> --role <roll>`.
- *För många misslyckade försök:* vänta fem minuter.
- Inloggningen fungerar men du loggas ut direkt: om `SSRMS_COOKIE_SECURE=true`
  måste sidan öppnas med `https://`.

### Det står "Återansluter" uppe till höger

Webbläsaren har tappat realtidsanslutningen till servern.

- Kort stund efter att servern startats om: normalt, den ansluter själv.
- Hela tiden: kontrollera i loggen att det inte står `No supported WebSocket
  library detected`. Då saknas paketet `websockets`; kör `install.sh` igen.
- Via omvänd proxy: proxyn måste släppa igenom WebSocket, se driftsättningsguiden.

### Det står "Servern saknar MQTT" uppe till höger

Backend når inte brokern.

```bash
systemctl status mosquitto
sudo tail -n 30 /var/log/mosquitto/mosquitto.log
```

Står det `not authorised` för `ssrms-backend` stämmer inte lösenordet i
`ssrms.env` med det i `/etc/mosquitto/ssrms/passwd`. Sätt samma lösenord igen:

```bash
sudo mosquitto_passwd -b /etc/mosquitto/ssrms/passwd ssrms-backend "<lösenordet i ssrms.env>"
sudo systemctl reload mosquitto
```

### Rummet visar Okänd

Ingen nod har skickat data inom tidsgränsen. Direkt efter en omstart av servern
är det normalt den första minuten. Annars: se nästa avsnitt.

## Noden

### Noden är Frånkopplad eller Okänd

*Frånkopplad* betyder att brokern har sett anslutningen brytas. *Okänd*
betyder att servern inte har fått data på över en minut.

1. Lyser lysdioden? Om inte: ström.
2. Blinkar den? Då når noden inte servern. Kontrollera Wi-Fi och att Pi:n är igång.
3. Anslut noden till en dator och titta på utskrifterna med `mpremote repl`.
4. Titta i Mosquittos logg efter nodens namn:
   `sudo grep rack-01 /var/log/mosquitto/mosquitto.log | tail`.
   - `not authorised`: fel lösenord i `node_secrets.py`, eller noden är borttagen.
   - Inga rader alls: noden når inte Pi:n. Kontrollera `MQTT_HOST` och Wi-Fi.

### Noden startar inte

Anslut till datorn och kör `mpremote repl`. Vanliga meddelanden:

| Meddelande | Orsak |
|---|---|
| `node_secrets.py saknas` | Filen är inte uppladdad |
| `ImportError: no module named 'umqtt'` | Installera med `mpremote mip install umqtt.simple` |
| Upprepade försök till Wi-Fi | Fel nätnamn eller lösenord, eller nätet är bara 5 GHz. Picon klarar bara 2,4 GHz. |
| Noden startar om var tionde sekund | Ett fel i programmet. Felet skrivs ut före omstarten. Avbryt med Ctrl+C inom tio sekunder för att komma åt Picon. |

### Sensorfel

- Kontrollera att DATA sitter på GP15 (stift 20) och att VCC och GND är rätt.
- Utan sensormodul behövs ett motstånd på 10 kΩ mellan DATA och 3,3 V.
- Byt sensor om felet finns kvar. DHT22 går sönder ibland.

### Värdena verkar fel

- Jämför med en vanlig termometer bredvid sensorn i tio minuter.
- Sitter sensorn i luftströmmen från AC:n eller nära en server som blåser ut varm luft? Flytta den.
- DHT22 har ±0,5 °C och ±2 till 5 % RH. Små skillnader mellan två noder är normalt.

### Sensorstatusen visar saknade meddelanden

Varje mätvärde har ett löpnummer. Fattas nummer räknas de som saknade.

- Efter att servern har startats om är några saknade meddelanden normalt.
  Det som skickades medan servern var nere sparas inte.
- Ökar antalet hela tiden: dålig Wi-Fi-signal. Titta på signalstyrkan. Under
  -75 dBm bör noden flyttas eller nätet förbättras.
- *Omstarter* ökar när noden har startats om, till exempel efter strömavbrott eller krasch.

## Larm

### Ett larm försvinner inte fast värdet är normalt

Larm har hysteres. Ett varningslarm vid 27 °C med hysteres 0,5 försvinner
först under 26,5 °C. Det är meningen, så att larmet inte slås av och på.
Hysteresen kan ändras under *Inställningar*.

### Det kommer inga larm till Teams, Slack eller ntfy

1. Är `SSRMS_WEBHOOK_URL` satt? `sudo grep WEBHOOK /etc/ssrms/ssrms.env`
2. Står det `Kunde inte skicka avisering` i loggen? Då når Pi:n inte adressen.
   Kontrollera internet och adressen.
3. Kvitteringar skickas aldrig, bara nya, ändrade och återställda larm.

### Det kommer larm när servern har startats om

Direkt efter omstart väntar servern en tidsgräns innan den larmar för tysta
noder. Kommer larmen ändå efter en minut är det noderna som inte hör av sig.
