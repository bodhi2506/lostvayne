"""What was seen on the screen is spoken by this PC and never goes to a cloud model or into the memory."""

from __future__ import annotations

import sys
from types import SimpleNamespace

import numpy as np
import pytest

from ultron import ultron_voice as v

REAL_OFFLINE = v.offline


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


@pytest.fixture
def kitten(tmp_path, monkeypatch):
    """A pretend Kitten voice. The real one is tried by scripts/offline_check.py."""
    (tmp_path / "voices.bin").write_bytes(b"x")
    monkeypatch.setenv("ULTRON_OFFLINE_VOICE", str(tmp_path))
    return tmp_path


def test_silence_or_a_fault_falls_back_to_the_voice_of_windows(kitten, monkeypatch):
    monkeypatch.setattr(v, "offline", REAL_OFFLINE)
    monkeypatch.setattr(v, "_windows", lambda text, rate: np.ones(500, np.float32))
    for bad in (lambda *a: (np.zeros(0, np.float32), 24000), lambda *a: 1 / 0):
        monkeypatch.setattr(v, "_kitten", bad)
        assert v.offline("Good evening.")[1] == 22050
    asked = []
    monkeypatch.setattr(v, "_kitten", lambda text, rate, speaker: asked.append((text, speaker)) or (np.ones(24000, np.float32), 24000))
    assert v.synth(v.private("Good evening."), "en-US-GuyNeural")[1] == 24000
    v.synth("Good evening.", v.LOCAL_WOMAN)
    assert asked == [("Good evening.", v.SPEAKERS[v.LOCAL]), ("Good evening.", v.SPEAKERS[v.LOCAL_WOMAN])]


def test_the_second_voice_of_this_pc_is_only_offered_with_the_model(kitten, monkeypatch):
    assert v.LOCAL_WOMAN in v.offered()
    monkeypatch.setenv("ULTRON_OFFLINE_VOICE", "")
    assert v.LOCAL_WOMAN not in v.offered() and v.LOCAL in v.offered()


def test_the_quiet_around_a_sentence_is_cut_off():
    x = np.concatenate([np.zeros(9000), np.full(5000, 0.3), np.zeros(9000)]).astype(np.float32)
    assert 5000 <= len(v._bare(x, 24000)) < 7500 and len(v._bare(np.zeros(100, np.float32), 24000)) == 0


def test_the_desktop_app_lets_the_server_speak_it(kitten, monkeypatch):
    if sys.platform != "win32":
        pytest.skip("Windows only")
    from ultron import ultron_desktop as d

    sent = []
    wav = v.wav_bytes(np.full(8000, 0.3, np.float32), 24000)
    monkeypatch.setattr(d, "_HTTP", SimpleNamespace(post=lambda url, json, timeout: sent.append(json) or SimpleNamespace(raise_for_status=lambda: None, content=wav)))
    m = d.Mouth.__new__(d.Mouth)
    assert m._from_server("It is late.", "en-US-GuyNeural") is None and sent == [], "an online voice is not asked for there"
    audio, sr = m._from_server(v.private("A letter is open."), "")
    assert sr == 24000 and len(audio) and v.PRIVATE in sent[0]["text"]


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
