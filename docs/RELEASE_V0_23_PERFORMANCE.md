# Alltagshelfer v0.23.0 – Performance und messbare Startseite

## Ziel

Das iPhone soll nach dem Öffnen und beim Wechseln zwischen Bereichen schneller **bedienbar** sein. Die gut funktionierende, vom Dokument-Scroll entkoppelte Dock-Navigation aus v0.22.4 bleibt unverändert.

## Änderungen

1. **Heute progressiv:** Kalender, Aufgaben und Erinnerungen laden parallel, aber jede Antwort aktualisiert ihre Kachel **sofort**. Nicht mehr auf den langsamsten API-Aufruf warten. Die Morgenpriorisierung wird erst erstellt, wenn Aufgaben und Erinnerungen geladen sind und der Kalender wenigstens geantwortet hat; bei Kalenderfehlern bleiben unsichere Fokus-Zeitfenster deaktiviert.
2. **Sanfter Refresh:** Bereits angezeigte Daten bleiben während eines Reloads sichtbar. Wenn eine Abfrage fehlschlägt, erscheint ein Fehler statt eines irreführenden „0“. Eine während des Ladens angelegte Aufgabe löst danach genau eine aktualisierte Abfrage aus (kein verlorenes data-changed-Ereignis).
3. **News bei Bedarf:** Die News-Kachel auf „Heute“ startet ihren Download erst, wenn sie in die Nähe des sichtbaren Bereichs kommt. Das gilt auch für den eigenständigen iOS-Scrollbereich.
4. **Vorladen erst nach Leerlauf:** Andere Seitenmodule werden nach einem kurzen Aufschub über requestIdleCallback vorgeladen. Das erzeugt keine zusätzlichen API-Abfragen und lässt Kalender/Tasks/Reminders beim ersten Öffnen mehr Ressourcen.
5. **Lokale Ladezeit-Diagnose:** Einstellungen → Ladezeiten auf diesem Gerät. Letzte Antwortzeit und Durchschnitt für Kalender, Aufgaben, Erinnerungen, Homelab und Nachrichten. Max. 30 Messungen **nur im RAM**, ohne personenbezogene Inhalte, Cookies, Uploads oder persistente API-Caches.

## Nicht geändert

- SQL-Datenbank, Alembic, Backend, Telegram, iCloud-CalDAV-Worker und ProxMenux-Schnittstellen
- Kein anderes KI-Modell oder zusätzliche API-Schlüssel
- Die Liquid-Glass-Oberfläche, die bereits in v0.22.4 behobene Navigation und die Schnell-Erfassung

## Test nach Merge

1. **Heute** öffnen: Die drei Kennzahlen sollten einzeln erscheinen, sobald ihre Anfrage erfolgreich antwortet. Bei langsamem Kalender sind Aufgaben und Erinnerungen schon sichtbar.
2. Unter **Einstellungen → Ladezeiten auf diesem Gerät** die Zahlen kontrollieren. Dann mehrfach Heute öffnen und Werte vergleichen (kein behaupteter Benchmark vor echtem Test).
3. Heute scrollen: Nachrichten erscheinen spätestens kurz vor Erreichen des Nachrichtenbereichs.
4. Aufgabe/Erinnerung über **+** erstellen, dann zu Heute zurück: neue Inhalte vorhanden.
5. Unterwegs per WireGuard und daheim per WLAN vergleichen.
6. KI-Chat, Kalender-Editor, Dock, „Mehr“, iPhone-Tastatur und Homelab unverändert testen.
7. PWA einmal komplett schließen/neu öffnen. Version v0.23.0 prüfen.
8. Bei WLAN/VPN-Ausfall sollte die Seite eine klare Fehlermeldung zeigen und keine „0 Termine“ erfinden.

## Deployment

Nur Frontend aktualisieren. Keine Datenbankmigration und kein Backend-Neubau. Zunächst CI und manuellen iPhone-Test beachten; Hauptbranch bleibt bis zum Merge unverändert.

**Messgrenze:** Die dargestellten Millisekunden beziehen sich auf API-Antworten (Netzwerk + Server), nicht auf die komplette Zeit bis zur ersten bedienbaren Ansicht. Eine echte End-to-End-Messung ist auf deinem iPhone zu vergleichen. Nach v0.23 steht v0.24 Sprachsteuerung an.
