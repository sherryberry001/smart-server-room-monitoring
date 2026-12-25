# Kopplingsschema

> Schemat är ritat utifrån databladen före kursstart och är inte provat på
> riktig hårdvara än. Kontrollera stiften mot kursens kit och modulens
> märkning innan strömmen kopplas in. Resultatet förs in i testprotokollet (HW-01, HW-02).

## Komponenter per nod

| Komponent | Antal | Kommentar |
|---|---|---|
| Raspberry Pi Pico 2 WH | 1 | H betyder med lödda stiftlister |
| DHT22 (AM2302) | 1 | Helst som modul med inbyggt motstånd. Annars 10 kΩ pull-up. |
| RGB-lysdiod, gemensam katod | 1 | Gemensam anod går också, se `LED_COMMON_ANODE` |
| Motstånd 220 Ω | 1 | för röd |
| Motstånd 100 Ω | 2 | för grön och blå |
| Motstånd 10 kΩ | 1 | bara om DHT22 inte sitter på en modul |
| Kopplingsdäck, kablar, USB-nätdel 5 V | | |

## Kopplingar

| Från | Pico 2 W (fysiskt stift) | GPIO | Kommentar |
|---|---|---|---|
| DHT22 VCC (stift 1) | 36 | 3V3(OUT) | 3,3 V räcker för DHT22 |
| DHT22 DATA (stift 2) | 20 | GP15 | 10 kΩ mellan DATA och 3V3 om modul saknas |
| DHT22 stift 3 | | | används inte |
| DHT22 GND (stift 4) | 38 | GND | |
| LED röd, via 220 Ω | 21 | GP16 | |
| LED grön, via 100 Ω | 22 | GP17 | |
| LED blå, via 100 Ω | 24 | GP18 | |
| LED gemensam katod (längsta benet) | 23 | GND | |

Stiften kan ändras i [firmware/config.py](../firmware/config.py) (`SENSOR_PIN`, `LED_PINS`).

```
                 Raspberry Pi Pico 2 W (ovanifrån, USB uppåt)

                        ┌─────┤USB├─────┐
                 GP0  1 │ ●           ● │ 40 VBUS
                        │ :           : │
                        │             ● │ 38 GND ─────────────── DHT22 GND
                        │             ● │ 36 3V3(OUT) ──┬─────── DHT22 VCC
                        │ :           : │               │
                        │             : │             [10k]  (om modul saknas)
                        │             : │               │
  DHT22 DATA ── GP15 20 │ ●           ● │ 21 GP16 ──[220 Ω]── LED röd
                        │             ● │ 22 GP17 ──[100 Ω]── LED grön
                        │             ● │ 23 GND ──────────── LED katod
                        │             ● │ 24 GP18 ──[100 Ω]── LED blå
                        └───────────────┘

  Den andra änden av 10k går till DHT22 DATA.
```

## Varför de här värdena

**Pull-up på DHT22.** Datalinjen behöver ett motstånd mot 3,3 V. Firmware slår på
Picons inbyggda pull-up, men den är svag (cirka 50 kΩ) och räcker inte alltid
med längre kablar. En modul har oftast ett motstånd på kortet. Annars behövs 10 kΩ.

**Motstånd till lysdioden.** Picons utgångar ger 3,3 V och är som standard
inställda för 4 mA. Röd lysdiod har cirka 2,0 V framspänning:
(3,3 - 2,0) V / 220 Ω ≈ 6 mA. Grön och blå har cirka 3,0 V och skulle bli mycket
svaga med 220 Ω, därför 100 Ω: (3,3 - 3,0) V / 100 Ω ≈ 3 mA. Firmware dämpar
dessutom med PWM till 30 % (`LED_BRIGHTNESS`). Värdena är beräknade, inte uppmätta.
Om kitets lysdiod har inbyggda motstånd behövs inga.

**GP15 och GP16 till GP18.** Stiften ligger nära varandra och nära jord, så
kablarna blir korta. De används inte av Wi-Fi-kretsen på Pico 2 W.

## Placering i rummet

- Sätt den första noden vid rackets framsida, där servrarna suger in luft, i
  mitthöjd. Det är luften där som avgör om utrustningen klarar sig.
- Sätt inte sensorn i direkt luftström från AC:n eller från serverns utblås.
- En andra nod vid AC:n visar om felet sitter i kylningen eller i luftflödet.
- Lysdioden ska synas från dörren.
- Kontrollera Wi-Fi-signalen i sensorstatusen. Under -75 dBm blir det fler
  tappade meddelanden.

## Servern

Raspberry Pi Zero 2 W behöver inga extra komponenter. Använd en nätdel på
5 V och minst 2,5 A, och ett microSD-kort på minst 16 GB. Sätt servern där den
inte blir varm, gärna utanför serverrummet så att den fungerar även när kylningen inte gör det.
