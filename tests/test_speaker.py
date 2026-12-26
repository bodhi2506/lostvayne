"""Opening and closing sound from several threads at once once ended the whole program."""

from __future__ import annotations

import re
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from ultron import speaker


@pytest.fixture
def card(monkeypatch):
    """A sound card that notices what PortAudio does not forgive: two threads in it at once, or a sound closed twice by two of them."""
    c = SimpleNamespace(inside=0, faults=[], last=None, played=0, opened=0)

    class Busy:
        def __enter__(self):
            c.inside += 1
            if c.inside > 1:
                c.faults.append("two threads at once")
            time.sleep(0.002)

        def __exit__(self, *_):
            c.inside -= 1

    class Stream:
        def __init__(self, seconds=0.03, **_):
            with Busy():
                self.until, self.open = time.time() + seconds, True
                c.opened += 1

        active = property(lambda self: self.open and time.time() < self.until)

        def start(self):
            pass

        def stop(self):
            with Busy():
                self.until = 0

        def close(self):
            with Busy():
                self.open = False

    def play(data, rate):
        stop()
        c.last, c.played = Stream(data), c.played + 1

    def stop():
        if c.last:
            c.last.stop()
            c.last.close()

    def get_stream():
        if c.last is None:
            raise RuntimeError
        return c.last

    c.sd = SimpleNamespace(play=play, stop=stop, get_stream=get_stream, InputStream=Stream, PortAudioError=OSError)
    monkeypatch.setitem(sys.modules, "sounddevice", c.sd)
    return c


def test_muting_keys_chime_and_speaking_at_once_do_not_meet_in_the_sound_card(card):
    end = time.time() + 1.0

    def again(job):
        while time.time() < end:
            job()

    def hear():
        with speaker.microphone(samplerate=16000):
            time.sleep(0.003)

    jobs = [lambda: (speaker.play(0.03, 1), speaker.wait()), speaker.stop, speaker.stop, lambda: speaker.play(0.01, 1), hear]
    threads = [threading.Thread(target=again, args=(j,)) for j in jobs]
    [t.start() for t in threads]
    [t.join(10) for t in threads]
    assert not any(t.is_alive() for t in threads) and card.faults == [] and card.played > 10


def test_waiting_ends_with_the_sound_with_a_stop_or_with_the_next_sound(card):
    speaker.wait()  # nothing was played yet
    speaker.play(0.1, 1)
    began = time.time()
    speaker.wait()
    assert 0.08 < time.time() - began < 0.5 and not card.last.open
    for cut in (speaker.stop, lambda: speaker.play(5, 1)):
        speaker.play(5, 1)
        threading.Timer(0.05, cut).start()
        began = time.time()
        speaker.wait()
        assert time.time() - began < 1


def test_a_sentence_that_was_just_stopped_does_not_begin(card):
    assert speaker.play(1, 1, wanted=lambda: False) is False and card.played == 0


def test_a_microphone_that_fails_is_closed_and_leaves_the_gate_open(card):
    with pytest.raises(ValueError), speaker.microphone():
        raise ValueError
    done = threading.Thread(target=speaker.stop)
    done.start()
    done.join(2)
    assert not done.is_alive() and card.faults == []


def test_nobody_goes_around_the_gate():
    for f in (Path(__file__).parents[1] / "src" / "ultron").rglob("*.py"):
        if f.name not in ("speaker.py", "voice_io.py"):  # voice_io belongs to the command line: another process, with one thread for sound
            assert not re.search(r"\bsd\.(?:play|stop|wait|rec|playrec|\w*Stream)\(", f.read_text(encoding="utf8")), f.name
