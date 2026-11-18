# Alltagshelfer v0.17.0 – iCloud-Termine erstellen, bearbeiten und löschen

## Was ist neu?

- **Tages-Cockpit:** Die Startseite hebt den nächsten sinnvollen Schritt aus echten Terminen, Aufgaben und fälligen Erinnerungen hervor; Aufgaben lassen sich direkt starten oder erledigen und Erinnerungen um 15 Minuten verschieben. Freie Zeitfenster werden ohne KI-Kosten aus den heutigen Kalenderdaten berechnet. Bei fehlendem Kalenderabruf werden keine freien Slots behauptet.
- Ruhe statt Dashboard-Wirrwarr: Die bisherige Karte „Jetzt wichtig“ wird durch den handlungsorientierten Tagesstart ersetzt; die bekannten Kalender-/Aufgaben-/Erinnerungskarten bleiben darunter.
- Neue Termine direkt in einen ausgewählten iCloud-Kalender schreiben (oder bewusst nur lokal speichern).
- In „Verbundene Kalender → Details anzeigen“ einen schreibbaren iCloud-Kalender als Standard festlegen.
- Einzeltermine bearbeiten: Titel, Beginn, Ende, Ganztagsmodus, Ort und Beschreibung.
- Einzeltermine löschen, mit Sicherheitsabfrage. Bei iCloud-Ziel wird auch in iCloud gelöscht.
- Termine, die ursprünglich mit Apple Kalender erstellt wurden, dürfen jetzt bearbeitet werden, **wenn** sie eine normale, nicht wiederkehrende, nicht eingeladene und laut CalDAV beschreibbare VEVENT-Ressource sind.
- Schutz vor gleichzeitigen Änderungen: Vor einer Änderung wird die aktuelle iCloud-Ressource abgefragt und mit der zuletzt synchronisierten Kopie verglichen; bei Unterschied erhält der Benutzer einen Fehler und soll zuerst synchronisieren.
- Vor dem Schreiben/Entfernen wird die vollständige Remote-Ressource erneut geprüft: Serien, Einladungen und mehrteilige VEVENT-Ressourcen bleiben schreibgeschützt.
- Ganztägige Termine benutzen im Formular ein einschließendes Enddatum; CalDAV speichert wie standardisiert ein ausschließendes Enddatum.
- Verschobene iCloud-Einzeltermine behalten bei der Synchronisierung nach Möglichkeit ihre interne Event-ID.
- Keine neuen DB-Tabellen oder Migrationen.

## Grenzen und Sicherheit

- **Nicht unterstützt**: Serie oder einzelne wiederkehrende Vorkommnisse bearbeiten/löschen, Meetings mit Einladungen/Organisatoren ändern, Kalenderübertrag zwischen Konten, Teilnehmerverwaltung und Apple-Reminders.
- Exchange/Microsoft-365-Kalender, die lediglich auf einem iPhone angezeigt werden, sind **nicht** über den iCloud-CalDAV-Account erreichbar.
- Die tatsächlich verfügbare Schreibberechtigung entscheidet Apple/iCloud. Ein freigegebener Kalender kann trotz Anzeige als beschreibbar einzelne Änderungen ablehnen; Alltagshelfer zeigt einen Fehler.
- Bei einer fehlgeschlagenen Remote-Aktion wird die lokale Änderung nicht übernommen. Bei einem 409-Konflikt bitte über „Jetzt synchronisieren“ den aktuellen Stand laden.
- Das aktuell fixierte caldav==3.2.1 unterstützt keine durchgängig bedingte DELETE-Operation; vor dem Löschen wird der Remote-Stand daher geprüft, es bleibt aber eine kleine Race-Condition zwischen Prüfung und tatsächlichem Löschen. Vor den ersten Tests am besten einen **eigenen Testkalender in iCloud** verwenden, nicht einen produktiven Gruppenkalender.
- Alltagshelfer und der CalDAV-Sync-Worker greifen auf dieselbe Datenbank zu. Keine parallelen manuellen Bearbeitungen desselben Termins während des Tests.
- Niemals Apple-App-Passwort, INTERNAL_API_KEY oder .env nach GitHub übertragen.

## Installation auf deiner VM – nur nach grünem CI und Merge

    cd ~/alltagshelfer-github
    git pull --ff-only origin main

    # Sicherung von Code und DB wie bei v0.16.0 empfohlen.
    sudo rsync -a \
      --exclude='.git/' --exclude='.env' --exclude='.env.*' \
      --exclude='node_modules/' --exclude='dist/' --exclude='.venv/' \
      --exclude='backups/' --exclude='*.dump' --exclude='*.sqlite*' \
      ~/alltagshelfer-github/ /opt/ideas-ai/

    cd /opt/ideas-ai
    docker compose config --quiet
    docker compose build api calendar-sync frontend
    docker compose up -d --no-deps api calendar-sync frontend
    docker compose ps api calendar-sync frontend
    curl -fsS http://10.10.10.5:3000/api/health

Erwartet: API-Health-Version 0.17.0; Sidebar/Heute/Einstellungen ebenfalls v0.17.0. WICHTIG: Neben api auch calendar-sync neu bauen/starten, da der Sync-Worker importierte iCloud-Einzeltermine erst mit dieser Version als editierbar markiert. Kein docker compose down -v, keine Änderung an Docker-Volumes, Datenbank oder .env.

## Funktionstest

1. Startseite öffnen und Tages-Cockpit prüfen: stärkste Priorität, nächster Termin, optionale Fokuszeit; Testaufgabe über „Starten“ bearbeiten.
2. Im Apple-Kalender einen **eigenen Testkalender** anlegen. In Alltagshelfer „Jetzt synchronisieren“, dann unter „Details anzeigen“ den Kalender als Standard setzen.
2. Neuen Termin im Alltagshelfer erstellen, Ziel iCloud-Testkalender wählen. Prüfen, ob er auf dem iPhone erscheint.
3. Den Termin im Alltagshelfer ändern; im Apple Kalender kontrollieren.
4. Auf dem iPhone einen einfachen **nicht wiederkehrenden Termin** erstellen. „Jetzt synchronisieren“ und in Alltagshelfer bearbeiten. Auf dem iPhone Änderung kontrollieren.
5. Probeweise parallel auf iPhone ändern und in Alltagshelfer alte Kopie bearbeiten: Erwartet 409-Konflikt, keine Überschreibung.
6. Ganztägigen Termin über die Kalenderauswahl erstellen und beide Seiten kontrollieren.
7. Testtermin löschen. Löschung sollte auch in iCloud erscheinen.
8. Bestehende Serientermine und Termineinladungen zeigen weiterhin keine Bearbeiten-/Löschen-Schaltflächen (bei expandierter Serie notfalls serverseitiger Schutz mit 409).
9. Abschließend normale Termine, Heute-Ansicht und iCloud-Sync verifizieren.

Die automatisierten Tests benutzen einen Fake-CalDAV-Client ohne Apple-Zugangsdaten. Eine echte iCloud-Verbindung kann CI nicht simulieren. Sicherheitshalber zunächst nur im Testkalender prüfen.

## Fehleranalyse

    cd /opt/ideas-ai
    docker compose logs --tail=100 api calendar-sync
    docker compose ps

Ein 409 bei Bearbeitung bedeutet, dass sich der Remote-Stand geändert hat oder es sich um eine geschützte Serie/Einladung handelt. Nicht einfach wiederholt überschreiben.
