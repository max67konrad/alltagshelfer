# Ideas AI v0.5.0 - Business Assistant

v0.5 erweitert den Personal Assistant um einen eigenständigen Business-Bereich.

## Neu

- persönliches Business-Profil mit Budget, Zeit, Interessen, Zielen und Marktfokus
- KI-Ideenlabor für profilbasierte Businessideen
- Bewertung über zehn Dimensionen
- serverseitig berechneter Gesamtscore
- kritische Empfehlung: verfolgen, beobachten oder eher nicht
- Opportunity Radar mit aktueller SearXNG-Websuche
- gespeicherte Webquellen und Evidenzhinweise
- vertiefte Analysen für Skalierbarkeit, Umsetzung, Validierung und Konkurrenz
- Konkurrenz-Check mit frischer Webrecherche und gespeicherten Quellen
- Businesschance kann als normale Idee übernommen und danach wie gewohnt in ein Projekt umgewandelt werden
- Businesschancen fließen in Memory Beta ein
- Dashboard zeigt aktive Businesschancen
- Telegram: /business, /businessidea und /radar

## Wichtige Semantik der Scores

Bei Schwierigkeit, Umsetzungsaufwand, Startkapital und Wettbewerbsdruck ist 10 ein hoher bzw. ungünstiger Wert.
Bei Skalierbarkeit, Marktpotenzial, Monetarisierung, Automatisierbarkeit, Time-to-Revenue und persönlichem Fit ist 10 ein starker bzw. günstiger Wert.

Generierte Businessideen sind zunächst Hypothesen. Aktuelle Marktbehauptungen sollen erst über Radar oder Konkurrenz-Check mit Webquellen geprüft werden.

## Datenbank

Neue Tabellen:

- business_profiles
- business_radar_runs
- business_radar_sources
- business_opportunities
- business_ai_outputs
- business_ai_output_sources

Alembic Head: `a6d4e8f19c42`
