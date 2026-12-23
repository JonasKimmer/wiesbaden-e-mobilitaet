# Wie elektrisch ist Wiesbaden unterwegs?

Anwendung für Challenge 06. Die beiden Oberflächen lesen dieselbe SQLite-Datei. Der Datenstand der Auslieferung umfasst die Jahre 2021 bis 2025.

## Projektarbeit von Oussama Mabchour und Jonas Kimmer

[Paper (PDF)](projektarbeit/Paper.pdf) · [LaTeX-Quelle](projektarbeit/Paper.tex) · [Präsentation (PowerPoint, 16 Folien)](projektarbeit/Praesentation.pptx) · [Quellen und Lizenzen](QUELLEN.md) · [Webseite](https://wiesbaden-elektrisch.vercel.app)

Zum Ausprobieren gleich zu [Lokal starten](#lokal-starten).

Das Paper mit `cd projektarbeit && tectonic Paper.tex` bauen. `python projektarbeit/pruefskript.py` rechnet die Zahlen des Papers aus den Quelldateien nach, schreibt sie nach `projektarbeit/zahlen.txt` und erzeugt die Diagramme (vorher `pip install -r requirements.txt matplotlib` ausführen).

## Ergebnis 2025

| | mit Ladehubs | ohne Ladehubs |
|---|---|---|
| E-Fahrzeuge (BEV und PHEV) je Ladepunkt | 9,5 | 15,4 |
| nur BEV je Ladepunkt | 5,8 | 9,4 |
| Leistungsvorgabe der EU (AFIR) erfüllt zu | 309 % | 235 % |
| Ladepunkte im Wohnumfeld, ohne Bahnhöfe und Einkaufszentren | 1.073 von 1.266 | 591 von 784 |

Zwölf der 26 Ortsbezirke haben Nachholbedarf. Bis zum Richtwert fehlen 496 Ladepunkte.

## Definitionen

Die Werte stehen als Konstanten am Anfang von build.py und gelten für Webseite, Superset und Paper.

- **E-Fahrzeuge** sind BEV und PHEV. Die Webseite kann auf „nur BEV“ umschalten.
- **Ladehub** ist eine Adresse mit mindestens 50 Ladepunkten. Das sind das Parkhaus Elsässer Platz (422) und die Tiefgarage Kurhaus (60). Vergleiche zwischen Bezirken rechnen ohne Ladehubs.
- **Einstufung** nach E-Fahrzeugen je Ladepunkt. Bis 10 gut (EU-Richtwert von 2014), bis 20 angespannt, darüber oder ohne Ladepunkt Nachholbedarf. Die Grenze von 20 ist eine eigene Festlegung.
- **Leistungsvorgabe** nach AFIR sind 1,3 kW je BEV und 0,8 kW je PHEV. Sie gilt eigentlich für Mitgliedstaaten.
- **Wohnortnah** sind Ladepunkte bis 200 m Luftlinie zu einem Wohngebiet.

## Grenzen

- Private Wallboxen, Auslastung und tatsächliches Ladeverhalten sind nicht erfasst.
- Stillgelegte Ladepunkte fehlen im Register. Frühere Jahre wirken deshalb eher zu schlecht versorgt.
- Der Import eines neuen Jahrgangs ist mit künstlichen Daten getestet, nicht mit einer echten Lieferung.
- Die Quelldatei der Stadt nennt Betreiber, darunter vermutlich einzelne Privatpersonen. Der Export für die Webseite enthält das Feld nicht.

## Einsatz von KI

Große Teile von Code, Tests, Superset-Dashboard, Paper, Folien und dieser README sind mit Claude (Anthropic) entstanden oder überarbeitet worden. Ein erster Dashboard-Entwurf der KI wurde wegen seiner Gestaltung verworfen. Das Prüfskript ist ebenfalls mit KI entstanden und ersetzt keine eigene Kontrolle.

- [ ] Ergänzen, welche KI für die erste Fassung genutzt wurde und wofür
- [ ] Ergänzen, welche Zahlen und Codeteile ihr selbst geprüft habt

## Lokal starten

Docker mit Compose v2, Bash und OpenSSL installieren. Aus dem entpackten Projektverzeichnis ausführen.

    bash start.sh
    docker compose ps
    docker compose logs -f superset

Beim ersten Start werden Images geladen und die Superset-Metadaten angelegt. Das dauert einige Minuten. Das Portal unter http://localhost:3000 startet unabhängig vom Dashboard. Superset ist unter http://localhost:8088/superset/dashboard/wiesbaden/ erreichbar, sobald http://localhost:8088/health mit OK antwortet. Benutzer admin, Passwort ADMIN_PASSWORD aus der automatisch erzeugten Datei .env. Das Importpasswort steht dort unter IMPORT_PASSWORD. .env privat halten. Die Datei superset.zip ist eine ältere Exportsicherung mit acht Diagrammen und wird nicht benötigt. Der reguläre Start erzeugt das Dashboard automatisch.

    docker compose exec -T portal python test_pipeline.py
    docker compose stop
    docker compose start

## Funktionsumfang

- Apache Superset 6.0.0 bietet 19 Diagramme und Tabellen in fünf Reitern (Überblick, Bedarf, Entwicklung, Wohnortnähe, Alle Werte) mit Bezirks- und Jahresfilter. Die Zeitreihen bleiben über alle Jahre sichtbar. Altersgruppen und Wohnbebauung liegen nur bis 2024 vor. Bei Bedarf die Diagramme nach dem Import neu laden. Die initiale Dashboarddefinition steht in dashboard.py. Änderungen an einem bestehenden Dashboard bleiben beim Neustart erhalten. Wer von einer älteren Fassung kommt, legt das Dashboard mit `docker compose exec -e REBUILD=1 superset python /demo/dashboard.py` einmalig neu an. Eigene Änderungen daran gehen dabei verloren. Eine veraltete Datenbank unter runtime erkennt das Portal beim Start und berechnet sie neu.
- Das ergänzende Python-Portal bietet Straßenkarte, Ladeeinrichtungen, Vergleich mit ähnlich großen Bezirken, Berichtstext, Druck, CSV-Import, Ladepunktfilter und interaktive Streudiagramme. Die Karte nutzt OpenStreetMap-Kacheln und bei Ladefehlern einen lokal gespeicherten vereinfachten Straßenausschnitt. Die Karte in Superset lädt ihren Kartenstil von CARTO. Die externen Kartendienste erhalten beim Aufruf IP-Adresse und Kartenausschnitt.
- Unter Wohnortnähe bleiben Gesamtwerte sichtbar. Beide Filter gemeinsam aktivieren, um Bahn und Einkaufszentren gleichzeitig auszuschließen. Bei Überschneidungen wird ein Punkt nur einmal abgezogen. Der Tabellenwert je 1.000 Einwohner bezieht sich hier auf die Auswahl.
- Unter Zusammenhänge zeigen die Achsen Siedlungsstruktur, Alter oder Bevölkerungsdichte und eine frei wählbare Versorgungskennzahl. Jeder Bezirk zählt einmal. Der Schalter schließt Bezirke mit einem Ladehub aus. Fehlende Werte und undefinierte Quoten werden paarweise ausgeschlossen. Pearson r beschreibt lineare Beziehungen, keine Ursache und keine individuelle Nutzung. Es handelt sich um Bezirksvergleiche, keinen Test räumlicher Autokorrelation.
- Beispiel 2024 mit 26 Bezirken. Anteil ab 65 und Ladepunkte je 1.000 Einwohner ergeben r = −0,361, ohne Bezirk 06 r = −0,347. Anteil kleiner Wohngebäude und Ladepunkte je 1.000 Wohnungen ergeben r = −0,309. Die Korrelation von Anteil kleiner Gebäude und BEV-Anteil liegt bei +0,063.

## Daten und Aktualisierung

data enthält acht CSV-Quellen. build.py lädt sie als Tabellen kfz_bestand, kfz_neu, ladeinfrastruktur, wohnungs, bevoelkerung, bezirke, umfeld und zentren. Die drei berechneten Tabellen monitor, standorte und korrelationen werden ebenfalls als CSV unter runtime exportiert. Die Datenbank heißt runtime/monitor.db. Beim ersten Start erzeugt das Portal diese Dateien aus den Quellen. Für eine separate Berechnung außerhalb des laufenden Betriebs kann man nach Installation der requirements.txt mit WI_DIR=neu python build.py einen frischen Ausgangsstand aus data erzeugen.

1. Im Portal **Daten & Methodik** öffnen, unten auf **Weitere Analysen & CSV** und dann auf **CSV-Import** klicken. Dort die vollständigen Quelldateien herunterladen. Neue Jahrgänge anhängen oder bestehende Zeilen berichtigen. Dateinamen, Kopfzeile, UTF-8 und Trenner beibehalten. Die Wohnungsdatei behält ihren Namen auch für neuere Jahre. Je Bezirk und Jahr bei den Strukturdaten genau eine Zeile liefern. Bei den Kfz-Daten ist zusätzlich die Antriebsart relevant. Für jedes neue Bestandsjahr müssen die BEV- und PHEV-Werte aller 26 Bezirke zum 31.12. vorliegen.
2. Aktive Ladeeinrichtungen mit eindeutiger ID und AC/DC-Summen prüfen. Historische Schlüssel dürfen über den Import nicht gelöscht werden. Stilllegungen und Änderungen der Gebietsgrenzen benötigen eine gesonderte Datenmigration. Jahresendwerte ergeben sich aus dem aktuellen Register und dem Datum der Inbetriebnahme. Für exakte historische Daten sind archivierte Stichtagsregister nötig.
3. Eine oder mehrere der fünf jährlich veränderlichen Dateien und Importpasswort auswählen. Vorschau kontrollieren. Die Vorschau gilt 30 Minuten. Eine neue Vorschau ersetzt die vorherige. Erst die Freigabe tauscht die Datenbank aus. Der bisherige Datenstand liegt unter runtime/history. Importe nacheinander durchführen. Fehlende Strukturwerte bleiben leer. Ein Kfz-Jahr allein garantiert keinen vollständigen Stand der anderen Quellen.
4. Bezirksgrenzen, Umfeld und Einkaufszentren sind Referenzdaten. Die Tabelle zentren enthält den historischen Adressauszug mit Auswertung für 2025. Berechnet werden Abstände aus umfeld. Für aktualisierte Geometrien eine neue Version der Referenzdateien bereitstellen und alle aktuellen Quellen offline neu rechnen.

## Betrieb

Diese Konfiguration ist für einen einzelnen Rechner mit einem Importprozess ausgelegt. Docker bindet an Loopback. Für gemeinsames Hosting einen TLS-Reverse-Proxy mit Zugangsschutz für beide Dienste verwenden, SUPERSET_URL in .env setzen, Superset-Berechtigungen einschränken und die Metadaten auf PostgreSQL migrieren. SQLite-Zugriff ist in dieser isolierten Superset-Installation ausdrücklich freigeschaltet. Keine öffentliche Freigabe mit diesen Voreinstellungen. Das Portal schützt Schreibzugriffe mit dem Importpasswort, Lesen ist lokal offen. Vor Updates runtime, .env und das Docker-Volume meta sichern. Passwörter werden bei der Ersteinrichtung erzeugt. Eine spätere Änderung von ADMIN_PASSWORD allein ändert den vorhandenen Admin nicht.

## Hosting

Die veröffentlichte Webseite liegt auf Vercel und zeigt den Ordner docs. Für die interaktive Leseansicht in GitHub Pages unter Settings → Pages
„Deploy from a branch“, main und /docs wählen. Nach Datenänderungen mit
laufendem Portal `python export_pages.py` ausführen und docs erneut committen.
Der Export enthält öffentliche Standortdaten und Statistiken. Vor Veröffentlichung
die Freigabe neuer Daten prüfen. CSV-Import und Superset erfordern Docker.
Für eine geschützte Cloud-Vorschau kann PORTAL_BIND=0.0.0.0 in .env gesetzt
werden. Ohne diese Einstellung bleibt das Portal lokal erreichbar.

## Bahnhöfe & Zentren

Das Register gruppiert OSM-Haltepunkte mit zugehörigen Gebäuden und ordnet sie
über den Haltepunkt bzw. einen Innenpunkt des Zentrums einem Ortsbezirk zu.
Bei neuen OSM-Daten die Zuordnung in places.py prüfen. Die 200-m-Distanz
berücksichtigt auch die Gebäudegeometrien und überschreitet Bezirksgrenzen.
Name und Adresse sind Beschriftungen. Das Deaktivieren entfernt den Standort
aus dem jeweiligen Ausschlussfilter für alle Jahre. Änderungen liegen in
localStorage des Browsers. Datenbank, Downloads und Superset bleiben unverändert.

## Dashboard und eigene Auswertungen

Das neue Dashboard nutzt die Layouts, lokalen Schriften und Karten des Klickentwurfs.
Unter **Eigene Daten → + Neu** eine Zahlenspalte anlegen. Werte direkt eingeben
oder eine CSV mit Kopfzeile über **CSV laden** zuordnen. Beispiel:

```csv
Bezirk;Jahr;Ausbauziel
Mitte;2025;100
Nordost;2025;140
```

Die Zielwerte sind fiktiv. Die Zuordnung erfolgt nach Bezirksnummer oder Name
und Jahr. Jeder Schlüssel darf nur einmal in der Datei vorkommen. Eine leere
Zelle ersetzt den Wert durch einen fehlenden Wert. Die Formel nutzt die ausgewählte
Basisspalte links und die eigene Spalte rechts. Division durch null bleibt leer.
Im Diagrammeditor stehen Rohwerte und berechnete Spalten zur Auswahl. Die
Aggregation fasst bei der Jahresachse Bezirke und bei der Bezirksachse Jahre
zusammen. Jahresbestände sollten nicht über mehrere Jahre addiert werden.

Eigene Spalten, gespeicherte Diagramme und Änderungen an Standorten liegen im
localStorage dieses Browserprofils je Domain. Beim Löschen der Websitedaten gehen
sie verloren. CSV-Export ist über das Downloadsymbol und im Diagrammeditor möglich.
Die zentrale Datenbank und Superset bleiben davon getrennt. Weitere Analysen und
die serverseitigen Funktionen der Docker-Version sind über Daten & Methodik erreichbar.
Die Detailkarte lädt beim Zoomen graustufig dargestellte OpenStreetMap-Kacheln nach.

Frontend-Test mit Playwright und Chromium unter /usr/bin/chromium (anderer Pfad über die Umgebungsvariable CHROME):
`python tests/dashboard_smoke.py http://localhost:3000/`.
Für docs lokal mit `python -m http.server 3911 --directory docs` starten und
`python tests/dashboard_smoke.py` ausführen. Die Quelldateien liegen unter
static/ui, der Export unter docs/static/ui. Lizenzen liegen bei den Assets.
