"""How far the start is: read by the app window's launch page (launch.json) and shown on the widget.

The time left is learned from the last start on this PC, because a guess would be wrong on any other.
"""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

STEPS = {  # in the order they are usually finished
    "models": "Waking the AI models",
    "server": "Starting its mind",
    "page": "Drawing the window",
    "voice": "Tuning its ears to your voice",
}
FIRST = 75.0  # seconds, when it was never started before


class Launch:
    def __init__(self, home: Path):
        self.file, self.took = home / "launch.json", home / "launch-took.json"
        self.began = time.time()
        self.done: set[str] = set()
        self.url = ""
        self.error = ""
        self.expected, self.opens = FIRST, FIRST * 0.7  # until everything is ready, and until the window can be used
        try:
            last = json.loads(self.took.read_text())
            self.expected, self.opens = (min(300.0, max(5.0, float(last[k]))) for k in ("seconds", "window"))
        except (OSError, ValueError, KeyError, TypeError):
            pass
        self._top = {"all": 0.0, "window": 0.0}
        self._opened = 0.0
        self._write()
        threading.Thread(target=self._run, daemon=True, name="ultron-launch").start()

    @property
    def ready(self) -> bool:
        """The window can be used. The dragon's own ears may take a little longer."""
        return "server" in self.done and "page" in self.done

    @property
    def over(self) -> bool:
        return self.done >= STEPS.keys() or bool(self.error)

    @property
    def text(self) -> str:
        return self.error or next((t for k, t in STEPS.items() if k not in self.done), "Ready")

    @property
    def progress(self) -> float:
        """0 to 1, until everything is ready."""
        return self._how_far("all", set(STEPS), self.expected)

    @property
    def window(self) -> float:
        """0 to 1, until the window can be used."""
        return self._how_far("window", set(STEPS) - {"voice"}, self.opens)

    def _how_far(self, what: str, steps: set[str], expected: float) -> float:
        """Half of it is time, half is what is really done; it never goes back."""
        if self.done >= steps:
            return 1.0
        gone = min(0.97, (time.time() - self.began) / expected)
        self._top[what] = max(self._top[what], 0.5 * gone + 0.5 * len(self.done & steps) / len(steps))
        return self._top[what]

    def finish(self, step: str) -> None:
        if step in self.done:
            return
        self.done.add(step)
        if self.ready and not self._opened:
            self._opened = time.time() - self.began
        if self.done >= STEPS.keys():
            try:
                self.took.write_text(json.dumps({"seconds": round(time.time() - self.began, 1), "window": round(self._opened, 1)}))
            except OSError:
                pass
        self._write()

    def fail(self, why: str) -> None:
        self.error = why
        self._write()

    def end(self) -> None:
        """Lostvayne was closed: nothing may be opened from what is written here."""
        self.file.unlink(missing_ok=True)

    def _run(self) -> None:
        while not self.over:
            time.sleep(0.4)
            self._write()

    def _write(self) -> None:
        left = max(0, round(self.opens - (time.time() - self.began)))
        state = {"text": self.text, "progress": round(self.window, 3), "left": left, "ready": self.ready, "url": self.url, "error": self.error, "at": time.time()}
        new = self.file.with_suffix(".new")
        try:
            new.write_text(json.dumps(state), encoding="utf-8")
            os.replace(new, self.file)  # never half a file
        except OSError:
            pass  # somebody is reading it this very moment; the next one comes soon
