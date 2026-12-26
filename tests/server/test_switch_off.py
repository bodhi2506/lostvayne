"""Switching Lostvayne off: only as a whole sentence about itself, never when the PC is meant, and never from Telegram."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from ultron.server import assistant_tools, ultron_brain as brain


@pytest.mark.parametrize(
    "said, off",
    [("Switch yourself off", True), ("Hey Lostvayne, turn yourself off please.", True), ("Lost vein, shut yourself down", True), ("Turn off Lostvayne", True), ("quit Lostvayne now", True), ("Could you switch yourself off?", True),
     ("Shut down", False), ("Shut down my PC", False), ("Switch off the lights", False), ("Turn off Bluetooth", False), ("How do I switch Lostvayne off?", False), ("Close Chrome", False), ("Turn yourself off and open Chrome", False),
     ("Do not switch yourself off", False)],
)  # fmt: skip
def test_only_a_whole_sentence_about_itself(said, off):
    assert bool(brain._SWITCH_OFF.match(said)) is off


def test_the_app_hears_of_it_after_the_goodbye(monkeypatch):
    monkeypatch.setattr(brain, "_check", lambda *a, **k: None)
    monkeypatch.setitem(assistant_tools._OFF, "at", 0.0)
    assert brain.ultron_events(None, client="desktop")["off"] is False
    assistant_tools.switch_off(60)
    assert brain.ultron_events(None, client="desktop")["off"] is False, "the goodbye is still being spoken"
    assistant_tools.switch_off(-1)
    assert brain.ultron_events(None, client="desktop")["off"] is True


def test_telegram_cannot_do_it(monkeypatch):
    """reply_events is what Telegram uses. The off switch sits before it, in the route of this PC."""
    monkeypatch.setitem(assistant_tools._OFF, "at", 0.0)
    monkeypatch.setattr(brain, "_prefetch", lambda conv, said: None)
    monkeypatch.setattr(brain, "_chat_stream", lambda convo, name="": iter(["I cannot do that from here."]))
    list(brain.reply_events("telegram", [{"role": "user", "content": "Switch yourself off"}]))
    assert assistant_tools._OFF["at"] == 0.0


def test_quitting_ends_everything_once(monkeypatch):
    d = pytest.importorskip("ultron.ultron_desktop")
    did = []
    monkeypatch.setattr(d.subprocess, "run", lambda cmd, **k: did.append(cmd[0]))
    monkeypatch.setattr(d, "stop_services", lambda: did.append("services"))
    app = SimpleNamespace(done=False, mouth=SimpleNamespace(stop=lambda: did.append("quiet")), launch=SimpleNamespace(end=lambda: did.append("launch")), icon=SimpleNamespace(stop=lambda: did.append("icon")))
    d.UltronApp.quit(app)
    d.UltronApp.quit(app)
    assert did == ["quiet", "launch", "taskkill", "services", "icon"] and app.done
