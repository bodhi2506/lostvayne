"""Ctrl+Alt, held down, means "listen": at once, in any program, and for as long as they are down.

It only asks Windows whether these keys are down (no keyboard hook, so nothing that is typed passes through here). Any other key
makes it an ordinary shortcut such as Ctrl+Alt+M or Ctrl+Alt+Del, and what was heard is thrown away. The right Alt key is left
alone: on many keyboards it types characters and counts as Ctrl+Alt. That two bare modifier keys are enough is from Clicky.
"""

from __future__ import annotations

import ctypes
import logging
import threading
import time
from collections.abc import Callable

log = logging.getLogger("ultron.desktop")
CTRL, ALT, ALT_GR, SHIFT, WINDOWS = (0xA2, 0xA3), 0xA4, 0xA5, 0x10, (0x5B, 0x5C)
OTHERS = [k for k in range(0x08, 0xFF) if k not in (0x10, 0x11, 0x12, 0x5B, 0x5C) and not 0xA0 <= k <= 0xA5]
FIRM_S = 0.15  # shorter is an accident


class HoldKeys:
    def __init__(self, pressed: Callable[[], None] = lambda: None, held: Callable[[int], bool] | None = None, clock: Callable[[], float] = time.monotonic):
        self.held = held or (lambda k: bool(ctypes.windll.user32.GetAsyncKeyState(k) & 0x8000))
        self.pressed, self.clock = pressed, clock
        self.also = 0  # the key of the hotkey (Ctrl+Alt+Space): with it, it is the same thing
        self.active = False  # firmly held
        self.spoiled = False  # another key came with it
        self.since = 0.0

    def look(self) -> None:
        held = self.held
        ctrl, alt = any(held(k) for k in CTRL), held(ALT)
        if not (ctrl and alt):
            self.active, self.since = False, 0.0
            if not ctrl and not alt:
                self.spoiled = False
            return
        if self.spoiled:
            return
        if held(ALT_GR) or held(SHIFT) or any(held(k) for k in WINDOWS) or any(held(k) for k in OTHERS if k != self.also):
            self.spoiled, self.active = True, False
            return
        self.since = self.since or self.clock()
        if not self.active and self.clock() - self.since >= FIRM_S:
            self.active = True
            self.pressed()

    def start(self) -> None:
        def run() -> None:
            while True:
                try:
                    self.look()
                except Exception:
                    log.exception("Looking at Ctrl+Alt failed")
                    time.sleep(1)
                time.sleep(0.015)

        threading.Thread(target=run, daemon=True, name="ultron-keys").start()
