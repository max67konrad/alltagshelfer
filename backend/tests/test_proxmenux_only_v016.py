"""Contract tests for the ProxMenux-only assistant context.

No real network, database, credentials, or Proxmox connection is needed.
"""
from unittest.mock import Mock

from app.services import proxmenux_context as context


def test_irrelevant_question_makes_no_monitor_requests(monkeypatch):
    summary = Mock(side_effect=AssertionError("unexpected monitor read"))
    monkeypatch.setattr(context, "get_summary", summary)
    assert context.homelab_context(None, "Was steht heute in meinem Kalender?") == ""
    summary.assert_not_called()


def test_proxmenux_only_summary_and_guests(monkeypatch):
    monkeypatch.setattr(context, "get_summary", lambda: {
        "configured": True, "online": True,
        "system": {"cpu_usage": 8.5, "memory_usage": 42.0},
        "errors": [{"title": "Update verfügbar", "token": "never-show-me"}],
    })
    monkeypatch.setattr(context, "get_details", lambda: {
        "guests": [
            {"vmid": 100, "name": "wireguard", "type": "lxc", "status": "running", "secret": "never-show-me"},
            {"vmid": 105, "name": "gaming", "type": "qemu", "status": "stopped"},
        ],
        "section_errors": {},
    })
    response = context.homelab_context(None, "Wie geht es meinem Proxmox Homelab?")
    assert "ProxMenux" in response
    assert "8.5" in response
    assert "42.0" in response
    assert "2 insgesamt, 1 laufend" in response
    assert "wireguard" in response
    assert "gaming" in response
    assert "never-show-me" not in response


def test_not_configured_and_offline_never_try_details(monkeypatch):
    detail_reader = Mock(side_effect=AssertionError("must not run"))
    monkeypatch.setattr(context, "get_details", detail_reader)
    monkeypatch.setattr(context, "get_summary", lambda: {"configured": False, "online": False})
    assert "nicht eingerichtet" in context.homelab_context(None, "Status Homelab")
    monkeypatch.setattr(context, "get_summary", lambda: {"configured": True, "online": False})
    assert "offline" in context.homelab_context(None, "Status Homelab")
    detail_reader.assert_not_called()


def test_missing_guest_section_does_not_invent_running_guests(monkeypatch):
    monkeypatch.setattr(context, "get_summary", lambda: {
        "configured": True, "online": True, "system": {},
        "errors": [],
    })
    monkeypatch.setattr(context, "get_details", lambda: {
        "section_errors": {"guests": "timeout"}, "guests": [],
    })
    result = context.homelab_context(None, "Welche VMs sind online?")
    assert "nicht verfügbar" in result
    assert "0 insgesamt" not in result
