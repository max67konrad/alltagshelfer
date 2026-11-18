# Ideas AI v0.6.0 - Everyday Assistant / Aktuelles

v0.6 erweitert den Personal Assistant um einen eigenstaendigen Bereich fuer aktuelle Nachrichten und einen persoenlichen Daily Brief.

## Neu

- neuer Hauptbereich `Aktuelles`
- Themen: Deutschland, Welt, Technik & IT, KI sowie Wirtschaft & Business
- aktuelle Suche ueber das bereits interne SearXNG
- KI kuratiert nur aus den gefundenen Quellen und speichert die Quelle jeder Meldung
- Wichtigkeits- und persoenlicher Relevanz-Score pro Meldung
- eigener Filter `Fuer mich relevant`
- Personalisierung ueber Interessen sowie vorhandene Projekte, Ideen und Businesschancen
- News-Einstellungen fuer Themen, Interessen, Brief-Zeit und Umfang
- Daily Brief verbindet News mit Aufgaben, Ueberfaelligem, Erinnerungen, Projekten, Ideen-Inbox und Businesschancen
- Dashboard zeigt Aktuelles und letzten Daily Brief
- Telegram `/news` und `/brief`
- optionaler automatischer Telegram Daily Brief zur im Web konfigurierten Uhrzeit

## Datenmodell

Neue Tabellen:

- `news_preferences`
- `news_runs`
- `news_items`
- `daily_briefs`

Alembic Head: `b7e2c6a4d901`

## Aktualitaet und Quellen

SearXNG sucht zuerst mit einem kurzen Zeitfenster und erweitert bei zu wenig Treffern auf einen groesseren aktuellen Suchzeitraum. Die KI erhaelt nur die gefundenen Quellen und darf keine nicht belegten aktuellen Ereignisse erfinden. Falls eine Quelle keinen verifizierbaren Publikationszeitpunkt liefert, zeigt die App stattdessen den Abrufzeitpunkt an.

Der News-Bereich ist bewusst kein Ersatz fuer die Originalquelle. Jede Meldung enthaelt einen direkten Link zur Quelle.
