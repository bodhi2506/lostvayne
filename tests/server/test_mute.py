"""One mute for the page, the widget and the hotkey."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from ultron.server import assistant_tools as tools
from ultron.server import ultron_brain as brain


CHECK = brain._check


@pytest.fixture(autouse=True)
def mic(monkeypatch):
    monkeypatch.setattr(brain, "_check", lambda request: None)
    monkeypatch.setitem(tools._MIC, "muted", False)
    monkeypatch.setitem(tools._MIC, "want", None)


def test_muting_on_the_page_reaches_the_dragon():
    assert brain.ultron_mute(None, on=True) == {"muted": True}
    assert brain.ultron_events(None, client="hud")["muted"] is True
    told = brain.ultron_events(None, client="desktop", muted=False)
    assert told["mute"] is True, "the dragon still has its microphone open"
    assert brain.ultron_events(None, client="desktop", muted=True)["mute"] is None, "done, nothing left to ask"
    assert tools.mic_muted()


def test_muting_on_the_dragon_reaches_the_page():
    brain.ultron_mute(None, on=True, client="desktop")
    assert brain.ultron_events(None, client="hud")["muted"] is True
    brain.ultron_mute(None, on=False)
    assert brain.ultron_events(None, client="desktop", muted=True)["mute"] is False
    assert not tools.mic_muted()


@pytest.mark.parametrize(
    "origin, host, fine",
    [
        ("http://127.0.0.1:8010", "127.0.0.1:8010", True),  # the page in Lostvayne's own window
        ("http://localhost:8010", "localhost:8010", True),
        (None, "127.0.0.1:8010", True),
        ("http://127.0.0.1:9999", "127.0.0.1:8010", False),  # another program's page on this PC
        ("https://evil.example", "127.0.0.1:8010", False),
        ("http://evil.example:8010", "evil.example:8010", False),  # a site that pretends to be this PC
        ("null", "127.0.0.1:8010", False),
    ],
)
def test_only_its_own_page_may_give_orders(origin, host, fine):
    request = SimpleNamespace(headers={"host": host, **({"origin": origin} if origin else {})})
    if fine:
        CHECK(request)
    else:
        with pytest.raises(HTTPException):
            CHECK(request)
