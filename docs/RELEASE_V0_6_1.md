# Ideas AI v0.6.1 - News reliability update

## Verbesserungen

- News werden pro Kategorie statt in einem einzigen grossen KI-Call kuratiert.
- Ziel: bis zu 5 Meldungen je aktivem Thema.
- Bis zu 12 Webquellen je Thema werden als Kandidaten gesammelt.
- Wenn die KI fuer eine Kategorie ausfaellt, werden brauchbare Webquellen als Fallback gespeichert statt den ganzen Refresh abzubrechen.
- Kategorie und Quellenbezug werden serverseitig festgelegt; fehlerhafte KI-Kategoriezuordnungen koennen keine Meldungen mehr verwerfen.
- Der Daily Brief darf keine News mehr selbst erfinden. News werden nur aus einem erfolgreichen, quellengebundenen News-Lauf angehaengt.
- News-Tabs zeigen die Anzahl je Kategorie.
- Jede Meldung kann einen Quellenauszug als zusaetzlichen Kontext anzeigen.
- Keine neue Datenbankmigration erforderlich.
