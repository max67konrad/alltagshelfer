"""Small, explicitly allowlisted diagnostic functions for the Alltagshelfer VM.

No arbitrary shell execution, user-provided paths or URLs, docker exec, logs,
credential access, environment dumping, service restarts or deploy actions.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

APP_DIR = Path("/opt/ideas-ai")
ALLOWED_SERVICES = frozenset({
    "api", "frontend", "db", "calendar-sync", "push-worker", "telegram-bot",
})
MAX_OUTPUT = 48_000


def parse_compose_ps(text: str) -> list[dict[str, str]]:
    """Parse Docker Compose JSON or JSON-lines; return only safe status fields."""
    rows: list[dict[str, Any]] = []
    stripped = text.strip()
    if not stripped:
        return []
    try:
        payload = json.loads(stripped)
        if isinstance(payload, list):
            rows = [item for item in payload if isinstance(item, dict)]
        elif isinstance(payload, dict):
            rows = [payload]
    except json.JSONDecodeError:
        for line in stripped.splitlines():
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(item, dict):
                rows.append(item)

    result: list[dict[str, str]] = []
    for row in rows:
        service = row.get("Service")
        if service not in ALLOWED_SERVICES:
            continue
        result.append({
            "service": str(service),
            "state": str(row.get("State") or "unknown")[:32],
            "health": str(row.get("Health") or "unknown")[:32],
        })
    return sorted(result, key=lambda item: item["service"])[:12]


def container_status(base: Path = APP_DIR) -> dict[str, Any]:
    """Fixed read-only Compose command. No shell and no untrusted arguments."""
    if not (base / "compose.yaml").is_file():
        return {"ok": False, "reason": "compose_file_missing", "services": []}

    # Do not forward CONTROL_PLANE_API_KEY or any other secret to Docker.
    minimal_env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": str(Path.home()),
        "LANG": "C.UTF-8",
    }
    try:
        proc = subprocess.run(
            ["docker", "compose", "ps", "--format", "json"],
            cwd=base, stdin=subprocess.DEVNULL,
            capture_output=True, text=True, timeout=8,
            env=minimal_env, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"ok": False, "reason": "docker_unavailable", "services": []}
    if proc.returncode != 0:
        # Never return raw Docker error output: it may include sensitive values.
        return {"ok": False, "reason": "compose_status_failed", "services": []}
    return {"ok": True, "services": parse_compose_ps(proc.stdout[:MAX_OUTPUT])}


def source_version(base: Path = APP_DIR) -> dict[str, str]:
    """Source files only; not a claim about the image currently running."""
    path = base / "frontend" / "package.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        version = str(payload.get("version") or "unbekannt")[:36]
        if not version.replace(".", "").replace("-", "").replace("+", "").isalnum():
            version = "unbekannt"
        return {"source_version": version, "note": "Quellcodeversion, nicht Docker-Image-Version"}
    except (OSError, ValueError, TypeError):
        return {"source_version": "unbekannt", "note": "Quellcodeversion nicht ermittelbar"}


def host_resources() -> dict[str, Any]:
    """Local host totals only; no system files or credentials are returned."""
    result: dict[str, Any] = {}
    try:
        disk = shutil.disk_usage("/")
        result["disk_total_gib"] = round(disk.total / 1024**3, 1)
        result["disk_free_gib"] = round(disk.free / 1024**3, 1)
    except OSError:
        result["disk"] = "unavailable"
    try:
        meminfo = Path("/proc/meminfo").read_text(encoding="utf-8")
        mem = {}
        for line in meminfo.splitlines():
            key, _, raw = line.partition(":")
            if key in {"MemTotal", "MemAvailable"}:
                mem[key] = int(raw.strip().split()[0])
        if "MemTotal" in mem:
            result["memory_total_gib"] = round(mem["MemTotal"] / 1024**2, 1)
        if "MemAvailable" in mem:
            result["memory_available_gib"] = round(mem["MemAvailable"] / 1024**2, 1)
    except (OSError, ValueError, IndexError):
        result["memory"] = "unavailable"
    return result
