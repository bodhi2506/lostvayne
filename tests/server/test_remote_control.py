"""Voice remote control: sentences are understood in code, and only as commands."""

import sys

import pytest

if sys.platform != "win32":
    pytest.skip("Windows only", allow_module_level=True)

from ultron.server import pc_control
from ultron.server import remote_control as rc


@pytest.fixture(autouse=True)
def desk(monkeypatch):
    wins = [rc.Win(1, "Inbox - Google Chrome", "chrome"), rc.Win(2, "todo.txt", "notepad")]
    monkeypatch.setattr(rc, "open_windows", lambda: wins)
    monkeypatch.setattr(pc_control, "_start_menu_shortcuts", lambda: {})
    monkeypatch.setattr(pc_control, "_match_processes", lambda name: [])


@pytest.mark.parametrize(
    "said",
    ["is Chrome open", "Interview the car is my Chrome browser is opened or not?"],
)
def test_is_it_open(said):
    assert rc.instant(said).startswith("Yes, Chrome is open")


def test_not_open_and_list():
    assert "not open" in rc.instant("is calculator running?")
    assert "2 apps open" in rc.instant("what apps are open right now")


@pytest.mark.parametrize(
    ("said", "tool", "args"),
    [
        ("switch to chrome", "window_control", {"action": "show", "app": "chrome"}),
        ("minimize notepad", "window_control", {"action": "minimize", "app": "notepad"}),
        ("new tab in chrome", "quick_key", {"command": "new tab", "app": "chrome"}),
        ("scroll down", "quick_key", {"command": "scroll down", "app": ""}),
        ("close notepad", "close_app", {"name": "notepad"}),
    ],
)
def test_commands(said, tool, args):
    assert rc.instant(said) == (tool, args)


@pytest.mark.parametrize(
    "said",
    ["close the deal with Ravi", "are you open to ideas", "show me the weather", "open notepad"],
)
def test_other_talk_is_left_to_the_model(said):
    assert rc.instant(said) is None


def test_closing_always_asks_first(monkeypatch):
    class P:
        info = {"name": "notepad.exe"}

    monkeypatch.setattr(pc_control, "_match_processes", lambda name: [P()])
    assert "confirm" in pc_control.run("close_app", {"name": "notepad"}, "close notepad")
