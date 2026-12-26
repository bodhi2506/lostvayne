"""Listening without a gap.

Writing down what was said takes a second or more on a small laptop. The microphone used to wait for that, and whatever was said or
clapped meanwhile was lost: with music in the room, a good part of every minute. Here one thread only reads the microphone. It keeps the
last seconds until somebody has time for them, and it notices two claps by itself, also while a sentence is being written down.
"""

from __future__ import annotations

import collections
import logging
import re
import threading
import time
from collections.abc import Callable
from typing import Any

import numpy as np

log = logging.getLogger("ultron.desktop")
SR = 16000
STEP = SR // 100  # 10 ms
KEEP_S = 8.0  # so much may wait to be heard; older sound is dropped
STALE_S = 0.6
OTHERS, HISS = 0.65, 0.35  # how loud the rest may be, and how much of a clap is hiss


def _hits(x: np.ndarray) -> tuple[list[int], np.ndarray, np.ndarray, float]:
    """Sudden bangs. Measured in the hiss (first difference), where music and voices are weak and claps are strong."""
    hiss = np.diff(x, prepend=x[:1])
    env = np.sqrt(np.mean(hiss[: len(x) // STEP * STEP].reshape(-1, STEP) ** 2, axis=1))
    loud = np.sqrt(np.mean(x[: len(x) // STEP * STEP].reshape(-1, STEP) ** 2, axis=1))
    floor = float(np.median(env)) + 1e-5
    top = float(env.max())
    hits: list[int] = []
    for i in range(1, len(env)):
        before = float(env[max(0, i - 4) : i].min())
        if env[i] > max(0.3 * top, 5 * floor) and env[i] > 4 * before and (not hits or i - hits[-1] > 8):
            hits.append(i)
    return hits, env, loud, floor


def two_claps(x: np.ndarray) -> tuple[bool, str]:
    """Exactly two sharp claps, 0.15 to 0.8 s apart, in a piece of sound (-1..1). Also says why not, for the log."""
    if len(x) < SR // 2:
        return False, ""
    hits, env, loud, floor = _hits(x)
    if len(hits) != 2:
        return False, ""
    a, b = hits
    if not 15 <= b - a <= 80:
        return False, ""
    peaks = [float(env[i : i + 3].max()) for i in hits]
    volume = max(float(loud[i : i + 3].max()) for i in hits)
    note = f"{(b - a) / 100:.2f} s apart, volume {volume:.2f}, {max(peaks) / floor:.0f} times the room"
    if volume < 0.05:
        return False, note + ": too quiet"
    if min(peaks) < 0.35 * max(peaks):
        return False, note + ": not alike"
    others = loud.copy()
    for i in hits:
        others[max(0, i - 1) : i + 12] = 0
    if float(others.max()) > OTHERS * volume:  # in speech the vowels are louder than any "t" or "k"
        return False, note + f": something else is as loud ({others.max() / volume:.2f})"
    for i, peak in zip(hits, peaks, strict=True):
        after = env[i + 9 : i + 14]
        if after.size and float(after.mean()) > 0.25 * peak + floor:  # still ringing: a voice or music
            return False, note + ": not short enough"
        part = x[i * STEP : (i + 4) * STEP]
        power = np.abs(np.fft.rfft(part * np.hanning(len(part)))) ** 2
        hz = np.fft.rfftfreq(len(part), 1 / SR)
        share = float(power[hz > 1200].sum() / (power.sum() + 1e-12))
        if share < HISS:
            return False, note + f": too dull, like a knock ({share:.2f})"
    return True, note


class Claps:
    """Watches the sound as it comes in. Decides half a second after the second clap: a third one would be applause."""

    WINDOW, AFTER = int(2.2 * SR), int(0.5 * SR)

    def __init__(self) -> None:
        self.x = np.zeros(0, np.float32)
        self.rest = 0  # samples until it looks again after a find

    def feed(self, chunk: np.ndarray) -> bool:
        self.x = np.concatenate([self.x, chunk.astype(np.float32) / 32768.0])[-self.WINDOW :]
        if self.rest > 0:
            self.rest -= len(chunk)
            return False
        if len(self.x) < self.WINDOW // 2:
            return False
        hits = _hits(self.x)[0]
        if len(hits) != 2:
            return False
        since = len(self.x) - hits[1] * STEP
        if not self.AFTER <= since < self.AFTER + len(chunk):  # once for every pair, at the right moment
            return False
        found, note = two_claps(self.x)
        if note:
            log.info("Two claps? %s%s", note, " -> yes" if found else "")
        if found:
            self.rest = SR
        return found

    def forget(self) -> None:
        self.x = np.zeros(0, np.float32)


def join_tail(before: str, tail: str) -> str | None:
    """*before* was written down at the last pause, *tail* is the sound from shortly before that pause until now. Both have some words
    in common; joined there, a long sentence is not written down again from its beginning at every pause. None: no safe place to join.
    (The idea is from RealtimeSTT by Kolja Beigel, Apache-2.0; this is our own small version.)"""
    old, new = before.split(), tail.split()
    plain = [[re.sub(r"[^\w']", "", w).lower() for w in words] for words in (old, new)]
    for cut in range(3):  # the last word or two may have been cut off by the pause
        end = len(old) - cut
        for size in (5, 4, 3):
            if end < size:
                continue
            anchor = plain[0][end - size : end]
            places = [i for i in range(len(new) - size + 1) if plain[1][i : i + size] == anchor]
            if len(places) == 1 and all(anchor):  # twice the same words: nobody can tell which
                return " ".join(old[: end - size] + new[places[0] :])
    return None


_vad: Any = None


def is_voice(audio: np.ndarray) -> bool:
    """Is there a voice in it at all? Takes 5 ms; writing it down takes a second or more. When in doubt: yes."""
    global _vad
    try:
        if _vad is None:
            from faster_whisper.vad import VadOptions, get_speech_timestamps

            _vad = lambda x: get_speech_timestamps(x, VadOptions(threshold=0.3, min_speech_duration_ms=120, min_silence_duration_ms=100))  # noqa: E731
        top = float(np.abs(audio).max())
        return bool(_vad((audio / top * 0.6).astype(np.float32))) if top > 0 else False
    except Exception:
        log.warning("No voice detector; every sound is checked", exc_info=True)
        _vad = lambda x: [1]  # noqa: E731
        return True


class Microphone:
    """Stands in for the sound card's stream: read() gives the next piece, however late it is asked for."""

    def __init__(self, stream: Any, chunk: int, talking: Callable[[], bool], clapped: Callable[[], None]) -> None:
        self.stream, self.chunk, self.talking, self.clapped = stream, chunk, talking, clapped
        self.waiting: collections.deque = collections.deque(maxlen=max(1, int(KEEP_S * SR / chunk)))
        self.news = threading.Condition()
        self.over = False
        self.error: Exception | None = None
        self.claps = Claps()
        self.thread = threading.Thread(target=self._listen, daemon=True, name="ultron-mic")

    def __enter__(self) -> Microphone:
        self.thread.start()
        return self

    def __exit__(self, *_: Any) -> None:
        self.over = True
        self.thread.join(timeout=2)  # the sound card may only be closed when nobody reads it

    def _listen(self) -> None:
        try:
            while not self.over:
                x = np.array(self.stream.read(self.chunk)[0][:, 0])
                own = self.talking()  # its own voice is in the room: remembered now, because later nobody can tell
                if own:
                    self.claps.forget()
                elif self.claps.feed(x):
                    self.clapped()
                with self.news:
                    self.waiting.append((time.time(), own, x))
                    self.news.notify()
        except Exception as exc:
            with self.news:
                self.error = exc
                self.news.notify()

    def read(self, _n: int) -> tuple[np.ndarray, bool]:
        while True:
            with self.news:
                while not self.waiting:
                    if self.error:
                        raise self.error
                    if not self.news.wait(5):
                        raise TimeoutError("the microphone gives no sound")
                at, own, x = self.waiting.popleft()
            # An echo must never count as an answer: what it said itself is not heard afterwards, when it is silent again.
            if not (own and time.time() - at > STALE_S):
                return x[:, None], False

    def since(self, moment: float) -> None:
        """Forget what was in the room before this moment (time.time())."""
        with self.news:
            while self.waiting and self.waiting[0][0] < moment:
                self.waiting.popleft()

    def skip(self) -> None:
        """Forget what has not been heard yet."""
        with self.news:
            self.waiting.clear()
