"""Read-only Homelab context sourced exclusively from ProxMenux Monitor.

Avoid direct Proxmox API requests, database healthchecks and background polling.
The caller invokes this only when building a relevant AI response.
"""
from __future__ import annotations

import re
from typing import Any

from app.routes.proxmenux import get_details, get_summary

HOMELAB_WORDS = re.compile(
    r"\b(?:homelab|proxmox|proxmenux|vm|vms|lxc|container|server|storage|"
    r"dienste?|offline|online|systemstatus|infrastruktur|backup|backups|"
    r"monitor|virtualisierung)\b", re.IGNORECASE
)


def _metric(value: Any) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value:.1f}"
    return "unbekannt"


def homelab_context(_db: Any, query: str) -> str:
    if not HOMELAB_WORDS.search(query):
        return ""

    try:
        summary = get_summary()
    except Exception:
        return "HOMELAB (ProxMenux): Monitoring momentan nicht verfügbar."

    if not summary.get("configured"):
        return "HOMELAB (ProxMenux): Monitor nicht eingerichtet."
    if not summary.get("online"):
        return "HOMELAB (ProxMenux): Monitor offline; Live-Daten unbekannt."

    system = summary.get("system") or {}
    warnings = summary.get("errors") or []
    lines = [
        "HOMELAB (ProxMenux read-only, Live-Daten):",
        f"- CPU: {_metric(system.get('cpu_usage'))}; RAM: {_metric(system.get('memory_usage'))}",
        f"- Aktive Warnungen: {len(warnings)}",
    ]
    for warning in warnings[:5]:
        if isinstance(warning, dict):
            title = str(warning.get("title") or warning.get("category") or "Warnung")
        else:
            title = str(warning)
        lines.append(f"- Warnung: {title[:100]}")

    try:
        details = get_details()
    except Exception:
        return "\n".join(lines + ["- VM-/LXC-Details zurzeit nicht verfügbar."])

    if details.get("section_errors", {}).get("guests"):
        lines.append("- VM-/LXC-Status nicht verfügbar.")
    else:
        guests = details.get("guests") or []
        running = sum(1 for guest in guests if guest.get("status") == "running")
        lines.append(f"- VMs und LXCs: {len(guests)} insgesamt, {running} laufend.")
        for guest in guests[:12]:
            kind = str(guest.get("type") or "Gast")[:8]
            name = str(guest.get("name") or "")[:75]
            state = str(guest.get("status") or "unbekannt")[:20]
            lines.append(f"- {kind} #{guest.get('vmid') or '?'} {name}: {state}")

    return "\n".join(lines)
