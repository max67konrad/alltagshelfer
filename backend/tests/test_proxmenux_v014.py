"""Fast, network-free checks for the optional ProxMenux adapter."""
from unittest.mock import patch

import httpx

from app.routes import proxmenux


def reset_cache():
    proxmenux._cached = {}
    proxmenux._cache_until = 0
    proxmenux._history_cached = {"configured": False, "items": []}
    proxmenux._history_until = 0


def test_unconfigured_does_not_connect(monkeypatch):
    monkeypatch.delenv("PROXMENUX_URL", raising=False)
    monkeypatch.delenv("PROXMENUX_API_TOKEN", raising=False)
    reset_cache()
    with patch.object(proxmenux, "_read") as read:
        assert proxmenux.get_summary()["configured"] is False
        read.assert_not_called()


def test_summary_parallel_and_cached(monkeypatch):
    monkeypatch.setenv("PROXMENUX_URL", "http://192.168.178.2:8008")
    monkeypatch.setenv("PROXMENUX_API_TOKEN", "placeholder")
    reset_cache()
    values = {
        "/api/system": {"cpu_usage": 0.4},
        "/api/health/status": {"status": "healthy"},
        "/api/health/active-errors": [{"severity": "warning", "title": "RAM"}],
    }
    with patch.object(proxmenux, "_read", side_effect=lambda path: values[path]) as read:
        summary = proxmenux.get_summary()
        assert summary["online"] is True
        assert summary["system"]["cpu_usage"] == 0.4
        assert len(summary["errors"]) == 1
        assert proxmenux.get_summary() is summary
        assert read.call_count == 3


def test_timeout_fails_closed_and_avoids_repeat_requests(monkeypatch):
    monkeypatch.setenv("PROXMENUX_URL", "http://192.168.178.2:8008")
    monkeypatch.setenv("PROXMENUX_API_TOKEN", "placeholder")
    reset_cache()
    with patch.object(proxmenux, "_read", side_effect=httpx.ConnectTimeout("timeout")) as read:
        assert proxmenux.get_summary()["online"] is False
        assert "ProxMenux" in proxmenux.get_summary()["error"]
        assert read.call_count == 3
