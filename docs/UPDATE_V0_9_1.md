# Update auf v0.9.1

v0.9.1 behebt die iCloud-CalDAV-Verbindung.

## Ursache

Ein Teil der `caldav==3.2.1` Wheels enthaelt das in der Dokumentation genannte
`features="icloud"` Profil nicht. Der direkte Verbindungsweg ueber
`https://caldav.icloud.com/` funktioniert dagegen mit Apple.

## Aenderung

Der Assistant nutzt jetzt direkt `DAVClient(url=...)` und benoetigt kein
benanntes Compatibility-Profil mehr. Es gibt keine Datenbankmigration.
