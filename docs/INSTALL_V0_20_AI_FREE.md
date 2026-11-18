# Alltagshelfer v0.20.0 – Kostenloses KI-Upgrade

## Leitlinie: nur kostenlose KI-Modelle

**Keine kostenpflichtigen OpenAI-, Claude- oder sonstigen Modelle.**
Kein automatischer Fallback auf kostenpflichtige Dienste. Das Backend
akzeptiert ausschließlich vier festgelegte kostenlose Modelle:

| Auswahl in Alltagshelfer | Modell-ID beim Provider | Zugang |
| --- | --- | --- |
| Groq GPT-OSS 120B | `openai/gpt-oss-120b` | Bestehender Groq **Free**-Account |
| Groq Qwen 3.8 27B | `qwen/qwen3.8-27b` | Derselbe Groq **Free**-Account |
| Google Gemini 3.1 Flash-Lite | `gemini-3.1-flash-lite` | Google AI Studio **Free Tier** |
| OpenRouter Free | `openrouter/free` | OpenRouter **Free**, nur kostenlose Modellroute |

Quellen (bei Modellwechsel/Preisanpassungen vor Einsatz erneut prüfen):

- https://console.groq.com/docs/rate-limits
- https://console.groq.com/docs/billing-faqs
- https://ai.google.dev/gemini-api/docs/pricing
- https://ai.google.dev/gemini-api/docs/billing
- https://openrouter.ai/openrouter/free
- https://openrouter.ai/pricing

**Wichtig:** Groq und Gemini unterscheiden zwischen kostenloser und
kostenpflichtiger Konto-/Projektstufe. Ein bestimmter Modellname garantiert
NICHT, dass ein später auf Bezahlung umgestelltes Konto keine Kosten verursacht.
Die App kann den Abrechnungsstatus nicht zuverlässig feststellen. Deshalb
nur API-Schlüssel aus tatsächlich kostenlosen Konten verwenden, beim Anbieter
keine Zahlungsmethode für Upgrades hinterlegen und Abrechnung regelmäßig
prüfen. Für Google wird jeder Request zusätzlich gesperrt, bis du die
Free-Tier-Eigenschaft selbst bestätigt hast.

**Datenschutz:** In Googles kostenlosem Tarif können API-Eingaben für die
Verbesserung der Produkte verwendet werden. Bei OpenRouter Free können
verschiedene Modellanbieter deine Daten verarbeiten. Solche Anbieter nicht
mit privaten Kunden-/Arbeitgeberdaten oder sensiblen Kalenderdaten testen,
ohne deren Datenschutzregeln zu prüfen. Standardmäßig bleibt Groq gewählt.
Beim Anbieterwechsel warnt die Weboberfläche, bevor Kontext versendet wird.

## Was die Version tatsächlich kann

- KI-Chat hat einen dezenten Modellauswahlschalter.
- Unter **Einstellungen → Modelle & Qualitätsvergleich** werden alle
  kostenlosen Optionen mit Zugangsvoraussetzungen aufgelistet.
- Zwei eingerichtete Modelle mit **demselben, manuell eingegebenen
  Testprompt** vergleichen. Es wird kein privater Chatverlauf an das
  Vergleichsmodell geschickt. Höchstens fünf Vergleiche pro 24 Stunden.
- Anzeige von Antworten, Dauer und ggf. Input-/Output-Tokenzahlen.
- Nutzungsstatistik für die letzten 30 Tage: Anfrageanzahl, Fehler,
  Tokenzahlen und Laufzeiten. Keine Prompttexte, Antworten oder API-Keys in
  der neuen Metriktabelle.
- Modellpräferenz ist pro Benutzer gespeichert.
- Bestehendes Groq im KI-Chat bleibt ohne neue Keys und ohne Einstellung
  weiterhin funktionstüchtig.
- Kalender, Aufgaben, Erinnerungen, das Telegram-Morgenbriefing, News und
  ProxMenux werden nicht durch neue Anbieter automatisch geändert.
- Kein neues kostenpflichtiges API-Konto, keine automatische Anbieterrotation,
  keine kostenpflichtigen Tools. Die OpenRouter-Free-Router-Option kann
  intern wechselnde **kostenlose** Modelle auswählen.

## API-Schlüssel (optional)

Die aktuelle `/opt/ideas-ai/.env` ist die einzige Datei, in die neue
Schlüssel eingetragen werden sollten. **Nicht** im Browser, Chat oder GitHub.

- Schon vorhandenes `GROQ_API_KEY` behalten. Groq-Konto auf **Free**
  belassen, nicht auf Developer (Pay-as-you-go) upgraden.
- Optional Google: `GEMINI_API_KEY=...` aus einem **Google AI Studio-Projekt
  ohne aktivierte Abrechnung**, zusätzlich
  `GEMINI_FREE_TIER_CONFIRMED=true` erst nach eigener Kontrolle.
  Die App lehnt Google sonst ab.
- Optional OpenRouter: `OPENROUTER_API_KEY=...` aus einem Free-Account
  (keine Käufe, keine Pflicht zum Hinterlegen einer Karte).
  Die App verwendet ausschließlich `openrouter/free`.

Die Tokens/Schlüssel sind im Browser niemals sichtbar. Danach den
API-Container **neu erstellen** (nur `restart` übernimmt die frisch
geänderte Compose-`env_file` oft nicht).

Kein Schlüssel für Google oder OpenRouter nötig, wenn du nur die zwei
Groq-Modelle vergleichen möchtest.

## Installation nach grünem CI und Merge

**Datenbank-Sicherung** vor der neuen Alembic-Migration:

    cd /opt/ideas-ai
    umask 077
    docker compose exec -T db sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$HOME/alltagshelfer-before-v020.sql"
    test -s "$HOME/alltagshelfer-before-v020.sql" && echo "Backup vorhanden"

Quellen synchronisieren, Services neu bauen und Migration durchführen:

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

Erwartet: `"version":"0.20.0"`. Niemals `docker compose down -v`.
Die neuen Tabellen sind nur
`ai_user_settings` (pro-Benutzer-Modellauswahl) und
`ai_request_metrics` (Anfrage-Metadaten). Alles andere bleibt vorhanden.

Falls du neue Keys nachträglich in `.env` einträgst:

    cd /opt/ideas-ai
    docker compose up -d --no-deps --force-recreate api

## Funktionstest – ohne irgendeinen Kauf

1. **Einstellungen → KI-Modelle**: Groq GPT-OSS 120B und Groq Qwen 3.8
   müssen mit dem bestehenden `GROQ_API_KEY` als „Bereit“ angezeigt werden.
2. Über den Chat oben das Modell auf Groq Qwen 3.8 ändern,
   einen normalen Testprompt absenden, dann zurück zu GPT-OSS 120B.
3. Im KI-Labor Groq 120B gegen Groq Qwen 3.8 vergleichen:
   zwei echte Antworten, Laufzeiten und die Tokenzahlen (falls vorhanden).
4. **Keine** weiteren API-Schlüssel nötig. Wenn du kostenloses Gemini oder
   OpenRouter möchtest, deren Free-Projekte/Keys wie oben ergänzen.
5. Nur mit einem echten Google-Free-Tier-Key + Bestätigung darf
   Gemini auswählbar sein. Kein aktives Billing im Google-Projekt.
6. **Vergleichslimit:** Nach höchstens fünf Vergleichen in 24 Stunden
   stoppt die App automatisch.
7. Unveränderte Funktionen verifizieren: Kalender (iCloud), News,
   Aufgaben/Erinnerungen, Telegram-`/morgen`, Homelab über ProxMenux.

Fehlerdiagnose:

    cd /opt/ideas-ai
    docker compose logs --tail=100 api
    docker compose exec -T api alembic current

Ohne Google- oder OpenRouter-Key werden die Modelle korrekt als
„nicht eingerichtet“ angezeigt. Bereits verwendete Groq-Modelle
funktionieren trotzdem.

## Nach dem KI-Upgrade – Projektplanung

Danach bewusst zunächst keine unkoordinierten neuen Releases. Stattdessen:

1. Was wird morgens tatsächlich genutzt, was stört?
2. Verbessern der Entscheidungs-/Aktionsqualität mit echten Tests
   (Kalender, Erinnerungen, Homelab).
3. Zugriff ohne manuelles VPN via eigener HTTPS-Domain und gute Push-Nachrichten.
4. Outlook-/Microsoft-365-Kalender nur bei freigegebenem Tenant/OAuth.
5. iCloud-Serientermine und Erinnerungslogik inklusive Konfliktschutz.
6. Mehrbenutzersystem erst nach sauberer Trennung privater Daten.

Auf Basis deines v0.20-Nutzungstests priorisieren wir eine konkrete Roadmap
anstatt bloß zusätzliche Menüpunkte zu bauen.
