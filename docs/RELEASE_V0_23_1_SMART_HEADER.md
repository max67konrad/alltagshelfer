# Alltagshelfer v0.23.1 – intelligente schwebende Kopfzeile

## iPhone-PWA

Die obere Glaskapsel mit Logo, Alltagshelfer-Schriftzug, Plus und Einstellungen:
- **Herunterscrollen**: Ab einer echten Scrollbewegung (ca. 22 px nach den ersten ~115 px) fährt sie nach oben aus dem Bild
- **Ein bisschen hochscrollen**: Nach etwa 9 px in die Gegenrichtung erscheint sie weich wieder, ohne zum Seitenanfang springen zu müssen
- **Oben angekommen**: Sie wird stets angezeigt
- **Seitenwechsel oder Dialog öffnen**: Sie ist wieder sichtbar
- **KI-Chat**: Funktioniert auch beim Scrollen des Chatverlaufs
- **Desktop** und die **untere Navigation**: Unverändert

Die Animation beruht auf CSS-Transformationen, die Scroll-Richtung wird als reine TypeScript-Logik berechnet. Sie reagiert ausschließlich auf den eigenständigen Inhalts-Scroller der PWA oder den Chatverlauf, nicht auf das alte document/window-Scrolling.

Um einen sichtbaren leeren Streifen zu vermeiden, beginnt der Inhalts-Scroller im Bereich der Kopfzeile. Sein oberer Innenabstand entspricht der vorherigen Höhe – bei App-Start sieht alles wie gewohnt aus. Danach läuft der Inhalt hinter der ausgeblendeten Leiste weiter. Die Höhe des Scrollers wird beim Umschalten nicht verändert: kein Layoutsprung und kein Eingriff in die bewährte iOS-Scroll-Isolation.

Für Accessibility werden versteckte Bedienelemente inert/aria-hidden gesetzt; bei „Bewegung reduzieren“ erfolgt das Umschalten ohne Animation.

## QA

1. iPhone: Heute öffnen, bis in die Karten scrollen – Kopfzeile verschwindet.
2. Währenddessen ein Stück nach oben ziehen – Kopfzeile erscheint sofort wieder.
3. Am Seitenanfang bleibt sie sichtbar; das Plus öffnet die unveränderte Schnellerfassung.
4. Untere Navigation ist immer erreichbar, auch während der Header ausgeblendet ist.
5. Kalender, Aufgaben, Einstellungen und langer KI-Chat: gleicher Mechanismus.
6. Schnellerfassung öffnen, Eingabe und Tastatur prüfen; Desktop unverändert.
7. Version **v0.23.1** prüfen und PWA nach Update einmal neu starten.

Frontend-only. Keine Datenbankmigration, keine Backend-Anpassungen, kein zusätzliches Modell oder API-Kosten. Keine Änderungen an WebGL-/Liquid-Glass-Materialien. Der reale Safari-Eindruck ist separat am iPhone zu prüfen.
