# Ideas AI v0.12.0 — Homelab Assistant Foundation

v0.12 verschiebt die mobile/PWA-Stufe vorerst nach hinten und baut stattdessen die erste Homelab-Intelligence-Schicht.

## Neu

- neuer Bereich `/homelab`
- read-only Proxmox-VE-Anbindung über dedizierten API-Token
- verschlüsselte Speicherung des Token-Secrets
- Live-Status für Nodes, QEMU-VMs, LXCs und Storage
- konfigurierbare HTTP-Healthchecks für lokale Dienste
- zentrale Assistant-Anfragen wie „Ist im Homelab alles okay?“ erhalten Live-Homelab-Kontext
- futuristisches Homelab-Dashboard passend zum v0.11 Redesign

## Sicherheitsentscheidung

v0.12 ist absichtlich read-only. Es gibt noch keine Aktionen zum Starten/Stoppen/Neustarten von Gästen oder zum Ändern von Proxmox-Konfigurationen. Spätere schreibende Aktionen benötigen eigene Berechtigungen und Bestätigungs-/Policy-Schichten.

## Danach geplant

- Trivy-basierte Security-Scans
- Backup-/Restart-/Anomaly-Auswertung
- Homelab Alerts im Daily Brief
- später Wazuh und OPA
- Developer Agent, der mit dem Homelab Agent zusammenarbeitet
