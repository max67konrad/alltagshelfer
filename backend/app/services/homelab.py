from __future__ import annotations

import base64
import hashlib
import os
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

import httpx
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from app.models import HomelabIntegration, HomelabService


class HomelabError(RuntimeError):
    pass


@dataclass
class ProxmoxSnapshot:
    version: str | None
    nodes: list[dict[str, Any]]
    guests: list[dict[str, Any]]
    storages: list[dict[str, Any]]


ICONS_BY_KIND = {
    "assistant": "assistant",
    "web": "globe",
    "dns": "globe",
    "proxy": "shield",
    "service": "activity",
}


def _credential_cipher() -> Fernet:
    source = os.getenv("HOMELAB_CREDENTIAL_KEY") or os.getenv("INTERNAL_API_KEY")
    if not source:
        raise HomelabError(
            "INTERNAL_API_KEY oder HOMELAB_CREDENTIAL_KEY muss gesetzt sein, "
            "damit Homelab-Zugangsdaten verschluesselt gespeichert werden koennen."
        )
    digest = hashlib.sha256(f"ideas-ai-homelab:{source}".encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(secret: str) -> str:
    return _credential_cipher().encrypt(secret.encode("utf-8")).decode("ascii")


def decrypt_secret(token: str) -> str:
    try:
        return _credential_cipher().decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise HomelabError(
            "Homelab-Zugangsdaten konnten nicht entschluesselt werden. "
            "Wurde INTERNAL_API_KEY geaendert?"
        ) from exc


def _normalize_base_url(value: str) -> str:
    value = value.strip().rstrip("/")
    if not value.startswith(("http://", "https://")):
        value = "https://" + value
    return value


def _proxmox_headers(token_id: str, token_secret: str) -> dict[str, str]:
    return {
        "Authorization": f"PVEAPIToken={token_id}={token_secret}",
        "Accept": "application/json",
    }


def _proxmox_get(
    *,
    base_url: str,
    token_id: str,
    token_secret: str,
    verify_ssl: bool,
    path: str,
) -> Any:
    url = f"{_normalize_base_url(base_url)}{path}"
    try:
        response = httpx.get(
            url,
            headers=_proxmox_headers(token_id, token_secret),
            verify=verify_ssl,
            timeout=8.0,
            follow_redirects=True,
        )
        response.raise_for_status()
        payload = response.json()
        return payload.get("data")
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        if status in (401, 403):
            raise HomelabError(
                f"Proxmox hat den API-Token abgelehnt (HTTP {status}). "
                "Pruefe Token-ID, Secret und Berechtigungen."
            ) from exc
        raise HomelabError(f"Proxmox API antwortet mit HTTP {status}.") from exc
    except httpx.ConnectError as exc:
        raise HomelabError(
            "Proxmox ist nicht erreichbar. Pruefe URL, Port 8006, Routing und Firewall."
        ) from exc
    except httpx.TimeoutException as exc:
        raise HomelabError("Proxmox API Timeout.") from exc
    except (ValueError, TypeError) as exc:
        raise HomelabError("Proxmox hat keine gueltige JSON-Antwort geliefert.") from exc


def test_proxmox_connection(
    *,
    base_url: str,
    token_id: str,
    token_secret: str,
    verify_ssl: bool,
) -> dict[str, Any]:
    version = _proxmox_get(
        base_url=base_url,
        token_id=token_id,
        token_secret=token_secret,
        verify_ssl=verify_ssl,
        path="/api2/json/version",
    ) or {}
    resources = _proxmox_get(
        base_url=base_url,
        token_id=token_id,
        token_secret=token_secret,
        verify_ssl=verify_ssl,
        path="/api2/json/cluster/resources",
    ) or []
    return {
        "version": version.get("version"),
        "release": version.get("release"),
        "resource_count": len(resources),
    }


def _ratio(value: Any, maximum: Any) -> float:
    try:
        value_f = float(value or 0)
        max_f = float(maximum or 0)
        return value_f / max_f if max_f > 0 else 0.0
    except (TypeError, ValueError):
        return 0.0


def _resource_status(value: Any) -> str:
    return str(value or "unknown").lower()


def fetch_proxmox_snapshot(integration: HomelabIntegration) -> ProxmoxSnapshot:
    token_secret = decrypt_secret(integration.secret_encrypted)
    version_data = _proxmox_get(
        base_url=integration.base_url,
        token_id=integration.token_id,
        token_secret=token_secret,
        verify_ssl=integration.verify_ssl,
        path="/api2/json/version",
    ) or {}
    resources = _proxmox_get(
        base_url=integration.base_url,
        token_id=integration.token_id,
        token_secret=token_secret,
        verify_ssl=integration.verify_ssl,
        path="/api2/json/cluster/resources",
    ) or []

    nodes: list[dict[str, Any]] = []
    guests: list[dict[str, Any]] = []
    storages: list[dict[str, Any]] = []

    for item in resources:
        kind = item.get("type")
        if kind == "node":
            nodes.append({
                "node": item.get("node") or item.get("id") or "unknown",
                "status": _resource_status(item.get("status")),
                "cpu_ratio": _ratio(item.get("cpu"), 1),
                "cpu_cores": int(item.get("maxcpu") or 0),
                "memory_used": int(item.get("mem") or 0),
                "memory_total": int(item.get("maxmem") or 0),
                "memory_ratio": _ratio(item.get("mem"), item.get("maxmem")),
                "disk_used": int(item.get("disk") or 0),
                "disk_total": int(item.get("maxdisk") or 0),
                "disk_ratio": _ratio(item.get("disk"), item.get("maxdisk")),
                "uptime": int(item.get("uptime") or 0),
            })
        elif kind in ("qemu", "lxc"):
            guests.append({
                "vmid": int(item.get("vmid") or 0),
                "name": item.get("name") or f"{kind}-{item.get('vmid', '?')}",
                "type": kind,
                "node": item.get("node") or "-",
                "status": _resource_status(item.get("status")),
                "cpu_ratio": _ratio(item.get("cpu"), 1),
                "cpu_cores": int(item.get("maxcpu") or 0),
                "memory_used": int(item.get("mem") or 0),
                "memory_total": int(item.get("maxmem") or 0),
                "memory_ratio": _ratio(item.get("mem"), item.get("maxmem")),
                "disk_used": int(item.get("disk") or 0),
                "disk_total": int(item.get("maxdisk") or 0),
                "uptime": int(item.get("uptime") or 0),
                "template": bool(item.get("template")),
            })
        elif kind == "storage":
            storages.append({
                "storage": item.get("storage") or item.get("id") or "unknown",
                "node": item.get("node") or "-",
                "status": _resource_status(item.get("status")),
                "used": int(item.get("disk") or item.get("used") or 0),
                "total": int(item.get("maxdisk") or item.get("total") or 0),
                "usage_ratio": _ratio(
                    item.get("disk") if item.get("disk") is not None else item.get("used"),
                    item.get("maxdisk") if item.get("maxdisk") is not None else item.get("total"),
                ),
            })

    nodes.sort(key=lambda item: item["node"])
    guests.sort(key=lambda item: (item["status"] != "running", item["vmid"]))
    storages.sort(key=lambda item: (item["node"], item["storage"]))

    return ProxmoxSnapshot(
        version=str(version_data.get("version") or version_data.get("release") or "") or None,
        nodes=nodes,
        guests=guests,
        storages=storages,
    )


def check_service(service: HomelabService) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        response = httpx.get(
            service.url,
            timeout=float(max(1, min(service.timeout_seconds, 20))),
            follow_redirects=True,
            verify=False if service.allow_insecure_tls else True,
        )
        latency_ms = int((time.perf_counter() - started) * 1000)
        reachable = response.status_code < 500
        return {
            "id": service.id,
            "name": service.name,
            "url": service.url,
            "kind": service.kind,
            "status": "online" if reachable else "degraded",
            "http_status": response.status_code,
            "latency_ms": latency_ms,
            "error": None,
        }
    except Exception as exc:
        return {
            "id": service.id,
            "name": service.name,
            "url": service.url,
            "kind": service.kind,
            "status": "offline",
            "http_status": None,
            "latency_ms": int((time.perf_counter() - started) * 1000),
            "error": str(exc)[:220],
        }



def check_services(services: list[HomelabService]) -> list[dict[str, Any]]:
    if not services:
        return []
    with ThreadPoolExecutor(max_workers=min(8, len(services))) as pool:
        return list(pool.map(check_service, services))


def homelab_context(db: Session, query: str) -> str:
    normalized = query.lower()
    keywords = (
        "homelab", "proxmox", "vm", "lxc", "container", "server", "storage",
        "dienst", "service", "offline", "online", "systemstatus", "infrastruktur",
    )
    if not any(word in normalized for word in keywords):
        return ""

    lines = ["HOMELAB-LIVE-STATUS:"]
    integration = db.query(HomelabIntegration).filter(
        HomelabIntegration.provider == "proxmox",
        HomelabIntegration.enabled.is_(True),
    ).first()

    if integration is None:
        lines.append("- Proxmox: nicht verbunden")
    else:
        try:
            snapshot = fetch_proxmox_snapshot(integration)
            online_nodes = sum(1 for item in snapshot.nodes if item["status"] == "online")
            running = sum(1 for item in snapshot.guests if item["status"] == "running")
            stopped = sum(1 for item in snapshot.guests if item["status"] == "stopped")
            lines.append(
                f"- Proxmox {snapshot.version or ''}: {online_nodes}/{len(snapshot.nodes)} Nodes online, "
                f"{running} Gaeste running, {stopped} stopped"
            )
            for node in snapshot.nodes[:4]:
                lines.append(
                    f"  Node {node['node']}: {node['status']}, CPU {node['cpu_ratio']*100:.0f}%, "
                    f"RAM {node['memory_ratio']*100:.0f}%, Disk {node['disk_ratio']*100:.0f}%"
                )
            for guest in snapshot.guests[:16]:
                lines.append(
                    f"  {guest['type'].upper()} #{guest['vmid']} {guest['name']}: {guest['status']} auf {guest['node']}"
                )
        except HomelabError as exc:
            lines.append(f"- Proxmox: Fehler: {exc}")

    services = db.query(HomelabService).filter(HomelabService.enabled.is_(True)).order_by(HomelabService.name).all()
    for service, result in zip(services[:12], check_services(services[:12])):
        detail = f"HTTP {result['http_status']}" if result["http_status"] is not None else (result["error"] or "nicht erreichbar")
        lines.append(f"- Service {service.name}: {result['status']} ({detail}, {result['latency_ms']} ms)")

    return "\n".join(lines)
