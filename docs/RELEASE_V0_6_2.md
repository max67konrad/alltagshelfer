# Ideas AI v0.6.2 - Article-first news feed

## Ziel

Der Bereich "Aktuelles" soll konkrete einzelne Meldungen zeigen statt News-Startseiten oder Ressort-Uebersichten.

## Aenderungen

- Mehrere konkrete Suchvarianten pro News-Kategorie statt nur einer generischen Query.
- Heuristische Filter fuer Startseiten, Ressortseiten und allgemeine News-Uebersichten.
- Best-effort Abruf und Textextraktion aus einzelnen Artikelseiten.
- KI-Auswahl verwirft explizit Landingpages und Themenuebersichten.
- Jede Meldung bekommt 3-5 kompakte Stichpunkte.
- Jede Meldung bekommt eine ausfuehrliche, eigenstaendig formulierte Zusammenfassung.
- Der Feed bleibt kompakt; Details werden ueber "Beitrag aufklappen" eingeblendet.
- Die Originalquelle bleibt separat verlinkt.
- Fallbacks verwenden nur ausreichend inhaltsreiche Einzelquellen und keine leeren Uebersichten.

## Datenbank

Neue Felder in `news_items`:

- `bullet_points` JSON
- `detail_summary` TEXT

Alembic Head: `c8f41d2a7b65`
