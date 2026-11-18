"""Optional, read-only ProxMenux Monitor integration.

All requests are fixed GET endpoints, authenticated server-to-server.  No API
secret, full ProxMenux config or arbitrary upstream JSON is sent to the phone.
The integration stays completely idle without PROXMENUX_URL and API token.
"""
from __future__ import annotations

import hashlib
import os
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from typing import Annotated, Any
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, Depends, Query

from app.auth import require_user
from app.models import User

router = APIRouter(prefix="/proxmenux", tags=["proxmenux"])
_guard = Lock()
_details_guard = Lock()
_cached: dict = {}
_cache_until = 0.0
_cache_key = ""
_summary_last_fetch = 0.0
_history_cached: dict = {"configured": False, "items": []}
_history_until = 0.0
_history_key = ""
_details_cached: dict = {}
_details_until = 0.0
_details_key = ""
_details_last_fetch = 0.0

# All downstream requests use GET and these static, documented paths only.
DETAIL_PATHS = {
    "host": "/api/info",
    "guests": "/api/vms",
    "backups": "/api/backups",
    "health_details": "/api/health/details",
    "notifications": "/api/notifications/history?limit=12",
}


def _config() -> tuple[str, str] | None:
    raw = os.getenv("PROXMENUX_URL", "").strip().rstrip("/")
    token = os.getenv("PROXMENUX_API_TOKEN", "").strip()
    if not raw or not token:
        return None
    parsed = urlsplit(raw)
    if (parsed.scheme not in {"http", "https"} or not parsed.hostname
        or parsed.username or parsed.password or parsed.query or parsed.fragment):
        return None
    return raw, token


def _config_key() -> str:
    config = _config()
    if not config:
        return ""
    return hashlib.sha256((config[0] + "\x00" + config[1] + "\x00" +
        os.getenv("PROXMENUX_VERIFY_SSL", "true")).encode()).hexdigest()


def _read(path: str) -> Any:
    config = _config()
    if not config:
        return None
    # A caller cannot supply a path: only static paths in this file are used.
    base, token = config
    verify = os.getenv("PROXMENUX_VERIFY_SSL", "true").lower() not in ("0", "false", "no")
    with httpx.Client(timeout=5.0, verify=verify, follow_redirects=False) as client:
        result = client.get(base + path, headers={
            "Authorization": f"Bearer {token}", "Accept": "application/json"
        })
        result.raise_for_status()
        if len(result.content) > 2_000_000:
            raise ValueError("Antwort zu gross")
        payload = result.json()
        if isinstance(payload, dict) and payload.get("success") is False:
            raise ValueError("ProxMenux meldet success=false")
        # API versions may wrap responses in {success, data}.
        if (isinstance(payload, dict) and "data" in payload
            and ("success" in payload or "status" in payload)):
            return payload["data"]
        return payload


def _failure(exc: Exception) -> str:
    """Public, stable error category.  Do not leak URLs/tokens/exceptions."""
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        if code == 401:
            return "auth"  # expired / wrong API token
        if code == 403:
            return "forbidden"
        if code == 404:
            return "unsupported"  # older Monitor version
        return "http_error"
    if isinstance(exc, httpx.TimeoutException):
        return "timeout"
    if isinstance(exc, httpx.ConnectError):
        return "connect"
    if isinstance(exc, httpx.HTTPError):
        return "network"
    return "invalid_response"


def _items(data: Any, *keys: str) -> list[dict]:
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        for key in (*keys, "items", "data", "results"):
            if key in data:
                value = data[key]
                if isinstance(value, list):
                    return [item for item in value if isinstance(item, dict)]
                if isinstance(value, dict):
                    return _items(value, *keys)
        # Some versions group guests by VM/LXC type.
        if "qemu" in data or "lxc" in data:
            return [*[{**x, "type": "qemu"} for x in _items(data.get("qemu"))],
                    *[{**x, "type": "lxc"} for x in _items(data.get("lxc"))]]
    return []


def _text(value: Any, limit: int = 250) -> str:
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        return ""
    return str(value)[:limit]


def _number(value: Any) -> int | float | None:
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return None
    try:
        numeric = float(value)
        return numeric if numeric == numeric and abs(numeric) < 1e20 else None
    except ValueError:
        return None


def _first(row: dict, *keys: str) -> Any:
    for key in keys:
        if row.get(key) is not None:
            return row[key]
    return None


def _guest(row: dict) -> dict:
    vmid = _number(_first(row, "vmid", "id"))
    vmid = int(vmid) if vmid is not None else None
    kind = _text(_first(row, "type", "vm_type", "kind"), 16).lower()
    return {
        "vmid": vmid,
        "name": _text(_first(row, "name", "vm_name", "hostname") or f"Gast {vmid or '?'}", 110),
        "type": "lxc" if kind in {"lxc", "ct", "container"} else "qemu",
        "status": _text(_first(row, "status", "state") or "unknown", 24).lower(),
        "node": _text(row.get("node"), 80),
        "cpu": _number(_first(row, "cpu", "cpu_usage")),
        "memory_used": _number(_first(row, "mem", "memory_used")),
        "memory_total": _number(_first(row, "maxmem", "memory_total")),
    }


def _backup(row: dict) -> dict:
    return {
        "vmid": _number(_first(row, "vmid", "guest_id")),
        "name": _text(_first(row, "name", "vm_name", "volid", "filename"), 120),
        "storage": _text(_first(row, "storage", "storage_name"), 80),
        "size": _number(_first(row, "size", "size_bytes", "bytes")),
        "created_at": _text(_first(row, "ctime", "created_at", "timestamp", "time", "date"), 60),
        "format": _text(_first(row, "format", "type"), 20),
    }


def _event(row: dict) -> dict:
    return {
        "title": _text(_first(row, "title", "event_type", "type", "category"), 140),
        "message": _text(_first(row, "message", "details", "description"), 450),
        "severity": _text(_first(row, "severity", "level", "status"), 30),
        "channel": _text(row.get("channel"), 40),
        "time": _text(_first(row, "timestamp", "created_at", "sent_at", "time", "date"), 60),
    }


def _health_categories(data: Any) -> list[dict]:
    if not isinstance(data, dict):
        return []
    root = _first(data, "categories", "details", "checks")
    if root is None:
        root = data
    categories: list[dict] = []
    if isinstance(root, dict):
        for key, value in root.items():
            if isinstance(value, dict):
                categories.append({
                    "name": _text(key, 70),
                    "status": _text(_first(value, "status", "severity", "level"), 30),
                })
    elif isinstance(root, list):
        for row in root:
            if isinstance(row, dict):
                categories.append({
                    "name": _text(_first(row, "name", "category", "id"), 70),
                    "status": _text(_first(row, "status", "severity", "level"), 30),
                })
    return categories[:20]


def _summary_error(exc: Exception) -> str:
    code = _failure(exc)
    return {
        "auth": "API-Token abgelehnt (HTTP 401)",
        "forbidden": "API-Zugriff verweigert (HTTP 403)",
        "unsupported": "API-Endpunkt nicht verfuegbar",
        "timeout": "Timeout zum ProxMenux Monitor",
        "connect": "ProxMenux Monitor nicht erreichbar",
        "network": "Netzwerk- oder TLS-Fehler",
    }.get(code, "Unerwartete Antwort vom ProxMenux Monitor")


def get_summary(*, refresh: bool = False) -> dict:
    global _cached, _cache_until, _cache_key, _summary_last_fetch
    key = _config_key()
    if not key:
        return {"configured": False, "online": False, "error": None,
                "system": None, "health": None, "errors": [], "notifications": []}
    with _guard:
        if (key == _cache_key and time.monotonic() < _cache_until and not refresh) or (key == _cache_key and refresh and time.monotonic() - _summary_last_fetch < 5):
            return _cached
        endpoints = {
            "system": "/api/system",
            "health": "/api/health/status",
            "active_errors": "/api/health/active-errors",
        }
        values: dict[str, Any] = {}
        failures: dict[str, str] = {}
        with ThreadPoolExecutor(max_workers=3, thread_name_prefix="proxmenux") as pool:
            futures = {name: pool.submit(_read, path) for name, path in endpoints.items()}
            for name, future in futures.items():
                try:
                    values[name] = future.result()
                except (httpx.HTTPError, ValueError, TypeError) as exc:
                    failures[name] = _summary_error(exc)
        system = values.get("system")
        online = isinstance(system, dict)
        # Only the numbers required by the app, not full host JSON.
        system_public = {key: system.get(key) for key in ("cpu_usage", "memory_usage", "uptime") if key in system} if online else None
        health_raw = values.get("health")
        health_public = {key: _text(health_raw[key], 150) for key in ("status", "severity", "summary") if key in health_raw} if isinstance(health_raw, dict) else {}
        raw_errors = values.get("active_errors")
        active: list[Any] = [{
            "title": _text(_first(row, "title", "category", "error"), 140),
            "message": _text(_first(row, "message", "description"), 400),
            "category": _text(row.get("category"), 80),
            "severity": _text(_first(row, "severity", "status", "level"), 30),
        } for row in _items(raw_errors, "errors", "active_errors")[:12]]
        raw = raw_errors if isinstance(raw_errors, list) else (raw_errors.get("errors", raw_errors.get("active_errors", [])) if isinstance(raw_errors, dict) else [])
        if isinstance(raw, list) and raw and all(isinstance(x, str) for x in raw):
            active = [_text(x, 250) for x in raw[:12]]
        _cached = {
            "configured": True,
            "online": online,
            "error": None if online else failures.get("system", "ProxMenux antwortet mit unbekanntem Systemformat"),
            "system": system_public,
            "health": health_public,
            "errors": active,
            "section_errors": failures,
            "notifications": [],
            "generated_at": time.time(),
        }
        _cache_until = time.monotonic() + (60 if online else 20)
        _summary_last_fetch = time.monotonic()
        _cache_key = key
        return _cached


def _fetch_detail_sections() -> tuple[dict[str, Any], dict[str, str]]:
    values: dict[str, Any] = {}
    failures: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=5, thread_name_prefix="proxmenux-details") as pool:
        futures = {name: pool.submit(_read, path) for name, path in DETAIL_PATHS.items()}
        for name, future in futures.items():
            try:
                values[name] = future.result()
            except (httpx.HTTPError, ValueError, TypeError) as exc:
                failures[name] = _failure(exc)
    return values, failures


def get_details(*, refresh: bool = False) -> dict:
    global _details_cached, _details_until, _details_key, _details_last_fetch
    key = _config_key()
    if not key:
        return {"configured": False, "online": False, "generated_at": None,
                "host": {}, "guests": [], "backups": [], "notifications": [],
                "health_categories": [], "section_errors": {}}
    with _details_guard:
        # Even a manual refresh has a 5-second cooldown to avoid flooding PVE.
        age = time.monotonic() - _details_last_fetch
        if (key == _details_key and _details_cached and
            (time.monotonic() < _details_until and not refresh or refresh and age < 5)):
            return _details_cached
        values, failures = _fetch_detail_sections()
        info = values.get("host")
        if not isinstance(info, dict):
            info = {}
        host = {
            "hostname": _text(_first(info, "hostname", "host", "node"), 100),
            "pve_version": _text(_first(info, "pve_version", "proxmox_version", "version"), 80),
            "kernel": _text(_first(info, "kernel", "kernel_version"), 120),
        }
        guests = [_guest(x) for x in _items(values.get("guests"), "vms", "guests", "machines")][:150]
        backups = [_backup(x) for x in _items(values.get("backups"), "backups", "files")][:60]
        notifications = [_event(x) for x in _items(values.get("notifications"), "history", "notifications")][:12]
        categories = _health_categories(values.get("health_details"))
        _details_cached = {
            "configured": True,
            "online": bool(values) and len(failures) < len(DETAIL_PATHS),
            "generated_at": time.time(),
            "host": host,
            "guests": guests,
            "backups": backups,
            "notifications": notifications,
            "health_categories": categories,
            "section_errors": failures,
        }
        _details_key = key
        _details_last_fetch = time.monotonic()
        _details_until = _details_last_fetch + (60 if values else 15)
        return _details_cached


@router.get("/summary")
def summary(user: Annotated[User, Depends(require_user)], refresh: bool = Query(default=False)):
    return get_summary(refresh=refresh)


@router.get("/details")
def details(user: Annotated[User, Depends(require_user)],
            refresh: bool = Query(default=False)):
    return get_details(refresh=refresh)


@router.get("/history")
def history(user: Annotated[User, Depends(require_user)]):
    """Backward-compatible lightweight history endpoint; read-only."""
    global _history_cached, _history_until, _history_key
    key = _config_key()
    if not key:
        return {"configured": False, "items": []}
    with _guard:
        if key == _history_key and time.monotonic() < _history_until:
            return _history_cached
        try:
            data = _read("/api/notifications/history?limit=10")
            items = [_event(x) for x in _items(data, "history", "notifications")][:10]
            _history_cached = {"configured": True, "items": items}
            _history_until = time.monotonic() + 30
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            _history_cached = {"configured": True, "items": [], "error": _summary_error(exc)}
            _history_until = time.monotonic() + 15
        _history_key = key
        return _history_cached
