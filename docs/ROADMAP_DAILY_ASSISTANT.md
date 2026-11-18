# Alltagshelfer – vom Dashboard zum täglichen Assistenten

Stand: 18.11.2026. Dieses Dokument ist eine Produkt-Roadmap, keine Zusage,
dass alle beschriebenen Funktionen schon implementiert sind.

## Leitprinzip

Morgens einen klaren, handlungsfähigen Überblick statt einer dekorativen
Ansammlung von Daten. Informationen erst aus verlässlichen Quellen laden,
dann priorisieren und mit einer Aktion verknüpfen. Die App muss auch ohne KI
funktionieren; Groq oder andere Modellanbieter liefern Zusatznutzen.

## v0.17.0 – Tagesstart und iCloud-Schreibfunktion (dieser PR)

- iCloud-Einzeltermine erstellen, bearbeiten und löschen sowie Zielkalender wählen.
- Vor dem Schreiben einen Konflikt mit Änderungen auf Apple-Geräten prüfen.
- Serientermine/Einladungen vorerst vor ungewollten Änderungen schützen.
- Tagesstart mit konkreter Top-Priorität, fälligen Erinnerungen,
  Aufgabenaktionen, nächstem Termin und freien Zeitfenstern.
- Gleiches ruhiges Desktop-/iPhone-Layout, keine Datenmigration.

**Abnahme:** Morgen im Dashboard eine Aufgabe direkt starten und einen
einfachen iCloud-Testtermin auf beiden Geräten erfolgreich ändern.

## v0.18 – Proaktiver Morgenbrief

- Einstellbare Morgenzeit und Zeitzone; erster Zustellweg **Telegram**,
  da Telegram schon verbunden ist und kein HTTPS auf dem iPhone benötigt.
- Kurzbrief: heute anstehende Termine, überfällige/hochpriorisierte Aufgaben,
  zeitnahe Erinnerungen, relevante Homelab-Warnungen (nur ProxMenux).
- Nicht jede Minute neue KI-Antworten: Tagesdigest wird einmal berechnet,
  pro Nutzer/Tag idempotent versendet, mit manuellem 'Neu erstellen'.
- Klare Knöpfe/Links zu Aufgaben, Terminen und Erinnerungen.
- Volle Kontrolle: pausieren, Uhrzeit einstellen, bei Fehler nichts erfinden.
- Optional später iPhone-Web-Push, nach eigener HTTPS-Domain.

## v0.19 – Seriöse Nachrichten statt generierter Schlagzeilen

- Nachrichten ausschließlich aus realen externen Quellen mit Titel,
  Original-Link, Quelle und Veröffentlichungszeit.
- Empfehlung: bestehende RSS-Feeds seriöser Verlage/Redaktionen
  (z. B. Tagesschau, Deutschlandfunk, heise) über einen kleinen Feed-Aggregator
  oder die GNews API als austauschbaren Provider. Nutzungsbedingungen beachten.
- Nur echte Meldungen zeigen. KI darf eine knappe Zusammenfassung und
  persönliche Relevanz auf Basis des tatsächlich abgerufenen Textes erklären,
  niemals Nachrichten oder Quellen erfinden.
- Deduplizierung, Themenfilter, Zeithorizont (z. B. 24 h),
  'Wichtig für mich'-Gewichtung, klare Quellenlinks.
- Keine Wiederbelebung der alten Legacy-News-Generatoren.

## v0.20 – Wählbare KI-Provider und Evaluierung

- Aktuell: Groq via Python-SDK und AI_MODEL, standardmäßig
  openai/gpt-oss-120b. Das ist bereits leistungsfähig und kostengünstig;
  ein Wechsel muss anhand echter Nutzeraufgaben begründet werden.
- Separater Provider-Adapter für Groq, OpenAI und optional Anthropic.
- Routing nach Aufgabe: schnelle Extraktion/Aktionsplanung versus
  komplexe Tagesplanung oder Beratung, plus kontrollierte Fallbacks.
- Testfälle für Deutsch, Datumsverständnis, Kalenderaktionen, 
  Erinnerungen, falsche Fakten und Fehlerbehandlung.
- Kosten-/Latenzprotokoll pro Anbieter ohne Geheimnisse oder
  private Prompts in Logs.
- API-Schlüssel ausschließlich serverseitig, nie in Browser, GitHub
  oder Chat. Datenweitergabe je Anbieter transparent.

## Weitere direkt sinnvolle Integrationen

- **Microsoft 365 Kalender** über Graph OAuth, falls der Arbeits-Tenant das
  genehmigt. Apple Kalender auf dem iPhone zeigt Exchange-Termine an,
  über iCloud-CalDAV sind diese jedoch nicht automatisch verfügbar.
- **Notizen aus Telegram**, ohne nachträgliches Suchen: schnell erfassen,
  später in der Startseite als offene Aufgabe/Notiz wiederfinden.
- **ProxMenux-Warnungen** in die Tagespriorisierung aufnehmen
  (ausschließlich die ProxMenux-Antwort, keine separate Proxmox-API).
- **Wetter und Pendelzeit** nur bei explizit gewähltem Standort
  und mit externer Datenquelle, kein stiller Standortzugriff.

## Sicherheits- und Qualitätsmaßstab

- Schreiboperationen bevorzugt mit Vorschau und gezielter Freigabe,
  insbesondere für fremde Kalendereinträge, Serientermine und Einladungen.
- Serientermine vollständig editierbar machen **erst nach korrekter**
  Umsetzung der RFC-5545-Semantik für RRULE, RECURRENCE-ID,
  Ausnahmen, ETags und Konflikte. Keine Blind-PUTs auf iCloud.
- Jede Version: Backend-Tests, Frontend-Build, manuelle iPhone- und
  Desktop-Checks, Backup/Restore-Vorgaben und eigenständiger GitHub-PR.
