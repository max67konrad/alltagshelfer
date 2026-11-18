from __future__ import annotations

from types import SimpleNamespace

import app.services.homelab as homelab


def test_homelab_secret_roundtrip(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "test-internal-key")
    encrypted = homelab.encrypt_secret("super-secret-token")
    assert encrypted != "super-secret-token"
    assert homelab.decrypt_secret(encrypted) == "super-secret-token"


def test_fetch_proxmox_snapshot_parses_resources(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "test-internal-key")
    secret = homelab.encrypt_secret("secret")
    integration = SimpleNamespace(
        base_url="https://pve.example:8006",
        token_id="assistant@pve!homelab",
        secret_encrypted=secret,
        verify_ssl=False,
    )

    def fake_get(**kwargs):
        if kwargs["path"].endswith("/version"):
            return {"version": "9.0.8"}
        return [
            {
                "type": "node", "node": "pve", "status": "online", "cpu": 0.25,
                "maxcpu": 4, "mem": 4_000_000_000, "maxmem": 8_000_000_000,
                "disk": 20_000_000_000, "maxdisk": 100_000_000_000, "uptime": 3600,
            },
            {
                "type": "qemu", "vmid": 100, "name": "assistant", "node": "pve",
                "status": "running", "cpu": 0.1, "maxcpu": 2, "mem": 1_000_000_000,
                "maxmem": 2_000_000_000, "disk": 10, "maxdisk": 100, "uptime": 1200,
            },
            {
                "type": "storage", "storage": "local-lvm", "node": "pve",
                "status": "available", "disk": 50, "maxdisk": 100,
            },
        ]

    monkeypatch.setattr(homelab, "_proxmox_get", fake_get)
    snapshot = homelab.fetch_proxmox_snapshot(integration)
    assert snapshot.version == "9.0.8"
    assert snapshot.nodes[0]["cpu_ratio"] == 0.25
    assert snapshot.guests[0]["name"] == "assistant"
    assert snapshot.guests[0]["memory_ratio"] == 0.5
    assert snapshot.storages[0]["usage_ratio"] == 0.5
