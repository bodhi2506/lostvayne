"""What was seen on the screen is spoken by this PC and never goes to a cloud model or into the memory."""

from __future__ import annotations

import sys
from types import SimpleNamespace

import numpy as np
import pytest

from ultron import ultron_voice as v


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(v, "get_config_dir", lambda: tmp_path)
    sent = []
    monkeypatch.setitem(sys.modules, "edge_tts", SimpleNamespace(Communicate=lambda text, *a, **k: sent.append(text) or 1 / 0))
    monkeypatch.setattr(v, "offline", lambda text, *a: (np.zeros(10, np.float32), 22050))
    return sent


def test_every_private_sentence_stays_here(home):
    marked = v.private("Your bank page is open. It shows 200! Shall I go on?")
    for sentence in marked.split(" "):
        assert "bank" not in sentence or v.PRIVATE in marked
    parts = [p for p in __import__("re").split(r"(?<=[.!?])\s+", marked)]
    assert len(parts) == 3 and all(p.startswith(v.PRIVATE) for p in parts)
    for p in parts:
        v.synth(p, "en-US-GuyNeural")
    assert home == []
    with pytest.raises(ZeroDivisionError):
        v.synth("It is four o'clock.", "en-US-GuyNeural")
    assert home == ["It is four o'clock."]


def test_the_voice_of_this_pc_sends_nothing(home):
    v.choose({"voice": v.LOCAL})
    v.synth("Good evening.")
    assert home == []


def test_only_known_voices_and_sound_values():
    assert v.choose({"voice": "nonsense", "fx": 7, "rate": -90}) == {"voice": v.VOICE, "fx": 1.0, "rate": -30}
    assert v.choose({"voice": "en-GB-RyanNeural", "fx": True, "rate": "fast"}) == {"voice": "en-GB-RyanNeural", "fx": 1.0, "rate": -30}


def test_a_cloud_model_only_learns_that_there_was_an_answer(monkeypatch):
    from ultron.server import ultron_brain as brain

    seen = []

    def model(messages, name=""):
        seen.append(str(messages))
        yield "Fine."
        return {"role": "assistant", "content": "Fine."}

    monkeypatch.setattr(brain, "_chat_stream", model)
    monkeypatch.setattr(brain, "_instant", lambda conv, said: None)
    history = [{"role": "user", "content": "What is on my screen?"}, {"role": "assistant", "content": v.private("A letter to Riya. It is long.")}]
    list(brain.reply_events("p", [*history, {"role": "user", "content": "Tell me something nice about the sea please"}]))
    assert seen and "Riya" not in "".join(seen) and "stays on this PC" in seen[0]


def test_a_look_at_the_screen_is_marked(monkeypatch):
    from ultron.server import ultron_brain as brain

    tool = SimpleNamespace(NAMES={"read_screen"}, run=lambda *a: {"final": "A letter. It is long."})
    monkeypatch.setattr(brain, "_modules", lambda: (tool,))
    monkeypatch.setattr(brain, "log_action", lambda *a: None)
    assert "letter" not in brain._run_tool("q", "read_screen", {}, "what is on my screen")
    assert brain._FINAL.pop("q").count(v.PRIVATE) == 2
