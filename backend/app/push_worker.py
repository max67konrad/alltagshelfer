"""Independent fallback for web push even when Telegram is unreachable.

Telegram itself marks reminders done; this worker only sends push and leaves
existing reminder life-cycle untouched. The bot calls /push/internal/reminder
before marking done to close the small timing race.
"""
import logging
import time
from datetime import datetime, timezone
from sqlalchemy import select

from app.database import SessionLocal
from app.models import PushSubscription, Reminder
from app.services.push import deliver_reminder, push_ready

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)


def tick():
    if not push_ready():
        return
    with SessionLocal() as db:
        # When the iPhone is on HTTP/WireGuard there are normally zero Web
        # Push subscriptions. Avoid scanning all reminders every 20 seconds.
        if db.scalar(select(PushSubscription.id).limit(1)) is None:
            return
        due = db.scalars(
            select(Reminder)
            .where(Reminder.status == "pending", Reminder.due_at <= datetime.now(timezone.utc))
            .order_by(Reminder.due_at.asc())
            .limit(40)
        ).all()
        for reminder in due:
            deliver_reminder(db, reminder)


def main():
    log.info("Alltagshelfer Push worker gestartet")
    while True:
        try:
            tick()
        except Exception:
            log.exception("Push-Worker Fehler")
        time.sleep(20)

if __name__ == "__main__":
    main()
