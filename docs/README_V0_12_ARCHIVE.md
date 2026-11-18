# Ideas AI / Personal Assistant

Selbst gehosteter persoenlicher KI-Assistent fuer Ideen, Recherche, Projekte und konkrete Umsetzung.

## v0.6

Der aktuelle Stand bietet:

- Webinterface mit Login und serverseitigen Sessions
- schnelle Ideen-Inbox
- Status, Favoriten, Kategorien, Tags und Archiv
- normale und KI-gestuetzte Suche
- aehnliche Ideen
- mehrere gezielte KI-Modi
- einklappbare Web-Recherche mit SearXNG und gespeicherten Quellen
- Projekte mit Idee-zu-Projekt-Workflow
- Projektfortschritt aus erledigten Aufgaben
- Aufgaben mit Status, Prioritaet, Termin und optionalem Meilenstein
- Meilensteine mit Zieltermin
- persistenter KI-Projektchat mit Projektkontext
- Telegram-Bot mit Buttons, Voice-Capture, Projekten, Aufgaben, Business, News und Daily Brief
- manuellen Tagesrueckblick und personalisierten Daily Brief
- Aktuelles mit Deutschland, Welt, Technik, KI und Business inkl. Quellen
- Business Assistant mit Opportunity Radar und Bewertung
- PostgreSQL, Alembic, Docker Compose und Backups

## Architektur

- FastAPI Backend
- PostgreSQL 17
- React / TypeScript / Vite Frontend
- Telegram Bot
- Groq fuer KI und Audio-Transkription
- internes SearXNG fuer Web-Suche
- Docker Compose

## Betrieb

Produktiver Zugriff erfolgt ueber das Frontend. PostgreSQL, FastAPI und SearXNG sind nicht direkt im LAN veroeffentlicht.

Siehe `docs/OPERATIONS.md`, `docs/RELEASE_V0_3.md` und die Update-Dokumente unter `docs/`.


## Aktueller Stand: v0.5.0

Der Assistent umfasst jetzt Ideen, Projekte, zentrale Aufgaben, Notizen,
Erinnerungen, Projektentscheidungen, Recherche, Telegram und eine erste
gemeinsame Memory-Schicht. Details stehen in `docs/RELEASE_V0_4.md`.


## v0.5 Business Assistant

Der neue Bereich `/business` erzeugt und bewertet Businesschancen, bietet einen aktuellen Opportunity Radar mit Webquellen und kann interessante Chancen als normale Ideen in den bestehenden Workflow übernehmen.


## Aktueller Stand: v0.11.0

Der Assistent umfasst jetzt Ideen, Projekte, Kalender, Aufgaben, Notizen, Erinnerungen, Memory, Business Assistant, Aktuelles/Daily Brief sowie eine Dokument-Wissensbasis. Details stehen in den Release-Dokumenten unter `docs/`.


## v0.8 knowledge base

The assistant can store and index PDF, DOCX, TXT, Markdown, CSV, JSON and LOG documents. Documents can be linked to projects and are available to Memory.

## v0.8.1 project knowledge patch

- Project chat retrieves relevant chunks from project-linked documents instead of claiming it cannot access them.
- Project loading is resilient to temporary failures in optional sub-resources.
- Docker DNS proxying and safe GET retries reduce transient `NetworkError` failures after API recreates.
- Idea-to-project and project idea-link regressions from v0.8 are fixed.





## v0.8.5 Reliable Assistant Actions

- Explizite deutsche Aktionsbefehle im Projektchat werden zuerst deterministisch geparst, bevor ein LLM-Fallback verwendet wird.
- Follow-ups wie `trag es ein` koennen den vorherigen Task-/Termin-/Reminder-Kontext uebernehmen.
- Natuerliche Datumsangaben wie `morgen um 18 Uhr`, `naechsten Samstag von 14 bis 16 Uhr` und `21. August 2026` werden in Europe/Berlin aufgeloest.
- Telegram `/remind` akzeptiert neben dem alten Uhrzeitformat jetzt auch natuerliche Anweisungen.
- Neuer Telegram-Befehl `/do <Anweisung>` fuehrt additive Aktionen aus; `/project ID` aktiviert den Projektchat fuer normale Textnachrichten.
- Bei erkannten, aber unsicheren Aktionswuenschen faellt der Projektchat nicht mehr irrefuehrend auf `ich kann das nicht` zurueck.

## v0.8.4 Lifecycle Controls

- Einheitliche manuelle Lebenszyklen fuer Ideen, Projekte, Aufgaben und Erinnerungen.
- Projekte haben jetzt eine aktive und eine Archiv-Ansicht sowie explizite Archivieren/Wiederherstellen-Aktionen.
- Aufgaben koennen archiviert, wiederhergestellt, erledigt/wieder geoeffnet und endgueltig geloescht werden. Archivierte Aufgaben zaehlen nicht zum Projektfortschritt, Kalender oder Daily Brief.
- Erinnerungen koennen erledigt, wieder geoeffnet, archiviert, wiederhergestellt und endgueltig geloescht werden.
- Ideen behalten ihre bestehende getrennte Archivansicht und Loeschfunktion.

## v0.8.3 Assistant Actions

Der Projektchat kann ausdruecklich beauftragte additive Aktionen jetzt direkt ausfuehren: Aufgaben, Meilensteine, Notizen, Entscheidungen, Kalendereintraege, Erinnerungen, Ideen und Projekte. Aktionen werden protokolliert und gegen versehentliche Doppelanlage abgesichert.

## v0.8.2 Daily Brief patch

- Daily Brief is rendered from exact stored data instead of one long AI blob.
- Telegram/Web brief is grouped into short sections for calendar, overdue/due tasks, reminders, project focus, selected news, business and inbox.
- News in the brief are limited to concrete, sufficiently relevant article items; generic section/news pages are omitted.
- Generic German news-page titles are normalized before filtering (including umlauts), which improves article-first refresh quality.
- No database migration is required.


## v0.9.1 iCloud CalDAV Fix

- Apple/iCloud wird direkt ueber `DAVClient(url="https://caldav.icloud.com/")` verbunden.
- Kein Abhaengigkeitsrisiko mehr vom in manchen `caldav`-Wheels fehlenden benannten `icloud`-Profil.
- Verbindungsfehler liefern jetzt konkrete Hinweise fuer HTTP 401/403, Timeout, DNS und TLS.
- `caldav` ist fuer reproduzierbare Builds auf `3.2.1` gepinnt.

## v0.9.0 Connected Calendar

- Apple/iCloud Kalender per CalDAV verbinden.
- Externe Termine werden automatisch in den Assistant gespiegelt und stehen Tagesplanung, Memory und Daily Brief zur Verfuegung.
- Neue Assistant-Termine koennen direkt in einen ausgewaehlten iCloud-Kalender geschrieben werden.
- Ein separater `calendar-sync` Worker synchronisiert im Hintergrund.
- Zugangsdaten werden verschluesselt gespeichert; das App-spezifische Apple-Passwort wird nie an den Browser zurueckgegeben.

## v0.10.0 - Central Assistant

Neu in v0.10:
- zentraler persistenter Assistant-Chat unter `/assistant`
- kombiniert strukturierten Kalender-/Task-/Reminder-Kontext mit Memory
- optionale Projektfokussierung direkt im zentralen Chat
- direkte Aktionen: Reminder, Termine, Ideen, Projekte und projektbezogene Aufgaben/Notizen/Meilensteine/Entscheidungen
- Lifecycle-Aktionen fuer Aufgaben, Projekte, Ideen und Erinnerungen (erledigen, wieder oeffnen, archivieren, wiederherstellen)
- endgueltiges Loeschen nur nach expliziter Bestaetigung im Chat
- Quellen aus Memory sind im Chat aufklappbar und direkt verlinkt
- aktueller App-Status und gespeicherte News koennen in Antworten einbezogen werden
- Dashboard und Hauptnavigation verlinken den zentralen Assistant prominent

Alembic Head: `1c4f9a2b7d10`

## v0.10.1 - Natural lifecycle actions

Patch fuer den zentralen Assistant:

- Aufgaben koennen ueber ihren Namen statt nur ueber IDs verwaltet werden.
- Ein ausgewaehlter Projektkontext grenzt gleichnamige Aufgaben sicher ein.
- Befehle wie `Loesche die Aufgabe test`, `Markiere Vergaser testen als erledigt` und `Archiviere dieses Projekt` werden erkannt.
- Endgueltiges Loeschen bleibt bestaetigungspflichtig.
- Mehrdeutige gleichnamige Aufgaben werden absichtlich nicht automatisch ausgewaehlt.
- Die TypeScript-Importkorrekturen fuer `AssistantPage.tsx` aus v0.10.0 sind im Paket enthalten.


## v0.11.0 - Futuristic UI/UX Redesign

Die komplette Oberflaeche wurde visuell neu ausgerichtet. Das Redesign orientiert sich am gemeinsam erstellten v0.11-Mockup (`docs/v0.11-ui-reference.png`) und laesst die bestehende Funktionalitaet unveraendert.

Neu bzw. ueberarbeitet:

- neue futuristische Dark-UI mit Cyan/Violett-Neonakzenten, Glassmorphism und Ambient-Hintergrund
- animierte Navigation, Robot-Marke, Statusanzeigen und Mikrointeraktionen
- Central Assistant als visuelles Zentrum mit eigenem Insight-Rail fuer Tasks, Kalender, News, Business und Fokus
- komplett neues Dashboard/Command Center mit Assistant-Hero, Tagesmetriken und moderneren Karten
- modernes Login-Erlebnis
- globale Design-Tokens und einheitliche Panels, Formulare, Buttons, Cards, Tabs und Chats
- responsive Anpassungen fuer kleinere Displays als Vorbereitung fuer die spaetere PWA/iPhone-Stufe
- `prefers-reduced-motion` wird respektiert

Keine Datenbankmigration notwendig. Alembic-Head bleibt `1c4f9a2b7d10`.
