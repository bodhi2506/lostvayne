"""Hold the hotkey, speak, let go."""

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
    app = SimpleNamespace(s={"listening": True}, mouth=mouth, conversing=False, holding=True, set_state=states.append, level=0.0, words="", release=10, circle=Circle(), keep_page_out=lambda: None, keys=SimpleNamespace(active=False, spoiled=False))
    app.ears_open = lambda: app.s["listening"]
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


def test_ctrl_alt_starts_at_once_with_the_first_syllable(ears):
    import numpy as np

    ears.app.keys.active = True
    first = [np.full(1280, 900, np.int16)] * 3
    assert ears._held(ears.stream, None, first) and ears.said == ["quiet", 3 + 10 + 2, "What is the time?"]


def test_a_shortcut_with_ctrl_alt_is_thrown_away(ears):
    ears.app.keys.active = ears.app.keys.spoiled = True
    assert ears._held(ears.stream, None) and ears.said == ["quiet"] and ears.states[-1] == "idle"


def test_what_was_said_before_a_pause_is_not_written_down_twice(ears):
    """A long sentence with a pause, then the keys are let go in silence: the text is there at once."""
    from concurrent.futures import ThreadPoolExecutor

    import numpy as np

    loud, quiet = np.full((1280, 1), 3000, np.int16), np.zeros((1280, 1), np.int16)
    ears.app.release, ears.app.keys.active, ears.pool, heard = 26, True, ThreadPoolExecutor(1), []

    def read(n):
        ears.stream.n += 1
        time.sleep(0.03)
        return (loud if ears.stream.n < 15 else quiet), False

    ears.stream.read = read
    ears._listen = lambda stt, sound, still, before: heard.append(len(sound)) or ("The whole question?", True)
    assert ears._held(ears.stream, None)
    assert ears.said == ["quiet", "The whole question?"] and len(heard) == 1, "never transcribed a second time"


@pytest.fixture
def muted(ears, monkeypatch):
    """Muted, with the held keys allowed to open the microphone."""
    from contextlib import contextmanager

    from ultron import ultron_desktop as d

    app, ears.mic = ears.app, []
    app.s.update(listening=False, hold_only=True)
    app.keys.active = True
    app.key_down = lambda: ears.stream.n < app.release or setattr(app.keys, "active", False)
    app.ears_open = lambda: d.UltronApp.ears_open(app)
    app.brain, app.hint = SimpleNamespace(busy=False), ("One moment", "", 9e9)

    @contextmanager
    def microphone(**_):
        ears.mic.append("open")
        yield ears.stream
        ears.mic.append("closed")

    @contextmanager
    def listening(stream, *_):
        yield stream

    monkeypatch.setattr(d.speaker, "microphone", microphone)
    monkeypatch.setattr(d, "Microphone", listening)
    monkeypatch.setattr(d, "pick_mic", lambda wanted: None)
    app.s.setdefault("mic", "")
    write = ears._transcribe
    ears._transcribe = lambda stt, audio: ears.mic.append("written down") or write(stt, audio)
    return ears


def test_muted_the_keys_open_the_microphone_only_while_they_are_held(muted):
    muted._muted(None)
    assert muted.said[-1] == "What is the time?", "what was said is answered, although it is muted again by then"
    assert muted.mic == ["open", "closed", "written down"], "closed before anything else is done"
    assert muted.app.hint[0] == "" and muted.states[0] == "paused" and muted.states[1] == "hearing"
    muted._muted(None)
    assert muted.mic.count("open") == 1 and muted.states[-1] == "paused"


def test_muted_without_that_permission_it_stays_closed(muted):
    muted.app.s["hold_only"] = False
    muted._muted(None)
    assert muted.mic == [] and muted.said == []


def test_muted_a_shortcut_opens_nothing_that_is_answered(muted):
    muted.app.keys.spoiled = True
    muted._muted(None)
    assert muted.mic == ["open", "closed"] and muted.said == ["quiet"]


def test_muted_it_still_shows_that_it_is_answering(muted):
    muted.app.keys.active = False
    for who, name in ((muted.app.brain, "thinking"), (muted.app.mouth, "speaking")):
        setattr(who, "busy" if name == "thinking" else "speaking", True)
        muted._muted(None)
        assert muted.states[-1] == name and muted.mic == []


@pytest.mark.parametrize("s, state, hint", [({"listening": True}, "hearing", ""), ({"listening": False, "hold_only": True}, None, "One moment"), ({"listening": False}, None, "Muted")])
def test_it_says_when_it_can_hear_you(monkeypatch, s, state, hint):
    from ultron import ultron_desktop as d

    monkeypatch.setattr(d, "expect", lambda: None)
    app = SimpleNamespace(s=s, keys=SimpleNamespace(active=True), hint=("", "", 0.0), state=None)
    app.set_state = lambda x: setattr(app, "state", x)
    app.ears_open = lambda: d.UltronApp.ears_open(app)
    d.UltronApp._keys_held(app)
    assert app.state == state and app.hint[0] == hint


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
