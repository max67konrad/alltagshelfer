"""Integration contract tests: no live Proxmox or credentials required."""
import httpx
from unittest.mock import patch

from app.routes import proxmenux as pm


def reset():
    pm._cached = {}
    pm._cache_until = 0
    pm._summary_last_fetch = 0
    pm._history_until = 0
    pm._history_cached = {"configured": False, "items": []}
    pm._details_cached = {}
    pm._details_until = 0
    pm._details_last_fetch = 0


def configured(monkeypatch):
    monkeypatch.setenv("PROXMENUX_URL", "http://192.168.178.100:8008")
    monkeypatch.setenv("PROXMENUX_API_TOKEN", "super-secret-should-never-leak")
    reset()


def test_no_config_never_connects(monkeypatch):
    monkeypatch.delenv("PROXMENUX_URL", raising=False)
    monkeypatch.delenv("PROXMENUX_API_TOKEN", raising=False)
    reset()
    with patch.object(pm, "_read") as reader:
        assert pm.get_summary()["configured"] is False
        assert pm.get_details()["configured"] is False
        reader.assert_not_called()


def test_details_shapes_and_cache(monkeypatch):
    configured(monkeypatch)
    values = {
        "/api/info": {"hostname": "pve01", "pve_version": "9.0"},
        "/api/vms": {"vms": [{"vmid": 101, "name": "home-assistant", "status": "running", "type": "qemu", "network_secret": "do-not-return"},
                                {"vmid": 102, "name": "adguard", "status": "stopped", "type": "lxc"}]},
        "/api/backups": {"backups": [{"vmid": 101, "storage": "local", "size": 2048, "ctime": 1794340000, "password": "do-not-return"}]},
        "/api/health/details": {"categories": {"cpu": {"status": "ok"}, "memory": {"severity": "warning"}}},
        "/api/notifications/history?limit=12": {"history": [{"title": "LXC update", "message": "Package update", "severity": "INFO", "token": "do-not-return"}]},
    }
    with patch.object(pm, "_read", side_effect=lambda path: values[path]) as reader:
        details = pm.get_details()
        assert details["configured"] and details["online"]
        assert details["host"]["hostname"] == "pve01"
        assert len(details["guests"]) == 2
        assert details["guests"][0]["vmid"] == 101
        assert details["backups"][0]["size"] == 2048
        assert details["notifications"][0]["title"] == "LXC update"
        assert {x["name"] for x in details["health_categories"]} == {"cpu", "memory"}
        assert "do-not-return" not in str(details)
        assert pm.get_details() is details
        assert reader.call_count == 5


def test_details_one_failed_route_not_all_offline(monkeypatch):
    configured(monkeypatch)
    def read(path):
        if path == "/api/backups":
            raise httpx.HTTPStatusError("not found", request=httpx.Request("GET", "http://host"),
                                        response=httpx.Response(404, request=httpx.Request("GET", "http://host")))
        return {"hostname": "pve01"} if path == "/api/info" else []
    with patch.object(pm, "_read", side_effect=read):
        result = pm.get_details()
    assert result["online"]
    assert result["section_errors"]["backups"] == "unsupported"
    assert result["host"]["hostname"] == "pve01"


def test_summary_remains_online_if_health_endpoint_unsupported(monkeypatch):
    configured(monkeypatch)
    def read(path):
        if path == "/api/health/status":
            raise ValueError("upstream body should not appear")
        return {"cpu_usage": 25} if path == "/api/system" else []
    with patch.object(pm, "_read", side_effect=read):
        result = pm.get_summary()
    assert result["online"] is True
    assert result["system"]["cpu_usage"] == 25
    assert "upstream body" not in str(result)
    assert "health" in result["section_errors"]


def test_secrets_not_leaked_when_unauthorized(monkeypatch):
    configured(monkeypatch)
    req = httpx.Request("GET", "http://internal/api/system")
    error = httpx.HTTPStatusError("invalid token super-secret-should-never-leak", request=req,
                                   response=httpx.Response(401, request=req))
    with patch.object(pm, "_read", side_effect=error):
        summary = pm.get_summary()
        details = pm.get_details()
    assert summary["online"] is False
    assert "401" in summary["error"]
    assert "super-secret" not in str(summary) + str(details)
    assert all(x == "auth" for x in details["section_errors"].values())


def test_config_change_invalidates_cached_results(monkeypatch):
    configured(monkeypatch)
    with patch.object(pm, "_read", return_value={"cpu_usage": 7}) as reader:
        assert pm.get_summary()["system"]["cpu_usage"] == 7
        pm.get_summary()
        assert reader.call_count == 3
        monkeypatch.setenv("PROXMENUX_API_TOKEN", "new-token")
        pm.get_summary()
        assert reader.call_count == 6


def test_read_uses_bearer_get_without_redirect(monkeypatch):
    configured(monkeypatch)
    calls = []
    original_client = httpx.Client
    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"success": True, "data": {"hostname": "pve01"}})
    def fake_client(**kwargs):
        assert kwargs["follow_redirects"] is False
        return original_client(transport=httpx.MockTransport(handler), **kwargs)
    with patch.object(pm.httpx, "Client", side_effect=fake_client):
        result = pm._read("/api/info")
    assert result == {"hostname": "pve01"}
    assert calls[0].method == "GET"
    assert calls[0].headers["Authorization"] == "Bearer super-secret-should-never-leak"
    assert calls[0].url.path == "/api/info"


def test_bad_url_not_accepted(monkeypatch):
    monkeypatch.setenv("PROXMENUX_URL", "http://username:password@server.local:8008")
    monkeypatch.setenv("PROXMENUX_API_TOKEN", "something")
    assert pm._config() is None
    monkeypatch.setenv("PROXMENUX_URL", "javascript://example.local")
    assert pm._config() is None


def test_manual_refresh_has_short_cooldown(monkeypatch):
    configured(monkeypatch)
    with patch.object(pm, "_read", return_value={"cpu_usage": 21}) as reader:
        pm.get_summary()
        pm.get_summary(refresh=True)
        assert reader.call_count == 3
        pm._summary_last_fetch -= 6
        pm.get_summary(refresh=True)
        assert reader.call_count == 6
        pm.get_details()
        pm.get_details(refresh=True)
        assert reader.call_count == 11
        pm._details_last_fetch -= 6
        pm.get_details(refresh=True)
        assert reader.call_count == 16


def test_summary_sanitizes_raw_host_information(monkeypatch):
    configured(monkeypatch)
    raw = {
        "/api/system": {"cpu_usage": 41, "memory_usage": 22, "uptime": 5000, "credentials": "unexpected secret"},
        "/api/health/status": {"status": "ok", "internal_config": "unexpected secret"},
        "/api/health/active-errors": {"errors": [{"title": "Disk", "severity": "warning", "env": "unexpected secret"}]},
    }
    with patch.object(pm, "_read", side_effect=lambda path: raw[path]):
        result = pm.get_summary()
    assert result["online"]
    assert result["system"]["cpu_usage"] == 41
    assert "unexpected secret" not in str(result)
