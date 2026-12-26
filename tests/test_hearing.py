"""A sentence with pauses is heard as a whole, and none of it is lost."""

from __future__ import annotations

import io

import numpy as np
import pytest
import soundfile as sf

from ultron import parakeet as p


@pytest.fixture
def ears(monkeypatch):
    """A recogniser that says how many seconds of sound it was given."""
    monkeypatch.setattr(p, "shared", lambda: "model")
    monkeypatch.setattr(p, "_alone", lambda model, audio, quiet: (f"{len(audio) / p.SR:.0f}s", True))
    p._turns.clear()

    def hear(seconds, turn=""):
        b = io.BytesIO()
        sf.write(b, np.full(int(seconds * p.SR), 0.1, np.float32), p.SR, format="WAV")
        return p.hear_upload(b.getvalue(), 0.0, turn)[0]

    return hear


def test_pieces_are_heard_together(ears):
    assert ears(3, "a") == "3s"
    assert ears(4, "a") == "7s" and p.heard_whole("a")
    assert ears(2, "b") == "2s", "another sentence"
    assert ears(2) == "2s" and not p.heard_whole("")


def test_long_speech_loses_nothing(ears):
    assert [ears(4, "a") for _ in range(5)] == ["4s", "8s", "12s", "12s 4s", "12s 8s"]
    assert ears(0.05, "a") == "12s 8s", "a click adds nothing and takes nothing away"


def test_pauses_do_not_use_up_the_room(ears):
    b = io.BytesIO()
    sf.write(b, np.full(3 * p.SR, 0.1, np.float32), p.SR, format="WAV")
    assert p.hear_upload(b.getvalue(), 1.35, "q")[0] == "2s"


def test_a_quiet_voice_is_raised_and_silence_is_not():
    quiet = np.sin(np.arange(p.SR) / 5).astype(np.float32) * 0.01
    up = p.louder(quiet)
    assert np.abs(up).max() == pytest.approx(0.01 * p.MOST, rel=0.05)
    loud = quiet * 90
    assert np.abs(p.louder(loud)).max() == pytest.approx(np.abs(loud).max()), "never made quieter, never clipped"


def test_music_is_not_heard_as_words():
    assert p._BABBLE.search("Claude Claude Claude Claude Claude Claude")
    assert p._BABBLE.search("la, la, la, la")
    assert not p._BABBLE.search("no no, stop") and not p._BABBLE.search("Tell Claude that Claude mode is on")


@pytest.mark.parametrize("said, order", [("Stop.", True), ("Wait a sec.", True), ("hold on please", True), ("One second", True), ("Stop the music in Chrome", False), ("wait for the download to finish and open it", False)])  # fmt: skip
def test_orders_that_cannot_wait(said, order):
    assert bool(p._ORDER.match(said)) is order
