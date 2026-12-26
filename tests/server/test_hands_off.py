"""The model may use the mouse and keyboard, but never where that would run a command or give a permission."""

from __future__ import annotations

import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")

from ultron.server import desktop_control as dc  # noqa: E402


@pytest.fixture
def screen(monkeypatch):
    """A pretend window; records every real key, click and letter that would have gone out."""
    out: list = []
    state = SimpleNamespace(exe="notepad", front=1, sends="")
    win = SimpleNamespace(NativeWindowHandle=1, Name="Window", ClassName="X")
    monkeypatch.setattr(dc, "on_uia_thread", lambda fn, *a, **k: fn(*a))
    monkeypatch.setattr(dc, "_window", lambda app: win)
    monkeypatch.setattr(dc, "focus", lambda hwnd: out.append(("focus", hwnd)) or True if state.exe != "notepad" else True)
    monkeypatch.setattr(dc, "_enter_sends", lambda win: state.sends)
    monkeypatch.setattr(dc, "press", lambda keys: out.append(("press", keys)))
    monkeypatch.setattr(dc, "click_at", lambda x, y, **k: out.append(("click", x, y)))
    monkeypatch.setattr(dc, "type_text", lambda text, *a: out.append(("type", text)))
    monkeypatch.setattr(dc, "_find", lambda w, name: dc._El(name, "Button", 5, 6, False))
    names = {1: lambda: state.exe, 2: lambda: "windowsterminal"}
    monkeypatch.setattr(dc.psutil, "Process", lambda pid: SimpleNamespace(name=lambda: names[state.front]() + ".exe"))
    return SimpleNamespace(out=out, state=state)


@pytest.mark.parametrize("exe", ["cmd", "powershell", "WindowsTerminal", "regedit", "claude", "python", "pythonw"])
@pytest.mark.parametrize(
    "tool, args",
    [("desktop_click", {"name": "OK"}), ("desktop_type", {"text": "del *"}), ("desktop_keys", {"keys": "enter"})],
)
def test_commands_and_permissions_stay_with_the_user(screen, exe, tool, args):
    screen.state.exe = exe
    answer = dc.run(tool, {**args, "app": "x"}, "")
    assert isinstance(answer, str) and ("won't" in answer or "don't" in answer)
    assert screen.out == []


@pytest.mark.parametrize("action, args", [("keys", {"keys": "alt+f4"}), ("click", {"name": "Yes"})])
def test_not_even_after_a_yes(screen, action, args):
    screen.state.exe = "claude"
    dc.execute(action, {**args, "app": "x"})
    assert [o for o in screen.out if o[0] != "focus"] == []


def test_a_window_that_jumps_in_front_gets_nothing(screen, monkeypatch):
    # The app asked for is fine, but a terminal has taken the keyboard since.
    real = dc._hands_off
    monkeypatch.setattr(dc, "_hands_off", lambda hwnd: "" if hwnd == 1 else real(hwnd))
    monkeypatch.setattr(dc, "_user32", SimpleNamespace(**{n: getattr(dc._user32, n) for n in (
        "GetWindowTextLengthW", "GetWindowTextW", "GetWindowThreadProcessId")}, GetForegroundWindow=lambda: 2))  # fmt: skip
    screen.state.front = 2
    assert "command" in dc.run("desktop_type", {"text": "hello", "app": "x"}, "")
    assert screen.out == []


def test_enter_asks_first_where_it_would_send(screen):
    screen.state.sends = "the “Send” button"
    for keys in ("enter", "Return", "ctrl+enter"):
        assert "send" in dc.run("desktop_keys", {"keys": keys, "app": "x"}, "")["confirm"]
    assert screen.out == []
    screen.state.sends = ""
    assert "Pressed" in dc.run("desktop_keys", {"keys": "enter", "app": "x"}, "")


def test_ordinary_apps_still_work(screen):
    assert "Clicked" in dc.run("desktop_click", {"name": "Bold", "app": "x"}, "")
    assert "Typed" in dc.run("desktop_type", {"text": "hello", "app": "x"}, "")
    assert "Pressed" in dc.run("desktop_keys", {"keys": "ctrl+b", "app": "x"}, "")
    assert [o[0] for o in screen.out] == ["click", "type", "press"]


@pytest.mark.parametrize("keys", ["alt+f4", "f4+alt", "Control + W", "del", "shift+del"])
def test_risky_keys_ask_in_any_spelling(screen, keys):
    assert "confirm" in dc.run("desktop_keys", {"keys": keys, "app": "x"}, "")
    assert screen.out == []


def test_it_recognises_a_real_approval_popup():
    """Not a pretend one: a pop-up like Lostvayne's, made by a real Python process."""
    title = "Lostvayne permission test"
    code = f"import ctypes; ctypes.windll.user32.MessageBoxTimeoutW(None, 'test', {title!r}, 0x41000, 0, 8000)"
    popup = subprocess.Popen([sys.executable, "-c", code], creationflags=0x08000000)
    try:
        hwnd = 0
        for _ in range(60):
            if hwnd := dc._user32.FindWindowW(None, title):
                break
            time.sleep(0.1)
        assert hwnd, "the pop-up did not appear"
        assert "give permission" in dc._hands_off(hwnd)
    finally:
        popup.kill()
