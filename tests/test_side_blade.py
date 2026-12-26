"""The sword beside the mouse: there when it is wanted, soft in its movement, and never in the way."""

from __future__ import annotations

import sys
import time
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
if sys.platform == "win32":
    from ultron import side_blade as b


def test_it_follows_softly_and_arrives():
    for dt in (0.015, 0.05):  # fast and slow computers
        s, far = b.Spring(), 0.0
        s.jump(0, 0)
        for _ in range(round(0.12 / dt)):
            s.step(400, 100, dt)
        assert 100 < s.x < 480
        for _ in range(round(1.0 / dt)):
            s.step(400, 100, dt)
            far = max(far, s.x)
        assert abs(s.x - 400) < 0.5 and abs(s.y - 100) < 0.5 and far < 460


@pytest.fixture
def blade(monkeypatch):
    import tkinter as tk

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no screen")
    root.withdraw()
    root.update()
    circle = SimpleNamespace(trace=None, busy=False, start=None, answer=None)
    app = SimpleNamespace(s={}, state="idle", level=0.5, keys=SimpleNamespace(active=False), circle=circle, by_keys=False, mode={"accent": "#ff2a1f"})
    k = b.SideBlade(app, root, 1.0)
    k.app, k.where = app, (300, 300)
    monkeypatch.setattr(k, "_pointer", lambda: k.where)

    def run(seconds=0.4):
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            wait = k.step()
            root.update()
            time.sleep(wait / 1000)
        return k.shown

    k.run = run
    yield k
    root.destroy()


def place(k):
    r = b.wt.RECT()
    b.ctypes.windll.user32.GetWindowRect(k.glass.hwnd, b.ctypes.byref(r))
    return (r.left + r.right) / 2, (r.top + r.bottom) / 2


def test_with_the_keys_it_comes_and_stays_until_it_has_answered(blade, monkeypatch):
    monkeypatch.setattr(b, "AFTER_S", 0.2)
    u, app = b.ctypes.windll.user32, blade.app
    front = u.GetForegroundWindow()
    assert not blade.run(0.1)
    app.keys.active = True
    assert blade.run(0.1) and blade._kind()[0] == "rest", "no flame before the microphone is open"
    app.state = "hearing"
    assert blade.run(0.6) and blade._kind()[0] == "listen"
    x, y = place(blade)
    assert abs(x - 333) < 3 and abs(y - 325) < 3, "beside the mouse"
    style = u.GetWindowLongW(blade.glass.hwnd, -20)
    assert style & 0x20 and style & 0x08000000 and u.GetForegroundWindow() == front
    app.circle.trace = SimpleNamespace(kind="loop")
    blade.run(0.5)
    x, y = place(blade)
    assert blade._kind()[0] == "pen" and abs(x - 303) < 3 and abs(y - 303) < 3, "its point is at the mouse"
    app.keys.active, app.circle.trace, app.by_keys, app.state = False, None, True, "thinking"
    assert blade.run(0.5) and blade._kind()[0] == "think"
    app.state = "speaking"
    assert blade.run(0.3) and blade._kind()[0] == "speak"
    app.state = "idle"
    assert not blade.run(0.9)


def test_always_and_never(blade):
    blade.app.s["blade"] = "always"
    assert blade.run(0.4) and blade.step() <= 45
    blade.where = None
    assert not blade.run(0.4), "a film or a game hides the mouse, and this with it"
    blade.where = (500, 200)
    assert blade.run(0.3)
    blade.app.circle.start, blade.app.circle.answer = (1, 1), object()
    assert not blade.run(0.4), "it has flown to a button"
    blade.app.circle.start = None
    blade.app.s["blade"], blade.app.keys.active = "never", True
    assert not blade.run(0.4)


def test_when_nothing_is_wanted_it_costs_nothing(blade):
    assert blade.step() == 40 and not blade.shown


def test_every_mood_can_be_drawn():
    for kind in ("rest", "listen", "think", "speak", "pen"):
        for scale in (1.0, 1.5):
            a = b.picture(kind, 5, (255, 42, 31), scale).astype(int)
            assert a.shape == (round(b.SIZE * scale), round(b.SIZE * scale), 4) and a[..., 3].max() > 240 and (a[..., :3] <= a[..., 3:] + 1).all()
