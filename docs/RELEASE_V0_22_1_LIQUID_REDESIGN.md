# Alltagshelfer v0.22.1 — Liquid-Glass-Redesign

## Warum diese Version?

v0.22.0 bot vorrangig statische halbtransparente Karten. Diese Version ersetzt die aktive Experimentier-CSS-Schicht durch eine interaktive Materialarchitektur, orientiert an Apples *navigation-first* Designprinzipien. Die bereits funktionierende Schnellerfassung, Kalender, Chat, ProxMenux, News und Server-APIs bleiben erhalten.

## Neu

- **WebGL2-Hintergrund**: ein GPU-Fragment-Shader berechnet animierte Lichtfelder und sanfte Caustics. Kein Remote-Skript, keine Screenshots und keine Übermittlung von Nutzerdaten
- **Liquid-Glass-Material**: bewegliche Highlights, transparente Bedienelemente, gebrochene Lichtkanten über dekorative SVG-Filter; WebKit/Safari-Fallback
- **Neue mobile Navigation**: schwebende fünfteilige Kapsel mit über React animierter Federlinse; Heute, Assistent, Kalender, Aufgaben und **Mehr**. Über Mehr erreichbar: Homelab, News, Erinnerungen, Notizen und Einstellungen
- **Desktop**: schwebende Glas-Seitenleiste und Werkzeugleiste mit denselben Tokens
- **Animationen**: Web Animations API für Seitenwechsel und Dialoge (kein schwerer Animations-Framework-Zwang)
- **Einheitliche Darstellung**: Login, Heute, Chat, Kalender, Aufgaben, Erinnerungen, Notizen, News, Homelab, Einstellungen, Schnellsuche und Schnellerfassung
- **Darstellung**: unter Einstellungen → Design & Darstellung: Automatisch, Hell, Dunkel und Glasqualität Immersiv (60 FPS), Ausgewogen (30 FPS), Reduziert (statisch). Frühere Einstellungen aus v0.22 werden übernommen
- **Bedienbarkeit**: Safe-Areas, iPhone-Home-Indicator, Touch-Ziele, Tastaturfokus, reduzierter Kontrast/Transparenz/Bewegung und Browser ohne WebGL2 bleiben berücksichtigt

## Technische Grenzen

Eine PWA kann Apples native SwiftUI- oder UIKit-Liquid-Glass-Engine nicht nutzen. Der WebGL-Shader rendert die **Umgebungsbeleuchtung**, CSS \`backdrop-filter\` rendert Hintergrundunschärfe, SVG verzerrt **dekorative Reflexionen** und React bewegt die Auswahl. Das ist eine eigenständige hochwertige Web-Annäherung, **keine pixelgenaue native Lichtbrechung des darunterliegenden HTML-Inhalts**.

Die vorhandenen Seitenstylesheets bleiben wegen ihrer fachlichen Layouts im Repository aktiv; die 0.22.0-Glasschicht wird nicht mehr geladen. Die v0.22.1-Datei ist die neue zentrale visuelle Schicht. Eine spätere Entfernung der alten Modul-Layouts wäre ein gesonderter Breaking-Change.

## QA nach Merge

1. **Vorher DB-Backup**; Datenbankmigration und Backend-Neubau sind für dieses Release nicht erforderlich.
2. **iPhone 17 Pro / Safari-PWA**: obere schwebende Werkzeugleiste, freie Home-Indicator-Zone, fünfteilige untere Navigation, aktives Element gleitet federnd.
3. **Mehr** öffnen: alle alten Ziele vorhanden, schließen via Hintergrund, Schließen-Button und Tastatur-Escape, anschließend Navigation testen.
4. **Funktionen**: neue Aufgabe, Erinnerung und Notiz; Kalender-Sync; Chat; ProxMenux/Homelab; News; Einstellungen.
5. **Einstellungen**: Hell/Dunkel/Automatisch, Immersiv/Ausgewogen/Reduziert. App schließen/neu öffnen.
6. **Safari ohne WebGL** (optional): CSS-Fallback muss sämtliche Inhalte lesbar zeigen.
7. **Desktop**: schwebende Leiste, einklappbare Navigation, Strg+K, Schnellerfassung.
8. **Accessibility**: Reduce Motion, Reduce Transparency, größerer Text, Tastatur-Navigation.

Nur Frontend, Dokumentation und Quality-Tests geändert. **Kein Merge und kein Server-Deployment automatisch.**
