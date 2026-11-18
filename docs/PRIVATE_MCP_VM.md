# Privater Alltagshelfer-VM-Zugriff per MCP (Read-only)

**Status:** Prototyp für sichere Diagnostik; kein SSH-Ersatz, keine Deployment-Rechte und keine automatische Installation. Zuerst PR und Testlauf prüfen.

## Prinzip

- ChatGPT bzw. ein anderer berechtigter OpenAI-Client fragt einen privaten MCP-Server über **Secure MCP Tunnel** ab.
- Der Tunnel-Client startet auf der VM eine lokale **stdio**-Instanz des Python-MCP-Servers.
- Der Tunnel-Client initiiert nur ausgehende HTTPS-Verbindungen zu OpenAI. **Keine Router-Portweiterleitung, kein öffentliches SSH, kein öffentlicher Proxmox-Port.**
- Nur drei zugelassene Diagnosewerkzeuge: Containerstatus ausgewählter Alltagshelfer-Dienste, Host-Festplatte/RAM und Quellcode-Versionsnummer.
- Es gibt **keine** Werkzeuge für beliebige Shellbefehle, Logs, .env, Docker-Exec, Neustarts, Updates oder Dateizugriff.

> Achtung: Docker-Berechtigungen auf dem Host sind sicherheitskritisch. Ein Benutzer mit Docker-Socket-Zugriff kann normalerweise Root-ähnliche Aktionen ausführen, auch wenn die derzeit freigegebenen MCP-Tools nur read-only sind. Deshalb nur geprüften MCP-Code installieren, den Tunnel auf berechtigte Accounts beschränken und Tool-Änderungen ausschließlich per PR übernehmen. Bei hohem Schutzbedarf Docker-Status über einen vorgelagerten, beschränkten Status-Exporter beziehen.

## Voraussetzungen

- ChatGPT-Workspace erlaubt **Add custom MCP server** und die gewünschte Nutzung. Ein Workspace-Admin muss ggf. freischalten.
- OpenAI-Platform-Organisation ist mit dem ChatGPT-Workspace verbunden und erlaubt **Tunnels Read + Use** sowie für die Erstellung **Tunnels Read + Manage**.
- Tunnel-ID und ein separater *Runtime API key* (kein Admin-Key für den laufenden Client).
- Der Tunnel-Client läuft auf der VM und hat ausgehendes HTTPS zu OpenAI.

Offizielle Anleitungen:
- https://developers.openai.com/api/docs/guides/secure-mcp-tunnels
- https://github.com/openai/tunnel-client/blob/master/docs/onboarding.md
- https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt

## 1. Python-MCP-Server separat installieren

**Erst nach Merge der getesteten Änderungen** auf der VM:

    cd "$HOME/alltagshelfer-github"
    git pull --ff-only origin main
    cd tools/homelab-mcp
    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python -m unittest discover -s tests -v

Kein Kopieren nach /opt/ideas-ai und kein Neustart der produktiven Docker-Dienste erforderlich. Die neue .venv wird durch die bestehende .gitignore ignoriert.

## 2. Tunnel-ID und Runtime-Key ausschließlich im OpenAI-Konto anlegen

1. https://platform.openai.com/settings/organization/tunnels öffnen, neuen Tunnel erstellen und passende Workspace-Zuordnung prüfen.
2. Unter https://platform.openai.com/settings/organization/api-keys einen **Runtime API key** mit Tunnels Read + Use erzeugen.
3. Den aktuellen **tunnel-client** von der offiziellen Tunnel-Verwaltung herunterladen.
4. Niemals API-Keys in GitHub, Chats oder Screenshots veröffentlichen; besonders keine .env mit Tokens hochladen.

## 3. Lokalen MCP-Server über Tunnel starten

Die CLI-Dokumentation zeigt folgenden Profilansatz (Tunnel-ID durch eigenen Wert ersetzen):

    tunnel-client help quickstart
    tunnel-client init --sample sample_mcp_stdio_local --profile alltagshelfer-vm --tunnel-id DEINE_TUNNEL_ID --mcp-command "/home/max/alltagshelfer-github/tools/homelab-mcp/.venv/bin/python /home/max/alltagshelfer-github/tools/homelab-mcp/server.py"
    tunnel-client doctor --profile alltagshelfer-vm --explain
    tunnel-client run --profile alltagshelfer-vm

Der Prozess benötigt CONTROL_PLANE_API_KEY aus einem **privaten** Runtime-Key, beispielsweise über eine nur für den VM-Benutzer zugängliche Umgebung. Keinen Schlüssel in eine öffentlich sichtbare Shell-History oder ins Repository eingeben. Prüfe die aktuelle offizielle CLI-Anleitung, falls die Flags verändert wurden.

Nur eine laufende tunnel-client-Instanz pro Tunnel-ID für stdio nutzen. Für Dauerbetrieb nach erfolgreichem ersten Test einen passenden Systemdienst mit beschränkten Rechten und kontrollierter Umgebungsdatei einrichten.

## 4. In ChatGPT verbinden

- ChatGPT > Plugins > '+' > Add custom MCP server
- Connection > Tunnel > den passenden Tunnel wählen oder tunnel_id eingeben
- Sicherheitswarnung prüfen, Verbindung erstellen und die drei Diagnosewerkzeuge entdecken lassen
- Werkzeugaufrufe testen, z. B. "Wie ist der Containerstatus meiner Alltagshelfer-VM?"

Falls der Punkt fehlt: Workspace- oder Platform-Tunnelberechtigungen prüfen. Dieser Chat erhält dadurch nicht automatisch Zugriff; der neue Connector muss explizit verbunden und hier verfügbar sein.

## Sicherheit und Ausbau

- Keine API-Tokens, iCloud-Zugangsdaten oder andere Secrets als Toolantwort ausgeben.
- Keine Logs ohne gesonderte Filter-/Redaktionsregeln.
- Keine Schreibwerkzeuge im selben ersten Schritt.
- Später: separate, parameterarme Aktionen für vordefinierte Deployments/Restart **nur mit erneuter Risikoprüfung, expliziter Freigabe und Backups**.
- Tunnel nicht mit anderen unberechtigten Accounts/Workspaces teilen. Bei Zweifel Runtime-Key widerrufen und Tunnel anhalten.

Erste lokale Tests prüfen nur Tool-Logik, nicht die Tunnel-Verbindung oder die laufende VM.
