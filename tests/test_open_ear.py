"""It listens without a gap: claps and the name are noticed while something else is being written down (26 Dec 2026)."""

from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest

from ultron import open_ear
from ultron import ultron_desktop as d
from ultron.open_ear import SR, Claps, Microphone, two_claps

CHUNK = d.CHUNK


def _room(seconds=3.0, noise=0.002, seed=1):
    return np.random.default_rng(seed).normal(0, noise, int(seconds * SR)).astype(np.float32)


def _bang(x, at, volume, dull=False, seed=2):
    n = int(0.06 * SR)
    t = np.arange(n) / SR
    wave = np.sin(2 * np.pi * 180 * t) if dull else np.random.default_rng(seed).normal(0, 1, n)
    i = int(at * SR)
    x[i : i + n] += (wave * np.exp(-t / 0.008) * volume * 1.8).astype(np.float32)
    return x


def _pcm(x):
    return (np.clip(x, -1, 1) * 32767).astype(np.int16)


def _count(x):
    c, pcm = Claps(), _pcm(x)
    return sum(c.feed(pcm[i : i + CHUNK]) for i in range(0, len(pcm) - CHUNK, CHUNK))


@pytest.mark.parametrize("volume", [0.12, 0.3, 0.6])
def test_two_claps_are_found_once(volume):
    assert _count(_bang(_bang(_room(), 0.9, volume), 1.3, volume)) == 1


def test_what_is_no_pair_of_claps():
    assert _count(_bang(_room(), 0.9, 0.4)) == 0, "one"
    assert _count(_bang(_bang(_bang(_room(), 0.9, 0.4), 1.25, 0.4), 1.6, 0.4)) == 0, "three are applause"
    assert _count(_bang(_bang(_room(), 0.9, 0.4, dull=True), 1.3, 0.4, dull=True)) == 0, "a knock on the table"
    assert _count(_bang(_bang(_room(), 0.9, 0.02), 1.3, 0.02)) == 0, "far too quiet"
    assert _count(_bang(_bang(_room(4), 0.9, 0.4), 2.2, 0.4)) == 0, "too far apart"
    loud = _bang(_bang(_room(), 0.9, 0.2), 1.3, 0.2)
    loud += 0.3 * np.sin(2 * np.pi * 200 * np.arange(len(loud)) / SR).astype(np.float32) * (np.arange(len(loud)) > 1.5 * SR)
    assert not two_claps(loud)[0], "a voice right after it is louder"


class Card:
    """A sound card that plays *x*, at the real speed or as fast as it is asked."""

    def __init__(self, x, real=False):
        self.x, self.i, self.real, self.began = _pcm(x), 0, real, time.time()

    def read(self, n):
        if self.i + n > len(self.x):
            time.sleep(0.02)
            return np.zeros((n, 1), np.int16), False
        if self.real:
            time.sleep(max(0, self.began + (self.i + n) / SR - time.time()))
        self.i += n
        return self.x[self.i - n : self.i, None], False


def test_nothing_is_lost_while_nobody_reads():
    x = np.arange(20 * CHUNK) % 1000 / 32768
    with Microphone(Card(x), CHUNK, lambda: False, lambda: None) as mic:
        time.sleep(0.3)
        got = np.concatenate([mic.read(CHUNK)[0][:, 0] for _ in range(20)])
    assert np.array_equal(got, _pcm(x)[: len(got)])


def test_its_own_voice_is_not_heard_afterwards():
    """An echo must never approve anything, also not one that waited in the queue."""
    own = threading.Event()
    own.set()
    said = np.full(5 * CHUNK, 0.5)
    with Microphone(Card(said, real=True), CHUNK, own.is_set, lambda: None) as mic:
        time.sleep(0.45)
        own.clear()
        time.sleep(open_ear.STALE_S + 0.3)
        first = mic.read(CHUNK)[0]
    assert np.abs(first).max() == 0, "what it said itself came back"


def test_a_broken_microphone_is_noticed():
    def broken(n):
        raise OSError("unplugged")

    with Microphone(SimpleNamespace(read=broken), CHUNK, lambda: False, lambda: None) as mic, pytest.raises(OSError):
        mic.read(CHUNK)


@pytest.fixture
def ears(monkeypatch):
    monkeypatch.setattr(d, "Learner", lambda: SimpleNamespace(process=lambda t: (t, ""), fixes={}))
    mouth = SimpleNamespace(voiced="", recent="", last_spoke=0.0, said=[], speaking=False, drop=lambda: None, stop=lambda: None, chime=lambda: None)
    mouth.say = mouth.said.append
    app = SimpleNamespace(s={"listening": True, "clap": True, "follow_up_s": 8, "pause_s": 0.3}, mouth=mouth, conversing=False, holding=False, held=("", 0.0),
                          hud_listening=False, summon=threading.Event(), brain=SimpleNamespace(busy=False, asked=""), set_state=lambda s: None,
                          keys=SimpleNamespace(active=False, spoiled=False), circle=SimpleNamespace(busy=False))  # fmt: skip
    return d.Ears(app)


def _run(ears, x, seconds):
    def go():
        with Microphone(Card(x, real=True), CHUNK, ears._own_voice, ears._claps) as mic:
            ears._loop(mic, None, None)

    t = threading.Thread(target=go, daemon=True)
    t.start()
    end = time.time() + seconds
    while time.time() < end and not ears.app.mouth.said:
        time.sleep(0.02)
    ears.restart.set()
    ears.app.s["listening"] = False
    t.join(3)
    assert not t.is_alive()


def test_claps_are_heard_while_a_sentence_is_written_down(ears, monkeypatch):
    monkeypatch.setattr(d, "is_voice", lambda a: True)
    started = []

    def slow(wake, audio):
        started.append(time.time())
        ears.heard = "people talking in a film"
        time.sleep(2.5)
        return False

    monkeypatch.setattr(ears, "is_wake", slow)
    x = _room(4.5)
    x[int(0.3 * SR) : int(0.9 * SR)] += 0.05 * np.sin(2 * np.pi * 220 * np.arange(int(0.6 * SR)) / SR).astype(np.float32)
    _run(ears, _bang(_bang(x, 2.2, 0.4), 2.6, 0.4), 4.5)
    assert started and ears.app.mouth.said == ["Yes, sir?"]


def test_a_sound_without_a_voice_is_not_written_down(ears, monkeypatch):
    asked = []
    monkeypatch.setattr(d, "is_voice", lambda a: False)
    monkeypatch.setattr(ears, "is_wake", lambda *a: asked.append(1))
    _run(ears, _bang(_room(1.5), 0.5, 0.5), 1.6)
    assert not asked


@pytest.mark.parametrize("heard", ["Hey Lost Vein", "Lost Vein.", "A lost win.", "The lost wing", "Uh, Lost Vane, what time is it", "He lost her."])
def test_the_name_as_it_is_written_down(heard):
    assert d._WAKE_ANY.search(heard)


@pytest.mark.parametrize("heard", ["I've lost my keys", "He lost her keys", "She lost my open hour.", "We lost when it rained", "At last we won", "He is a little bathwin."])
def test_other_sentences_are_not_the_name(heard):
    assert not d._WAKE_ANY.search(heard)


@pytest.mark.parametrize(
    "before, tail, whole",
    [
        ("I want to open the big report", "open the big report and send it to Rahul", "I want to open the big report and send it to Rahul"),
        ("Please open the file from last week.", "file from last week, and print it twice", "Please open the file from last week, and print it twice"),
        ("Search the web for quiet key", "the web for quiet keyboards under two thousand", "Search the web for quiet keyboards under two thousand"),
        ("Open the door", "something quite different was heard here", None),
        ("Buy the milk and", "buy the milk and buy the milk and bread", None),
        ("Yes", "yes please do it", None),
    ],
)
def test_a_long_sentence_is_joined_and_not_written_down_twice(before, tail, whole):
    assert open_ear.join_tail(before, tail) == whole


def test_only_the_new_part_is_written_down(ears, monkeypatch):
    monkeypatch.setattr(d.turn, "ending", lambda *a: 0.0)
    monkeypatch.setattr(d.turn, "finished", lambda *a: True)
    lengths = []

    def write(stt, audio):
        lengths.append(round(len(audio) / SR, 1))
        return "open the big report and send it" if len(audio) < 6 * SR else "I want to open the big report and send it (whole)"

    monkeypatch.setattr(ears, "_transcribe", write)
    ten = np.zeros(10 * SR, np.float32)
    assert ears._listen(None, ten, 0.3, ("I want to open the big report", 8 * SR))[0] == "I want to open the big report and send it" and lengths == [4.5]
    lengths.clear()
    assert ears._listen(None, ten, 0.3, ("Nothing like it at all", 8 * SR))[0].endswith("(whole)") and lengths == [4.5, 10.0]
    lengths.clear()
    ears._listen(None, ten, 0.3)
    assert lengths == [10.0], "the first pause writes down everything"


def test_ctrl_alt_is_answered_while_a_sentence_is_written_down(ears, monkeypatch):
    monkeypatch.setattr(d, "is_voice", lambda a: True)
    began, held = [], []

    def slow(wake, audio):
        began.append(time.time())
        ears.heard = "people talking in a film"
        threading.Timer(0.3, lambda: setattr(ears.app.keys, "active", True)).start()
        time.sleep(2.5)
        return False

    def hold(stream, stt, before=None):
        held.append(time.time())
        ears.app.keys.active = False
        return True

    monkeypatch.setattr(ears, "is_wake", slow)
    monkeypatch.setattr(ears, "_held", hold)
    x = _room(3.0)
    x[int(0.3 * SR) : int(0.9 * SR)] += 0.05 * np.sin(2 * np.pi * 220 * np.arange(int(0.6 * SR)) / SR).astype(np.float32)
    _run(ears, x, 3.0)
    assert len(held) == 1 and held[0] - began[0] < 0.8, "at once, not after the writing down"
