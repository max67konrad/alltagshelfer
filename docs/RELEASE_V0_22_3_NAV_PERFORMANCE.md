# Alltagshelfer v0.22.3 – sofortige iPhone-Navigation während des Scrollens

## Beobachtung

Auf dem iPhone wirkte das neue Liquid Glass teilweise träge: Während eine Seite noch mit Momentum scrollte, ließen sich andere Bereiche über die untere Navigation nicht immer unmittelbar öffnen.

## Änderungen

- Die Dock-Leiste erkennt einen **bewussten Touch-Tap** direkt aus start/end, anstatt sich ausschließlich auf den durch Safari synthetisierten Click zu verlassen. Ein Swipe über mehr als 15 px, ein langes Halten oder abgebrochene Touch-Sequenzen navigieren nicht.
- Ein möglicherweise zusätzlich ausgelöster Click wird unterdrückt: Keine doppelte Navigation und kein doppeltes Öffnen/Schließen von „Mehr“.
- Mobile Pointer-Moves lösen keine dekorativen DOM-Layoutmessungen aus.
- WebGL: Keine wiederholten LocalStorage-Lesezugriffe und keine 60-fache Canvas-Display-Zuweisung pro Sekunde mehr; Canvas-Größe/Viewport nur bei Bedarf. Während des Scrollens Shader auf 12 FPS gedrosselt, danach wieder automatisch auf das konfigurierte 30-/60-FPS-Niveau.
- iPhone: Seiten erscheinen beim Tabwechsel direkt, ohne bisherige 330-ms-Einblendung. Desktop-Animationen bleiben.
- Nach dem Start werden die JavaScript-Module von Assistent, Kalender, Aufgaben und nachfolgend weiterer Bereiche vorgeladen. **Nur Code**, keine Nutzerdaten oder API-Anfragen. Dadurch wird die erste Navigation über WireGuard weniger stark durch das Laden des Seiten-Bundles gebremst.
- Weniger aufwendige SVG-Noise-Filter auf festen mobilen Navigationsflächen; Glasreflexe, Blur und Linse bleiben sichtbar.
- App-/PWA-Versionen auf 0.22.3, inklusive Service-Worker-Asset-Cache.

## Nicht verändert

Backend, Datenbank, iCloud-Sync, Groq-KI, Telegram, ProxMenux oder vorhandene Aufgaben und Erinnerungen.

## Test nach Merge

1. Auf **Heute** kräftig nach unten wischen und **während die Seite noch ausrollt** auf „Assistent“ tippen. Der Wechsel sollte beim ersten kurzen Tipp starten.
2. Gleiches mit **Kalender ↔ Aufgaben** und während Scroll-Momentum auf die Taste **„Mehr“**.
3. Mit dem Finger über die Leiste wischen, ohne kurz zu tippen: keine versehentlichen Wechsel.
4. Mehr-Menü öffnen und direkt wieder schließen: ein Tastendruck pro Aktion.
5. Chat öffnen und schließen; prüfen, dass Nachrichten-Eingabe und iOS-Tastatur erreichbar bleiben.
6. Einstellungen: **Immersiv** aktivieren und prüfen, ob nach dem Scrollen die Animation wieder läuft.
7. Desktop: Tabs, Strg+K und die Seitenwechsel weiterhin prüfen.

**Grenze der Tests:** GitHub CI prüft Programm- und Regressionsverhalten, simuliert aber kein echtes iOS-Inertial-Scrolling. Bitte die praktische Bedienung in der installierten iPhone-PWA kontrollieren.
