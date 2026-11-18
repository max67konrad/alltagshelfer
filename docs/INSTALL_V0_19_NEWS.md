# Alltagshelfer v0.19.0 – Echte Nachrichten statt KI-Schlagzeilen

## Funktionen

- Neuer **News**-Bereich auf iPhone und Desktop. Die alte KI-generierte News-Logik bleibt vollständig deaktiviert.
- Nachrichten aus **offiziellen RSS-/Atom-Feeds** von tagesschau, Deutschlandfunk und heise online / heise Security.
- Immer echte Quelle, Original-Link, Veröffentlichungszeit, kurze Verlagsbeschreibung (max. 220 Zeichen), ohne fremde Bilder oder vollständige Artikel.
- Themenfilter: Für dich, Alle Meldungen, IT, Sicherheit, KI, Deutschland, Welt, Wirtschaft.
- Sortierung nach Aktualität oder transparenter Relevanz (Interessenübereinstimmung und Artikelalter), Suche, Quellenauswahl, ungelesene Meldungen.
- Artikel markieren als gelesen oder merken. Die Merkliste bleibt auch erhalten, nachdem eine Schlagzeile aus dem aktuellen Feed verschwunden ist.
- Benutzerbezogene Einstellungen und Merkliste in zwei neuen PostgreSQL-Tabellen.
- Bis zu vier ausgewählte echte Meldungen auf der Heute-Seite, abschaltbar unter Einstellungen → Deine Startseite → Nachrichten.
- **Keine zusätzliche API, kein News-API-Key, keine neuen KI-Kosten.**

## Quellen, Rechte, Sicherheit

Das Produkt ist für privates, nicht-kommerzielles Selfhosting ausgelegt.

- tagesschau offizielle Feed-Übersicht: https://www.tagesschau.de/infoservices/rssfeeds
- Deutschlandfunk offizielle Feed-Übersicht: https://www.deutschlandfunk.de/rss-angebot-102.html
- heise offizielle RSS-Übersicht: https://www.heise.de/news-extern/news.html

tagesschau erlaubt die private, nicht-kommerzielle Nutzung ihrer Feeds. heise gestattet verlinkte Überschriften/Teaser, aber nicht die Übernahme der Feed-Bilder. Für öffentliche kommerzielle Plattformen sind die Verlagsbedingungen gesondert zu prüfen. Fehlende oder verzögerte Nachrichten sind möglich. Der Keyword-Filter ist keine redaktionelle Faktenprüfung.

Sicherheitsvorgaben: Nur fest programmierte HTTPS-URLs, keine Weiterleitungen, 800-KB-Downloadgrenze je Feed, keine Artikel-Volltextabfrage, Domain-Whitelist für Artikel-Links, 10-Minuten-Cache, limitierter manueller Reload. Keine benutzerspezifischen Informationen werden an die Redaktionen übertragen.

## Installation auf personal-assistant nach PR-Merge

Vorher Datenbank sichern:

    cd /opt/ideas-ai
    umask 077
    docker compose exec -T db sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$HOME/alltagshelfer-before-v019.sql"
    test -s "$HOME/alltagshelfer-before-v019.sql" && echo "Backup OK"

Nach erfolgreich abgeschlossenem Backup:

    cd ~/alltagshelfer-github
    git pull --ff-only origin main

    sudo rsync -a \
      --exclude='.git/' --exclude='.env' --exclude='.env.*' \
      --exclude='node_modules/' --exclude='dist/' --exclude='.venv/' \
      --exclude='backups/' --exclude='*.dump' --exclude='*.sqlite*' \
      ~/alltagshelfer-github/ /opt/ideas-ai/

    cd /opt/ideas-ai
    docker compose config --quiet
    docker compose build api frontend
    docker compose run --rm api alembic upgrade head
    docker compose up -d --no-deps api frontend
    docker compose ps api frontend
    curl -fsS http://10.10.10.5:3000/api/health

Erwartet: Version 0.19.0. Niemals Docker-Volumes löschen (kein down -v), keine Änderung an .env, iCloud oder Telegram-Keys. Die neue Alembic-Migration fügt nur zwei News-Tabellen hinzu; alte Daten bleiben erhalten.

## Funktionstest (Desktop und iPhone)

1. News öffnen (am iPhone sechster Menüpunkt unten).
2. Für dich zeigt Meldungen aus den ausgewählten offiziellen Quellen mit Quellenangabe, Original-Link und Datum.
3. Filter IT, Sicherheit, KI, Deutschland und Neueste zuerst testen.
4. Einen Artikel öffnen: Der Link muss zur Original-Redaktion führen.
5. Merken drücken, Gemerkte wählen und das Ergebnis auf dem iPhone mit demselben Alltagshelfer-Login prüfen.
6. Markiere Gelesen und aktiviere Nur ungelesene.
7. Quelleneinstellungen ändern. Sie müssen nach erneuter Anmeldung bestehen bleiben.
8. Auf Heute die Nachrichtenkarte kontrollieren; in Einstellungen das Ein-/Ausblenden testen.
9. Ausfälle einzelner Quellen werden angezeigt, andere Feeds bleiben nutzbar.
10. Danach Kalender, Aufgaben, Morgenbriefing über Telegram und ProxMenux prüfen.

Diagnose:

    cd /opt/ideas-ai
    docker compose logs --tail=100 api
    docker compose exec -T api alembic current

Aus Datenschutzgründen sollte eine API-Abfrage ohne Anmeldung zu /api/live-news mit HTTP 401 abgelehnt werden.

## Folgeversionen

Optional später: kurze KI-Einordnung ausschließlich mit echten Quellen, mit Original-Link und überprüfbaren Aussagen. Multi-Provider-Modellvergleich als gesondertes Release; keine automatische Groq-generierte News-Produktion in v0.19.
