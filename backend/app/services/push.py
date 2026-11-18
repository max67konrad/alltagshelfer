"""Web Push with durable per-occurrence deduplication (iOS home-screen PWA)."""
from __future__ import annotations

import ipaddress
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from pywebpush import WebPushException, webpush
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import PushSubscription, PushDelivery, Reminder

log = logging.getLogger(__name__)


def push_ready() -> bool:
    return bool(os.getenv("VAPID_PUBLIC_KEY") and os.getenv("VAPID_PRIVATE_KEY") and os.getenv("VAPID_SUBJECT"))


def validate_endpoint(value: str) -> bool:
    """Accept HTTPS public push providers only; not local URLs (SSRF hardening)."""
    try:
        url = urlsplit(value)
        if url.scheme != "https" or not url.hostname or url.username or url.password:
            return False
        if url.port not in (None, 443):
            return False
        try:
            ipaddress.ip_address(url.hostname)
            return False
        except ValueError:
            pass
        hostname = url.hostname.lower()
        providers = (
            "push.apple.com", "push.services.mozilla.com", "fcm.googleapis.com",
            "googleapis.com", "notify.windows.com", "push.microsoft.com",
        )
        return any(hostname == domain or hostname.endswith("." + domain) for domain in providers)
    except ValueError:
        return False


def send(subscription: PushSubscription, title: str, body: str, url: str = "/reminders") -> None:
    if not push_ready():
        raise RuntimeError("VAPID not configured")
    if not validate_endpoint(subscription.endpoint):
        raise ValueError("Invalid Web Push endpoint")
    payload = json.dumps({"title": title[:120], "body": body[:500], "url": url, "icon": "/icons/icon-192.png"}, ensure_ascii=False)
    webpush(
        subscription_info={"endpoint": subscription.endpoint, "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth_key}},
        data=payload,
        vapid_private_key=os.environ["VAPID_PRIVATE_KEY"],
        vapid_claims={"sub": os.environ["VAPID_SUBJECT"]},
        timeout=12,
        ttl=3600,
    )


def deliver_reminder(db: Session, reminder: Reminder) -> int:
    if not push_ready():
        return 0
    subs = db.scalars(select(PushSubscription)).all()
    count = 0
    now = datetime.now(timezone.utc)
    due_at = reminder.due_at
    for sub in subs:
        stmt = insert(PushDelivery).values(
            subscription_id=sub.id, reminder_id=reminder.id, due_at=due_at,
            status="processing", attempted_at=now,
        ).on_conflict_do_nothing(constraint="uq_push_delivery_occurrence")
        inserted = db.execute(stmt).rowcount == 1
        if not inserted:
            # Retry failed/stale attempts only after backoff; sent ones never repeat.
            claimed = db.execute(
                update(PushDelivery)
                .where(
                    PushDelivery.subscription_id == sub.id,
                    PushDelivery.reminder_id == reminder.id,
                    PushDelivery.due_at == due_at,
                    PushDelivery.status.in_(["failed", "processing"]),
                    PushDelivery.attempted_at < now - timedelta(minutes=5),
                )
                .values(status="processing", attempted_at=now)
                .returning(PushDelivery.id)
            ).first()
            inserted = claimed is not None
        db.commit()  # claim visible to worker + API; prevents duplicate sends
        if not inserted:
            continue
        try:
            send(sub, "⏰ " + reminder.title, reminder.message or "Deine Erinnerung ist fällig.")
            db.execute(update(PushDelivery).where(
                PushDelivery.subscription_id == sub.id,
                PushDelivery.reminder_id == reminder.id,
                PushDelivery.due_at == due_at,
            ).values(status="sent", sent_at=datetime.now(timezone.utc)))
            count += 1
        except WebPushException as exc:
            http_status = getattr(exc, "status_code", None)
            if http_status in (404, 410):
                db.delete(sub)
            else:
                log.warning("Push %s fehlgeschlagen (HTTP %s)", sub.id, http_status)
                db.execute(update(PushDelivery).where(
                    PushDelivery.subscription_id == sub.id,
                    PushDelivery.reminder_id == reminder.id,
                    PushDelivery.due_at == due_at,
                ).values(status="failed"))
        except Exception as exc:
            log.warning("Push %s fehlgeschlagen: %s", sub.id, type(exc).__name__)
            db.execute(update(PushDelivery).where(
                PushDelivery.subscription_id == sub.id,
                PushDelivery.reminder_id == reminder.id,
                PushDelivery.due_at == due_at,
            ).values(status="failed"))
        db.commit()
    return count
