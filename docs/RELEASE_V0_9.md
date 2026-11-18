# v0.9.0 - Connected Calendar

v0.9 connects the internal Assistant calendar to Apple/iCloud via CalDAV.

## Highlights

- iCloud connection from the Calendar page using Apple Account + app-specific password.
- Calendar credentials are encrypted before being stored in PostgreSQL.
- Automatic background sync through the `calendar-sync` Docker service.
- Multiple iCloud calendars can be enabled or disabled independently.
- One external calendar can be selected as the default write target.
- Existing iCloud events are mirrored into the Assistant and participate in day planning, Memory and Daily Brief.
- Existing external events are read-only in the Assistant to avoid accidental remote changes.
- New Assistant events can be written directly to a selected iCloud calendar.
- Assistant-created synced events can be edited or deleted from the Assistant and are updated remotely.
- Applied AI focus blocks can be written to the selected default external calendar.
- Natural-language calendar actions use the selected default external calendar as well.

## Security

The Apple app-specific password is never returned to the frontend after connection.
It is encrypted in PostgreSQL using a key derived from `CALENDAR_CREDENTIAL_KEY`
or, when that optional variable is empty, from the existing `INTERNAL_API_KEY`.

Changing the key used for encryption makes the stored calendar credential unreadable;
in that case reconnect iCloud from the Calendar page.

## Synchronization window

By default the worker mirrors 30 days into the past and 365 days into the future.
The default interval is 5 minutes and can be changed from the Calendar connection panel.

## Limitations

- Imported iCloud events are read-only in the Assistant in v0.9.
- Recurring events are mirrored as occurrences inside the sync window; editing recurring iCloud series remains an Apple Calendar task for now.
- Apple Reminders are not part of this integration yet.
- Google Calendar is planned as a separate provider later.
