# Alltagshelfer v0.22.4 — mobile Navigation unabhängig vom Scrollen

## Problem

Auf dem iPhone bleibt die Liquid-Glass-Navigation während des Nachscrollens manchmal vorübergehend unbedienbar, auch nach v0.22.3.

**Tatsächlicher Fehler im bisherigen Ansatz:** v0.22.3 passte Touch-Events, React-Übergänge und Shader-Arbeit an, **ließ jedoch die gesamte Webseite selbst scrollen**. Auf iOS-WebKit ist die Kombination aus asynchron scrollendem Dokument, fest positionierten Elementen und Filter-Compositing bekanntermaßen problematisch (siehe WebKit Bug 301172 und 315992). Die Fehlerberichte belegen einen Browserfehler, beweisen aber nicht die genaue Ursache auf diesem Gerät.

## Architekturänderung

- **Dokument bei eingeloggter mobiler App fixieren:** Auf schmalen Ansichten werden HTML/Body/Root auf die Viewport-Höhe begrenzt, ohne selbst zu scrollen.
- **Ein einziger Seiten-Scroller:** \`.ah-main.ah-liquid-main\` ist ein flexibles, eigenständiges \`overflow-y:auto\`-Element. Kalender, Aufgaben, Heute, News usw. scrollen im Inhalt. Native Trägheit bleibt innerhalb dieses Bereichs erhalten.
- **Navigation bleibt unabhängig:** Header und Liquid Dock sind außerhalb des Content-Scrollers. Der Touch-Bereich des Docks trägt selbst keinen \`backdrop-filter\` mehr, sondern eine separate, pointer-transparente Glasfläche.
- **Seitenwechsel:** Der interne Scroller springt vor der Darstellung des neuen Bereichs an den Anfang.
- **Login unberührt:** Die Scroll-Sperre ist auf die authentifizierte mobile App begrenzt. Desktop-Layout bleibt unverändert.
- **Schnellerfassung & KI-Chat:** Behalten ihre eigenen scrollbaren Bereiche; bestehende Chat-Fixed-Insets und iOS-Safe-Areas bleiben aktiv.
- Versions-/PWA-Cache-Bump auf v0.22.4; keine Backend- oder Datenbankmigration.

## Test auf iPhone nach Merge

1. Öffne die PWA, prüfe **v0.22.4**.
2. Unter **Heute** stark nach unten wischen und **noch während die Karten nachlaufen** auf Kalender oder Aufgaben tippen.
3. Wechsle während des Scrollens zwischen Heute, Kalender, Aufgaben und Assistent; versuche außerdem „Mehr“ zu öffnen.
4. In Kalender/News/Erinnerungen bis zum Ende scrollen: letzte Aktionen dürfen nicht unter dem Dock verschwinden.
5. **Assistent:** Chat-Verlauf scrollen und direkt Tab wechseln; Tastatur ein- und ausblenden; Nachrichten senden.
6. **Schnellerfassung:** Plus drücken, Text eingeben, Dialog scrollen und wieder schließen.
7. Login nach Abmeldung: Seite bleibt lesbar/scrollbar, falls Displayhöhe knapp ist.
8. Desktop: Seitennavigation, Strg+K und Formulare unverändert.

## Rollback und Grenze

Diese Version ist eine **hypothesengeleitete Architekturkorrektur**, keine Bestätigung eines iOS-Gerätetests. CI kann Safari-Momentum-Scrolling nicht realistisch nachbilden. Falls das Problem auf dem iPhone trotz dieses Updates gleich bleibt, braucht es einen kurzen Bildschirmmitschnitt oder einen iOS-Web-Inspector-Test. Das ist besser als weitere spekulative Touch-Handler.

Keine externen Abhängigkeiten, keine neuen KI- oder API-Kosten, keine Serverkonfigurationsänderung.
