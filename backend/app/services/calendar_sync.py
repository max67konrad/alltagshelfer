from __future__ import annotations

import base64
import hashlib
import os
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    CalendarEvent,
    CalendarIntegration,
    CalendarPreference,
    ExternalCalendar,
)


class CalendarSyncError(RuntimeError):
    pass


class CalendarSyncConflict(CalendarSyncError):
    """The iCloud event changed remotely; refuse to overwrite it."""
    pass


@dataclass
class RemoteCalendarInfo:
    name: str
    url: str


@dataclass
class SyncResult:
    calendars: int
    events_seen: int
    events_created: int
    events_updated: int
    events_removed: int


ICLOUD_SERVER_URL = "https://caldav.icloud.com/"


def _credential_cipher() -> Fernet:
    source = os.getenv("CALENDAR_CREDENTIAL_KEY") or os.getenv("INTERNAL_API_KEY")
    if not source:
        raise CalendarSyncError(
            "INTERNAL_API_KEY oder CALENDAR_CREDENTIAL_KEY muss gesetzt sein, "
            "damit Kalender-Zugangsdaten verschluesselt gespeichert werden koennen."
        )
    digest = hashlib.sha256(f"ideas-ai-calendar:{source}".encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(secret: str) -> str:
    return _credential_cipher().encrypt(secret.encode("utf-8")).decode("ascii")


def decrypt_secret(token: str) -> str:
    try:
        return _credential_cipher().decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise CalendarSyncError(
            "Kalender-Zugangsdaten konnten nicht entschluesselt werden. "
            "Wurde INTERNAL_API_KEY geaendert?"
        ) from exc


def _get_client(*, provider: str, server_url: str, username: str, password: str):
    """Create a CalDAV client without relying on named compatibility profiles.

    caldav 3.2.1 documentation mentions an ``icloud`` feature profile, but some
    released wheels do not actually expose that named profile.  iCloud works
    reliably when the documented CalDAV root URL is supplied directly, so the
    Assistant deliberately uses DAVClient(url=...) here.  This also keeps the
    connection path explicit and easier to diagnose.
    """
    try:
        from caldav import DAVClient
    except ImportError as exc:  # pragma: no cover - deployment guard
        raise CalendarSyncError("Python-Paket caldav ist nicht installiert.") from exc

    return DAVClient(
        url=server_url,
        username=username,
        password=password,
        timeout=30,
    )


def _exception_chain(exc: BaseException) -> list[BaseException]:
    chain: list[BaseException] = []
    current: BaseException | None = exc
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        chain.append(current)
        current = current.__cause__ or current.__context__
    return chain


def _http_status_from_exception(exc: BaseException) -> int | None:
    for item in _exception_chain(exc):
        for attr in ("status_code", "status"):
            value = getattr(item, attr, None)
            if isinstance(value, int):
                return value
        response = getattr(item, "response", None)
        value = getattr(response, "status_code", None)
        if isinstance(value, int):
            return value
    return None


def _connection_error_message(exc: BaseException, *, stage: str) -> str:
    status = _http_status_from_exception(exc)
    if status == 401:
        return (
            "Apple hat die Zugangsdaten abgelehnt (HTTP 401). "
            "Pruefe die Apple-Account-Adresse und verwende ein frisches "
            "App-spezifisches Passwort, nicht dein normales Apple-Passwort."
        )
    if status == 403:
        return (
            "Apple hat den CalDAV-Zugriff abgelehnt (HTTP 403). "
            "Pruefe Zwei-Faktor-Authentifizierung und das App-spezifische Passwort."
        )
    if status == 404:
        return "Der Apple-CalDAV-Endpunkt wurde nicht gefunden (HTTP 404)."

    combined = " ".join(str(item) for item in _exception_chain(exc)).lower()
    if "timed out" in combined or "timeout" in combined:
        return f"{stage} ist in ein Timeout gelaufen. Pruefe Internetzugriff und DNS der VM."
    if "certificate" in combined or "ssl" in combined or "tls" in combined:
        return f"{stage} ist an der TLS-Zertifikatspruefung gescheitert."
    if any(token in combined for token in ("name or service", "temporary failure in name", "dns")):
        return f"{stage} konnte caldav.icloud.com nicht per DNS erreichen."
    if any(token in combined for token in ("connection refused", "connection error", "network is unreachable")):
        return f"{stage} konnte keine Netzwerkverbindung zu iCloud herstellen."

    detail = str(exc).strip().replace("\n", " ")
    if len(detail) > 300:
        detail = detail[:297] + "..."
    if detail:
        return f"{stage} fehlgeschlagen ({type(exc).__name__}): {detail}"
    return f"{stage} fehlgeschlagen ({type(exc).__name__})."


def discover_calendars(
    *,
    provider: str,
    server_url: str,
    username: str,
    password: str,
) -> list[RemoteCalendarInfo]:
    try:
        with _get_client(
            provider=provider,
            server_url=server_url,
            username=username,
            password=password,
        ) as client:
            principal = client.get_principal()
            calendars = principal.get_calendars()
            result: list[RemoteCalendarInfo] = []
            for calendar in calendars:
                try:
                    name = str(calendar.get_display_name() or "Kalender")
                except Exception:
                    name = "Kalender"
                result.append(
                    RemoteCalendarInfo(
                        name=name,
                        url=str(calendar.url),
                    )
                )
            if not result:
                raise CalendarSyncError("Der Account enthaelt keine erreichbaren Kalender.")
            return result
    except CalendarSyncError:
        raise
    except Exception as exc:
        raise CalendarSyncError(
            _connection_error_message(
                exc,
                stage="iCloud-CalDAV-Verbindung",
            )
        ) from exc


def _normalize_url(value: str) -> str:
    return value.rstrip("/")


def _safe_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _component_value(component: Any, name: str) -> Any:
    prop = component.get(name)
    if prop is None:
        return None
    if hasattr(prop, "dt"):
        return prop.dt
    try:
        return component.decoded(name)
    except Exception:
        return prop


def _pref_timezone(db: Session) -> ZoneInfo:
    pref = db.scalar(select(CalendarPreference).order_by(CalendarPreference.id).limit(1))
    name = pref.timezone if pref else "Europe/Berlin"
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        return ZoneInfo("Europe/Berlin")


def _as_utc(value: date | datetime, tz: ZoneInfo) -> tuple[datetime, bool]:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=tz)
        return value.astimezone(timezone.utc), False
    local = datetime(value.year, value.month, value.day, tzinfo=tz)
    return local.astimezone(timezone.utc), True


def _parse_remote_event(resource: Any, tz: ZoneInfo) -> dict[str, Any] | None:
    try:
        component = resource.get_icalendar_component()
    except Exception:
        try:
            component = resource.component
        except Exception:
            return None

    start_raw = _component_value(component, "DTSTART")
    if not isinstance(start_raw, (date, datetime)):
        return None
    start_at, all_day = _as_utc(start_raw, tz)

    end_raw = _component_value(component, "DTEND")
    if isinstance(end_raw, (date, datetime)):
        end_at, _ = _as_utc(end_raw, tz)
    else:
        end_at = start_at + (timedelta(days=1) if all_day else timedelta(hours=1))

    if end_at <= start_at:
        end_at = start_at + (timedelta(days=1) if all_day else timedelta(hours=1))

    uid = _safe_text(component.get("UID")) or str(uuid.uuid4())
    recurrence_raw = _component_value(component, "RECURRENCE-ID")
    recurrence_id = None
    if isinstance(recurrence_raw, datetime):
        if recurrence_raw.tzinfo is None:
            recurrence_raw = recurrence_raw.replace(tzinfo=tz)
        recurrence_id = recurrence_raw.astimezone(timezone.utc).isoformat()
    elif isinstance(recurrence_raw, date):
        recurrence_id = recurrence_raw.isoformat()
    elif recurrence_raw is not None:
        recurrence_id = str(recurrence_raw)

    editable = not any(component.get(key) is not None for key in (
        "RRULE", "RDATE", "EXDATE", "RECURRENCE-ID", "ORGANIZER", "ATTENDEE",
    ))
    return {
        "uid": uid,
        "recurrence_id": recurrence_id,
        "editable": editable,
        "title": _safe_text(component.get("SUMMARY")) or "Ohne Titel",
        "description": _safe_text(component.get("DESCRIPTION")),
        "location": _safe_text(component.get("LOCATION")),
        "start_at": start_at,
        "end_at": end_at,
        "all_day": all_day,
        "href": str(getattr(resource, "url", "")) or None,
    }


def _remote_key(
    *,
    integration_id: int,
    calendar_id: int,
    uid: str,
    recurrence_id: str | None,
    start_at: datetime,
) -> str:
    # Events created by Ideas AI use stable UIDs and are never recurring.
    if uid.startswith("ideas-ai-"):
        raw = f"{integration_id}|{calendar_id}|{uid}"
    else:
        occurrence = recurrence_id or start_at.isoformat()
        raw = f"{integration_id}|{calendar_id}|{uid}|{occurrence}"
    return "caldav:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _discover_and_upsert_calendars(
    db: Session,
    integration: CalendarIntegration,
    remote_infos: list[RemoteCalendarInfo],
) -> list[ExternalCalendar]:
    now = datetime.now(timezone.utc)
    existing = {
        _normalize_url(item.external_url): item
        for item in db.scalars(
            select(ExternalCalendar).where(ExternalCalendar.integration_id == integration.id)
        ).all()
    }
    result: list[ExternalCalendar] = []
    for remote in remote_infos:
        key = _normalize_url(remote.url)
        item = existing.get(key)
        if item is None:
            item = ExternalCalendar(
                integration_id=integration.id,
                external_url=remote.url,
                name=remote.name,
                enabled=True,
                writable=True,
                last_seen_at=now,
            )
            db.add(item)
            db.flush()
        else:
            item.name = remote.name
            item.external_url = remote.url
            item.last_seen_at = now
        result.append(item)

    # Do not silently delete calendars that temporarily disappeared; disable stale entries instead.
    seen = {_normalize_url(item.external_url) for item in result}
    for key, item in existing.items():
        if key not in seen:
            item.enabled = False

    if result and not any(item.is_default_target for item in result):
        result[0].is_default_target = True
        pref = db.scalar(select(CalendarPreference).order_by(CalendarPreference.id).limit(1))
        if pref and pref.default_external_calendar_id is None:
            pref.default_external_calendar_id = result[0].id

    return result


def sync_integration(db: Session, integration: CalendarIntegration) -> SyncResult:
    now = datetime.now(timezone.utc)
    integration.last_sync_at = now
    db.commit()

    try:
        password = decrypt_secret(integration.secret_encrypted)
        with _get_client(
            provider=integration.provider,
            server_url=integration.server_url,
            username=integration.username,
            password=password,
        ) as client:
            principal = client.get_principal()
            remote_calendars = principal.get_calendars()
            infos = [
                RemoteCalendarInfo(
                    name=str(calendar.get_display_name() or "Kalender"),
                    url=str(calendar.url),
                )
                for calendar in remote_calendars
            ]
            local_calendars = _discover_and_upsert_calendars(db, integration, infos)
            db.commit()

            remote_by_url = {
                _normalize_url(str(calendar.url)): calendar
                for calendar in remote_calendars
            }
            tz = _pref_timezone(db)
            range_start = now - timedelta(days=integration.lookback_days)
            range_end = now + timedelta(days=integration.lookahead_days)

            created = updated = removed = seen_count = 0
            for local_calendar in local_calendars:
                if not local_calendar.enabled:
                    continue
                remote_calendar = remote_by_url.get(_normalize_url(local_calendar.external_url))
                if remote_calendar is None:
                    continue

                try:
                    resources = remote_calendar.search(
                        event=True,
                        start=range_start,
                        end=range_end,
                        expand=True,
                    )
                except Exception as exc:
                    raise CalendarSyncError(
                        f"Kalender '{local_calendar.name}' konnte nicht gelesen werden."
                    ) from exc

                seen_keys: set[str] = set()
                for resource in resources:
                    parsed = _parse_remote_event(resource, tz)
                    if parsed is None:
                        continue
                    key = _remote_key(
                        integration_id=integration.id,
                        calendar_id=local_calendar.id,
                        uid=parsed["uid"],
                        recurrence_id=parsed["recurrence_id"],
                        start_at=parsed["start_at"],
                    )
                    seen_keys.add(key)
                    seen_count += 1
                    event = db.scalar(select(CalendarEvent).where(CalendarEvent.external_id == key))
                    if event is None and parsed["editable"] and parsed["recurrence_id"] is None:
                        # A non-recurring imported event can be moved in time via
                        # Alltagshelfer or iPhone. Its old key contained DTSTART;
                        # retain the existing DB row (and ID) by its stable UID.
                        matches = db.scalars(
                            select(CalendarEvent).where(
                                CalendarEvent.integration_id == integration.id,
                                CalendarEvent.external_calendar_id == local_calendar.id,
                                CalendarEvent.external_uid == parsed["uid"],
                                CalendarEvent.external_recurrence_id.is_(None),
                            ).limit(2)
                        ).all()
                        if len(matches) == 1:
                            event = matches[0]
                            event.external_id = key
                    if event is None:
                        event = CalendarEvent(
                            title=parsed["title"],
                            description=parsed["description"],
                            start_at=parsed["start_at"],
                            end_at=parsed["end_at"],
                            all_day=parsed["all_day"],
                            location=parsed["location"],
                            source=integration.provider,
                            external_id=key,
                            integration_id=integration.id,
                            external_calendar_id=local_calendar.id,
                            external_href=parsed["href"],
                            external_uid=parsed["uid"],
                            external_recurrence_id=parsed["recurrence_id"],
                            read_only=not (
                                local_calendar.writable and parsed["editable"] and parsed["href"]
                            ),
                        )
                        db.add(event)
                        created += 1
                    else:
                        event.title = parsed["title"]
                        event.description = parsed["description"]
                        event.start_at = parsed["start_at"]
                        event.end_at = parsed["end_at"]
                        event.all_day = parsed["all_day"]
                        event.location = parsed["location"]
                        event.integration_id = integration.id
                        event.external_calendar_id = local_calendar.id
                        event.external_href = parsed["href"]
                        event.external_uid = parsed["uid"]
                        event.external_recurrence_id = parsed["recurrence_id"]
                        # A simple, standalone iCloud event can be edited.
                        # Recurrences/invitations remain protected; remote writes revalidate.
                        event.read_only = not (
                            local_calendar.writable and parsed["editable"] and parsed["href"]
                        )
                        updated += 1

                stale = db.scalars(
                    select(CalendarEvent).where(
                        CalendarEvent.integration_id == integration.id,
                        CalendarEvent.external_calendar_id == local_calendar.id,
                        CalendarEvent.start_at < range_end,
                        CalendarEvent.end_at > range_start,
                    )
                ).all()
                for event in stale:
                    if event.external_id and event.external_id not in seen_keys:
                        db.delete(event)
                        removed += 1
                db.commit()

        integration.last_success_at = datetime.now(timezone.utc)
        integration.last_error = None
        db.commit()
        return SyncResult(
            calendars=len([item for item in local_calendars if item.enabled]),
            events_seen=seen_count,
            events_created=created,
            events_updated=updated,
            events_removed=removed,
        )
    except Exception as exc:
        integration.last_error = str(exc)[:2000]
        db.commit()
        if isinstance(exc, CalendarSyncError):
            raise
        raise CalendarSyncError("Kalender-Synchronisierung fehlgeschlagen.") from exc


def _load_remote_calendar(db: Session, external_calendar: ExternalCalendar):
    integration = db.get(CalendarIntegration, external_calendar.integration_id)
    if integration is None or not integration.enabled:
        raise CalendarSyncError("Kalender-Verbindung ist nicht aktiv.")
    password = decrypt_secret(integration.secret_encrypted)
    client = _get_client(
        provider=integration.provider,
        server_url=integration.server_url,
        username=integration.username,
        password=password,
    )
    principal = client.get_principal()
    calendars = principal.get_calendars()
    target = next(
        (
            calendar
            for calendar in calendars
            if _normalize_url(str(calendar.url)) == _normalize_url(external_calendar.external_url)
        ),
        None,
    )
    if target is None:
        client.close()
        raise CalendarSyncError("Der ausgewaehlte externe Kalender ist nicht erreichbar.")
    return integration, client, target


def push_new_event(
    db: Session,
    event: CalendarEvent,
    external_calendar: ExternalCalendar,
    *,
    commit: bool = True,
) -> CalendarEvent:
    if not external_calendar.enabled or not external_calendar.writable:
        raise CalendarSyncError("Der ausgewaehlte Kalender ist nicht beschreibbar.")

    integration, client, calendar = _load_remote_calendar(db, external_calendar)
    try:
        from icalendar import Calendar as ICalendar, Event as IEvent

        tz = _pref_timezone(db)
        uid = f"ideas-ai-{event.id}-{uuid.uuid4().hex[:12]}@personal-assistant"
        ical = ICalendar()
        ical.add("prodid", "-//Ideas AI Personal Assistant//Calendar Sync//DE")
        ical.add("version", "2.0")
        component = IEvent()
        component.add("uid", uid)
        component.add("dtstamp", datetime.now(timezone.utc))
        component.add("summary", event.title)
        if event.description:
            component.add("description", event.description)
        if event.location:
            component.add("location", event.location)
        if event.all_day:
            component.add("dtstart", event.start_at.astimezone(tz).date())
            component.add("dtend", event.end_at.astimezone(tz).date())
        else:
            component.add("dtstart", event.start_at)
            component.add("dtend", event.end_at)
        component.add("x-ideas-ai-local-id", str(event.id))
        ical.add_component(component)

        remote = calendar.add_event(ical.to_ical().decode("utf-8"))
        key = _remote_key(
            integration_id=integration.id,
            calendar_id=external_calendar.id,
            uid=uid,
            recurrence_id=None,
            start_at=event.start_at,
        )
        event.source = integration.provider
        event.external_id = key
        event.integration_id = integration.id
        event.external_calendar_id = external_calendar.id
        event.external_href = str(remote.url)
        event.external_uid = uid
        event.external_recurrence_id = None
        event.read_only = False
        if commit:
            db.commit()
            db.refresh(event)
        else:
            db.flush()
        return event
    except Exception as exc:
        raise CalendarSyncError("Termin konnte nicht in iCloud angelegt werden.") from exc
    finally:
        client.close()


def _event_snapshot(event: CalendarEvent) -> dict[str, Any]:
    """Fields checked before a remote write so stale local copies never win."""
    return {
        "title": event.title,
        "description": event.description,
        "start_at": event.start_at,
        "end_at": event.end_at,
        "all_day": event.all_day,
        "location": event.location,
    }


def _checked_remote_event(db: Session, calendar: Any, event: CalendarEvent,
                          expected: dict[str, Any]) -> Any:
    """Reload the full iCloud resource and refuse unsafe or stale modifications.

    This intentionally excludes recurring calendar resources and invitations.
    The search(expand=True) result may omit recurrence metadata, so only the
    freshly retrieved *unexpanded* object is authoritative.
    """
    remote = calendar.event_by_url(event.external_href)
    remote.load()
    ical = remote.get_icalendar_instance()
    components = [
        component for component in ical.subcomponents
        if getattr(component, "name", None) == "VEVENT"
    ]
    if len(components) != 1:
        raise CalendarSyncConflict(
            "Dieser Serientermin kann hier noch nicht bearbeitet werden. "
            "Bitte Apple Kalender verwenden."
        )
    component = components[0]
    if any(component.get(prop) is not None for prop in (
        "RRULE", "RDATE", "EXDATE", "RECURRENCE-ID", "ORGANIZER", "ATTENDEE",
    )):
        raise CalendarSyncConflict(
            "Serientermine und Einladungen bitte vorerst in Apple Kalender bearbeiten."
        )
    parsed = _parse_remote_event(remote, _pref_timezone(db))
    if parsed is None or parsed["uid"] != event.external_uid:
        raise CalendarSyncConflict(
            "Der Termin konnte in iCloud nicht eindeutig zugeordnet werden. "
            "Bitte zuerst synchronisieren."
        )
    for field in ("title", "description", "start_at", "end_at", "all_day", "location"):
        if parsed[field] != expected[field]:
            raise CalendarSyncConflict(
                "Der Termin wurde inzwischen in iCloud geaendert. "
                "Bitte zuerst synchronisieren und dann erneut bearbeiten."
            )
    return remote


def update_remote_event(
    db: Session,
    event: CalendarEvent,
    *,
    expected: dict[str, Any],
) -> None:
    if event.read_only or not event.external_calendar_id or not event.external_href:
        raise CalendarSyncError("Dieser iCloud-Termin ist schreibgeschuetzt.")
    external_calendar = db.get(ExternalCalendar, event.external_calendar_id)
    if external_calendar is None or not external_calendar.enabled or not external_calendar.writable:
        raise CalendarSyncError("Dieser iCloud-Kalender ist nicht beschreibbar.")
    _, client, calendar = _load_remote_calendar(db, external_calendar)
    try:
        remote = _checked_remote_event(db, calendar, event, expected)
        tz = _pref_timezone(db)
        with remote.edit_icalendar_component() as component:
            component["SUMMARY"] = event.title
            if event.description:
                component["DESCRIPTION"] = event.description
            else:
                component.pop("DESCRIPTION", None)
            if event.location:
                component["LOCATION"] = event.location
            else:
                component.pop("LOCATION", None)
            component.pop("DTSTART", None)
            component.pop("DTEND", None)
            if event.all_day:
                component.add("DTSTART", event.start_at.astimezone(tz).date())
                component.add("DTEND", event.end_at.astimezone(tz).date())
            else:
                component.add("DTSTART", event.start_at)
                component.add("DTEND", event.end_at)
        remote.save()
    except CalendarSyncConflict:
        raise
    except Exception as exc:
        if _http_status_from_exception(exc) in {409, 412}:
            raise CalendarSyncConflict(
                "iCloud hat die Aktualisierung wegen einer gleichzeitigen Aenderung abgelehnt. "
                "Bitte synchronisieren."
            ) from exc
        raise CalendarSyncError("iCloud-Termin konnte nicht aktualisiert werden.") from exc
    finally:
        client.close()


def delete_remote_event(db: Session, event: CalendarEvent) -> None:
    if event.read_only or not event.external_calendar_id or not event.external_href:
        raise CalendarSyncError("Dieser iCloud-Termin ist schreibgeschuetzt.")
    external_calendar = db.get(ExternalCalendar, event.external_calendar_id)
    if external_calendar is None or not external_calendar.enabled or not external_calendar.writable:
        raise CalendarSyncError("Dieser iCloud-Kalender ist nicht beschreibbar.")
    _, client, calendar = _load_remote_calendar(db, external_calendar)
    try:
        remote = _checked_remote_event(db, calendar, event, _event_snapshot(event))
        # caldav 3.2.1 does not offer conditional delete; preflight protects
        # against stale copies but a tiny race remains between GET and DELETE.
        remote.delete()
    except CalendarSyncConflict:
        raise
    except Exception as exc:
        if _http_status_from_exception(exc) in {409, 412}:
            raise CalendarSyncConflict(
                "iCloud hat das Loeschen wegen einer gleichzeitigen Aenderung abgelehnt."
            ) from exc
        raise CalendarSyncError("iCloud-Termin konnte nicht geloescht werden.") from exc
    finally:
        client.close()


def disconnect_integration(db: Session, integration: CalendarIntegration) -> None:
    # Imported read-only mirrors disappear locally. Events created by Ideas AI remain
    # as internal copies after disconnecting, so disconnecting never destroys user data.
    events = db.scalars(
        select(CalendarEvent).where(CalendarEvent.integration_id == integration.id)
    ).all()
    for event in events:
        if event.read_only:
            db.delete(event)
        else:
            event.source = "manual"
            event.external_id = None
            event.integration_id = None
            event.external_calendar_id = None
            event.external_href = None
            event.external_uid = None
            event.external_recurrence_id = None
            event.read_only = False

    pref = db.scalar(select(CalendarPreference).order_by(CalendarPreference.id).limit(1))
    if pref and pref.default_external_calendar_id is not None:
        calendar_ids = {
            item.id
            for item in db.scalars(
                select(ExternalCalendar).where(ExternalCalendar.integration_id == integration.id)
            ).all()
        }
        if pref.default_external_calendar_id in calendar_ids:
            pref.default_external_calendar_id = None

    db.delete(integration)
    db.commit()
