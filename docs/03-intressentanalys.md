# Intressentanalys

Intressenterna gäller den fiktiva beställaren i
[02-bestallarprofil.md](02-bestallarprofil.md) och kursen.

## Intressenter

| Intressent | Roll | Intresse i projektet | Inflytande | Påverkan om behovet missas |
|---|---|---|---|---|
| Maria, IT-ansvarig | Beställare och huvudanvändare | Få veta i tid när något är fel, enkelt att använda | Högt | Systemet används inte |
| Extern IT-konsult | Tekniker, får larm | Tydliga larm med orsak, kunna felsöka och ändra gränser | Medel | Fel åtgärdas sent |
| VD | Betalar, vill kunna titta | Driftsäkerhet, låg kostnad | Högt, men lite engagerad | Projektet får inte fortsätta |
| Anställda | Indirekt | Att systemen fungerar | Lågt | Märks först vid avbrott |
| Utbildaren | Spelar beställaren, bedömer | Agilt arbete, spårbarhet, överlämning | Högt | Underkänt |
| Projektgruppen | Utvecklar | Lära sig, leverera något som fungerar | Högt | |
| Skolans IT och nätverk | Miljö för demo | Att utrustningen inte stör nätet | Lågt | Demo fungerar inte på plats |

## Påverkan och intresse

```mermaid
quadrantChart
  title Intressenter
  x-axis Lågt intresse --> Högt intresse
  y-axis Litet inflytande --> Stort inflytande
  quadrant-1 Samarbeta nära
  quadrant-2 Håll nöjd
  quadrant-3 Följ
  quadrant-4 Håll informerad
  Maria: [0.9, 0.85]
  Utbildaren: [0.8, 0.9]
  VD: [0.3, 0.8]
  IT-konsult: [0.75, 0.45]
  Anställda: [0.2, 0.15]
  Skolans IT: [0.15, 0.3]
```

## Vad det betyder för arbetet

- **Maria** ska vara med på varje sprint review. Hennes frågor styr prioriteringen.
  Hon är inte teknisk, så demonstrationer görs i dashboarden och på sensorn, inte i kod.
- **IT-konsulten** representeras av krav på felsökningsguide, driftsättningsguide
  och tydliga larmtexter med värde och gräns. Rollen "tekniker" i systemet är
  tänkt för konsulten.
- **VD:n** representeras av rollen "läsare" och av kravet på ingen löpande kostnad.
- **Utbildaren** bedömer arbetssättet. Därför dokumenteras planering, möten,
  ändrade krav och beslut löpande, med spårbarhet från krav till test.
- **Skolans nätverk** kan blockera MQTT eller kräva inloggning på Wi-Fi. Gruppen
  tar med en egen router eller mobil hotspot till demonstrationen (se risk R-05).

## Kommunikation

| Med vem | Hur | När |
|---|---|---|
| Beställaren | Sprint review, frågor via utbildaren | Varje tisdag och vid behov |
| Gruppen | Daily stand-up, GitHub-tavlan, gruppens chatt | Varje arbetsdag |
| Utbildaren | Handledning, uppstartsdokument, rapport | Enligt kursplaneringen |
