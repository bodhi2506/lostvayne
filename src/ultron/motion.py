"""How things of ours move on the screen: on a spring, whatever the time between two pictures is."""

from __future__ import annotations

import ctypes
import math


class Spring:
    """Follows a point softly. *response*: about how long it takes, in seconds. *damping*: below 1 it swings over a little."""

    def __init__(self, response: float = 0.2, damping: float = 0.62) -> None:
        self.omega, self.damping = 2 * math.pi / response, damping
        self.x = self.y = self.vx = self.vy = 0.0

    def jump(self, x: float, y: float) -> None:
        self.x, self.y, self.vx, self.vy = x, y, 0.0, 0.0

    def step(self, x: float, y: float, dt: float) -> None:
        pull, brake = self.omega * self.omega, 2 * self.damping * self.omega
        for _ in range(max(1, math.ceil(dt / 0.004))):
            h = min(0.004, dt)
            self.vx += (pull * (x - self.x) - brake * self.vx) * h
            self.vy += (pull * (y - self.y) - brake * self.vy) * h
            self.x += self.vx * h
            self.y += self.vy * h
            dt -= h
            if dt <= 0:
                return


_moving: set[str] = set()


def fine(who: str, on: bool) -> None:
    """Windows' clock ticks every 16 ms, too coarsely for even movement. While something moves it ticks every 1 ms, and not longer:
    that costs battery."""
    before = bool(_moving)
    (_moving.add if on else _moving.discard)(who)
    if bool(_moving) != before:
        clock = ctypes.windll.winmm
        (clock.timeBeginPeriod if on else clock.timeEndPeriod)(1)
