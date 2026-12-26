"""Hold the hotkey, speak, let go. And the small status at the top of the screen."""

from __future__ import annotations

import sys
import time
from types import SimpleNamespace

import numpy as np
import pytest

from ultron.circle import Circle

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")


class Stream:
    def __init__(self, app, esc_at=None):
        self.n, self.app, self.esc_at = 0, app, esc_at

    def read(self, size):
        self.n += 1
        return np.full((size, 1), 3000, np.int16), False


@pytest.fixture
def ears(monkeypatch):
    from ultron import ultron_desktop as d

    said, states = [], []
    mouth = SimpleNamespace(stop=lambda: said.append("quiet"), chime=lambda: None, recent="", voiced="", last_spoke=0.0, speaking=False)
    app = SimpleNamespace(s={"listening": True}, mouth=mouth, conversing=False, holding=True, set_state=states.append, level=0.0, words="", release=10, circle=Circle())
    e = d.Ears.__new__(d.Ears)
    e.app, e.turns = app, 5
    e._dispatch = lambda text, keep=False: said.append(text)
    e._end = lambda why: said.append("end")
    e._hold = lambda: said.append("hold")
    e._transcribe = lambda stt, audio: said.append(round(len(audio) / d.CHUNK)) or app.text
    app.text, e.said, e.states = "What is the time?", said, states
    e.stream = Stream(app)
    app.key_down = lambda: e.stream.n < app.release
    monkeypatch.setattr(d, "is_voice", lambda audio: True)
    monkeypatch.setattr(d.ctypes.windll.user32, "GetAsyncKeyState", lambda k: 0x8000 if e.stream.esc_at and e.stream.n >= e.stream.esc_at else 0, raising=False)
    return e


def test_what_is_said_while_the_key_is_down_is_the_question(ears):
    assert ears._held(ears.stream, None)
    assert ears.said == ["quiet", 12, "What is the time?"], "all of it, and a little more for the last syllable"
    assert ears.states == ["hearing", "thinking"] and ears.app.conversing and not ears.app.holding and ears.turns == 0
    assert ears.app.level > 0.9 and ears.app.words == "What is the time?"


def test_a_tap_is_still_only_a_call(ears):
    ears.app.release = 2
    assert not ears._held(ears.stream, None) and ears.said == [] and ears.states == []


def test_esc_throws_it_away(ears):
    ears.stream.esc_at = 6
    assert ears._held(ears.stream, None) and ears.said == ["quiet"] and ears.states[-1] == "idle"


@pytest.mark.parametrize("why", ["silence", "mute"])
def test_nothing_is_written_down_without_a_voice(ears, monkeypatch, why):
    from ultron import ultron_desktop as d

    if why == "mute":
        ears.app.s["listening"] = False
    else:
        monkeypatch.setattr(d, "is_voice", lambda audio: False)
    assert ears._held(ears.stream, None) and ears.said == ["quiet"] and ears.states[-1] == "idle"


@pytest.mark.parametrize("text, what", [("Stop.", "end"), ("Wait a sec.", "hold"), ("Yes.", "Yes."), ("", None)])
def test_orders_mean_the_same_with_the_key(ears, text, what):
    ears.app.text = text
    ears._held(ears.stream, None)
    assert ears.said[2:] == ([what] if what else [])


def test_the_status_shows_only_while_something_happens(monkeypatch):
    import tkinter as tk

    from ultron.pill import Pill

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no screen")
    root.withdraw()
    try:
        app = SimpleNamespace(s={}, state="idle", level=0.5, words="Open Chrome", mode={"accent": "#ff4632"}, asked=lambda: False)
        p = Pill(app, root, 1.0)
        front = p.glass.u.GetForegroundWindow()
        p.step()
        assert not p.shown
        app.state = "hearing"
        for _ in range(6):
            p.step()
        style = p.glass.u.GetWindowLongW(p.glass.hwnd, -20)
        assert p.shown and style & 0x20 and style & 0x08000000, "clicks go through it, and it never takes the keyboard"
        assert p.glass.u.GetForegroundWindow() == front
        app.state, p.seen = "idle", time.time() - 5
        for _ in range(8):
            p.step()
        assert not p.shown
        app.asked = lambda: True
        p.step()
        assert p.state == "waiting"
        app.s["pill"], p.seen = False, 0
        for _ in range(8):
            p.step()
        assert not p.shown
    finally:
        root.destroy()


def test_the_log_forgets_what_was_said_after_a_week(tmp_path):
    from ultron.ultron_desktop import forget_words

    log, now = tmp_path / "desktop.log", time.time()
    day = lambda back: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now - back * 86400))  # noqa: E731
    lines = [f"{day(9)},1 INFO x: Heard: my secret", f"{day(9)},1 INFO x: Ears ready", f"{day(8)},1 INFO x: Wake check: 'a film' -> no",
             f"{day(8)},1 INFO x: Heard with the key held: a", f"{day(1)},1 INFO x: Heard: today", "  a line of an error"]  # fmt: skip
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    forget_words(log)
    left = log.read_text(encoding="utf-8")
    assert "secret" not in left and "a film" not in left and "Ears ready" in left and "today" in left and "of an error" in left
    forget_words(tmp_path / "none.log")


def test_every_state_can_be_drawn():
    from ultron import pill

    for state in pill.LABELS:
        a = pill.draw(state, "x" * 200, 1.0, 3, (255, 0, 0)).astype(int)
        assert a.shape == (pill.H, pill.W, 4) and a[..., 3].max() > 200 and (a[..., :3] <= a[..., 3:] + 1).all()
    assert pill._colour("nonsense") == pill._colour(None) == (255, 70, 50)
