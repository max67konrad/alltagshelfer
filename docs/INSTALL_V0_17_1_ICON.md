# Alltagshelfer v0.17.1 – AH-App-Icon auf iPhone und PWA

Dieses Patch-Release ersetzt das generische A-/alte Stern-Icon durch das neue
AH-Design mit Kalender, Haken und Assistenten-Symbol.

## Technische Änderung

- Die im Gespräch entworfene Grafik liegt als komprimierte RGB-Quelle in
  frontend/scripts/ah-icon-source.b64 im Repository.
- Der normale Frontend-Build erzeugt daraus ohne Zusatzpakete PNGs in 180 px
  (iPhone), 192 px und 512 px (PWA/Android); auch die älteren Dateinamen werden
  für Rückwärtskompatibilität erzeugt.
- frontend/index.html verlinkt das iPhone-Touch-Icon ausdrücklich mit
  rel="apple-touch-icon" und sizes="180x180". Die Dateinamen sind neu, damit
  Safari und iOS nicht das alte Icon aus dem Cache verwenden.
- PWA-Manifest, Web-Push-Bild, Safari-Favicon, Startseitenheader und
  Anmeldeseite benutzen dasselbe neue Design.
- Der PWA-Service-Worker verwendet eine neue Cache-Version.
- App- und Backend-Version 0.17.1. Es gibt keine Datenbankänderungen.

## Auf der VM nach Pull-Request-Merge installieren

    cd ~/alltagshelfer-github
    git pull --ff-only origin main

    # Bestehende Zugangsdaten, Daten und Volumes bleiben unverändert.
    sudo rsync -a \
      --exclude='.git/' --exclude='.env' --exclude='.env.*' \
      --exclude='node_modules/' --exclude='dist/' --exclude='.venv/' \
      --exclude='backups/' --exclude='*.dump' --exclude='*.sqlite*' \
      ~/alltagshelfer-github/ /opt/ideas-ai/

    cd /opt/ideas-ai
    docker compose config --quiet
    docker compose build api frontend
    docker compose up -d --no-deps api frontend
    docker compose ps api frontend
    curl -fsS http://10.10.10.5:3000/api/health

Erwartet: version 0.17.1.

Im Browser prüfen:

    http://10.10.10.5:3000/icons/alltagshelfer-ah-180.png
    http://10.10.10.5:3000/icons/alltagshelfer-ah-192.png
    http://10.10.10.5:3000/manifest.webmanifest?v=0.17.1

Die ersten beiden URLs müssen das neue AH-Logo als PNG zeigen.

## So wird das neue Symbol auf dem iPhone sichtbar

iOS hält das Icon eines bereits zum Home-Bildschirm hinzugefügten
Web-App-Shortcuts oft getrennt vom Browser-Cache fest. Deshalb:

1. Auf dem Home-Bildschirm das **alte Alltagshelfer-Icon entfernen**.
   Wenn du die Web-App als Home-Screen-App installiert hast, entfernt das
   möglicherweise lokale Geräteeinstellungen/Sessions; deine serverseitigen
   Daten (Kalender, Aufgaben etc.) bleiben unverändert.
2. In **Safari** die aktualisierte Alltagshelfer-Adresse öffnen,
   z. B. http://10.10.10.5:3000 über WireGuard.
3. Optional zuerst die oben genannte Icon-PNG-Adresse in Safari prüfen.
4. In Safari auf Teilen → **Zum Home-Bildschirm** tippen und hinzufügen.
5. Das Icon sollte jetzt das violettblaue AH-Kalendersymbol anzeigen.
   Falls nicht, Safari-Tab neu laden und erneut zum Home-Bildschirm hinzufügen.

Kein neues iCloud-Passwort und keine Neuinstallation der Docker-Datenbank nötig.

## Qualität

Das Frontend wird von CI mit npm ci / npm run build geprüft; die
Bildgenerierung läuft im selben Prozess. Zusätzlich werden die PNG-Größen,
die verlinkten neuen Icons und die App-Version geprüft.
