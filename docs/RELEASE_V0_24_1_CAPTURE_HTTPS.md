# v0.24.1 – iPhone-Spracherfassung: Scrollen und HTTPS

## Fehlerbild und Fix

Nach dem Import einer längeren Audiodatei ist der Text korrekt erkannt, aber die Schnellerfassung kann nicht weiter nach unten gescrollt werden. Dadurch ist „Jetzt speichern“ nicht erreichbar.

Grund: Die iPhone-PWA sperrt seit v0.22.4 das Dokument-Scrolling. Die Schnellerfassung wird bislang innerhalb der fest positionierten, mit Overflow-Clip versehenen App-Shell gerendert. Das höhere Audio-Interface verbraucht zusätzlich Platz. Auf Safari kann der Dialog dann unter der sichtbaren Viewport-Kante feststecken.

**Fix:**
- Die Schnellerfassung wird via React Portal in document.body außerhalb der gesperrten Shell gerendert
- Der Dialog hat einen einzigen dedizierten Scrollbereich für Modus, Mikrofon, Text, Zeit und Details
- Abbrechen / Jetzt speichern sind im Formular enthalten und immer am unteren Fensterrand sichtbar, inklusive iPhone-Home-Indicator-Safe-Area
- Auf HTTPS ist der Dateiimport nur eine aufklappbare Alternative; bei HTTP bleibt er als Fallback direkt sichtbar
- Die Mikrofon-Datenschutzinfo wurde gekürzt, wichtige Hinweise bleiben
- Keine Backend-Änderung, keine Migration; bestehende Aufnahme/Transkription bleibt unverändert

## Kostenloses HTTPS ohne Router-Portfreigabe (bestehendes WireGuard behalten)

Mit der bestehenden Nginx-Proxy-Manager-LXC, DuckDNS und Let's Encrypt DNS-01 sind 0 € Zusatzkosten möglich.

1. Auf https://www.duckdns.org/ anmelden, freie Subdomain \`dein-name.duckdns.org\` anlegen. DuckDNS-Token NICHT ins Repository oder in einen Chat kopieren.
2. Nginx Proxy Manager → SSL Certificates → Add SSL Certificate → Let's Encrypt. Domain: exakt \`dein-name.duckdns.org\`. „Use a DNS Challenge“ aktivieren, Anbieter **DuckDNS**. Credentials File Content: \`dns_duckdns_token = DEIN_TOKEN\` (nur im NPM-Feld). Zertifikat erstellen. DNS-01 benötigt keine eingehende WAN-Portfreigabe.
3. Vom NPM-Host prüfen, ob \`http://10.10.10.5:3000\` erreichbar ist. Im NPM **Proxy Hosts → Add**: Domain \`dein-name.duckdns.org\`, Scheme **http**, Forward Hostname/IP \`10.10.10.5\`, Forward Port \`3000\`. SSL: eben erstelltes Zertifikat, Force SSL.
4. Der Hostname muss auf Geräten im Heimnetz und auf WireGuard-Clients zur **internen NPM-IP** aufgelöst werden. Im tatsächlich verwendeten Resolver (z. B. AdGuard Home / dnsmasq) einen lokalen DNS-Rewrite setzen: \`dein-name.duckdns.org → NPM_INTERNE_IP\`. WireGuard-DNS muss diesen Resolver nutzen. Ein öffentliches A-Record auf die Heimanschluss-IP genügt bei absichtlich fehlender Portfreigabe NICHT. Die internen IP-Adressen der NPM-LXC und des VPN-Resolvers sind hier nicht bekannt und dürfen nicht geraten werden.
5. Auf dem API-Server in \`/opt/ideas-ai/.env\`: \`PUBLIC_ORIGIN=https://dein-name.duckdns.org\`. Hintergrund: Das bestehende zweistufige Frontend-Nginx setzt X-Forwarded-Proto intern auf http. Die erlaubte öffentliche Origin muss daher ausdrücklich bekannt sein, sonst kann Browser-POST mit HTTP 403 scheitern. Danach \`docker compose up -d --no-deps --force-recreate api\`. Wenn HTTPS durchgehend funktioniert, \`AUTH_COOKIE_SECURE=true\` ergänzen und API erneut neu erstellen (das alte HTTP-Login funktioniert danach erwartungsgemäß nicht mehr).
6. iPhone mit aktivem WireGuard: \`https://dein-name.duckdns.org\` in Safari öffnen, Zertifikat prüfen und Mikrofonzugriff erlauben. PWA über die neue HTTPS-Adresse zum Home-Bildschirm hinzufügen und altes HTTP-Icon danach entfernen. Login-Daten werden nicht zwischen unterschiedlichen Origins übertragen; erneut anmelden.

**Sicherheit:** Keine 80/443-Portweiterleitung, NPM bleibt nur aus intern/VPN erreichbar. Nicht versehentlich NPM-Verwaltung oder Postgres veröffentlichen. Dieses Setup ermöglicht HTTPS, ersetzt aber NICHT das VPN. Für öffentlichen Zugriff ohne VPN ist ein zusätzlicher gesicherter Tunnel erforderlich.

**Kosten:** DuckDNS und Let's Encrypt kostenlos, vorhandenes NPM wiederverwendet. Ein Token sollte als Geheimnis behandelt und sicher aufbewahrt werden.

## Nach dem Merge testen

1. Auf + tippen, Erinnerung wählen, Datei importieren, Text/Termin kontrollieren
2. Scrollen bis zum Ende und ganz zurück, dabei sollten Abbrechen und Speichern durchgehend sichtbar sein
3. Speichern: Erinnerung muss genau einmal angelegt werden
4. Dialog schließen, erneut öffnen und prüfen, dass keine alte Eingabe übernommen wird
5. Ohne Datei normalen Task/Notiz erfassen
6. iPhone Dock/Smart Header und KI-Chat weiterhin testen
7. Über HTTPS: Mikrofon antippen, 3–5 Sekunden sprechen, stoppen, Text übernehmen, speichern
8. Der Browser muss ein gültiges Zertifikat ohne Warnung anzeigen

Keine Software- oder Provider-Kosten hinzugefügt. iPhone-Scrollverhalten vor Merge nicht hardwareseitig getestet.
