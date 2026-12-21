# Wie elektrisch ist Wiesbaden unterwegs?

Challenge 06 · Open Data Hackathon 2026/27 · Prototyp mit **simulierten Zahlen**. Keine Aussage über die reale Versorgung. Die Karte beruht auf vereinfachten OSM-Grenzen, siehe QUELLEN.md.

## In einer Minute vorführen

1. index.html im Browser öffnen. 2025 für die Gesamtstadt zeigen. 12.246 batterieelektrische Pkw geteilt durch 523 öffentliche Ladepunkte ergeben 23,4 E-Pkw pro Punkt im Beispiel.
2. Auf der Karte einen dunklen Bezirk wählen. Die Linie zeigt die Entwicklung. Nacheinander Bestand und Ladepunkte anklicken. Steigt die Quote, wächst der Bestand relativ schneller als das Angebot, sofern beide Größen im Ausgangsjahr positiv sind.
3. Heßloch als simulierten Sonderfall ohne Ladepunkt zeigen. Die Quote bleibt leer. Die Tabelle stellt Einwohnerzahl, Durchschnittsalter und Einfamilienhäuser gegenüber.
4. Eine hohe Quote ist ein Hinweis für die Planung. Private Lademöglichkeiten, Pendelverkehr, Ladeleistung und Auslastung bleiben offen.

## Superset 6.0.0 starten

Für einen neuen lokalen Container mit Docker, Bash, OpenSSL und Python 3.10+ im Projektordner ausführen.

    read -rs -p 'Lokales Demo-Passwort wählen ' DEMO_PASSWORD
    export DEMO_PASSWORD
    bash start.sh
    unset DEMO_PASSWORD

Nach dem Start http://127.0.0.1:8088/superset/dashboard/wiesbaden/ öffnen. Benutzer demo und gewähltes Passwort. Der Container wi-demo muss beim ersten Aufruf neu sein. Bei einem Neustart des vorhandenen Containers mit docker start wi-demo anschließend docker exec -d wi-demo superset run -h 0.0.0.0 -p 8088 --with-threads ausführen. Nur lokal verwenden. Die Konfiguration erlaubt SQLite. Für einen produktiven Einsatz eine freigegebene Datenbank und eigene sichere Konfiguration verwenden.

Das Skript erzeugt die sieben Diagramme direkt. superset.zip ist ein zusätzlicher Export aus Superset 6, ohne die SQLite-Daten. Für einen Import in eine eigene Instanz zunächst python3 build.py ausführen, monitor.db unter /demo/monitor.db bereitstellen oder die Datenbankverbindung anpassen. Die Superset-Karte zeigt Grenzen, die HTML-Karte färbt nach Quote. Ortsbezirk wirkt auf alle Ansichten, Jahr auf die Momentaufnahme. Die Zeitreihen bleiben über alle Jahre sichtbar.

## Jährliche Aktualisierung

Für den Prototyp erzeugt python3 build.py erneut Beispieldaten. Für eigene Daten eine separate Datei eingabe.csv im Format von werte.csv anlegen. Mit python3 build.py eingabe.csv neu berechnen. Bei Erstinstallation alternativ bash start.sh eingabe.csv mit gesetztem DEMO_PASSWORD verwenden. Die Dateien werte.csv, monitor.db und index.html werden überschrieben. In Superset anschließend die Diagramme neu laden und das gewünschte Jahr auswählen. Bei Umstellung auf geprüfte Echtdaten die Kennzeichnung im Dashboardtitel und das voreingestellte Jahr anpassen.

- Eine Zeile je Bezirk und Jahr ab 2021, UTF-8, Komma als Trennzeichen, Dezimalpunkt. Bezirksnamen wie in grenzen.json. Für die amtlichen Daten stabile Bezirksschlüssel zuordnen und historische Gebietsstände prüfen.
- bezirk, jahr, bev, ladepunkte, neue_bev, einwohner, alter, efh stehen für Ortsbezirk, Berichtsjahr, BEV-Pkw im Bestand, öffentliche Ladepunkte, BEV-Pkw-Neuzulassungen im Kalenderjahr, Bevölkerung, Durchschnittsalter und Zahl der Einfamilienhäuser. neue_bev bleibt 2021 leer. Fehlende Ladepunktdaten dürfen nicht als null Ladepunkte eingetragen werden.
- Die Zuordnung der Rohdaten steht noch aus. Bereinigten Fahrzeugbestand der Stadt verwenden, Leasing- und Mietwagenbehandlung sowie BEV-Definition mit dem Amt klären. Plug-in-Hybride sind hier ausgeschlossen.
- Standorte mittels Punkt-in-Polygon den amtlichen Grenzen zuordnen. Je Stichtag nur aktive öffentliche Ladepunkte zählen, Dubletten und Grenzfälle prüfen. Eine Säule kann mehrere Ladepunkte haben. Ohne historische Betriebsdaten keine früheren Jahreswerte aus einem heutigen Register ableiten.
- Für die Stadt Summe der BEV geteilt durch Summe der Ladepunkte berechnen. Bei Nenner null bleibt der Wert undefiniert. Jahres- und Bezirkssummen mit amtlichen Kontrollsummen abgleichen.

## Ergebnispräsentation

Für die Abgabe nach Einbindung der Originaldaten vier Folien vorbereiten. Zuerst Leitfrage und Definition, dann Zeitverlauf der Gesamtstadt, danach zwei kontrastierende Bezirke mit Strukturmerkmalen und zum Schluss Grenzen der Interpretation und jährliche Aktualisierung zeigen. Aussagen zu tatsächlichen Unterschieden erst nach Datenprüfung formulieren.
