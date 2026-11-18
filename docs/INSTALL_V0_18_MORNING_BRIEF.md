# Alltagshelfer v0.18.0 – Automatisches Morgenbriefing

## Warum?

Alltagshelfer soll morgens ohne Nachfrage helfen. Ein neues Briefing zeigt
reale Termine, offene/überfällige persönliche Aufgaben, fällige Erinnerungen
und ggf. aktive ProxMenux-Hinweise. Es verwendet **keine generierte News**,
keine erfundenen Fakten und keine zusätzlichen Groq-API-Aufrufe.

## Funktionen

- In **Einstellungen → Automatisches Morgenbriefing** Uhrzeit und Zeitzone
  einstellen (Standard: 07:30 Europe/Berlin).
- Eigenen privaten Telegram-Chat durch **einmaligen 10-Minuten-Code** verbinden:
  In Alltagshelfer Code erstellen; im erlaubten Bot-Chat \`/link CODE\` senden;
  danach in der App „Verbindung prüfen“ und Versand aktivieren.
- Bot-Befehl **\`/morgen\`** liefert jederzeit manuell den aktuellen Überblick
  an den verbundenen Chat (auch bei ausgeschaltetem Automatikversand).
- Versand nur bei aktiver, bestätigter Verknüpfung; keine globale Ausstrahlung
  an alle \`TELEGRAM_ALLOWED_USER_IDS\`.
- Morgens stündlich? **Nein:** Bot prüft einmal pro Minute; das Backend lässt
  pro lokalem Kalendertag höchstens eine automatische Zustellung zu.
- Zeitzonen-sicher, auch Sommer-/Winterzeit; maximal 3 Stunden Catch-up bei
  kurzem Bot-Ausfall. Nach einem verpassten Tag kein nächtlicher Nachversand.
- Aus Sicherheitsgründen wird vor dem Telegram-Senden ein täglicher Claim
  reserviert. Schlägt das Senden fehl, wird am selben Tag **nicht automatisch
  wiederholt**, um versehentliche Doppelmeldungen nach verlorenen Telegram-ACKs
  zu vermeiden. In diesem Fall lässt sich \`/morgen\` manuell abrufen.
- Preview in der Weboberfläche; Last-send/Fehlerstatus, Telegram wieder trennen.
- Eigene Datenbanktabelle je Alltagshelfer-Benutzer; keine iCloud/Telegram
  API-Geheimnisse werden im Frontend gespeichert.

## Anforderungen

- Bestehender Telegram-Bot mit \`TELEGRAM_BOT_TOKEN\`,
  \`INTERNAL_API_KEY\`, \`TELEGRAM_ALLOWED_USER_IDS\`.
- \`TELEGRAM_ALLOWED_USER_IDS\` enthält die persönliche Telegram-ID des
  gewünschten Empfängers (weiterhin Sicherheits-Whitelist).
- Kein extra API-Key, kein zusätzlicher Service, kein iPhone-HTTPS nötig.
- Das Backend nutzt die bestehende Postgres-DB; **eine Alembic-Migration ist
  erforderlich**.

## Sicherer Update-Ablauf auf personal-assistant

**Vor jedem Release:** PR mergen, Backup der produktiven Datenbank erstellen,
Sicherungsdatei vor anderen Benutzern schützen. Beispielsweise:

    cd /opt/ideas-ai
    umask 077
    docker compose exec -T db sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$HOME/alltagshelfer-before-v018.sql"
    test -s "$HOME/alltagshelfer-before-v018.sql" && echo "Backup vorhanden"

**Dann erst installieren:**

    cd ~/alltagshelfer-github
    git pull --ff-only origin main

    sudo rsync -a \
      --exclude='.git/' --exclude='.env' --exclude='.env.*' \
      --exclude='node_modules/' --exclude='dist/' --exclude='.venv/' \
      --exclude='backups/' --exclude='*.dump' --exclude='*.sqlite*' \
      ~/alltagshelfer-github/ /opt/ideas-ai/

    cd /opt/ideas-ai
    docker compose config --quiet
    docker compose build api frontend telegram-bot
    docker compose run --rm api alembic upgrade head
    docker compose up -d --no-deps api frontend telegram-bot
    docker compose ps api frontend telegram-bot
    curl -fsS http://10.10.10.5:3000/api/health

Erwartet: \`"version":"0.18.0"\`. Wenn die Migration scheitert, **nicht**
blind weiter installieren; die Fehlermeldung prüfen und Datenbank-Backup
vorhalten. **Nie** \`docker compose down -v\` benutzen. Das bestehende
Compose-Projekt bleibt \`ideas-ai\`; vorhandene iCloud-Daten, Kalender,
Task-Historie, Groq-Anbindung und ProxMenux bleiben unangetastet.

## Einrichtung und Test

1. Auf iPhone/Web Alltagshelfer öffnen → **Einstellungen** →
   **Automatisches Morgenbriefing**.
2. „Verbindungscode erzeugen“ drücken. In Telegram einen **privaten**
   Chat mit dem vorhandenen Alltagshelfer-Bot öffnen. \`/link CODE\` senden.
   Der Code ist 10 Minuten gültig, danach neuen Code erzeugen.
3. Zurück zu Alltagshelfer → „Verbindung prüfen“. Danach sollte
   „Verbunden“ stehen.
4. „Vorschau für heute anzeigen“ kontrollieren; Termine, Tasks und
   Erinnerungen müssen mit den echten Daten übereinstimmen.
5. Morgenuhrzeit festlegen, „Uhrzeit speichern“, dann
   „Morgenbriefing aktivieren“.
6. In Telegram \`/morgen\` testen. Das ist **manuell** und verbraucht
   den täglichen automatischen Versand nicht.
7. Am nächsten Tag zum eingestellten Zeitpunkt erhält der gekoppelte
   Telegram-Chat genau ein automatisches Briefing.
8. Testweise Deaktivierung / Entkoppelung prüfen, danach wieder aktivieren.

Die erste automatische Zustellung kann maximal eine Minute nach der
eingestellten Uhrzeit erfolgen, abhängig vom JobQueue-Intervall.
\`/morgen\` funktioniert ohne Warten.

### Fehlerprüfung

    cd /opt/ideas-ai
    docker compose logs --tail=100 api telegram-bot
    docker compose exec -T api alembic current

Fehlermeldungen in den Settings prüfen. Kein Token, App-Passwort,
Connection-String, Postgres-Backup oder Telegram-Linkcode in GitHub-Issues
oder Screenshots veröffentlichen.

## Ausblick und Grenze

- Die derzeitigen persönlichen Aufgaben nutzen die bestehende globale
  Inbox-Tabelle. Für ein echtes Mehrbenutzersystem wird in einem separaten
  Release eine strenge per-user Zuordnung der Aufgaben/Erinnerungen benötigt.
  **Sicherheitsgrenze:** Sobald mehr als ein aktiver Alltagshelfer-Benutzer
  vorhanden ist, verhindert das Backend die Telegram-Zustellung; dies schützt
  globale Inbox- und Erinnerungsdaten vor Weitergabe an andere Accounts.
  Erst nach sauberer Benutzerzuordnung kann der Versand für mehrere User
  freigegeben werden.
- Bei Bot-Ausfällen sind automatische Zustellungen bewusst at-most-once;
  manuelle \`/morgen\`-Abfrage bleibt verfügbar.
- iPhone-Push ohne HTTPS bleibt technisch limitiert; Telegram arbeitet
  bereits über den vorhandenen Bot, auch hinter WireGuard.
- Seriöser News-Feed über externe Redaktionen und Evaluierung mehrerer
  KI-Anbieter kommen als eigene Features, nicht als ungetestete Generatoren.
