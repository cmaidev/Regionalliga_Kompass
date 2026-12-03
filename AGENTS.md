# AGENTS.md

## Projektzweck
Dieses Repo berechnet eine saisonale 4x20-Kompass-Regionalliga, erzeugt CSV + Karten- und Distanzauswertungen.

## Arbeitsprinzipien
- Änderungen klein und nachvollziehbar halten.
- Keine stillen Regeländerungen: bei Logikänderungen immer README mitziehen.
- Datenquellen bevorzugt in dieser Reihenfolge nutzen: `FuPa -> Wikipedia`.
- Bei Koordinaten zuerst Wikipedia/Wikidata, Nominatim nur als Fallback.

## Kernregeln (aktueller Modus)
- Standard sind die DFB-Startkontingente mit 60 Regionalligisten, 16 Oberliga-Zugängen und vier Drittliga-Absteigern.
- Für den Start wird die spätere Oberliga-Verteilung angenommen. Der gemeinsame Platz Bayern/Nordost geht in allen Projektionen an Nordost.
- Die Teilnahme von Reserveteams wird anhand der erfassten ersten Mannschaften projiziert.

## Dateien mit zentraler Logik
- `kompass.py`: Datenbeschaffung, Saisonlogik, Clustering, CSV
- `kompass_report.py`: Karte + Distanzmetriken
- `season_transitions.json`: Marker-/Übergabedaten für Report

## Nach jeder Logikänderung
1. `python kompass.py`
2. `python kompass_report.py`
3. Kurzcheck:
   - CSV vorhanden
   - Karte vorhanden
   - `season_transitions.json` aktualisiert

## Nicht tun
- Keine destruktiven Git-Befehle.
- Keine Entfernung vorhandener Overrides ohne Ersatz.
- Keine unkommentierte Änderung an Quellenpriorität.
