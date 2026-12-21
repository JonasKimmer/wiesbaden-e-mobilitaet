# Präsentationsentwurf · 22.01.2027

> Foliensatz: [`praesentation.pptx`](praesentation.pptx), dieselbe Reihenfolge, Sprechtext steht in den Notizen.
>
> Entwurf, von Claude (KI) erstellt. Bitte in eigene Worte bringen und die Zahlen vor dem Termin mit dem Dashboard abgleichen
> (Stand hier: Stichtag 31.12.2025). Vorgeschlagene Dauer: 10 Minuten plus Fragen. Vorführung live im Dashboard mit `?standalone=1`.

Die Folien folgen derselben Reihenfolge wie die Tabs im Dashboard. So kann man nach Folie 2 ins Dashboard wechseln und einfach
Tab für Tab weiterklicken, statt zwischen Folien und Browser hin und her zu springen.

---

## 1 · Titel (30 s)
**Wie elektrisch ist Wiesbaden unterwegs?**
Kleinräumiges Monitoring von E-Mobilität und öffentlicher Ladeinfrastruktur in 26 Ortsbezirken.
Jonas Kimmer, Oussama Mabchour · Challenge 6 · Amt für Statistik und Stadtforschung, Referat Smart City

## 2 · Die Antwort in einem Satz (1 min)
- **9,5 E-Fahrzeuge teilen sich einen öffentlichen Ladepunkt.** Das liegt beim EU-Richtwert von 10.
- Aber: Ohne die Ladehubs Parkhaus Elsässer Platz (422 Ladepunkte) und Tiefgarage Kurhaus (60) sind es 15,4.
- 12 von 26 Ortsbezirken haben Nachholbedarf.
- *Sprechhinweis:* Eine Zahl für die ganze Stadt verdeckt, wie ungleich es verteilt ist. Darum geht es im Rest.

→ **Wechsel ins Dashboard**

## 3 · Tab 01 Versorgung: Wo fehlen Ladepunkte? (1,5 min)
- Karte und Rangfolge zeigen: Außenbezirke wie Breckenheim (69,5), Naurod (43,5), Rambach (39) liegen hinten.
- Gut versorgt: Medenbach, Kostheim, Westend.
- Live zeigen: Stichtag auf 31.12.2024 stellen. Heßloch, Auringen und Breckenheim hatten dann noch **keinen einzigen** öffentlichen Ladepunkt.

## 4 · Tab 02 Ladeleistung (1,5 min)
- Seit 2024 misst die EU (AFIR) Leistung statt Ladepunkten: 1,3 kW je E-Auto, 0,8 kW je Plug-in-Hybrid.
- Wiesbaden erfüllt das insgesamt zu 309 %, weil Schnelllader mit 17 % der Ladepunkte 51 % der Leistung liefern.
- Je Ortsbezirk ändert sich das Bild: Südost hat wenige, aber starke Ladepunkte. Breckenheim und Naurod liegen bei **beiden** Maßen hinten.
- *Botschaft:* Welche Kennzahl man wählt, ändert die Antwort. Deshalb zeigen wir beide.

## 5 · Tab 03 Ursachen (1,5 min, Kür)
- Je mehr Ein- und Zweifamilienhäuser, desto mehr E-Fahrzeuge je öffentlichem Ladepunkt (ρ = 0,54).
- Je dichter besiedelt, desto besser versorgt (ρ = −0,66).
- Erklärung: In Einfamilienhaus-Gebieten wird mehr an der eigenen Wallbox geladen. Öffentlicher Bedarf ist dort kleiner, als die Kennzahl zeigt.
- *Ehrlich sagen:* 26 Ortsbezirke, Zusammenhang, kein Beweis für eine Ursache.

## 6 · Tab 04 Entwicklung (30 s)
- E-Fahrzeuge ×2,6 seit Ende 2021, Ladepunkte ×6,7, Ladeleistung ×7,7.
- Der Sprung 2024 ist der Ladehub. Ohne ihn sinkt die Kennzahl langsamer.

## 7 · Tab 05 Ausblick 2030 (1 min)
- Wenn der Trend von 2023 bis 2025 anhält: rund 36.700 E-Fahrzeuge in 2030.
- Mit heutiger Ladeleistung fehlt dann in 21 von 26 Ortsbezirken Leistung, am meisten in Südost.
- Bei halbem Tempo: 16 Ortsbezirke.
- *Wichtig:* Fortschreibung, keine Prognose. Annahmen stehen im Dashboard.

## 8 · Tab 06 Robustheit (1 min)
- Zentrale Festlegungen: Plug-in-Hybride zählen mit, Ladehub ab 50 Ladepunkten.
- Nur reine E-Autos: 4 statt 12 Ortsbezirke mit Nachholbedarf, aber 4 der 5 Schlusslichter bleiben gleich.
- Die Ladehub-Grenze verschiebt die Kennzahl (14,3 bis 16,2), aber nicht die Zahl der Ortsbezirke mit Nachholbedarf.
- *Botschaft:* Die Aussage „Diese Ortsbezirke liegen hinten“ ist belastbar. Die Zahl „12 von 26“ hängt an unserer Definition.

## 9 · Wie es gebaut ist (1 min, zurück auf Folien)
- Python-Datenstrecke: Rohdaten des Amts + Open-Data-API → Kennzahlen → Postgres → Superset
- **Ein Befehl für die jährliche Aktualisierung:** `./update.sh`. Auch die Texte im Dashboard entstehen aus den Daten.
- 25 automatische Tests, die die Ergebnisse gegen die Rohdaten nachrechnen. Schlägt einer fehl, wird das Dashboard nicht aktualisiert.
- Prüfbericht mit Auffälligkeiten (Sammelkoordinate, Leasingflotten in Südost, Ortsbezirk-ID 99)

## 10 · Grenzen und KI-Einsatz (1 min)
- Grenzen: stillgelegte Ladepunkte fehlen (Zeitreihe ist Untergrenze), private Wallboxen nicht erfasst, Leasingflotten verzerren den Bestand,
  AFIR je Ortsbezirk ist unsere eigene Übertragung.
- KI: Claude als Programmierassistent für Code, Texte und Gestaltung. **Hier eure eigene Prüfung schildern:** Was habt ihr nachgerechnet,
  was habt ihr verworfen oder geändert, welche Definition habt ihr bewusst entschieden? (siehe Tabelle im README)

## 11 · Empfehlung an die Stadt (30 s)
- Ausbau zuerst dort, wo beide Maße schlecht sind: Breckenheim, Naurod.
- Bedarf in Einfamilienhaus-Gebieten mit Daten zu privaten Wallboxen gegenprüfen (Netzbetreiber).
- Das Monitoring jährlich mit `update.sh` fortschreiben.

---

### Mögliche Fragen der Jury
- *Warum zählt ihr Plug-in-Hybride mit?* → Sie laden extern und belegen Ladepunkte. Abschnitt 06 zeigt, was sich ohne sie ändert.
- *Warum ohne Ladehub?* → Ein Parkhaus mit 422 Ladepunkten versorgt die ganze Stadt und würde seinen Ortsbezirk künstlich gut aussehen lassen.
- *Wie verlässlich ist die Zeitreihe?* → Untergrenze, weil stillgelegte Ladepunkte im Datensatz fehlen.
- *Woher wisst ihr, dass die Zahlen stimmen?* → Tests rechnen sie unabhängig aus den Rohdaten nach. Live zeigen: `pytest -q`.
