# Kompass-Regionalliga 4x20

Dieses Projekt berechnet eine geografisch optimierte 4x20-Regionalliga auf Basis einer saisonalen Reformlogik. Teamdaten werden gesammelt, Koordinaten ermittelt, Vereine auf vier Ligen verteilt und die Ergebnisse als CSV, JSON sowie Kartenansichten ausgegeben.

## Projektziel
- 80 Vereine in vier Regionalligen mit je 20 Teams zusammenstellen
- Auswärtsdistanzen zwischen Vereinen minimieren
- Saisonübergänge (Auf-/Abstieg) nachvollziehbar markieren

## Kernlogik
- Standardmodus: DFB-Startkontingente mit 60 Regionalligisten, 16 Oberliga-Zugängen und vier separaten Drittliga-Absteigern. Der [DFB-Bundestag hat das Kompassmodell am 18.12.2026 beschlossen](https://www.dfb.de/news/kompassmodell-kommt-dfb-bundestag-beschliesst-regionalliga-reform/). Die Saison 2027/28 dient der Qualifikation für 2028/29. Das Projekt wendet die Kontingente auch auf die laufende Quellsaison als Modellrechnung an. [DFB-Antrag zur Qualifikation](https://assets.dfb.de/uploads/000/341/709/original_2026-10-30_Tagesordnung_und_Antr%C3%A4ge_DFB-Bundestag_2026.pdf#page=18)
- Für den Start wird die vorgeschlagene spätere Oberliga-Verteilung angenommen. Die zuständigen Regionalliga-Träger legen die tatsächliche Aufteilung fest.

| Verbandsgebiet | Startplätze | Aus der Regionalliga | Aus der Oberliga |
|---|---:|---:|---:|
| Nord | 15 | 12 | 3 |
| Nordost | 14 | 11 | 3 |
| West | 16 | 12 | 4 |
| Bayern | 14 | 12 | 2 |
| Südwest | 17 | 13 | 4 |
| **Gesamt** | **76** | **60** | **16** |

- Die Nord- und Südwest-Aufstiegsrunden nutzen dieselben Punktequotient-Annahmen wie die klassische Projektion. West erhält zwei Plätze für Westfalen und je einen für Mittelrhein und Niederrhein. Bayern erhält je einen Platz aus den beiden Bayernligen. Der gemeinsame Platz Bayern/Nordost geht in jeder Projektion an Nordost. Dafür wird unter den beiden nächstplatzierten berechtigten NOFV-Oberligisten nach Punktequotient entschieden. Die vier Aufsteiger aus den bisherigen Regionalligen zur 3. Liga folgen der bestehenden Direktaufstiegsrotation und derselben Playoff-Annahme wie im klassischen Modell.
- Die Reserveprüfung nutzt die erfassten ersten Mannschaften aus der 3. Liga, den Regionalligen und Oberligen. Die zwei besten Erstteams der 3. Liga werden als Aufsteiger in die 2. Bundesliga behandelt. Außerhalb dieser 20 Quellligen wird die Lizenzligenzugehörigkeit angenommen. Ein Drittliga-Abstieg eines Ersteams aus der 2. Bundesliga kann damit im Wochenverlauf offenbleiben. Bei einem nicht qualifizierbaren Drittliga-Absteiger stoppt die Auswahl zur Prüfung des Sonderfalls. Endgültige Zulassung und Nachrückentscheidungen setzen die Entscheidungen der zuständigen Stellen voraus.
- Quellenpriorität: `FuPa -> Wikipedia`
- Drittliga-Absteiger werden für die Referenzkarte geografisch zugeordnet. Bestehende Zuordnungs-Overrides bleiben erhalten:
  - `TSV Havelse -> Nord`
  - `FC Erzgebirge Aue -> Nordost`
  - `SSV Ulm 1846 -> Südwest`
  - `1. FC Schweinfurt 05 -> Bayern`
- Sonderfall für die Quellsaison 2025/26 (Reform 2026/27): `Fortuna Düsseldorf II` wird trotz Tabellenplatz als Regionalliga-Absteiger behandelt. Dieser Override gilt nicht für die Quellsaison 2026/27.
- Auch der alte Namensalias `Fortuna Düsseldorf -> Fortuna Düsseldorf II` gilt nur für 2025/26. In 2026/27 bleibt die erste Mannschaft als Drittliga-Team erhalten; FuPa-Reservebezeichnungen werden anhand des Mannschaftslevels ergänzt.
- Neue Spielstätten 2026/27: SGV Heilbronn-Freiberg im [Frankenstadion Heilbronn](https://www.heilbronn.de/kommunikation/pressemitteilungen/details/artikel/ins-frankenstadion.html), Kaiserslautern II im [Fritz-Walter-Stadion](https://fck.de/fussball/u21/). Club- und Stadion-Overrides verwenden die Koordinaten der jeweiligen Wikipedia-Stadionartikel.

## Stadionkoordinaten
- Bei identischen Stadionkoordinaten zeigt eine Zahl die Anzahl der dort spielenden Vereine. Beim Überfahren erscheinen alle Vereinsnamen, beim Anklicken die Details je Verein. Ein mehrfarbiger Ring kennzeichnet unterschiedliche Staffeln. Der Report erzeugt diese Markierungen auch für alle gespeicherten Wochenstände. Koordinaten und Distanzen bleiben unverändert.
- Clustering, Distanzmetriken, CSVs, Karten und Übergangsmarker verwenden dieselben geprüften Heimspielstätten aus `stadium_overrides.json` für die Quellsaison. Ungeprüfte Stadt-/Club-Caches und alte Overrides gelten nicht als Stadionnachweis.
- Stand 14.10.2026 sind alle 109 angezeigten Vereine der Quellsaison 2026/27 geprüft. Der [Koordinaten-Audit](data/stadium_coordinate_audit_2026_27.csv) enthält alte und neue Punkte, Verschiebung, Quellen und Sonderfälle. 42 Punkte wurden um mehr als 500 Meter korrigiert.
- Am 21.10.2026 wurden Saisonnachweise für SV Meppen ([Hänsch-Arena](https://www.fupa.net/club/sv-meppen)), SC Fortuna Köln ([Südstadion](https://www.fupa.net/club/sc-fortuna-koeln)) und SSV Jahn Regensburg ([Jahnstadion Regensburg](https://www.fupa.net/club/ssv-jahn-regensburg)) ergänzt, damit auch diese Drittliga-Abstiegskandidaten verarbeitet werden können. Der alte Fortuna-Punkt wurde auf die Wikipedia-Stadionkoordinaten korrigiert.
- Zusätzlich sind die aktuellen Oberliga-Aufstiegskandidaten Eintracht Braunschweig II (B-Platz/Rheingoldarena), FC Wegberg-Beeck (Waldstadion Beeck), BSV Eintracht Mahlsdorf (Am Rosenhag) und ZFC Meuselwitz (bluechip-Arena) für 2026/27 geprüft; die Quellen stehen in den jeweiligen Overrides.
- Am 16.11.2026 wurden die für aktuelle und nachgeholte Wochenstände benötigten Spielstätten von FC Kilia Kiel, SV Wilhelmshaven, VfB Auerbach 1906, SSV Merten, SV Erlbach und SC Spelle-Venhaus ergänzt. Quellen und Einschränkungen der Sportanlagenpunkte für Erlbach und Spelle stehen in `stadium_overrides.json`.
- Am 26.11.2026 wurde TSV 1880 Wasserburg für 2026/27 ergänzt: [FuPa](https://www.fupa.net/club/tsv-1880-wasserburg) und [BFV](https://www.bfv.de/mannschaften/tsv-1880-wasserburg-fb-h/016PCB1SO0000000VV0AG80NVV8OQVTB) bestätigen das Stadion an der Landwehrstraße. Die Koordinaten stammen aus dem Routenplaner der [Vereinsseite](https://fussball-wasserburg.de/club/spielstaetten/), da Wikipedia keinen Stadionpunkt enthält und Wikidata beim Abruf nicht verfügbar war.
- Am 18.12.2026 wurde für den Drittliga-Vergleich der [Sportpark Ronhof](https://de.wikipedia.org/wiki/Sportpark_Ronhof) als Heimstadion der ersten Mannschaft der SpVgg Greuther Fürth ergänzt. Der [Vereinsbericht zum Heimspiel gegen Wolfsburg](https://www.sgf1903.de/news/profis/bestbestueckter-kader-der-liga) bestätigt den Spielort. Für die zweite Mannschaft bleibt der Konrad-Ammon-Platz hinterlegt.
- Heimspielstätten: FuPa → Wikipedia; widersprüchliche Angaben und temporäre Einzelspielorte werden mit Vereins-/Verbandsseiten abgeglichen. Reserve-Teams werden separat geprüft und nicht automatisch dem Stadion der ersten Mannschaft zugeordnet.
- Koordinaten: direkte Stadionpunkte aus Wikipedia/Wikidata zuerst; bei fehlenden Punkten veröffentlichte Vereinskoordinaten oder Nominatim/OpenStreetMap als Fallback. Straßen, Gebäude, Tennisanlagen und Ortsmittelpunkte werden nicht als Fußballstadion akzeptiert. `coordinate_precision` unterscheidet Stadion-/Spielfeldpunkte von Punkten innerhalb einer größeren Sportanlage.
- Verwendet wird die aktuelle reguläre Heimspielstätte, keine noch unbestätigte Spielstätte nach einem möglichen Aufstieg. Sonderfälle stehen im jeweiligen Datensatz, etwa Havelse (zusätzlich zugelassenes Eilenriedestadion), Cham und Eichstätt (Einzelspiele an anderen Orten).
- Fehlende Saisonprüfung stoppt `kompass.py` mit einer Vereinsliste. Ein Report mit veralteten CSV-Koordinaten verlangt einen erneuten Lauf von `kompass.py`. Für historische oder neue Saisons müssen die entsprechenden Heimspielstätten zuerst geprüft werden; nicht aktuelle Override-Einträge bleiben erhalten.

## Staffeleinteilung nach dem Beschluss vom 18.12.2026

- Die [DFB-FAQ](https://www.dfb.de/news/faq-das-bedeutet-das-kompassmodell/) nennen höchstens zwei Staffeln pro Oberligagebiet als Ziel. Die Projektion setzt dies als feste Bedingung für alle 80 Teilnehmer je Sonntag um. Es dürfen je Gebiet von Woche zu Woche andere Staffeln sein.
- Die Zuordnung ist eine Modellannahme. Die 14 Oberliga-Tabellen der Quellsaison bilden 14 Gebiete. Die Oberligisten übernehmen ihr Gebiet aus der FuPa-Tabelle. Für die höheren Ligen einschließlich der Drittliga-Absteiger enthält `data/oberliga_territories_2026_27.json` die Zuordnung nach Verbandsgebiet. Besonders bei den veränderlichen Nord-/Süd-Grenzen von Bayernliga und NOFV ist dies eine Näherung. Für eine neue Saison muss die Gebietsliste geprüft werden. Der Stadionort allein entscheidet nicht.
- `kompass_rules.py` prüft die beste Distanzlösung. Bei einer Verteilung auf mehr als zwei Staffeln werden die gespeicherten Kandidaten geprüft und unzulässige Zuordnungen korrigiert. Ein gemischt-ganzzahliges Modell minimiert dafür zunächst die Kosten zu den bisherigen Gruppen mit je 20 Plätzen. Pro Gebiet dürfen höchstens zwei Gruppen aktiv sein. Anschließend verbessern zulässige Tausche die tatsächliche Summe der Paarentfernungen. Die günstigste gefundene Lösung wird übernommen. Eine globale Optimalitätsgarantie gibt es nicht. Der ursprüngliche Suchlauf bleibt bei einer Korrektur unter `distance_search` erhalten. Startverteilung und maximale Distanz sind reine Vergleichswerte.
- Ab acht zweiten Mannschaften von Lizenzvereinen in einer Staffel erlaubt der DFB eine Sonderregelung. Die Hauptprojektion bleibt in diesem Fall sichtbar. Zusätzlich berechnet die Anwendung eine Variante mit maximal sieben je Staffel und zeigt Vereinswechsel und Differenz je Auswärtsfahrt. Die Zählung verwendet FuPas Mannschaftsebene 2 und die oben beschriebene Projektion der ersten Mannschaften. Dritte Mannschaften zählen nicht mit.
- Lokale Derbys sollen nach Möglichkeit erhalten bleiben. Die Hauptprojektion enthält keine pauschale Entfernungsregel. Unter **Analyse → Simulator** lassen sich mehrere Wunschduelle gleichzeitig testen.

## Vergleichsmodelle
- `Kompassmodell` bleibt das Standardmodell des Repos.

### Klassische Regionalligen 2027/28

- **Bestehende Struktur** zeigt die fünf Verbandsstaffeln der Folgesaison. Die Projektion übernimmt die Tabellen der Quellsaison 2026/27 und berechnet vier Aufsteiger in die 3. Liga. West, Südwest und Nordost steigen direkt auf. Für Nord gegen Bayern gilt die bestehende Annahme aus `KOMPASS_FOURTH_TIER_PLAYOFF_WINNER`. Die Drittligaplätze 17–20 werden nach Verbandsgebiet zugeordnet.
- Nord erhält den Niedersachsen-Meister und zwei Teams aus der Aufstiegsrunde (Niedersachsen-Zweiter plus beste Teams aus Bremen, Hamburg und Schleswig-Holstein). Die Projektion setzt für die Runde die beiden besten Punktequotienten an und passt den Abstieg an die Sollstärke 18 an. [NFV-Spielordnung](https://www.nordfv.de/der-nfv/satzung-ordnungen/spielordnung)
- Nordost erhält die beiden Oberliga-Meister und ermittelt den Abstieg bis zur Sollstärke 18. West erhält je einen Aufsteiger aus Mittelrhein und Niederrhein sowie zwei aus Westfalen. Der West-Abstieg beträgt höchstens vier Vereine. Bei zwei Drittligazugängen ergibt das in der aktuellen Projektion 19 Mannschaften. [NOFV-Regeln](https://www.nofv-online.de/index.php/regionalliga-nordost.html) · [WDFV-Regeln](https://wdfv.de/spielbetrieb/herren-regionalliga-west)
- Südwest erhält drei Oberliga-Meister sowie den angenommenen Sieger der Aufstiegsrunde der Zweiten (höchster Punktequotient). Abstieg und Höchstzahl folgen dem Verbandsschema für eine 18er-Ausgangsstaffel. [RLSW-Spielordnung](https://res.cloudinary.com/rlsw/image/upload/v1785911302/Spielordnung_RLSW_Stand_Stand_01.08.26_pxvhrg.pdf#page=53)
- Bayern erhält die beiden Bayernliga-Meister und hat zwei feste Absteiger. Die beiden davor platzierten Regionalligisten sowie die beiden Bayernliga-Zweiten bilden das Relegationsfeld. Die Projektion bevorzugt die Regionalligisten. Bei nur einem freien Platz erhält ihn der besser platzierte Regionalligist. Amtliche Sonderregelungen und endgültige Zulassungen können die Kader ändern. [BFV-Auf- und Abstiegsregelung](https://www.bfv.de/spielbetrieb-verbandsleben/ligabetrieb/regionalliga-bayern)
- Die fünf Kader, Zu- und Abgänge und Relegationsannahmen stehen in `season_transitions.json` unter `classic_regionalliga`. Die Karte und `kompass_current_regionalliga_after_transitions.csv` verwenden dieselben Kader. Für Quellsaisons außerhalb 2026/27 bleibt die Herkunftszuordnung des Kompass-Pools verfügbar.

### Reisevergleich Kompassmodell und klassische Regionalliga

- Unter **Analyse → Regionalliga** steht der Vergleich. **Kompass und klassische Regionalliga vergleichen** führt von beiden Karten direkt dorthin. Beide Varianten verwenden dieselbe Quellsaison und dieselben Stadionkoordinaten. Die Vergleichstabelle verwendet die Schnittmenge der Kader und jeweils alle Gegner der betreffenden Staffel. Die Vereine sind absteigend nach der Differenz je Auswärtsfahrt sortiert.
- Der Vergleich berechnet für jeden gemeinsamen Verein die Saisondifferenz und die Differenz pro Auswärtsfahrt als Kompass minus klassische Regionalliga. Die Saisonwerte berücksichtigen die jeweilige Zahl der Auswärtsspiele. Für den Durchschnitt pro Fahrt werden die Vereinsdifferenzen gleich gewichtet. Die Kilometer zählen Hin- und Rückwege auf Basis der Stadionluftlinie.
- Alle Vereinswerte stehen auch in `outputs/csv/kompass_regionalliga_travel_comparison.csv`.

### 3. Liga mit 20 oder 22 Teams (BFV 22/5)

- Beide Kader werden aus denselben Quelltabellen von 2. Bundesliga, 3. Liga und den fünf Regionalligen projiziert. Es wird angenommen, dass zwei aufstiegsberechtigte Drittligisten direkt aufsteigen, die beiden direkten Zweitliga-Absteiger in die 3. Liga kommen und der Zweitligist in der Relegation die Klasse hält.
- Im 20er-Modus steigen die Drittligaplätze 17–20 ab. Vier Regionalliga-Vertreter steigen auf: West, Südwest, der rotierende Direktaufsteiger und der angenommene Playoff-Sieger aus `KOMPASS_FOURTH_TIER_PLAYOFF_WINNER`. Im [BFV-Antrag](https://www.bfv.de/news/sport-politik/2026/11/regionalliga-reform-22-5-antrag-dfb) hält beim Übergang im Sommer 2028 auch Platz 17 die Klasse und alle fünf Regionalliga-Meister steigen direkt auf. Ab dann sind fünf Absteiger pro Saison vorgesehen. Die Modellrechnung verwendet die Quellsaison als Beispiel für diesen Übergang.
- Unter **Analyse → Archiv der Reformvorschläge** lassen sich die Karten **20 Teams · geltender Modus** und **22 Teams · BFV-Übergang** wählen. Orange Punkte markieren die beiden zusätzlichen Vereine. Die Stadionpunkte zeigen die Reisebilanz je Verein.
- Unter **Analyse → Archiv der Reformvorschläge → 3. Liga** stehen Gesamtdistanz, Ø Saisondistanz je Team, Ø Auswärtsfahrt und die Mehrkilometer der 20 gemeinsamen Vereine. Jede der 19 bzw. 21 Fahrten zählt dort als Hin- und Rückfahrt (zweifache Luftlinie zwischen den Heimstadien der Quellsaison). Die Vereine sind absteigend nach der Differenz je Auswärtsfahrt sortiert. Die beiden Zugänge ohne Vergleichswert stehen am Ende. Die beiden Karten lassen sich unter `kompass_third_tier_map.html` gemeinsam öffnen.
- `season_transitions.json` speichert beide Kader unter `third_tier_bfv_22_5`. `kompass_report.py` exportiert die Ergebnisse als `outputs/csv/kompass_third_tier_per_club.csv` und `outputs/csv/kompass_third_tier_summary.csv`. Fehlende Tabellen oder unbestätigte Heimstadien werden im Vergleich ausgewiesen.

## Optimierung

### Neue zweigleisige 4. Liga (Vergleichsszenario)

- Zwei zusätzliche Varianten mit **2×18 Vereinen** liegen zwischen der eingleisigen 3. Liga und den fünf bisherigen Regionalligen. Das sind Projektannahmen, keine beschlossenen Regeln oder ein offizieller Einführungstermin; die Ausgabe projiziert wie bisher die Quellsaison auf die Folgesaison. Das bestehende 80er-Kompassmodell bleibt der Standard.
- Beide Varianten verwenden **denselben eigenständig qualifizierten Pool aus 36 Vereinen**: vier Drittliga-Absteiger und 32 Regionalligisten. Der feste Block `Staffel 1 = West + Südwest` und der feste Block `Staffel 2 = Nord + Nordost + Bayern` erhalten jeweils 18 Plätze. Zuerst werden die vier Drittliga-Absteiger nach der bestehenden geografischen Zuordnung samt Overrides aufgenommen. Die verbleibenden Plätze werden innerhalb jedes Blocks möglichst gleich auf dessen Regionalligen verteilt; Restplätze gehen reihum an die Regionalstaffeln, beginnend mit `Startjahr der Quellsaison modulo Anzahl der Regionalstaffeln` in der Reihenfolge West/Südwest bzw. Nord/Nordost/Bayern. Es werden weder Punktequotienten verschiedener Regionalligen verglichen noch Oberligisten direkt in die neue 4. Liga aufgenommen.
- Vier aktuelle RL-Spitzenreiter werden als Aufsteiger zur 3. Liga ausgeschlossen: West, Südwest, der rotierende Direktaufsteiger und der angenommene Playoff-Sieger. Für 2026/27 steigt [Nordost direkt auf](https://neu.nofv-online.de/index.php/index.php/regionalliga-nordost.html), [Nord und Bayern spielen den vierten Platz aus](https://www.bfv.de/spielbetrieb-verbandsleben/ligabetrieb/regionalliga-bayern). Standardannahme ist der zuerst genannte Playoff-Teilnehmer in der Reihenfolge Nord/Nordost/Bayern, aktuell **Nord**. `KOMPASS_FOURTH_TIER_PLAYOFF_WINNER=Bayern` zeigt das andere Szenario. Der angenommene Sieger steht ausdrücklich im Report; dies ist keine Vorhersage des Playoff-Ergebnisses. Reserve-/U-Teams bleiben erlaubt, saisonale erzwungene Absteiger werden bei der Qualifikation übersprungen.
- **Feste Blöcke:** alle Vereine bleiben in ihrem qualifizierenden Block.
- **Geografisch optimiert:** 32 deterministische Startverteilungen aus der festen Einteilung, acht geografischen Schnitten und balancierten Zufallsstarts; je 6000 Tausch-Iterationen mit festen Seeds. Es gelten 2×18 Plätze ohne Verbandsgrenzen. Das ist die beste gefundene Lösung dieses Suchprofils ohne Optimalitätsgarantie. Die Zuordnung der Staffeln für Wechselstatistiken wird anhand der größten Mitgliederüberschneidung abgeglichen. Die Variante mit begrenzten Grenzwechseln und ihre aktuellen Ausgabe-Dateien wurden entfernt.
- **Einmaliger Regionalliga-Übergang:** Die fünf bisherigen Staffelgrößen bleiben erhalten, einschließlich einer gegebenenfalls abweichenden Größe der RL Bayern. Alle RL-Vereine außerhalb der Qualifikation zur 3. oder neuen 4. Liga bleiben in ihrer bisherigen Regionalliga. Regulärer RL-Abstieg wird für diesen Übergang ausgesetzt; saisonale erzwungene Abstiegs-Overrides bleiben erhalten. Freie Plätze werden aus den zugehörigen Oberligen aufgefüllt. Deren Quoten werden je Regionalliga möglichst gleich verteilt, mit derselben jährlichen Restplatzrotation in der Reihenfolge der konfigurierten Oberligen. Ausgewählt werden die bestplatzierten verfügbaren Teams der jeweiligen Oberliga, Reserve-/U-Teams eingeschlossen.
- Bei unveränderten Größen und ohne erzwungene Abstiegs-Overrides müssen **36 Oberliga-Vereine** in die künftigen Regionalligen aufgenommen werden: Ersatz für 32 RL-Vereine in der neuen 4. Liga und vier Aufsteiger zur 3. Liga. Die Drittliga-Absteiger landen vollständig in der neuen 4. Liga. Die ausgewählten 14 Oberliga-Tabellenführer sind in diesen 36 Zugängen enthalten; weitere 22 Plätze gehen an die folgenden Tabellenplätze. Report und JSON berechnen diese Zahlen aus den tatsächlichen Ein-/Austritten statt reguläre Aufsteiger ein zweites Mal hinzuzuzählen.
- Die Parameter stehen in `kompass_fourth_tier.SETTINGS`. Ergebnisse erscheinen als zwei CSVs, zwei Karten und ein Kartenvergleich sowie unter **Analyse → Archiv der Reformvorschläge → Neue 4. Liga**. Darunter stehen eine Bilanz und vollständige Kaderlisten der fünf künftigen Regionalligen mit Herkunft und Quelltabellenplatz. Die Listen sind keine prognostizierten Abschlusstabellen. Reisevergleiche innerhalb der beiden Varianten beziehen sich auf denselben 36er-Pool und 17 Auswärtsgegner; ein Vergleich mit dem 80er-Kompassmodell enthält zusätzlich einen Unterschied in der Vereinsauswahl. „Nähe-Duelle“ sind geografische Paare bis 50 km, keine geprüften Derbys.
- **Eigenständige Regionalliga-Karte:** Die Ansicht **Künftige Regionalligen (5. Ebene)** zeigt alle verbleibenden und nachrückenden Vereine, aktuell 91. Jede der fünf Staffeln kann über die Kartenebenen einzeln angezeigt werden; Fünfecke markieren die 36 Oberliga-Zugänge. Beide 2×18-Varianten verwenden denselben Unterbau. Dessen Kader hängen von der Qualifikation zu den oberen Ebenen ab, seine Grenzen bleiben fest: Nord ← Niedersachsen, Schleswig-Holstein, Hamburg, Bremen; Nordost ← NOFV Nord und Süd; West ← Westfalen, Niederrhein, Mittelrhein; Südwest ← Baden-Württemberg, Hessen, Rheinland-Pfalz/Saar; Bayern ← Bayernliga Nord und Süd. Die geografische Optimierung der neuen 4. Liga ändert diese Zuordnung nicht. Die Auffüllquoten sind die oben beschriebene Szenarioannahme, keine regulären Aufstiegsquoten. Zuordnung und Quoten stehen auch im Report.
- Die Karte `outputs/html/kompass_future_regionalliga_map.html`, die Mannschaften mit Stadionpunkten in `outputs/csv/kompass_future_regionalliga.csv` sowie separate Vereins-/Staffelmetriken werden aus denselben Regionalliga-Kadern erzeugt. Es gelten ausschließlich saisonverifizierte Heimspielstätten; zusätzliche Nachweise und gegebenenfalls als Sportanlagenpunkt eingeschränkte Genauigkeit stehen in `stadium_overrides.json`.
- Für diese Karte wurden am 30.11.2026 weitere 15 Heimspielstätten anhand der jeweils letzten drei gespielten FuPa-Heimspiele geprüft; Reserve-Mannschaften wurden gesondert geprüft. Der ergänzende [Koordinaten-Audit](data/stadium_coordinate_audit_2026_27_regionalliga_refill.csv) erhält auch vorhandene Altkoordinaten. Wikipedia-Stadionpunkte haben Vorrang; bei fehlendem geeignetem Punkt wurde nach Nominatim-Suche ein passendes OSM-Sportanlagen-/Spielfeldobjekt verwendet. Abweichende Clubprofil-Angaben (HT16 und Türk Gücü Friedberg) sowie eingeschränkte Sportanlagenpunkte sind in den Overrides dokumentiert.
- `outputs/json/kompass_fourth_tier.json`, `outputs/csv/kompass_fourth_tier_qualification.csv` und `outputs/csv/kompass_fourth_tier_regionalligen.csv` dokumentieren Quoten, Herkunft, Tabellenplatz, Playoff-Annahme, Einteilungen, Metriken und die Regionalliga-Auffüllung. Pro oberer Variante werden außerdem Vereins-/Staffelmetriken und Reise-Paare exportiert. `season_transitions.json` enthält getrennte Marker für die beiden Varianten mit genau vier angenommenen Aufsteigern zur 3. Liga.
- `data/fourth_tier_history/<Quellsaison>_to_<Folgesaison>.json` erhält tatsächliche gespeicherte Einteilungen einschließlich früherer 2×20-Stände. Stabilitätsvergleiche und Wiederverwendung erfolgen ausschließlich innerhalb desselben Formats und derselben aktiven Varianten. Der erste 2×18-Stand ist daher eine neue Basis ohne gemessenen Wechselwert. Identischer Pool mit gleichen Stadionpunkten, festen Blöcken und Parametern erzeugt keinen weiteren Stand. Die Dateien für spätere Stabilitätsvergleiche erhalten.
- Die Qualifikation und Auffüllung werden bei jedem Lauf aus den bereits eingelesenen Tabellen mit unveränderter Quellenpriorität `FuPa → Wikipedia` erzeugt. Bei dauerhaft festen Grenzen erfordern geografisch ungleich verteilte Auf-/Absteiger in späteren Jahren variable Abstiegszahlen oder Staffelgrößen. Die neue Ausgabe berechnet die einmalige Einführung und die anschließenden Regionalliga-Kader.

### Stabilität zwischen Neuberechnungen
- `kompass.py` verwendet für die Hauptkarte die beste gespeicherte Aufteilung (Rank 1) des jüngsten abgeschlossenen Sonntags. Das Archiv `data/recalculation_history/<Quellsaison>_to_<Reformsaison>.json` dokumentiert veröffentlichte Berechnungsstände.
- Im HTML-Report stehen diese persönlichen Läufe unter **Analyse → Archiv einzelner Berechnungsläufe**. Die Hauptkennzahlen zur Stabilität stammen aus dem festen Sonntagsverlauf. Im Laufarchiv zählt ein Staffelwechsel nur bei Vereinen, die in beiden aufeinanderfolgenden Läufen im Pool sind; die Prozentzahl bezieht sich auf diese gemeinsamen Vereine. Staffel-Zugänge/-Abgänge enthalten sowohl Wechsel als auch Pool-Ein-/Austritte.
- Staffeln werden für jeden Vergleich anhand der größten Mitgliederüberschneidung einander zugeordnet. Ein bloßer Tausch der Kompassnamen zählt nicht als Wechsel. „Veränderte Aufteilungen“ zählt Vergleiche mit mindestens einem Wechsel oder einer Änderung des Pools, keine vollständig ausgetauschten Staffeln.
- Ein Fingerabdruck der eingelesenen Tabellen unterscheidet geänderte Tabellen von einer erneuten Optimierung bei gleichem Tabellenstand. Änderungen an Regeln oder Suchparametern werden zusätzlich markiert; Wechsel sind kein alleiniger Nachweis für einen Einfluss der Tabellen. Beim übernommenen Ausgangsstand ist der frühere Tabellenstand unbekannt.
- Wiederholtes Erzeugen des Reports fügt keine Läufe hinzu. Ein identisches Ergebnis eines neuen Berechnungslaufs bleibt als Vergleich mit null Wechseln sichtbar; frühere Wochen werden nicht rückwirkend erfunden. Ein nicht zur aktuellen Ausgabe passender Verlauf wird nicht als aktueller Vergleich angezeigt.
- Zusätzlich: `outputs/json/recalculation_changes.json` und `outputs/csv/kompass_recalculation_changes_per_club.csv`. Der erste gespeicherte Lauf ist nur der Ausgangsstand; Wechselstatistiken beginnen mit dem zweiten Lauf.

### Wöchentliche Rekonstruktion

- `python kompass.py` aktualisiert zuerst den Sonntagsverlauf und verwendet anschließend denselben jüngsten gespeicherten Stand für die Hauptkarte und die Vergleichsmodelle. Die Drittliga-Varianten lesen beim Aufbau auch die Tabelle der 2. Bundesliga ein. Danach erzeugt `python kompass_report.py` die HTML-Ausgabe und `docs/`. Ein Sonntag wird nach Tagesende aufgenommen. Verpasste Sonntage werden beim nächsten Lauf nachgeholt.
- `python kompass_weekly.py` kann den Wochenverlauf separat aktualisieren. Die datierten FuPa-Ergebnisse aller 20 Quellligen werden automatisch neu geladen, sobald der Cache den letzten abgeschlossenen Sonntag noch nicht vollständig abdeckt. Deckt er den Sonntag ab, bleibt ein erneuter Lauf in derselben Woche bei diesen Eingaben. `--refresh` lädt unabhängig davon erneut und übernimmt auch nachträgliche Wertungen. Jede geladene Ergebnismenge wird gegen die aktuellen FuPa-Tabellen geprüft. `--through YYYY-MM-DD` begrenzt den Verlauf, `--prepare-only` prüft Tabellen, Auswahlgrenzen und fehlende Stadien ohne Optimierung.
- Gemeinsamer Stichtag ist Sonntag, 23:59 Uhr in `Europe/Berlin`. Die erste Woche beginnt, sobald **alle 20 Ligen mindestens ein abgeschlossenes Spiel** haben. Ein noch laufender Sonntag wird ausgelassen. Für 2026/27 beginnt der Verlauf am 30.08.2026; Mittelrhein startete als letzte Liga am 28.08.2026. Gezählt wird das tatsächliche Spieldatum, nicht der angesetzte Spieltag; verschobene Spiele fließen erst nach Austragung ein.
- Abgesagte Spiele (`cancelled`) zählen im Wochenverlauf auch bei eingetragenem Ergebnis nicht als ausgetragen; explizite Sportgerichtswertungen (`verdict`) bleiben erhalten. FuPa kann abgesagte Spiele mit einem `0:0`-Platzhalter als Remis in die Tabelle aufnehmen. Die Validierung akzeptiert ausschließlich Abweichungen, die sich vollständig durch solche konkret identifizierten Spiele erklären lassen: je beteiligtem Verein ein Spiel und ein Punkt, keine Tore. Zur Prüfung der veröffentlichten Reihenfolge werden diese Platzhalter separat berücksichtigt; die rekonstruierten Tabellen und Wochen-Auswahlen enthalten sie nicht. Betroffene Begegnungen stehen mit dem unveränderten Quellergebnis in `cancelled_matches`, die in der Quelltabelle gezählten Fälle zusätzlich in `table_corrections`; JSON-Exporte und HTML-Report weisen diese Korrekturen aus. Sonstige Summen-/Reihenfolgeabweichungen und abgebrochene Spiele mit Ergebnis ohne Sportgerichtswertung stoppen weiterhin den Lauf. Am 28.11.2026 betraf dies VfB Lübeck II–SC Rapid Lübeck und Heider SV–VfR Neumünster; die Absetzungen sind auch auf [FUSSBALL.DE für Rapid Lübeck](https://www.fussball.de/mannschaft/sc-rapid-luebeck-sc-rapid-luebeck-schleswig-holstein/-/saison/2627/team-id/011MIC26NG000000VTVG0001VTR8C1K7) und [Heider SV](https://www.fussball.de/mannschaft/heider-sv-heider-sv-schleswig-holstein/-/saison/2627/team-id/011MIDFNVO000000VTVG0001VTR8C1K7) dokumentiert. Quellenpriorität und Live-Auswahl aus den veröffentlichten Tabellen bleiben unverändert.
- Das sind Rekonstruktionen mit **heutigem zertifizierten Spielwertungs- und Punktabzugsstand**, keine archivierten damaligen Veröffentlichungen. Nachträgliche Sportgerichtswertungen und Punktabzüge können frühere Wochen verändern. Zwischentabellen werden nach Punkten, Tordifferenz und erzielten Toren sortiert und gegen die veröffentlichte aktuelle Reihenfolge geprüft. Bei FuPa-Ligen mit `direct_comparison` (Niederrhein, Hessen und beide Bayernligen) gilt ab Saisonmitte zuerst der direkte Vergleich der punktgleichen Vereine: Punkte und Tordifferenz, bei mehr als zwei Vereinen zusätzlich erzielte Tore; anschließend die Gesamtwerte. Saisonmitte bedeutet hier mindestens die Hälfte der regulären Hin-/Rückrundenspiele am jeweiligen Stichtag, nicht den heutigen Saisonfortschritt. Das folgt dem [FuPa-Hinweis „wird ab Saisonmitte berücksichtigt“](https://www.fupa.net/league/hessenliga/standing); die Kriterien für Hessen stehen in [§ 55 der HFV-Spielordnung](https://hfv-online.de/wp-content/uploads/2026/11/Spielordnung.pdf). Vollständig gleiche Werte werden alphabetisch geordnet und markiert; Gleichstände über einer Auswahlgrenze werden sichtbar ausgewiesen.
- Die 80er-Auswahl verwendet dieselben DFB-Startkontingente, einschließlich des gemeinsamen Oberliga-Platzes für Nordost. Nur die geografische Referenzzuordnung der Drittliga-Absteiger zu bisherigen Regionalligen wird beim Vorbereiten ausgelassen. Historische Eingaben dürfen nicht auf heutige Tabellen zurückfallen. Die Auswahl der bisherigen 14 Sonntage benötigt zusätzlich die OBI-Arena des FC Eintracht Rheine, belegt durch das Heimspiel gegen SC Verl II. [Spielstätte bei FuPa](https://www.fupa.net/club/fc-eintracht-rheine) · [Stadionkoordinaten](https://de.wikipedia.org/wiki/BA.rena)
- Jeder neue Sonntagsstand erhält das volle Kompass-Suchprofil mit standardmäßig 500 Startläufen plus zehn festen Startverteilungen, Elite-Neustarts, LNS und optional CP-SAT. Das Ergebnis ist die beste gefundene Lösung dieses Suchbudgets. Identische Vereinspools mit identischen Koordinaten, Regeln und Suchparametern verwenden dieselbe gespeicherte Lösung. Eine erneute Ausführung für einen bereits vollständig exportierten Sonntagsstand überspringt auch die Exportberechnungen.
- Die Umstellung vom früheren Wochenprofil mit 50 Startläufen auf das volle Profil erfordert eine einmalige Neuberechnung der bisherigen Wochen. Ein fertig optimierter Sonntag wird während des Laufs sofort in `outputs/weekly_reconstruction/` gespeichert, sodass ein unterbrochener Lauf dort fortgesetzt werden kann. Mit `python kompass_weekly.py --prepare-only --through 2026-11-29` lässt sich die Auswahl der ersten 14 Sonntagsstände ohne Optimierung prüfen.
- `data/weekly_results_<Saison>.json` bewahrt datierte Ergebnisse und Quellen. `data/weekly_projections/<Quellsaison>_to_<Reformsaison>.json` enthält Tabellen, Aufteilungen, Suchergebnisse samt Rängen und Wechselverlauf. Bereits berechnete Sonntagslösungen werden auch bei fehlendem temporären Cache aus diesem Archiv wiederverwendet. `--runs` beziehungsweise `KOMPASS_MULTI_START_RUNS` ändern das Profil für alle Wochen eines Laufs. Wochenwechsel vergleichen Staffeln nach maximaler Mitgliederüberschneidung; Pool-Eintritte und -Austritte werden separat gezählt.
## HTML-Report

- **Übersicht** zeigt die neueste Kompasskarte. Die fünf klassischen Regionalligen bleiben als Vergleich wählbar.
- **Mein Verein** zeigt Tabellenplatz, Qualifikationsstatus, Staffeln im Wochenverlauf, entfallende und neue Gegner, kürzeste und längste Auswärtsreise und alle einzelnen Fahrten. Die Auswahl ist über den Vereinslink teilbar.
- **Qualifikation** zeigt die fünf aktuellen Tabellen, Aufstieg zur 3. Liga, Kompassplätze und Ausscheiden. Δ Pkt. bezieht sich auf den letzten ausgewählten Regionalligisten der Staffel. Spiele, Rangfolge und Zulassungen können bei gleicher Punktzahl entscheidend sein.
- **Wochenverlauf** enthält eine interaktive Karte der Staffelwechsel im aktuellen Pool, Wochenbalken, Karten, Quelltabellen und 80er-Zuordnungen. Nur gemeinsame Vereine zweier aufeinanderfolgender Sonntage können die Staffel wechseln. Ein- und Austritte werden separat gezählt. Historische Häufigkeiten sind keine Eintrittswahrscheinlichkeiten. Exporte liegen in `outputs/csv/kompass_weekly_changes.csv`, `outputs/csv/kompass_weekly_changes_per_club.csv` und `outputs/json/kompass_weekly_changes.json`.
- **Fahrtdistanz** vergleicht Luftlinie, Straßenkilometer und Fahrzeit für den gewählten Sonntag. Die Auswahl bleibt beim Wechsel zum Wochenverlauf erhalten. Die Tabelle der Straßenkilometer und Fahrzeiten je Verein bezieht sich auf die jüngste Hauptprojektion.
- **Analyse** enthält Regelprüfung, Simulator, Reisevergleich, Datenquellen und Methodik. Die [zurückgezogenen Anträge](https://www.dfb.de/news/faq-so-laeuft-der-ausserordentliche-dfb-bundestag/) zur 22/5-Variante und zur neuen 4. Liga stehen im Archiv. Maximale Distanz und experimentelle Varianten stehen unter den weiteren Berechnungen.

### Top 10

Unter **Analyse → Top 10** lassen sich zwei der gespeicherten Lösungen des jüngsten Sonntags auswählen. Die Rangfolge richtet sich nach der durchschnittlichen Stadionluftlinie für Hin- und Rückfahrt. Für den Vergleich werden die Staffeln jeder Lösung anhand der größten Mitgliederüberschneidung mit Rang 1 benannt. Die Karte zeigt die Wechsel. Jede neue Paarung zählt einmal, auch wenn beide Vereine ein Heimspiel haben. Die Reiseänderung je Verein bezieht sich auf alle 19 Auswärtsspiele.

Die Übersicht zeigt zunächst Vereine, die in unterschiedlichen Staffeln vorkommen. **Alle Vereine anzeigen** ergänzt die übrigen. **Mein Verein** zeigt die Verteilung je Club. Die Häufigkeiten beschreiben Alternativen für denselben Tabellenstand und sind keine Wahrscheinlichkeiten. Der **Wochenverlauf** vergleicht dagegen verschiedene Sonntage.

Berücksichtigt werden bis zu zehn unterschiedliche Lösungen aus den gespeicherten Rängen 1 bis 10 mit vier Staffeln zu je 20 Vereinen und maximal zwei Staffeln pro Oberligagebiet. Nicht verfügbare, doppelte oder wegen der Gebietsregel ausgeschlossene Lösungen werden nicht durch schlechtere Ränge ersetzt. Bei mehr als sieben zweiten Mannschaften erscheint ein Prüfhinweis. Straßenwerte stammen aus dem lokalen Routendatensatz und beeinflussen die Rangfolge nicht.

### Szenarien

`kompass_dashboard.js` wird beim Erzeugen in die HTML-Datei eingebettet. Die Tests im Browser verändern keine gespeicherten Ergebnisse. Jeder beginnt beim jüngsten Sonntagsstand. Die lokale Suche verwendet bis zu 25 Tauschrunden, prüft 4×20 und die Gebietsgrenzen und kennzeichnet Prüffälle bei Reserven. Für Wunschduelle versucht sie bei Bedarf zusätzlich einen gemeinsamen Wechsel mehrerer Vereine aus demselben Gebiet. Eine erfolglose Suche belegt keine Unmöglichkeit.

- **Wunschduelle** stehen nur für Vereine aus verschiedenen Kompassstaffeln zur Wahl. Standardmäßig müssen sie auch in der Quellsaison in verschiedenen Ligen spielen. Wer diesen Filter ausschaltet, sieht auch Spiele, die durch die Projektion wegfallen würden. Die drei nächsten Paarungen nach einfacher Stadionluftlinie sind Beispiele ohne automatische Einstufung als Derby. Duelle mit gemeinsamen Vereinen werden zusammenhängend eingeteilt. Die Suche prüft für jede solche Gruppe alle vier Zielstaffeln und gleicht die Größen durch Tausch aus.
- **Aufstieg** tauscht den projizierten Aufsteiger mit einem anderen qualifizierten Verein seiner Staffel. Bei Wechsel des Playoff-Siegers werden die beiden Kader angepasst.
- **Zulassung** verwendet als Beispiel den nächsten berechtigten Nachrücker aus derselben Quelltabelle mit geprüftem Stadion. Fälle ohne geprüften Ersatz und Drittliga-Absteiger werden nicht angeboten.
- **Bayern** verschiebt den gemeinsamen Oberligaplatz von Nordost nach Bayern. Die beiden Startkontingente bleiben bei 14. Für beide Verbandsgebiete werden auch die verbleibenden Regionalligisten angepasst.

Die Karte vergleicht **Bisher** und **Szenario** für alle vier Tests. Sie zeigt zunächst die beteiligten und gewechselten Vereine im Kartenausschnitt. **Alle Vereine** zoomt auf das gesamte Feld. Große Punkte markieren Änderungen, gestrichelte Linien die ausgewählten Duelle. Die Karte lädt Leaflet und OpenStreetMap-Kacheln online. Die Berechnung und die Änderungstabelle funktionieren auch ohne Karte.

### Straßenrouten

`python kompass_roads.py` nach `python kompass.py` und vor `python kompass_report.py` aktualisiert die Pkw-Routen für die Hauptkarte. Das Skript sendet die öffentlichen Stadionkoordinaten als eine Tabellenanfrage an [OSRM von FOSSGIS](https://routing.openstreetmap.de/about.html). Für eigene Dienste lässt sich `KOMPASS_OSRM_URL` setzen. Die [OSRM-Tabelle](https://project-osrm.org/docs/v5.24.0/api/#table-service) liefert Strecke und Fahrzeit für jede Richtung. Daten © [OpenStreetMap-Mitwirkende](https://www.openstreetmap.org/copyright).

Der normale Report liest den lokalen Stand aus `data/kompass_roads.json`. Sobald ein Standort fehlt oder sich geändert hat, entfallen die Straßenwerte der Hauptkarte bis zum nächsten Abruf. Die Saisonwerte addieren Hin- und Rückfahrten separat. Die Schwelle von vier Stunden gilt für die Hinfahrt. Fahrzeiten sind Schätzungen ohne Live-Verkehr und Pausen.

### Vollständige Neuberechnung aller drei Optimierungsziele

Unter **Fahrtdistanz** stehen für vollständig neu berechnete Sonntage drei getrennte Suchläufe zur Verfügung. Luftlinie bleibt die Grundlage der Hauptkarte und der Top 10. Die beiden weiteren Läufe optimieren Straßenkilometer und Fahrminuten. Für jedes Stadionpaar wird der Mittelwert der beiden Richtungen als Kostenwert je Strecke verwendet. Die Anzeige summiert Hin- und Rückweg. Alle Wochen verwenden den angegebenen Abrufstand der Routen, ohne historischen Verkehr.

Jeder Lauf verwendet das vollständige Suchprofil. Für die beiden Straßenziele werden zusätzlich die führenden Kandidaten aus allen drei Suchen unter dem jeweiligen Ziel mit zulässigen Tauschen geprüft. Die Luftlinienlösung bleibt als Vergleichskandidat erhalten. Die Auswertung zählt Wechsel anhand der größten Mitgliederüberschneidung, verlangt 4 × 20 und höchstens zwei Staffeln je Oberligagebiet und kennzeichnet Prüffälle bei Reserven. Eine globale Optimalität ist nicht nachgewiesen.

Beispiel für PowerShell mit dem Saisonordner 2026/27 und zwölf parallelen Suchen auf 24 logischen Prozessoren

```powershell
$weeks = "outputs/weekly_reconstruction/2026_27/prepared_weeks.json"
$batch = "outputs/full_20261218"
python kompass_weekly.py --prepare-only
python kompass_roads.py --weeks $weeks
python kompass_recalculate.py $batch --weeks $weeks --jobs 12
python kompass_recalculate.py $batch --weeks $weeks --install
python kompass.py
python kompass_report.py
```

Für einen neuen vollständigen Lauf einen neuen Ausgabeordner wählen. Im selben Ordner werden passende abgeschlossene Suchen fortgesetzt. Die Zahl der CP-SAT-Threads je Suche ergibt sich aus der Prozessorzahl geteilt durch `--jobs`, das Zeitlimit gilt pro Suche. Die OSRM-Anfragen für alle Wochen verwenden höchstens 100 verschiedene Orte pro Anfrage. Bei vorhandenen vollständigen Routen kann der Abruf entfallen. `--routes` wählt bei Suche und Übernahme eine eigene Routendatei aus.

`--install` prüft die Ergebnisse aller Sonntage vor der Übernahme in die lokalen Wochenordner. Der folgende Standardlauf speichert die Ergebnisse im Sonntagsarchiv. Ohne die gesonderte Neuberechnung bleiben die bisherigen Optimierungsvergleiche für passende Wochen erhalten. Ein neuer Sonntag erhält zunächst nur die Luftlinienberechnung. Die Ausgaben `outputs/csv/kompass_weekly_objectives.csv` und `outputs/csv/kompass_weekly_objectives_per_club.csv` enthalten die Mittelwerte je Ziel und die Saisonwerte je Verein.

### Wunschlisten-Optimierung
- Standardmäßig deaktiviert (`KOMPASS_WISH_SA_ENABLED=0`) und nicht im Report angeboten.
- Die reine Summe erfüllter Top-19-Wünsche ignoriert die Entfernung zu den übrigen Gegnern. Im Lauf für 2026/27 brachte die Variante nur 13 zusätzliche Wünsche, erhöhte aber die längste Hin- und Rückreise von rund 1.000 auf 1.560 km und verlegte Freiburg II, Oberachern und Mechtersheim in die Ost-Staffel.
- Acht Neustarts mit Reisegrenzen aus der Matrix-Lösung und ein 120-Sekunden-Solverlauf fanden keine bessere zulässige Coverage. Das ist keine Optimalitätsgarantie.
- Bei experimenteller Aktivierung mit `KOMPASS_WISH_SA_ENABLED=1` werden nur Ergebnisse exportiert und angezeigt, die mehr Wünsche erfüllen und weder die längste Reise noch den höchsten Vereinsdurchschnitt der Matrix-Lösung überschreiten. Alte oder verworfene Wunschlisten-Karten werden aus dem Report und `docs/` entfernt.

### Metriken

- In der Vereinsansicht entspricht die Differenz den Werten des Kompassmodells abzüglich der klassischen Regionalliga. Die Optimierung und die Reise-CSV-Exporte verwenden die doppelte Stadionluftlinie für Hin- und Rückweg. Pkw-Routen sind separat gekennzeichnet.
- **Durchschnittliche Auswärtsreise (km)** ist der Mittelwert der Vereinsdurchschnitte. Pro Verein zählt zu jedem der 19 Ligagegner ein Hin- und Rückweg.
- **Intra-Pair-Summe (km)** ist die interne Summe der einfachen Luftlinie aller Paare innerhalb jeder Liga (4 × 190 = 760 Paare). Der Optimierer minimiert diese Summe. Für die Anzeige gilt `Ø Auswärtsreise = 2 × Intra-Pair-Summe / 760`.

### 3-Phasen-Heuristik

**Phase 1 — Multi-Start-Suche** (Standard: 500 Runs)
- KMeans-Initialisierung + Simulated Annealing mit 2er/3er/4er-Tausch
- Stagnation-Shake zur Diversifikation

**Phase 2 — Elite-Restarts**
- Die besten/diversesten Phase-1-Lösungen werden intensiv nachoptimiert
- Höhere Anneal-Temperatur und mehr Iterationen

**Phase 3 — LNS (Large Neighborhood Search)**
- Ruin & Recreate: 35% der Zuordnungen zerstören, greedy via Centroid-Distanz reparieren
- Greedy Descent über 200 Iterationen
- Konfigurierbar via `KOMPASS_LNS_ITERATIONS`, `KOMPASS_LNS_DESTROY_FRACTION`
- Deaktivierbar: `KOMPASS_LNS_ENABLED=0`

### Diverse Initialisierungen
Neben KMeans werden 10 verschiedene Start-Seeds verwendet, um lokale Optima zu vermeiden:
- `initial_auto` — KMeans-Start
- `initial_north_south_extreme` / `initial_west_east_extreme` — extreme geografische Splits
- `initial_lat_stripes` / `initial_lon_stripes` — Streifen nach Breiten-/Längengrad
- `initial_diag_nw_se` / `initial_diag_ne_sw` — diagonale Streifen
- `initial_random_1..3` — zufällige balancierte Partitionen

**Phase 4 — CP-SAT Solver** (optional, `KOMPASS_CPSAT_ENABLED=1`)
- Exakter Solver via Google OR-Tools (`pip install ortools`)
- Nutzt die beste Heuristik-Lösung als Warm-Start
- CP-SAT setzt intern SAT, LP und LNS parallel ein
- Für n=80 in 120s: Ergebnis ~0.3% über Heuristik
- Zeitlimit konfigurierbar via `KOMPASS_CPSAT_TIME_LIMIT` (Default 120s)

## Dateistruktur
- `kompass.py` — Datenbeschaffung, Saisonlogik, Optimierung, CSV/JSON-Export
- `kompass_report.py` — Karten (Folium), Distanzmetriken, `index.html`, GitHub-Pages-Sync
- `kompass_utils.py` — Shared Utilities (normalize_text, haversine_km, Club-Klasse)
- `data/regionalliga_2026_27.json` — RL-Teilnehmerliste 2026/27 aus FuPa, einschließlich Reserve-Teamnummern; die historische Liste 2025/26 bleibt erhalten
- `season_transitions.json` — Auf-/Abstiegsmarker, inkl. modellbezogener Transition-Daten
- `tests/test_utils.py` — Offline-Tests für Hilfsfunktionen, Saison- und Quellenlogik

## Ausgaben
### CSV (`outputs/csv/`)
- `kompass_regionalliga_4x20.csv` — Rank 1 (Hauptausgabe)
- `kompass_current_regionalliga_after_transitions.csv` — bisherige 5 Regionalligen nach Auf-/Abstieg als Referenzkarte
- `kompass_regionalliga_4x20_matrix_rank2.csv` bis `_rank10.csv` — weitere Top-Lösungen
- `kompass_regionalliga_4x20_matrix_worst.csv` — schlechteste Lösung
- `kompass_regionalliga_4x20_initial*.csv` — verschiedene Initialverteilungen
- `kompass_solution_diff.csv` — Unterschiede zwischen Rank 1 und Rank 2
- `kompass_away_metrics_per_club.csv` / `_per_league.csv` — Distanzmetriken
- `kompass_longest_trips.csv` — längste Einzelreisen

### JSON (`outputs/json/`)
- `kompass_solutions_ranked.json` — Top-Lösungen mit Score, Gap und Teamlisten
- `stadium_coords_snapshot.json` — Stadion-Koordinaten-Snapshot

### HTML (`outputs/html/`)
- Auf kleinen Bildschirmen sind die Kartenlegenden zunächst eingeklappt. Über **Legende** lassen sie sich ein- und ausblenden. Der Kartenausschnitt passt sich beim Öffnen und bei Größenänderungen an die sichtbaren Stadion- und Übergangsmarker an.
- Bis 720 Pixel Breite stehen Vergleichskarten untereinander. Breite Tabellen lassen sich seitlich verschieben. In langen Vergleichstabellen bleiben dabei die Spaltenüberschriften und die erste Spalte sichtbar, in den Quelltabellen die Vereinsnamen.
- `index.html` — Übersichtsseite mit Kartenschalten
- `kompass_regionalliga_4x20_map.html` — Rank 1 Karte
- `kompass_current_regionalliga_after_transitions_map.html` — bisherige 5 Regionalligen nach Auf-/Abstieg
- `kompass_regionalliga_4x20_map_initial.html` — Initialverteilung
- `kompass_regionalliga_4x20_map_worst.html` — schlechteste Lösung
- Vergleichskarten (u.a. Initial vs Rank 1, Rank 1 vs Worst)

## Schnellstart
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python kompass.py
python kompass_report.py
```

Nach einem Ordnerwechsel können die Startskripte in `.venv` noch den alten Pfad enthalten. Bei gleicher Python-Version erzeugt `python -m venv .venv` aus einer frischen Shell die Aktivierungsskripte neu. Nach der Aktivierung mit `python -c "import sys; print(sys.executable)"` den Pfad prüfen und bei Bedarf die Pakete mit `python -m pip install --force-reinstall -r requirements.txt` neu installieren.

## Tests
`pytest.ini` setzt den Importpfad auf das Projektverzeichnis und begrenzt die automatische Testsuche auf `tests/`. So funktioniert auch `pytest -q` und alte temporäre Verzeichnisse in `outputs/` werden übersprungen.

```bash
python -m pytest tests/ -v
```

## Konfiguration (Umgebungsvariablen)

### Saison
- `KOMPASS_SEASON` is the source season (Default `2026/27`); current tables build a provisional 2027/28 reform pool. Promotion/relegation markers are model projections, not confirmed season results. The report and `season_transitions.json` record both seasons and the projection status.
- FuPa remains the preferred source for the active season. Its configured standing URLs do not select historical seasons, so historical runs use the season-specific Wikipedia tables instead; this prevents mixed-season pools after a season rollover.
- FuPa team levels are preserved as `II`/`III` suffixes, and tables with a different season in their team slugs are rejected before falling back to Wikipedia.
- Wikipedia/Wikidata coordinate requests use a contact URL in the User-Agent, paced requests, and retries for HTTP 429/503 that respect `Retry-After`, following the [Wikimedia rate-limit guidance](https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits).

### Phase 1
- `KOMPASS_MULTI_START_RUNS` (Default `500`)
- `KOMPASS_MULTI_START_KMEANS_N_INIT` (Default `5`)
- `KOMPASS_MULTI_START_CENTROID_ITERS` (Default `2000`)
- `KOMPASS_MULTI_START_MATRIX_ITERS` (Default `9000`)
- `KOMPASS_MULTI_START_COMPONENT_ITERS` (Default `7000`)
- `KOMPASS_MULTI_START_BASE_SEED` (Default `1000`)
- `KOMPASS_MULTI_START_SHAKE_SWAP_FRACTION` (Default `0.02`)
- `KOMPASS_MATRIX_ANNEAL_START_TEMP_KM` (Default `60.0`)
- `KOMPASS_MATRIX_ANNEAL_END_TEMP_KM` (Default `1.0`)
- `KOMPASS_MATRIX_MOVE_2_PROB` / `_3_PROB` / `_4_PROB` (Default `0.80` / `0.15` / `0.05`)
- `KOMPASS_MATRIX_STAGNATION_SHAKE_ITERS` (Default `2500`)

### Phase 2
- `KOMPASS_PHASE2_ELITE_COUNT` (Default `8`)
- `KOMPASS_PHASE2_ELITE_SELECTION_MODE` (Default `diverse`)
- `KOMPASS_PHASE2_RESTARTS_PER_ELITE` (Default `5`)
- `KOMPASS_PHASE2_BASE_SEED` (Default `100000`)
- `KOMPASS_PHASE2_MATRIX_ITERS` (Default `15000`)
- `KOMPASS_PHASE2_ANNEAL_START_TEMP_KM` (Default `120.0`)

### Phase 3 (LNS)
- `KOMPASS_LNS_ENABLED` (Default `1`, deaktivieren mit `0`)
- `KOMPASS_LNS_ITERATIONS` (Default `200`)
- `KOMPASS_LNS_DESTROY_FRACTION` (Default `0.35`)

### Phase 4 (CP-SAT, optional)
- `KOMPASS_CPSAT_ENABLED` (Default `1`, deaktivieren mit `0`; wird ohne installiertes `ortools` übersprungen)
- `KOMPASS_CPSAT_TIME_LIMIT` (Default `120`, in Sekunden)

### Sonstiges
- `KOMPASS_INITIAL_CSV_OVERRIDE` — Pfad zu manueller Initial-CSV

## Empfohlener Workflow
```powershell
# Standard (ca. 10-15 Min)
python kompass.py
python kompass_report.py

# Breite Suche (aggressiv)
$env:KOMPASS_MULTI_START_RUNS="10000"
$env:KOMPASS_PHASE2_ELITE_COUNT="16"
$env:KOMPASS_PHASE2_RESTARTS_PER_ELITE="12"
python kompass.py
python kompass_report.py
```

## GitHub Pages
Die Ausgabe wird aus `docs/` bereitgestellt (Repository-Settings: Branch `main`, Folder `/docs`).

`python kompass_report.py` synchronisiert automatisch `outputs/html/` nach `docs/` (inkl. `.nojekyll`).

Nach jedem Lauf die geänderten `docs/*.html` committen.

https://cmaidev.github.io/Regionalliga_Kompass/

### Besucherstatistik
Die öffentliche Startseite nutzt [GoatCounter](https://cmaidev.goatcounter.com/). Die Konto-Adresse steht in `kompass_report.py` unter `goatCounterSite` ohne abschließenden Schrägstrich. Ein leerer Wert deaktiviert die Statistik. Nach Änderungen den Report neu erzeugen und `docs/index.html` veröffentlichen.

Nur die öffentliche Startseite lädt das Skript. `/Regionalliga_Kompass/` und `/Regionalliga_Kompass/index.html` zählen als dieselbe Seite. Lokale Vorschauen, eingebettete Karten und Wechsel zwischen Ansichten lösen keine zusätzlichen Aufrufe aus. Die Auswertung steht im GoatCounter-Dashboard.
