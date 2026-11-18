# Alltagshelfer v0.22.2 — iPhone-PWA Liquid Glass Screenshot-Korrekturen

Diese Version behebt konkrete Probleme, die auf Screenshots der installierten v0.22.1 auf einem iPhone sichtbar wurden.

## Behoben

1. **Unsichtbarer GPU-Hintergrund:** Die WebGL-Canvas lag mit negativem z-index hinter dem Hintergrund der eigenen Wurzelkomponente. Jetzt zeichnet der Shader darüber, bleibt aber hinter Text, Navigation, Login und Dialogen. Damit können die Glasleisten tatsächlich die animierte Umwelt überlagern.
2. **Feste Chat-Seite:** Alte Maße aus v0.14.1 legten den Chat direkt unter die neue schwebende Kopfzeile und zu nah an den unteren Dock. Der Chat hat nun korrekte Insets relativ zum Header, zum Dock und zu den iOS-Safe-Areas.
3. **Eingabe und Tastatur:** Beim Fokussieren des Chat-Textfelds zieht sich die schwebende Navigation zurück und der Nachrichtenbereich kann den Platz verwenden. iOS-Safari/PWA muss visuell geprüft werden, da Tastaturen den sichtbaren Viewport je nach Modus unterschiedlich behandeln.
4. **Weitere Bereiche:** Beim Öffnen von „Mehr“ gleitet die aktive Linse zu „Mehr“, auch wenn die aktuelle Seite „Kalender“ oder „Heute“ ist. Beim Schließen via Hintergrund/Escape/Schließen-Button wird der Fokus für die Tastaturbedienung wiederhergestellt.
5. **Transition:** Der KI-Chat bekommt nur eine Einblendung; eine transformierte Vorfahrenebene könnte Safari-Fixed-Positionierung der Chat-Eingabe beschädigen.
6. **PWA:** Frontend-Version, Icon-/Manifest-Cache-URLs und Service-Worker-Assetcache sind jetzt v0.22.2. Kein Cache von Benutzer- oder API-Daten.

## Unverändert

API, Kalender-/iCloud-Synchronisierung, KI-Modellwahl, Schnellerfassung, Telegram, ProxMenux, Docker-Daten, Datenbank-Volumes und Alembic-Migrationen.

## Test vor dem Merge

CI muss die existierenden Frontend/Backend-Tests plus neue Regressionstests bestehen. Das sagt nichts darüber aus, wie Safari die GPU-Effekte tatsächlich darstellt.

## Manuelle QA nach dem Update

- **Heute:** Inhalte lassen sich bis zum Seitenende scrollen, ohne dass der Dock die letzte Aktion dauerhaft verdeckt.
- **KI-Chat:** Titel unter der Kopfzeile sichtbar, Eingabefeld und Senden-Button sind oberhalb des Docks, Tastatur öffnen/schließen.
- **Kalender → Mehr:** Beim Öffnen wandert die Auswahl zu „Mehr“; nach dem Schließen zurück zu Kalender.
- **Shader:** In Einstellungen → Design & Darstellung → Immersiv muss der Hintergrund subtil animiert sein. Bei „Reduziert“ ist die GPU-Ebene verborgen.
- **Hell/Dunkel:** Alle wichtigen Textfelder lesbar.
- **Schnellerfassung:** Aufgabe und Erinnerung testen; nichts wird ohne Speichern angelegt.

**Separater Hinweis:** Auf den Screenshots der Kalenderseite ist \`Connection aborted., OSError(90, 'Message too long')\` bei der iCloud-Synchronisierung zu sehen. Dieses Release ändert den Sync nicht. Bitte im nächsten unabhängigen Schritt anhand der \`calendar-sync\`-Logs untersuchen; keine Diagnose ohne Netzwerk-/Containerdaten behaupten.
