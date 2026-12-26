"""The live notch: there while something happens, silent otherwise, and never in the way."""

from __future__ import annotations

import sys
import time
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
if sys.platform == "win32":
    from ultron import notch as n


@pytest.fixture
def made(monkeypatch):
    import tkinter as tk

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no screen")
    root.withdraw()
    did = []
    mouth = SimpleNamespace(now="", stop=lambda: did.append("quiet"))
    app = SimpleNamespace(s={"listening": True}, state="idle", level=0.5, words="", said="", mouth=mouth, mute=lambda: did.append("mute"),
                          mode={"name": "wrath", "beast": "dragon", "accent": "#ff2a1f", "title": "Assault Mode"}, asked=lambda: False, launch=None)  # fmt: skip
    k = n.Notch(app, root, 1.0, lambda: did.append("open"))
    k.at = (900.0, 500.0)
    monkeypatch.setattr(k, "_pointer", lambda: k.at)
    monkeypatch.setattr(k, "_covered", lambda: False)
    k.t = k.clock()
    monkeypatch.setattr(k, "clock", lambda: k.t)

    def steps(count=12):
        for _ in range(count):
            k.t += 0.05
            k.step()

    k.app, k.did, k.steps = app, did, steps
    k.through = lambda: bool(k.glass.u.GetWindowLongW(k.glass.hwnd, -20) & n.THROUGH)
    yield k
    root.destroy()


def test_it_opens_with_the_words_and_goes_back_to_an_ember(made):
    front = made.glass.u.GetForegroundWindow()
    made.steps()
    assert made.shown and (made.wide, made.high) == n.REST and made.through()
    made.app.state, made.app.words = "thinking", "What is the weather?"
    made.steps(20)
    assert made.view.title == "Thinking" and made.view.lines == ("“What is the weather?”",) and made.high > 50
    made.app.state, made.app.mouth.now = "speaking", "\u2063A letter is open."
    made.steps()
    assert made.view.lines == ("A letter is open.",), "without the private sign"
    made.app.asked, made.app.state = lambda: True, "follow"
    made.steps(2)
    assert made.view.title == "Say yes or no"
    made.app.asked, made.app.state, made.kept_at = lambda: False, "idle", 0
    made.steps(1)
    made.kept_at = 0
    made.steps(20)
    assert (made.wide, made.high) == n.REST and made.through() and made.glass.u.GetForegroundWindow() == front


def test_pushing_against_the_edge_opens_it_and_only_then_it_can_be_clicked(made, monkeypatch):
    made.steps()
    made._click(None)
    assert made.did == []
    made.at = (0.0, 0.0)
    made.steps(1)
    made.edge_at = time.time()  # however slow this computer is
    made.steps(1)
    assert not made.open, "not when the mouse only passes by"
    made.edge_at = time.time() - 1
    made.steps(20)
    assert made.open and not made.through() and made.view.buttons == n.BUTTONS
    for i, what in enumerate(("open", "mute", "quiet")):
        b = n.button_boxes(made.view, made.wide, made.high)[i]
        made.at = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        made._click(None)
        assert made.did[-1] == what
    made.at, made.inside_at = (600.0, 400.0), 0
    made.steps(20)
    assert not made.open and made.through()


def test_a_new_sin_is_announced(made):
    made.steps()
    made.app.mode = {"name": "pride", "beast": "lion", "accent": "#ffd25e", "title": "The Perfectionist"}
    made.steps(3)
    assert made.view.title == "Lion's Sin of Pride" and made.view.beast == "lion"
    made.sin_until = made.kept_at = 0
    made.steps(3)
    assert made.view.kind == "rest"


def test_starting_muted_a_film_and_switched_off(made, monkeypatch):
    launch = made.app.launch = SimpleNamespace(over=False, ready=False, text="Starting its mind")
    made.steps(3)
    assert made.view.lines == ("Starting its mind",)
    launch.ready = True
    made.steps(3)
    assert "ears" in made.view.lines[0]
    launch.over, made.kept_at = True, 0
    made.app.s["listening"] = False
    made.at, made.edge_at, made.inside_at = (0.0, 0.0), time.time() - 1, time.time()
    made.steps(3)
    assert made.view.title == "Muted" and made.view.buttons[1] == "Unmute"
    made.at, made.inside_at, made.kept_at = (600.0, 400.0), 0, 0
    monkeypatch.setattr(made, "_covered", lambda: True)
    made.steps(24)
    assert not made.shown, "nothing hangs into a film"
    made.app.s["pill"], made.app.state = False, "speaking"
    made.steps(3)
    assert not made.shown


def test_everything_can_be_drawn():
    views = [n.View(), *(n.View("text", s, t, ("x" * 300, "y")) for s, t in n.LABELS.items()), n.View("open", "", "Muted", ("a", "b"), n.BUTTONS, "goat", False), n.View("word", "hearing", "Listening", beast="unknown")]
    for v in views:
        for scale in (1.0, 1.25, 2.0):
            a = n.draw(v, *v.size, 1.0, 3, (255, 0, 0), scale).astype(int)
            assert a.shape == (round(n.H * scale), round(n.W * scale), 4) and a[..., 3].max() > 200 and (a[..., :3] <= a[..., 3:] + 1).all()
    assert n._colour("nonsense") == n._colour(None) == (255, 70, 50)
