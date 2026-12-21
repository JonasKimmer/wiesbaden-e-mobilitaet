# Wie elektrisch ist Wiesbaden unterwegs?

**Open Data Hackathon Wiesbaden 2026/27 · Challenge 6**
Team: Jonas Kimmer, Oussama Mabchour (Hochschule RheinMain)
Challenge-Geber: Amt für Statistik und Stadtforschung · Referat Smart City, Landeshauptstadt Wiesbaden

Ein kleinräumiges Monitoring der E-Mobilität und der öffentlichen Ladeinfrastruktur in Wiesbaden. Dazu gehören eine
**automatisierte, jährlich aktualisierbare Datenstrecke in Python** und ein **interaktives Apache-Superset-Dashboard**
mit Kennzahlen, Zeitreihen und Karten für die Gesamtstadt und die 26 Ortsbezirke.

---

## Ergebnisse auf einen Blick (Stichtag 31.12.2025)

| Kennzahl | Wert |
|---|---|
| E-Fahrzeuge (BEV + PHEV) | 12.083 (+26,7 % ggü. Vorjahr) |
| Öffentliche Ladepunkte | 1.268 (+36,2 %) |
| **E-Fahrzeuge je öffentlichem Ladepunkt** | **9,5** (ohne Ladehubs: 15,4) |
| E-Anteil am Kfz-Bestand | 8,3 % |
| **AFIR-Ladeleistung** (EU-Vorgabe 1,3 kW je BEV + 0,8 kW je PHEV) | **309 % erfüllt** (41.257 statt 13.339 kW; ohne Ladehubs 235 %) |

* Die Gesamtstadt liegt **beim EU-Richtwert von 10 E-Fahrzeugen je Ladepunkt**. Das liegt aber vor allem am
  **Parkhaus Elsässer Platz** (422 Ladepunkte, seit 07/2024) und an der **Tiefgarage Kurhaus** (60 Ladepunkte, seit 02/2025).
  Ohne diese beiden Ladehubs kommen 15,4 E-Fahrzeuge auf einen Ladepunkt.
* Die Versorgung ist **räumlich sehr ungleich**. Gut versorgt sind Medenbach, Kostheim, Westend und Mitte mit weniger als 8 E-Fahrzeugen je Ladepunkt.
  Nachholbedarf haben Breckenheim (69,5), Naurod (43,5), Rambach (39,0), Delkenheim und Frauenstein (über 30).
  **Heßloch, Auringen und Breckenheim hatten bis Mitte 2025 keinen einzigen öffentlichen Ladepunkt.** Ende 2024 betraf das zusammen 269 E-Fahrzeuge.
* **Ladeleistung statt Ladepunkte (AFIR):** Gemessen an der seit 2024 geltenden EU-Vorgabe ist Wiesbaden insgesamt mehrfach
  versorgt. Schnelllader stellen mit 17 % der Ladepunkte 51 % der Leistung. Je Ortsbezirk weichen beide Maße teils stark ab:
  Südost (21,4 E-Fahrzeuge je Ladepunkt, aber 145 % AFIR) und Nordenstadt (21,8 bzw. 484 %) haben wenige, aber starke Ladepunkte.
  Breckenheim (22 %) und Naurod (45 %) liegen bei beiden Maßen hinten. Bis Mitte 2024 lag die Stadt nur knapp um 100 %.
* **Kür, räumliche Zusammenhänge:** Je höher der Anteil an Ein- und Zweifamilienhäusern, desto mehr E-Fahrzeuge kommen
  auf einen öffentlichen Ladepunkt (Spearman ρ = 0,54). Je dichter ein Ortsbezirk besiedelt ist, desto besser ist die Versorgung (ρ = −0,66).
  Eine naheliegende Erklärung ist, dass in Ortsbezirken mit vielen Einfamilienhäusern mehr privat an der Wallbox geladen wird.
  Der öffentliche Bedarf ist dort also kleiner, als die Kennzahl vermuten lässt. Das ist eine Korrelation, kein Beweis für eine Ursache.
* **Ausblick 2030 (Fortschreibung, keine Prognose):** Wächst der Bestand weiter wie von 12/2023 bis 12/2025 (BEV +33 %, PHEV +7 % pro Jahr),
  sind 2030 rund 36.700 E-Fahrzeuge zugelassen. Mit der heutigen Ladeleistung ohne Ladehub bräuchten dann **21 von 26 Ortsbezirken**
  mehr öffentliche Leistung, am meisten Südost (6.858 kW). Bei halbem Tempo sind es 16.
* **Robustheit:** Zählt man nur reine Elektroautos, haben 4 statt 12 Ortsbezirke Nachholbedarf. Von den fünf am schlechtesten
  versorgten bleiben dabei vier gleich. Die Grenze für Ladehubs (20, 50 oder 100 Ladepunkte) verschiebt die Kennzahl der Gesamtstadt (14,3 bis 16,2) und die AFIR-Erfüllung ohne Hubs (231 bis 240 %),
  ändert aber nichts an der Zahl der Ortsbezirke mit Nachholbedarf und an den Schlusslichtern.

---

## Schnellstart

Voraussetzungen: **Docker Desktop** und **Python ≥ 3.11**.

```bash
./update.sh
```

Das Skript startet Postgres und Superset, lädt die Open-Data-Strukturdaten, berechnet alle Kennzahlen und legt das
Dashboard an. Danach ist es erreichbar unter **http://localhost:8088/superset/dashboard/e-mobilitaet-wiesbaden/**
(lokaler Login: `admin` / `admin`, änderbar über `.env`, siehe `.env.example`).

Für Präsentationen ohne die Superset-Navigationsleiste: **http://localhost:8088/superset/dashboard/e-mobilitaet-wiesbaden/?standalone=1**
(die Filterleiste bleibt erhalten).

Die Schritte einzeln:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
docker compose up -d --build --wait          # Postgres (Port 5433) + Superset 6.1 (Port 8088)
.venv/bin/python pipeline/fetch_opendata.py  # Bevölkerung/Alter von opendata.cloud.wiesbaden.de
.venv/bin/python pipeline/build.py           # Kennzahlen + Prüfbericht + Datenbank
.venv/bin/python superset/setup_dashboard.py # Superset-Datensätze, Diagramme, Dashboard
```

`pipeline/build.py --no-db` erzeugt nur die CSV-Dateien in `data/processed/`. Dafür muss Docker nicht laufen.

---

## Aufbau des Repositorys

```
├── data/
│   ├── raw/                       Rohdaten (unverändert)
│   │   ├── kfz_bestand_antriebsart.csv          ┐
│   │   ├── kfz_neuzulassungen_antriebsart.csv   │ vom Challenge-Geber
│   │   ├── ladeinfrastruktur_ladepunkte.csv     │ (GitLab-Repo der Challenge)
│   │   ├── wohnungs_gebaeudestruktur_….csv      │
│   │   ├── ortsbezirke_wiesbaden(_utm32n).geojson┘
│   │   └── opendata/              automatisch geladen von fetch_opendata.py (+ quellen.csv)
│   └── processed/                 Ergebnis der Pipeline (CSV) + pruefbericht.md
├── pipeline/
│   ├── config.py                  zentrale Einstellungen (Definition E-Fahrzeug, Hub-Schwelle, DB)
│   ├── fetch_opendata.py          Download Strukturdaten über die API der Open-Data-Plattform
│   ├── build.py                   Bereinigung, Kennzahlen, Plausibilitätsprüfungen, Export
│   └── auswertung.py              Abschnittstexte aus den Daten, Ausblick 2030, Sensitivität, Korrelationsmatrix
├── tests/                         Tests der Kernrechnungen und Gegenproben gegen die Rohdaten (pytest)
├── superset/
│   ├── Dockerfile, entrypoint.sh  Superset 6.1 + Postgres-Treiber
│   ├── superset_config.py         deutsche Oberfläche, OpenStreetMap-Karten, Cross-Filter
│   └── setup_dashboard.py         legt Datenbank, Datensätze, 19 Diagramme und das Dashboard per REST-API an; ersetzt nur eigene Diagramme, selbst gebaute bleiben
├── docs/
│   ├── praesentation.pptx         Foliensatz für die Ergebnispräsentation am 22.01.2027 (mit Sprechernotizen)
│   ├── praesentation.md           Ablauf und Sprechtext zum Foliensatz
│   ├── pruefanleitung.md          Schritt für Schritt: Ergebnisse selbst nachprüfen (für die KI-Tabelle unten)
│   └── bilder/                    Dashboard-Ausschnitte für die Folien
├── docker-compose.yml
├── update.sh                      jährliche Aktualisierung mit einem Befehl
└── requirements.txt
```

### Datenstrecke

```
data/raw/*.csv ─┐
                ├─► build.py ─► data/processed/*.csv ─► Postgres (Schema emob) ─► Superset-Dashboard
Open-Data-API ──┘   (fetch_opendata.py)            └─► pruefbericht.md
```

| Tabelle (Schema `emob`) | Inhalt |
|---|---|
| `kennzahlen_ortsbezirk` | **Haupttabelle**: je Stichtag × Ortsbezirk alle Kennzahlen, Strukturdaten und Geometrie |
| `kennzahlen_gesamtstadt` | Summen der Gesamtstadt je Stichtag mit Veränderung zum Vorjahr (für den Kopfbereich des Dashboards) |
| `kfz_bestand`, `kfz_neuzulassungen` | Kfz nach Antriebsart im Langformat |
| `ladeeinrichtungen` | einzelne Ladeeinrichtungen mit Koordinaten, Leistung und Hub-Kennzeichen |
| `ortsbezirke` | Geometrien, Fläche (km², aus UTM 32N berechnet), Mittelpunkt |
| `bevoelkerung_ortsbezirk`, `wohnungen`, `altersgruppen_gesamtstadt` | Strukturdaten |
| `zusammenhaenge`, `korrelationsmatrix` | Korrelationen Strukturmerkmal × Versorgung (Kür), lang und als Matrix fürs Dashboard |
| `abschnitte` | je Stichtag die Kennzahl und den erklärenden Satz jedes Dashboard-Abschnitts, aus den Daten erzeugt |
| `ausblick_2030` | Fortschreibung des E-Bestands bis 2030 in zwei Szenarien und die daraus fehlende Ladeleistung je Ortsbezirk |
| `sensitivitaet` | Kernergebnisse unter abweichenden Definitionen (nur BEV, andere Ladehub-Grenzen) |

### Jährliche Aktualisierung

1. Die neuen Lieferungen des Amts (Kfz-Bestand, Neuzulassungen, Ladepunkte, Wohngebäude) mit **gleicher Spaltenstruktur** nach `data/raw/` legen.
   Bei der Wohngebäudedatei darf sich das Endjahr im Namen ändern (`…_2011_bis_2025.csv`), `build.py` nimmt die neueste.
2. `./update.sh` ausführen. Das Skript lädt die Strukturdaten, rechnet alles neu (zunächst nur als CSV), **führt die Tests aus**,
   schreibt erst danach die Datenbank und baut das Dashboard neu auf. Schlägt eine Gegenprobe fehl, bricht es ab, bevor
   das Dashboard neue Zahlen sieht.

`fetch_opendata.py` sucht die Bevölkerungsdaten über ihren **Titel** (z. B. „… Dezember 2026“) statt über eine feste ID.
Liefert die Plattform einen Jahrgang nur als Excel-Datei, wird er in CSV umgewandelt. Fehlt ein Jahrgang ganz, meldet der
Prüfbericht das, statt stillschweigend einen älteren Stand zu nutzen.
Neue Jahrgänge werden deshalb automatisch gefunden. Stichtage, Zeitreihen und der Standardwert des Dashboard-Filters
(neuester Stichtag) passen sich ohne Codeänderung an.
Auch die erklärenden Sätze im Dashboard (zum Beispiel welche Ortsbezirke hinten liegen oder wie stark eine Korrelation ist)
werden in `pipeline/auswertung.py` aus den Daten erzeugt. Sie stimmen also auch nach einer Aktualisierung und folgen dem Stichtag-Filter.
Danach den `pruefbericht.md` lesen: Er zeigt Auffälligkeiten wie Rückgänge im Bestand, neue Ladehubs oder fehlende Zuordnungen.

---

## Methodik und Definitionen

| Begriff | Definition |
|---|---|
| **E-Fahrzeug** | BEV (rein batterieelektrisch) + PHEV (Plug-in-Hybrid). Beide laden extern. HEV ohne Stecker zählt **nicht** dazu. Änderbar in `config.py` (`E_ANTRIEBE`). |
| **Ladepunkte zum Stichtag** | alle Ladepunkte aus dem Ladepunkt-Datensatz mit Inbetriebnahmedatum ≤ Stichtag |
| **Kernkennzahl** | E-Fahrzeuge ÷ öffentliche Ladepunkte je Ortsbezirk und Stichtag (niedriger = besser versorgt) |
| **Ladehub** | Standort mit ≥ 50 Ladepunkten (`HUB_MIN_LADEPUNKTE`). Aktuell das Parkhaus Elsässer Platz (422) und die Tiefgarage Kurhaus (60). Gruppiert wird über Koordinate und Adresse, weil in der Tiefgarage Kurhaus jede Wallbox eigens benannt ist. Ein Hub versorgt die ganze Stadt und verzerrt die Kennzahl seines Ortsbezirks (Rheingauviertel: 0,7 statt 8,0). Deshalb gibt es jede Kennzahl auch **ohne Hubs**. |
| **Richtwert** | 1 öffentlicher Ladepunkt je 10 E-Fahrzeuge (Richtlinie 2014/94/EU, Erwägungsgrund 23). Daraus ergeben sich die Versorgungsklassen ≤ 10 gut, 10–20 angespannt und > 20 Nachholbedarf sowie die Zahl der *fehlenden Ladepunkte bis zum Richtwert*. Die Klassen werden **ohne Ladehubs** berechnet, genau wie Karte und Rangfolge. |
| **AFIR-Vorgabe** | Verordnung (EU) 2023/1804, Art. 3, seit 13.04.2024: öffentlich zugängliche Ladeleistung von mindestens 1,3 kW je BEV und 0,8 kW je PHEV. Erfüllung = Summe der Nennleistung aller Ladeeinrichtungen ÷ Vorgabe. Je Ortsbezirk ohne Ladehubs gerechnet; Klassen < 50 %, 50–100 %, ≥ 100 %. Werte in `config.py` (`AFIR_KW_JE_BEV`, `AFIR_KW_JE_PHEV`). |
| **Strukturdaten** | jeweils der neueste verfügbare Stand bis zum Stichtagsjahr (z. B. Wohngebäude 2024 für den Stichtag 2025) |
| **Korrelation** | Spearman-Rangkorrelation über die 26 Ortsbezirke (robust gegen Ausreißer wie Breckenheim). Pearson ist zum Vergleich mit angegeben. |

### Aufbau und Gestaltung des Dashboards
Das Dashboard besteht aus **Tabs, die nacheinander je eine Frage beantworten**. Jeder Tab passt ohne Scrollen auf einen
Bildschirm (geprüft bei 1440 × 900). Eine frühere Fassung als lange Einzelseite haben wir verworfen, weil man für jede Aussage scrollen musste.

| Tab | Frage | Inhalt |
|---|---|---|
| Überblick | | die Antwort zuerst: Kernkennzahl groß mit Verlauf seit 2021, ein Satz dazu, fünf Begleitzahlen mit Vorjahresvergleich, Kennzahl im Zeitverlauf |
| 01 | Wo fehlen öffentliche Ladepunkte? | Karte und Rangfolge in denselben drei Versorgungsklassen |
| 02 | Reicht die Ladeleistung? | AFIR-Erfüllung je Ortsbezirk, installierte Leistung gegen die Vorgabe |
| 03 | Woran liegt das? | Streudiagramme und farbige Korrelationsmatrix (Kür) |
| 04 | Wie entwickeln sich Bestand und Ladenetz? | Zeitreihen seit 2021 |
| 05 | Was muss bis 2030 dazukommen? | Fortschreibung in zwei Szenarien, fehlende Leistung je Ortsbezirk |
| 06 | Wie robust sind die Ergebnisse? | dieselben Kernergebnisse unter anderen Definitionen |
| 07 | Alle Ortsbezirke im Detail | Tabelle und Karte aller Ladeeinrichtungen |
| Methodik | | Quellen, Definitionen, Grenzen |

Jeder Tab beginnt links mit einer Frage, einer Kennzahl und einem Satz, der sie einordnet. Kennzahl und Satz kommen aus der Tabelle
`abschnitte` und ändern sich mit dem Stichtag. Darunter stehen Quellen und Datenstand. Vorbild dafür war das AusbauMONITORING der Nationalen
Leitstelle Ladeinfrastruktur, mit dem wir das Dashboard verglichen haben. Bewusst gestrichen wurden zwei Diagramme ohne
eigenen Erkenntniswert: die Altersgruppen der Gesamtstadt (kein Ortsbezirksbezug; das Alter steckt in den Korrelationen) und die
reine Zahl der Ladepunkte (ersetzt durch die aussagekräftigere Ladeleistung).

**Gestaltung.** Durchgehend eine Groteskschrift des Systems (es wird nichts aus dem Internet nachgeladen); eine Serifenschrift für
Überschriften haben wir ausprobiert und wieder verworfen. Kopf, Abschnittsköpfe, Ranglisten, Ausblick, Robustheit und
Korrelationsmatrix sind **eigene HTML-Bausteine** (Superset-Diagrammtyp *Handlebars*), deren Zahlen live aus der Datenbank kommen.
Die Farben folgen festen Regeln: Jede Datenreihe hat überall dieselbe Farbe, Mengen werden in einem Farbton von hell nach dunkel gezeigt,
Rot, Gelb und Grün stehen nur für die Versorgungsklassen, und die Korrelationsmatrix nutzt Blau (gegenläufig) und Orange (gleichläufig).
Die Palette wurde mit einem Prüfskript auf Farbfehlsichtigkeit und Kontrast getestet. Weil Rot und Grün für manche Menschen schwer zu
unterscheiden sind, steht die Klasse zusätzlich als Zahl in der Rangfolge und in der Tabelle. Geprüft wurde die Darstellung bei 1440 × 900 Pixeln.

### Weitere Kennzahlen im Dashboard
E-Anteil am Kfz-Bestand, E-Anteil an den Neuzulassungen, Ladepunkte je 10.000 Einwohner (ohne Ladehubs), Ladepunkte je km², Anteil der Schnellladepunkte,
Wachstum gegenüber dem Vorjahr, Einwohnerdichte, Anteil der Ein- und Zweifamilienhäuser, Durchschnittsalter.

---

## Datenquellen

| Daten | Quelle | Stand |
|---|---|---|
| Kfz-Bestand nach Antriebsart und Ortsbezirk | Amt für Statistik und Stadtforschung Wiesbaden (Challenge-Repo) | halbjährlich 12/2021–12/2025 |
| Kfz-Neuzulassungen | ebd. | jährlich 2022–2025 |
| Öffentliche Ladeinfrastruktur | ebd. | 740 Ladeeinrichtungen, 1.366 Ladepunkte |
| Wohnungs- und Gebäudestruktur | ebd. | 2011–2024 |
| Ortsbezirksgeometrien | ebd. | 26 Ortsbezirke |
| Bevölkerung je Ortsbezirk („Kurzinfo Bevölkerungsbestand … Dezember JJJJ“) | [Open-Data-Plattform Wiesbaden](https://opendata.cloud.wiesbaden.de), CC BY 4.0 | 12/2021–12/2025 |
| Durchschnittsalter je Ortsbezirk | ebd., CC BY 4.0 | 12/2025 |
| Bevölkerung nach Altersgruppen (Gesamtstadt) | ebd., CC BY 4.0 | 2010–2025 |
| Kartenhintergrund | © OpenStreetMap-Mitwirkende (ODbL) | |

Die genauen Download-URLs stehen in `data/raw/opendata/quellen.csv`.

---

## Tests

```bash
.venv/bin/python -m pytest -q
```

`tests/test_rechnungen.py` prüft die Kernrechnungen mit kleinen, von Hand nachrechenbaren Beispielen: Ladepunkte zählen erst ab
Inbetriebnahme, der Ladehub wird herausgerechnet und zählt erst ab 50 Ladepunkten zum jeweiligen Stichtag, die Grenzen der Versorgungsklassen, die AFIR-Werte, Wachstumsrate,
Rangkorrelation und deutsche Zahlenformate. `tests/test_ergebnisse.py` rechnet die Ergebnisse unabhängig aus den Rohdaten nach:
E-Fahrzeuge, Ladepunkte und Ladeleistung der Gesamtstadt für jeden Stichtag, Ladepunkte ohne Ladehub je Ortsbezirk, die Summe der
Ortsbezirke gegen die Gesamtstadt, dass nur die 26 Ortsbezirke (ohne ID 99) als Nachholbedarf zählen, dass die Bevölkerung zum
Stichtag aktuell ist, Ortsbezirke ohne Ladepunkt und die Plausibilität des Ausblicks. Insgesamt 25 Tests. `update.sh` führt sie bei
jeder Aktualisierung aus, bevor die Datenbank geschrieben wird.

`tests/jahrgangsprobe.py` prüft die jährliche Aktualisierung selbst. Es rechnet in einem temporären Ordner den Stand
ohne den letzten Jahrgang, spielt ihn dann als neue Lieferung ein und vergleicht alle Ergebnisdateien mit dem Projekt.
Ergebnis: Stand 2024 plus Lieferung 2025 ergibt ohne Änderung am Code dieselben 14 Dateien.

```bash
.venv/bin/python tests/jahrgangsprobe.py
```

## Grenzen, Annahmen und Probleme

Diese Punkte prüft `build.py` automatisch. Sie stehen im Prüfbericht `data/processed/pruefbericht.md`.

* **Ladepunkte nur im heutigen Bestand.** Der Datensatz enthält nur Ladepunkte, die „In Betrieb“ sind. Stillgelegte fehlen.
  Die rekonstruierte Zeitreihe ist für frühere Jahre deshalb eine **Untergrenze**.
* **Sammelkoordinate.** 216 Ladeeinrichtungen im Parkhaus Elsässer Platz teilen sich eine Koordinate. Der Standort stimmt,
  die einzelnen Ladesäulen sind auf der Karte aber nicht unterscheidbar.
* **Benannte Wallboxen (behobener Fehler).** In der Tiefgarage Kurhaus trägt jede der 60 Wallboxen eine eigene
  Standortbezeichnung. Die erste Version hat Standorte über diese Bezeichnung gebildet und die Garage deshalb nicht als
  Ladehub erkannt. Seit der Korrektur wird über Koordinate und Adresse gruppiert; ein Test prüft, dass jeder Ort mit
  mindestens 50 Ladepunkten als Ladehub gilt. Dadurch stieg die Kennzahl der Gesamtstadt ohne Hubs von 14,3 auf 15,4,
  und Nordost wechselte von „gut“ zu „angespannt“.
* **Weitere behobene Fehler aus einer Code-Durchsicht.** Die Tests liefen anfangs erst nach dem Laden in die Datenbank, die
  Gruppe ohne Ortsbezirk (ID 99) zählte beim Nachholbedarf mit (frühe Stichtage je einer zu viel), Ladehubs wurden über den
  heutigen Bestand statt je Stichtag bestimmt, und der Bedarf bis zum Richtwert rechnete mit Ladehubs (443 statt 496 fehlende
  Ladepunkte). Alle vier sind korrigiert und durch Tests abgesichert.
* **Leasing- und Mietflotten** verzerren den Kfz-Bestand (Hinweis des Amts). Sichtbar wird das zum Beispiel im **Rückgang um 698 BEV in Südost**
  im 2. Halbjahr 2022. Fahrzeuge werden am Sitz des Halters gezählt, nicht dort, wo sie geladen werden.
* **Private Ladepunkte** (Wallboxen, Firmenparkplätze) sind nicht erfasst. Die Kennzahl misst nur die *öffentliche* Versorgung.
* **ID 99 „Ohne Zuordnung“** (14 E-Fahrzeuge, 2 Ladepunkte) ist in den Summen der Gesamtstadt enthalten, erscheint aber nicht auf Karten und in Rankings.
* **Strukturdaten haben Lücken.** Das Durchschnittsalter je Ortsbezirk gibt es auf der Plattform nur für 12/2025. Die Wohngebäude reichen bis 2024 und werden für 2025 fortgeschrieben.
  Altersgruppen gibt es nur für die Gesamtstadt.
* **Stichtage der Kfz-Daten.** Die Bevölkerungsdaten liegen jeweils zum 31.12. vor. Für die Halbjahresstichtage (30.06.) wird der Stand vom vorherigen Dezember verwendet.
* **AFIR je Ortsbezirk ist unsere eigene Übertragung.** Die Verordnung gilt für Mitgliedstaaten. Ein Schnellladepark an der Autobahn
  (z. B. Medenbach an der A3) versorgt vor allem Durchreisende und hebt den Wert seines Ortsbezirks stark an.
  Als Leistung zählt die gemeldete Nennleistung der Ladeeinrichtung, die im Alltag nicht immer voll abgerufen werden kann.
* **Kleine Fallzahlen.** In Dörfern wie Heßloch oder Breckenheim mit 2 Ladepunkten verändert schon ein neuer Ladepunkt die Kennzahl stark.
  Die Korrelationen beruhen auf nur 26 Ortsbezirken.
* **Technische Hürden** während der Bearbeitung: Die Open-Data-API lehnt den Standard-User-Agent von Python `requests` mit HTTP 403 ab.
  Deshalb setzt `fetch_opendata.py` einen eigenen User-Agent. Bevölkerungsdateien bis 2024 enthalten nur Ortsbezirksnamen, ab 2025 die ID.
  Das Mapping läuft über die normalisierten Namen. Superset 6 enthält ab Werk keinen Postgres-Treiber, deshalb gibt es ein eigenes Dockerfile.
  Karten ohne Mapbox-Schlüssel nutzen OpenStreetMap-Kacheln.
* **Sicherheitsabwägung für die HTML-Bausteine.** Handlebars-Diagramme übersetzen ihre Vorlage im Browser. Dafür braucht die
  Content-Security-Policy `'unsafe-eval'`, und die HTML-Bereinigung muss `class`- und `style`-Attribute erlauben (beides in `superset_config.py`).
  Für einen lokalen Prototyp mit eigenen Vorlagen ist das vertretbar. Vor einem Betrieb, bei dem Fremde Diagramme anlegen können, müsste man es neu bewerten.
* **Legenden-Schaltflächen.** Superset 6 blendet in jeder Diagrammlegende „Alle“ und „Invertiert“ ein. Das ist fest eingebaut und lässt sich nicht abschalten.
* **Ausblick 2030 ist eine Fortschreibung, keine Prognose.** Angenommen werden dasselbe Wachstum für alle Ortsbezirke (kleinräumige Raten
  wären bei kleinen Zahlen zu unruhig), kein Abgang alter Fahrzeuge und die heutige Ladeleistung ohne Ladehub als Ausgangspunkt.
  Grundlage ist das Wachstum 12/2023 bis 12/2025. Fördermittel, Preise oder Verbote, die das Tempo ändern, sind nicht berücksichtigt.
* **Karten und Mausrad.** Über einer Karte zoomt das Mausrad die Karte (fest in Superset). Ein Neuladen setzt den Ausschnitt zurück.
* **Gespeicherte Abfragen.** Die Diagramme werden per REST-API ohne gespeicherten `query_context` angelegt. Im Dashboard und im
  Diagramm-Editor fällt das nicht auf. Wer Diagrammdaten über `/api/v1/chart/{id}/data` abruft oder Berichte und Vorschaubilder nutzt,
  muss das Diagramm einmal im Editor öffnen und speichern.
* **Erster Aufruf.** Nach einem Neustart zeigt Superset 6.1 einige Sekunden „Waiting on …“, bis der Cache warm ist. Danach lädt das Dashboard normal.
* **Detailtabelle.** Die Tabelle aller 26 Ortsbezirke ist der einzige Baustein mit eigenem Scrollbalken; 26 Zeilen passen nicht auf einen Bildschirm.
* Die erklärenden Sätze im Dashboard werden aus den Daten erzeugt (`pipeline/auswertung.py`). Nur die Fragen, Definitionen und
  Methodik-Texte sind fest geschrieben.

---

## Kennzeichnung des KI-Einsatzes

Für dieses Projekt wurde **Claude (Anthropic) als Programmierassistent** genutzt, nach den Spielregeln des Hackathons
(„KI erwünscht, wenn geprüft und gekennzeichnet“).

| Bereich | Rolle der KI | Prüfung durch das Team (☐ offen · ☑ erledigt) |
|---|---|---|
| Datenexploration | Vorschläge für erste Auswertungen. Die KI hat dabei Auffälligkeiten gefunden (Sammelkoordinate/Ladehub, Rückgang in Südost, ID 99). | ☐ gegen die Rohdaten nachrechnen |
| Code (`pipeline/`, `superset/`, Docker) | Entwurf des Codes | ☐ Code lesen und verstehen · ☐ Summen je Stichtag mit den Rohdaten abgleichen |
| Kennzahlen-Definitionen | Vorschlag (BEV+PHEV, Hub-Schwelle 50, EU-Richtwert 10) | ☐ fachlich diskutieren und bewusst entscheiden (Parameter in `config.py`) |
| Interpretation der Korrelationen | Formulierungsvorschlag | ☐ einordnen (Korrelation ≠ Kausalität, n = 26) |
| Ausblick 2030 und Sensitivität | Idee und Entwurf | ☐ Annahmen der Fortschreibung diskutieren · ☐ Ergebnis der Sensitivität selbst einordnen |
| Tests (`tests/`) | Entwurf der Testfälle | ☐ Testfälle lesen, mindestens eine Gegenprobe von Hand nachrechnen |
| Gestaltung des Dashboards | Entwurf von Aufbau, Texten und Stil | ☐ Texte auf eigene Worte prüfen |
| README/Dokumentation, Präsentation (`docs/`) | Entwurf von Text und Foliensatz | ☐ überarbeiten und mit eigenen Erkenntnissen ergänzen · ☐ Platzhalter auf Folie 10 füllen |

Wie man die Haken ehrlich setzen kann, steht in [`docs/pruefanleitung.md`](docs/pruefanleitung.md): konkrete Zahlen zum Nachrechnen,
Codestellen zum Lesen und ein Test, den man absichtlich brechen kann.

Alle Zahlen im Dashboard berechnet der Code in diesem Repository deterministisch aus den genannten Quellen. Die KI hat keine Werte geschätzt oder erfunden.
