# Prüfanleitung für die KI-Tabelle

Die Tabelle „Kennzeichnung des KI-Einsatzes“ in der README hat Kästchen, die nur ihr abhaken dürft: Sie bestätigen,
dass ihr etwas selbst geprüft habt. Diese Anleitung sagt für jede Zeile, *was* ihr konkret tun könnt und welches
Ergebnis herauskommen muss. Hakt ein Kästchen erst ab, wenn ihr es wirklich gemacht habt, und schreibt bei
Abweichungen kurz dazu, was ihr gefunden habt. Auch das zählt für die Jury („kritischer, reflektierter Einsatz von KI“).

> Diese Anleitung ist selbst ein KI-Entwurf. Die erwarteten Werte stammen aus `data/processed/` (Stand 31.12.2025).

## 1. Datenexploration: gegen die Rohdaten nachrechnen

Öffnet `data/raw/kfz_bestand_antriebsart.csv` und `data/raw/ladeinfrastruktur_ladepunkte.csv` in Excel/Numbers.

| Prüfung | So geht's | Erwartet |
|---|---|---|
| E-Fahrzeuge Ende 2025 | Filter `datum = 2025-12-31`, `antriebsart` = BEV oder PHEV, Summe `fahrzeuge` | **12.083** |
| Ladepunkte Ende 2025 | Filter `inbetriebnahmedatum ≤ 31.12.2025`, Summe `ladepunkte` | **1.268** |
| Ladeleistung Ende 2025 | gleicher Filter, Summe `nennleistung_kw` | **41.257 kW** |
| Ladehub Elsässer Platz | nach `strasse` = „Klarenthaler Straße“, `hausnummer` = 28A filtern, Summe `ladepunkte` | **422** |
| Tiefgarage Kurhaus | `strasse` = „Kurhausplatz“, Summe `ladepunkte` | **60** |
| Rückgang Südost | Kfz-Bestand, `ortsbezirk_id` 3, BEV, 30.06.2022 vs. 31.12.2022 | **1.160 → 462** |

Kennzahl daraus: 12.083 ÷ 1.268 = **9,5**. Ohne beide Hubs: 12.083 ÷ (1.268 − 422 − 60) = **15,4**.

## 2. Code lesen und verstehen

Lest mindestens diese drei Stellen und erklärt sie euch gegenseitig in eigenen Worten:

* `pipeline/config.py`: alle Festlegungen (was ist ein E-Fahrzeug, ab wann ein Ladehub, AFIR-Werte).
* `pipeline/build.py`, Funktionen `lade_ladepunkte` und `ladepunkte_zeitreihe`: Wie wird ein Standort gebildet,
  wie entsteht aus dem Inbetriebnahmedatum die Zeitreihe?
* `update.sh`: Welche Schritte laufen bei der jährlichen Aktualisierung in welcher Reihenfolge?

Gute Kontrollfrage: *Warum hat die erste Version die Tiefgarage Kurhaus nicht als Ladehub erkannt?*
(Antwort steht in der README unter „Grenzen, Annahmen und Probleme“.)

## 3. Summen je Stichtag abgleichen

Im Dashboard den Stichtag-Filter auf **31.12.2024** stellen und die Zahl im Überblick notieren. Dann wie in Schritt 1,
aber mit 2024-12-31 bzw. Inbetriebnahme ≤ 31.12.2024 nachrechnen. Erwartet: **9.540 E-Fahrzeuge, 931 Ladepunkte, 10,2**.

## 4. Definitionen bewusst entscheiden

Diskutiert im Team und notiert eure Entscheidung mit einem Satz Begründung in der README:

* Zählen Plug-in-Hybride als E-Fahrzeug? (Tab 06 zeigt: ohne sie 4 statt 12 Ortsbezirke mit Nachholbedarf.)
* Ladehub ab 50 Ladepunkten, oder lieber ab 20 / 100? (Tab 06 zeigt die Auswirkung.)
* Ist „über 20 E-Fahrzeuge je Ladepunkt = Nachholbedarf“ eine sinnvolle Grenze?

Zum Ausprobieren: Wert in `pipeline/config.py` ändern, `./update.sh` ausführen, Dashboard ansehen, zurückändern.

## 5. Korrelationen einordnen

Tab 03 öffnen. Prüft, ob ihr diese drei Sätze in eigenen Worten erklären könnt:

* Was bedeutet ρ = 0,54 zwischen Einfamilienhaus-Anteil und E-Fahrzeugen je Ladepunkt?
* Warum ist das kein Beweis, dass Einfamilienhäuser die *Ursache* sind?
* Warum reichen 26 Ortsbezirke nur für vorsichtige Aussagen?

## 6. Ausblick und Sensitivität

* Ausblick (Tab 05): Die Fortschreibung nimmt das Wachstum 2023–2025 (BEV +33 %, PHEV +7 % pro Jahr) für alle
  Ortsbezirke gleich an und rechnet mit der heutigen Ladeleistung. Ist das plausibel? Was spricht dagegen?
* Sensitivität (Tab 06): Welche Aussage bleibt bei allen Varianten gleich, welche ändert sich?

## 7. Tests

`tests/test_ergebnisse.py` öffnen und einen Test auswählen, etwa `test_jeder_ort_mit_mindestens_50_ladepunkten_ist_ladehub`.
Nachvollziehen, was er prüft, und den Test absichtlich kaputt machen (z. B. in `config.py`
`HUB_MIN_LADEPUNKTE = 500` setzen), dann `.venv/bin/python pipeline/build.py --no-db && .venv/bin/python -m pytest -q`
ausführen. Der Test muss fehlschlagen. Danach den Wert zurücksetzen.

## 8. Texte und Präsentation

Dashboard-Texte, README und Folien sind KI-Entwürfe. Lest sie laut vor: Was ihr so nicht sagen würdet, schreibt um.
