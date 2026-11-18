from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.database import SessionLocal
from app.models import CalendarIntegration
from app.services.calendar_sync import CalendarSyncError, sync_integration


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger("calendar-sync")


def _is_due(integration: CalendarIntegration, now: datetime) -> bool:
    if not integration.enabled:
        return False
    if integration.last_sync_at is None:
        return True
    interval = max(1, integration.sync_interval_minutes)
    return integration.last_sync_at + timedelta(minutes=interval) <= now


def run_once() -> None:
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        integrations = db.scalars(
            select(CalendarIntegration).where(CalendarIntegration.enabled.is_(True))
        ).all()
        for integration in integrations:
            if not _is_due(integration, now):
                continue
            try:
                result = sync_integration(db, integration)
                logger.info(
                    "Synced %s: %s calendars, %s events, +%s ~%s -%s",
                    integration.label,
                    result.calendars,
                    result.events_seen,
                    result.events_created,
                    result.events_updated,
                    result.events_removed,
                )
            except CalendarSyncError as exc:
                logger.warning("Calendar sync failed for %s: %s", integration.label, exc)
            except Exception:
                logger.exception("Unexpected calendar sync failure for %s", integration.label)


def main() -> None:
    logger.info("Calendar sync worker started")
    while True:
        try:
            run_once()
        except Exception:
            logger.exception("Calendar sync worker iteration failed")
        time.sleep(60)


if __name__ == "__main__":
    main()
