# Prüfbericht der Datenstrecke

Automatisch erzeugt von `pipeline/build.py`. Nicht von Hand bearbeiten.

Letzter Stichtag: **31.12.2025** · E-Fahrzeuge (BEV+PHEV): **12.083** · öffentliche Ladepunkte: **1.268** · E-Fahrzeuge je Ladepunkt: **9.5** (ohne Hubs: 15.4)

| Prüfung | Ergebnis | Hinweis |
|---|---|---|
| 26 Ortsbezirke in den Geometrien | ✅ ok | 26 gefunden |
| Gesamtfläche plausibel (Wiesbaden ≈ 204 km²) | ✅ ok | 203.7 km² |
| Ladeeinrichtungen mit gültigem Inbetriebnahmedatum | ✅ ok | 0 ohne Datum |
| Ladepunkte = AC + DC | ✅ ok | 0 Abweichungen |
| Ladehubs (≥ 50 Ladepunkte an einem Standort) | ⚠️ auffällig | Klarenthaler Straße 28A (Rheingauviertel, Hollerborn): 422 LP; Kurhausplatz 1 (Nordost): 60 LP – werden in der Kennzahl 'ohne Hubs' herausgerechnet |
| Ladeeinrichtungen mit Sammelkoordinate | ⚠️ auffällig | 216 Einrichtungen teilen sich eine Koordinate (Standort korrekt, Einzelposition unbekannt) |
| Status aller Ladeeinrichtungen | ✅ ok | Datensatz enthält nur aktuell betriebene Ladepunkte; stillgelegte fehlen → Zeitreihe vor heute ist eine Untergrenze |
| Bevölkerung: 26 Ortsbezirke je Jahr zugeordnet | ✅ ok | 2021: 26, 2022: 26, 2023: 26, 2024: 26, 2025: 26 |
| BEV-Bestand steigt monoton | ⚠️ auffällig | Rückgang zu 2022-12-31: 2890 (größter Rückgang Ortsbezirk 03: -698) – vermutl. Ab-/Ummeldung von Leasing-/Mietflotten (Hinweis des Amts) |
| Datensätze ohne Ortsbezirk-Zuordnung (ID 99) | ⚠️ auffällig | in Summen enthalten, auf Karten nicht darstellbar (max. 14 E-Fz) |
| Bevölkerung zu jedem Stichtag aktuell (Dezember des Stichtagsjahrs bzw. Vorjahrs) | ✅ ok | fehlender Jahrgang: Titel auf der Open-Data-Plattform prüfen (fetch_opendata.py), sonst wird ein älterer Stand genutzt |
| Durchschnittsalter nur für einzelne Jahre | ⚠️ auffällig | Stand(e): 2025; frühere Jahre ohne Wert |
| Wohngebäudedaten reichen bis zum letzten Stichtag | ⚠️ auffällig | letzter Stand 2024, für spätere Stichtage fortgeschrieben |
