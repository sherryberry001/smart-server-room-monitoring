# Firmware för sensornoden

MicroPython för Raspberry Pi Pico 2 W (RP2350) med en DHT22 och en RGB-lysdiod.
Kopplingen finns i [docs/08-kopplingsschema.md](../docs/08-kopplingsschema.md).

> Instruktionerna nedan är skrivna före kursstart och är ännu inte provade på
> riktig hårdvara. Det som är testat är logiken, på datorn, och att alla filer
> kompilerar med MicroPythons kompilator `mpy-cross`. Se testprotokollet.

## Filer

| Fil | Innehåll |
|---|---|
| `main.py` | Startpunkt. Kopplar ihop riktig hårdvara med `NodeApp`. |
| `config.py` | Inställningar som inte är hemliga: stift, mätintervall, TLS |
| `node_secrets.example.py` | Mall för Wi-Fi- och MQTT-uppgifter |
| `lib/ssrms_node/logic.py` | Ren logik: ämnen, gränsvärden, LED-mönster, backoff, meddelanden |
| `lib/ssrms_node/app.py` | Huvudloopen som tillståndsmaskin, utan direkt beroende till hårdvaran |
| `lib/ssrms_node/hw.py` | Tunna klasser runt `machine`, `dht`, `network` |

Att hårdvaran skickas in i `NodeApp` gör att samma kod kan köras med låtsashårdvara
i `tests/firmware/` på en vanlig dator.

## Så fungerar noden

1. Lysdioden lyser blått under uppstart.
2. Noden ansluter till Wi-Fi och sedan till MQTT-brokern. Den registrerar ett
   Last Will-meddelande `offline` så att brokern meddelar servern om noden
   försvinner utan att säga hejdå. Efter anslutning skickar den `online`.
3. Var tionde sekund läses sensorn och ett JSON-meddelande skickas till
   `ssrms/v1/<nod-id>/telemetry`.
4. Gränsvärden tas emot på `ssrms/v1/config/thresholds`. Meddelandet är sparat
   (retained) i brokern så noden får det direkt vid anslutning.
5. Lysdioden visar klimatet: grönt OK, gult varning, rött kritiskt, lila
   sensorfel. Blinkar den saknar noden kontakt med servern och bedömer själv
   utifrån senast kända gränsvärden.
6. Tappas Wi-Fi eller MQTT väntar noden allt längre mellan försöken, från en
   eller två sekunder och dubbelt så länge varje gång, högst 60 sekunder.
   Lite slumpmässig spridning gör att flera noder inte försöker samtidigt.

## Installera på Picon

Du behöver `mpremote` på datorn: `pip install mpremote`.

1. Hämta MicroPython för **Pico 2 W** (`RPI_PICO2_W`) från
   https://micropython.org/download/RPI_PICO2_W/. Håll BOOTSEL nedtryckt när du
   ansluter USB-kabeln och kopiera `.uf2`-filen till enheten som dyker upp.
2. Kontrollera att MQTT-biblioteket finns:
   ```bash
   mpremote exec "import umqtt.simple; print('ok')"
   ```
   Saknas det: `mpremote mip install umqtt.simple` (Picon måste då vara på Wi-Fi,
   eller installera från datorn enligt MicroPythons dokumentation för `mip`).
3. Skapa nodens MQTT-konto på servern: `sudo ssrms-add-node rack-01`.
   Skriptet skriver ut lösenordet en gång.
4. Fyll i hemligheterna:
   ```bash
   cd firmware
   cp node_secrets.example.py node_secrets.py
   # Redigera node_secrets.py: NODE_ID, WIFI_SSID, WIFI_PASSWORD, MQTT_HOST, MQTT_USER, MQTT_PASSWORD
   ```
5. Ladda upp och starta om:
   ```bash
   mpremote cp -r lib :
   mpremote cp config.py node_secrets.py :
   mpremote cp main.py :
   mpremote reset
   ```
6. Följ utskrifterna med `mpremote repl`. Avsluta med Ctrl+X.

`node_secrets.py` ligger i `.gitignore`. Checka aldrig in den.

## Byta sensor eller stift

Ändra i `config.py`. `SENSOR_TYPE = "DHT11"` fungerar men har sämre noggrannhet
(±2 °C mot ±0,5 °C) och klarar bara 20 till 80 % RH. Har lysdioden gemensam anod
sätter du `LED_COMMON_ANODE = True`.

## Vakthund

`WATCHDOG = True` startar en hårdvaruvakthund som startar om Picon om loopen
hänger sig i mer än åtta sekunder. Den är avstängd tills noden har körts en tid
på riktig hårdvara, eftersom en vakthund som slår till under utveckling gör det
svårt att komma åt Picon. Se ADR-013 i
[docs/10-tekniska-designbeslut.md](../docs/10-tekniska-designbeslut.md).

## Felsökning

Se [docs/15-felsokningsguide.md](../docs/15-felsokningsguide.md). Kort:
om noden kraschar skriver `main.py` ut felet, väntar tio sekunder och startar
om. Under de tio sekunderna kan du avbryta med Ctrl+C i `mpremote repl`.
