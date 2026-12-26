"""The sound card, one thread at a time.

PortAudio may not be used by several threads at once. Lostvayne did: muting it while Ctrl+Alt was already silencing it closed the
same sound twice, which broke the memory of the program, and Windows ended it (27 Dec 2026, 0xc0000374). sounddevice's own
wait() closes the sound as well, so every interruption was a small gamble. Whatever opens or closes sound goes through here.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

GATE = threading.RLock()


def play(data: Any, rate: int, wanted: Callable[[], bool] = lambda: True) -> bool:
    """Start a sound instead of the present one. *wanted* is asked last: a stop that came just before it still counts."""
    import sounddevice as sd

    with GATE:
        if not wanted():
            return False
        sd.play(data, rate)
        return True


def stop() -> None:
    import sounddevice as sd

    with GATE:
        sd.stop()


def wait() -> None:
    """Until the present sound is over, was stopped, or another one has taken its place."""
    import sounddevice as sd

    mine = None
    while True:
        with GATE:
            try:
                now = sd.get_stream()
            except RuntimeError:  # nothing was ever played
                return
            mine = mine or now
            if now is not mine:
                return
            try:
                going = mine.active
            except sd.PortAudioError:
                going = False
            if not going:
                mine.close()
                return
        time.sleep(0.015)


@contextmanager
def microphone(**how: Any) -> Iterator[Any]:
    import sounddevice as sd

    with GATE:
        stream = sd.InputStream(**how)
        try:
            stream.start()
        except Exception:
            stream.close()
            raise
    try:
        yield stream
    finally:
        with GATE:
            stream.stop()
            stream.close()
