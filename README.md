# Wie elektrisch ist Wiesbaden unterwegs?

Anwendung für Challenge 06. Die beiden Oberflächen lesen dieselbe SQLite-Datei. Der Datenstand der Auslieferung umfasst die Jahre 2021 bis 2025.

## Lokal starten

Docker mit Compose v2, Bash und OpenSSL installieren. Aus dem entpackten Projektverzeichnis ausführen.

    bash start.sh
    docker compose ps
    docker compose logs -f superset

Beim ersten Start werden Images geladen und die Superset-Metadaten angelegt. Das dauert einige Minuten. Das Portal unter http://localhost:3000 startet unabhängig vom Dashboard. Superset ist unter http://localhost:8088/superset/dashboard/wiesbaden/ erreichbar, sobald http://localhost:8088/health mit OK antwortet. Benutzer admin, Passwort ADMIN_PASSWORD aus der automatisch erzeugten Datei .env. Das Importpasswort steht dort unter IMPORT_PASSWORD. .env privat halten. Die enthaltene superset.zip ist eine optionale Exportsicherung. Der reguläre Start erzeugt das Dashboard automatisch.

    docker compose exec -T portal python test_pipeline.py
    docker compose stop
    docker compose start

## Funktionsumfang

- Apache Superset 6.0.0 bietet acht Diagramme und Tabellen mit Bezirks- und Jahresfilter. Die Zeitreihen bleiben über alle Jahre sichtbar. Jahr 2024 wählen, um Altersstruktur und Wohnbebauung zu vergleichen. Bei Bedarf die Diagramme nach dem Import neu laden. Die initiale Dashboarddefinition steht in dashboard.py. Änderungen an einem bestehenden Dashboard bleiben beim Neustart erhalten.
- Das ergänzende Python-Portal bietet Straßenkarte, Ladeeinrichtungen, Vergleich mit ähnlich großen Bezirken, Berichtstext, Druck, CSV-Import, Ladepunktfilter und interaktive Streudiagramme. Die Karte nutzt OpenStreetMap-Kacheln und bei Ladefehlern einen lokal gespeicherten vereinfachten Straßenausschnitt. Der externe Kartendienst erhält beim Aufruf IP-Adresse und Kartenausschnitt.
- Unter Wohnortnähe bleiben Gesamtwerte sichtbar. Beide Filter gemeinsam aktivieren, um Bahn und Einkaufszentren gleichzeitig auszuschließen. Bei Überschneidungen wird ein Punkt nur einmal abgezogen. Der Tabellenwert je 1.000 Einwohner bezieht sich hier auf die Auswahl.
- Unter Zusammenhänge zeigen die Achsen Siedlungsstruktur, Alter oder Bevölkerungsdichte und eine frei wählbare Versorgungskennzahl. Jeder Bezirk zählt einmal. Der Schalter schließt den ganzen Bezirk mit Sammelkoordinate aus. Fehlende Werte und undefinierte Quoten werden paarweise ausgeschlossen. Pearson r beschreibt lineare Beziehungen, keine Ursache und keine individuelle Nutzung. Es handelt sich um Bezirksvergleiche, keinen Test räumlicher Autokorrelation.
- Beispiel 2024 mit 26 Bezirken. Anteil ab 65 und Ladepunkte je 1.000 Einwohner ergeben r = −0,361, ohne Bezirk 06 r = −0,347. Anteil kleiner Wohngebäude und Ladepunkte je 1.000 Wohnungen ergeben r = −0,309. Die Korrelation von Anteil kleiner Gebäude und BEV-Anteil liegt bei +0,063.

## Daten und Aktualisierung

data enthält acht CSV-Quellen. build.py lädt sie als Tabellen kfz_bestand, kfz_neu, ladeinfrastruktur, wohnungs, bevoelkerung, bezirke, umfeld und zentren. Die drei berechneten Tabellen monitor, standorte und korrelationen werden ebenfalls als CSV unter runtime exportiert. Die Datenbank heißt runtime/monitor.db. Beim ersten Start erzeugt das Portal diese Dateien aus den Quellen. Für eine separate Berechnung außerhalb des laufenden Betriebs kann man nach Installation der requirements.txt mit WI_DIR=neu python build.py einen frischen Ausgangsstand aus data erzeugen.

1. Im Portal unter CSV-Import die vollständigen Quelldateien herunterladen. Neue Jahrgänge anhängen oder bestehende Zeilen berichtigen. Dateinamen, Kopfzeile, UTF-8 und Trenner beibehalten. Die Wohnungsdatei behält ihren Namen auch für neuere Jahre. Je Bezirk und Jahr bei den Strukturdaten genau eine Zeile liefern. Bei den Kfz-Daten ist zusätzlich die Antriebsart relevant. Für jedes neue Bestandsjahr müssen die BEV-Werte aller 26 Bezirke zum 31.12. vorliegen.
2. Aktive Ladeeinrichtungen mit eindeutiger ID und AC/DC-Summen prüfen. Historische Schlüssel dürfen über den Import nicht gelöscht werden. Stilllegungen und Änderungen der Gebietsgrenzen benötigen eine gesonderte Datenmigration. Jahresendwerte ergeben sich aus dem aktuellen Register und dem Datum der Inbetriebnahme. Für exakte historische Daten sind archivierte Stichtagsregister nötig.
3. Eine oder mehrere der fünf jährlich veränderlichen Dateien und Importpasswort auswählen. Vorschau kontrollieren. Die Vorschau gilt 30 Minuten. Eine neue Vorschau ersetzt die vorherige. Erst die Freigabe tauscht die Datenbank aus. Der bisherige Datenstand liegt unter runtime/history. Importe nacheinander durchführen. Fehlende Strukturwerte bleiben leer. Ein Kfz-Jahr allein garantiert keinen vollständigen Stand der anderen Quellen.
4. Bezirksgrenzen, Umfeld und Einkaufszentren sind Referenzdaten. Die Tabelle zentren enthält den historischen Adressauszug mit Auswertung für 2025. Berechnet werden Abstände aus umfeld. Für aktualisierte Geometrien eine neue Version der Referenzdateien bereitstellen und alle aktuellen Quellen offline neu rechnen.

## Betrieb

Diese Konfiguration ist für einen einzelnen Rechner mit einem Importprozess ausgelegt. Docker bindet an Loopback. Für gemeinsames Hosting einen TLS-Reverse-Proxy mit Zugangsschutz für beide Dienste verwenden, SUPERSET_URL in .env setzen, Superset-Berechtigungen einschränken und die Metadaten auf PostgreSQL migrieren. SQLite-Zugriff ist in dieser isolierten Superset-Installation ausdrücklich freigeschaltet. Keine öffentliche Freigabe mit diesen Voreinstellungen. Das Portal schützt Schreibzugriffe mit dem Importpasswort, Lesen ist lokal offen. Vor Updates runtime, .env und das Docker-Volume meta sichern. Passwörter werden bei der Ersteinrichtung erzeugt. Eine spätere Änderung von ADMIN_PASSWORD allein ändert den vorhandenen Admin nicht.

## Hosting

Für die interaktive Leseansicht in GitHub Pages unter Settings → Pages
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
