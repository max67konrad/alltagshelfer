# Alltagshelfer v0.24.0 – Sprachsteuerung (iPhone und Desktop)

## Was neu ist

**Schnellerfassung (+):** Sprachbutton öffnen, sprechen, Aufnahme bewusst beenden. Der Text wird über den bereits vorhandenen authentifizierten /api/audio/transcribe-Endpunkt mit Groq Whisper auf Deutsch transkribiert. Die vorhandene lokale Satzerkennung macht daraus eine *Vorschau* für Aufgabe, Erinnerung oder Notiz. Erst „Übernehmen“ und „Jetzt speichern“ legen etwas an – keine Hintergrundaktionen.

**KI-Chat:** Sprachbutton öffnet dasselbe Aufnahme-/Datei-Interface. Erkannter Text wird in das Chat-Eingabefeld geschrieben und muss wie jede andere Nachricht aktiv abgeschickt werden. Antworten können über „Vorlesen“ mit dem iPhone/Browser vorgelesen werden. „Stimme an“ aktiviert außerdem optional das automatische Vorlesen neuer Antworten; iOS kann dies je nach Audiofreigabe einschränken.

**Fallback:** Bereits aufgenommene M4A, MP3, WAV, OGG oder WebM-Dateien auswählen und transkribieren. Unter iOS kann weiterhin das Mikrofon der Systemtastatur zum Diktieren benutzt werden.

## Unbedingt beachten: HTTPS für Live-Mikrofon

Browser erlauben navigator.mediaDevices.getUserMedia in der Regel nur in sicheren Kontexten. Dein bisheriger lokaler Aufruf http://10.10.10.5:3000 über WireGuard zählt **nicht automatisch** dazu. Für native Web-Mikrofonaufnahmen der iPhone-PWA musst du Alltagshelfer künftig über eine vertrauenswürdig per HTTPS erreichbare Domain/Host bereitstellen (z.B. Nginx Proxy Manager mit gültigem Zertifikat, erreichbar ausschließlich im VPN). HTTPS ist eine technische Voraussetzung des Browsers, keine Einstellung, die das Frontend umgehen kann.

Bis dahin: Audio aus Dateien importieren oder die iPhone-Tastatur-Diktierfunktion direkt im Textfeld verwenden. Ein unsicheres/selbstsigniertes Zertifikat ohne Vertrauensstellung löst das Problem nicht zuverlässig.

## API & Datenschutz

- Aufnahme nur nach bewusstem Tippen; Stoppen, Abbrechen, maximal 90 Sekunden; bei Abbruch werden Mikrofontracks beendet und Transkriptionsrequests abgebrochen
- Audio nur temporär als Blob im RAM, nicht im lokalen PWA-/Service-Worker-Cache oder in der Datenbank gespeichert
- Nach Stoppen/Dateiauswahl wird das Audio über deine authentifizierte Backend-Route an die Groq Speech-to-Text API übertragen. **Persönliche Sprachinhalte verlassen damit deinen Server**; verwende den Dienst nur, wenn du damit einverstanden bist
- Erlaubte Endungen und begrenzte Upload-Größe (Browser 20 MB, Backend 25 MB); Server liest maximal 25 MB + 1 Byte in den RAM
- Backend ruft den bereits konfigurierten GROQ_API_KEY auf und erlaubt nur whisper-large-v3-turbo und whisper-large-v3. **Es gibt keinen automatischen Wechsel auf kostenpflichtige Modelle.** Verfügbare Freikontingente und eventuelle Rechnungsstellung hängen vom Tarif deines Groq-Projekts ab. Das Backend erkennt einen später geänderten kostenpflichtigen Groq-Tarif nicht selbst
- Sprachwiedergabe nutzt die Web Speech API des Browsers/OS; keine zusätzliche TTS-Cloud-API, kein Tracking und keine neue Datenbanktabelle
- Bei ausgeschöpftem kostenlosen Groq-Kontingent erscheint ein Fehler; du kannst weiter normal tippen

## Testplan nach Merge

1. Vor jedem Update eine reguläre Sicherung erstellen; für v0.24.0 ist **keine Alembic-Migration** erforderlich.
2. API + Frontend neu bauen und starten. Der Backend-Health-Endpunkt sollte v0.24.0 liefern.
3. iPhone über lokales HTTP: **+ → Audiodatei auswählen** testen; Live-Aufnahme soll stattdessen auf HTTPS hinweisen.
4. Nach Einrichtung von HTTPS: Mikrofon erlauben, 5 Sekunden sprechen („Erinner mich morgen um 18 Uhr ans Backup“), Aufnahme stoppen, Text prüfen, Vorschlag übernehmen, erst danach speichern.
5. Mikrofonaufnahme abbrechen: Kein Eintrag/Chatpost entsteht und das Mikrofon muss ausgehen.
6. KI-Chat: Aufnahme → Erkannten Text bearbeiten → Senden; „Vorlesen“ und den „Stimme an“-Schalter testen.
7. Datumsangaben: Unklare Uhrzeiten müssen weiterhin manuell bestätigt werden, insbesondere bei Erinnerungen.
8. iPhone-PWA: Tabwechsel, Scrollen während Momentum, Smart Header und Liquid Glass unverändert prüfen.
9. Desktop: Strg+K und Chat funktionieren weiterhin auch ohne Mikrofonberechtigung.
10. Kostenloses Kontingent: Bei 429/502 klare Fehlermeldung, keine kostenpflichtigen Ausweichmodelle.

## Deployment (nach CI und Review)

Beide geänderten Dienste aktualisieren:

\`\`\`bash
cd ~/alltagshelfer-github
git pull --ff-only origin main
sudo rsync -a --exclude='.git/' --exclude='.env' --exclude='.env.*' --exclude='node_modules/' --exclude='dist/' --exclude='.venv/' ~/alltagshelfer-github/ /opt/ideas-ai/
cd /opt/ideas-ai
docker compose build api frontend
docker compose up -d --no-deps api frontend
docker compose ps api frontend
curl -fsS http://10.10.10.5:3000/api/health
\`\`\`

Keine Datenbankmigration. Bei Problemen zuerst Logs mit \`docker compose logs --tail=120 api frontend\` prüfen.

## Nächste optionale Sprach-Ausbaustufe

Ein freihändiger, ununterbrochener Dialog (immer lauschendes Mikrofon, Interrupt/Bar­ge-in, Streaming-Audio) erfordert deutlich mehr Browser-/Datenschutz- und iOS-Tests. v0.24.0 ist bewusst **Push-to-talk mit Textkontrolle und Vorlesen**, damit die bestehende App stabil und nachvollziehbar bleibt.
