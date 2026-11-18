# v0.21.0 – Schnellerfassung in natürlicher Sprache

Die Schnellerfassung kann kurze deutsche Sätze zu Aufgaben, Erinnerungen oder Notizen lokal interpretieren. Der Vorschlag wird sichtbar zur Übernahme angeboten; es wird nichts ohne Bestätigung angelegt. Der bisherige Formularmodus funktioniert weiter.

- Unterstützte Beispiele: „Erinnere mich morgen um 17 Uhr ans Backup“, „In 15 Minuten ans Meeting erinnern“, „Bis Freitag das Berichtsheft fertig machen“, „Idee: Backupstatus anzeigen“.
- Ohne explizite Uhrzeit wird keine Uhrzeit erfunden. Eine Erinnerung muss dann vor dem Speichern manuell terminiert werden.
- Vergangene Uhrzeiten ohne konkretes Datum werden für morgen vorgeschlagen und explizit gekennzeichnet.
- Keine API-Kosten, kein Prompt an externe KI, keine Datenbankmigration.

## Deployment

Nach bestandenem CI und Merge dieselbe sichere Deployment-Pipeline wie für v0.20 verwenden. Vor Änderungen an der App eine Datenbanksicherung erstellen. Testen: iPhone-PWA, Formularmodus, die neuen Formulierungsvorschläge, Datumseingabe und Abbruch ohne Speichern.

## Hinweis

Die Regelerkennung deckt bewusst nur typische Fälle ab. Komplexe Formulierungen bleiben manuell editierbar; die Vorschau ist keine verbindliche Kalenderplanung.
