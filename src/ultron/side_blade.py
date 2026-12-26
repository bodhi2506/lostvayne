"""A small sword that flies beside the mouse: there while Ctrl+Alt is held and answered, or always, or never (the widget's menu).

It shows what is going on where you are looking: its flame moves with your voice, it spins while Lostvayne thinks, and when you
draw, its point goes to the mouse and draws the line. Clicks go through it. A second pointer beside the mouse, the spring it
hangs on and its distance from the mouse are from Clicky (OverlayWindow.swift, MIT, see NOTICE); the sword is our own.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import math
import time
from functools import lru_cache
from typing import Any

import numpy as np

from ultron.notch import THROUGH, _colour

SIZE = 104  # the window, without the scale; the point of the sword is in its middle
BESIDE, PEN = (33.0, 25.0), (3.0, 3.0)
OMEGA, DAMPING = 2 * math.pi / 0.2, 0.62  # a spring that is there after a fifth of a second and swings over a little
REST_TURN = math.radians(-128)  # pointing up and left, at the mouse
AFTER_S = 1.2


class Spring:
    """Follows a point softly, whatever the distance between two pictures is."""

    def __init__(self) -> None:
        self.x = self.y = self.vx = self.vy = 0.0

    def jump(self, x: float, y: float) -> None:
        self.x, self.y, self.vx, self.vy = x, y, 0.0, 0.0

    def step(self, x: float, y: float, dt: float) -> None:
        for _ in range(max(1, math.ceil(dt / 0.004))):
            h = min(0.004, dt)
            self.vx += (OMEGA * OMEGA * (x - self.x) - 2 * DAMPING * OMEGA * self.vx) * h
            self.vy += (OMEGA * OMEGA * (y - self.y) - 2 * DAMPING * OMEGA * self.vy) * h
            self.x += self.vx * h
            self.y += self.vy * h
            dt -= h
            if dt <= 0:
                return


@lru_cache(maxsize=160)
def picture(kind: str, step: int, accent: tuple[int, int, int], scale: float) -> np.ndarray:
    """*kind*: rest | listen | think | speak | pen. *step*: how loud (0..8), or how far it has turned (0..23)."""
    from PIL import Image, ImageDraw, ImageFilter

    k = 3 * scale
    n = round(SIZE * k)
    im, glow = Image.new("RGBA", (n, n)), Image.new("L", (n, n))
    d, g = ImageDraw.Draw(im), ImageDraw.Draw(glow)
    mid = n / 2
    turn = REST_TURN
    if kind == "think":  # spins around its own middle, beside the mouse
        turn += step / 24 * 2 * math.pi
        mx, my = mid + 13 * k, mid + 13 * k
        ox, oy = mx + 17 * k * math.cos(turn), my + 17 * k * math.sin(turn)
    else:
        ox = oy = mid
    c, s = math.cos(turn), math.sin(turn)

    def at(a: float, b: float) -> tuple[float, float]:
        return ox + (a * c - b * s) * k, oy + (a * s + b * c) * k

    blade = [(0, 0), (-7, -4), (-22, -3.2), (-22, 3.2), (-7, 4)]
    heat = {"listen": 0.35 + step * 0.08, "speak": 0.35 + step * 0.08, "pen": 1.0, "think": 0.8}.get(kind, 0.4)
    g.polygon([at(*p) for p in [*blade, (-34, 0)]], round(255 * heat))
    if kind in ("listen", "speak"):  # the voice as a flame along the edge
        for i in range(5):
            tall = (2 + step * 1.5) * (1 - 0.18 * abs(i - 2)) * (0.75 + 0.25 * math.sin(step * 2.1 + i * 1.7))
            for side in (-1, 1):
                d.line([at(-5 - i * 4.2, side * 5.5), at(-6.5 - i * 4.2, side * (5.5 + tall))], (*accent, 255), round(2.1 * k))
    d.polygon([at(*p) for p in blade], (246, 236, 224, 255), (16, 8, 12, 255))
    d.polygon([at(*p) for p in ((-1, 0), (-7, 4), (-22, 3.2), (-22, 0))], (170, 156, 166, 255))
    d.line([at(0, 0), at(-22, 0)], (*accent, 255), round(1.1 * k))
    d.polygon([at(*p) for p in ((-22, -7.5), (-25, -7.5), (-25, 7.5), (-22, 7.5))], (*accent, 255), (16, 8, 12, 255))
    d.polygon([at(*p) for p in ((-25, -2.3), (-34, -2.3), (-34, 2.3), (-25, 2.3))], (22, 12, 17, 255), (*accent, 255))
    halo = glow.filter(ImageFilter.GaussianBlur(5 * k))
    back = Image.new("RGBA", (n, n), (*accent, 0))
    back.putalpha(halo.point(lambda v: min(150, round(v * 1.5))))
    back.alpha_composite(im)
    small = back.resize((round(SIZE * scale), round(SIZE * scale)), Image.LANCZOS)
    out = np.asarray(small).astype(np.uint16)
    out[..., :3] = out[..., :3] * out[..., 3:] // 255
    return out.astype(np.uint8)


class SideBlade:
    """Lives in the widget's thread, with a beat of its own."""

    def __init__(self, app: Any, root: Any, scale: float):
        import tkinter as tk

        from ultron.orb_window import Glass

        self.app, self.scale = app, scale
        self.win = tk.Toplevel(root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.size = round(SIZE * scale)
        self.win.geometry(f"{self.size}x{self.size}+0+0")
        self.win.update_idletasks()
        self.glass = Glass(int(self.win.frame(), 16), self.size, self.size)
        self.spring, self.shown, self.alpha = Spring(), False, 0.0
        self.last, self.at, self.seen, self.now, self.moved = None, (None, None), 0.0, time.monotonic(), 0.0
        self.mouse: tuple[int, int] | None = None

    def _pointer(self) -> tuple[int, int] | None:
        """Where the mouse is, or None while a program hides it (films, games)."""

        class Info(ctypes.Structure):
            _fields_ = [("size", wt.DWORD), ("flags", wt.DWORD), ("handle", wt.HANDLE), ("point", wt.POINT)]

        i = Info()
        i.size = ctypes.sizeof(i)
        if not ctypes.windll.user32.GetCursorInfo(ctypes.byref(i)) or not i.flags & 1:
            return None
        return i.point.x, i.point.y

    def _kind(self) -> tuple[str, int]:
        a = self.app
        t = time.monotonic()
        if a.keys.active:
            trace = a.circle.trace
            if trace is not None and trace.kind:
                return "pen", 0
            if a.state != "hearing":  # muted, or the microphone is still opening: no flame before it hears you
                return "rest", 0
            return "listen", min(8, round(getattr(a, "level", 0.0) * 8))
        if a.circle.busy or a.state == "thinking":
            return "think", int(t * 26) % 24
        if a.state == "speaking":
            return "speak", round(4 + 3.5 * math.sin(t * 11))
        return "rest", 0

    @property
    def wanted(self) -> bool:
        how, a = self.app.s.get("blade", "keys"), self.app
        if how == "never":
            return False
        if a.circle.start is not None and a.circle.answer is not None:
            return False  # it has flown to the thing it shows
        if how == "always":
            return True
        if a.keys.active or (getattr(a, "by_keys", False) and (a.circle.busy or a.state in ("thinking", "speaking"))):
            self.seen = time.monotonic()
        return time.monotonic() - self.seen < AFTER_S and self.seen > 0

    def step(self) -> int:
        """One picture. Returns after how many milliseconds the next one is needed."""
        now, dt = time.monotonic(), min(0.05, time.monotonic() - self.now)
        self.now = now
        mouse = self._pointer() if self.shown or self.wanted else None
        want = self.wanted and mouse is not None
        if not want and not self.shown:
            return 40
        self.alpha = min(1.0, self.alpha + 0.2) if want else max(0.0, self.alpha - 0.14)
        if self.alpha <= 0:
            self.win.withdraw()
            self.shown, self.last = False, None
            return 40
        kind, step = self._kind()
        if mouse is not None:
            if mouse != self.mouse:
                self.moved = now
            self.mouse = mouse
        beside = PEN if kind == "pen" else BESIDE
        x, y = self.mouse[0] + beside[0] * self.scale, self.mouse[1] + beside[1] * self.scale
        if not self.shown:
            self.spring.jump(*self.mouse)  # it comes out of the mouse
            self.win.deiconify()
            self.win.update_idletasks()
            self.glass.hwnd = wt.HWND(int(self.win.frame(), 16))
            self.shown, self.last, self.at = True, None, (None, None)
        self.spring.step(x, y, dt)
        accent = _colour((getattr(self.app, "mode", None) or {}).get("accent"))
        key = (kind, step, accent, round(self.alpha, 2))
        u = self.glass.u
        if key != self.last:
            self.last = key
            u.SetWindowLongW(self.glass.hwnd, -20, u.GetWindowLongW(self.glass.hwnd, -20) | THROUGH | 0x80000 | 0x80 | 0x08000000)
            self.glass.show(picture(kind, step, accent, self.scale), self.alpha)
        at = (round(self.spring.x - self.size / 2), round(self.spring.y - self.size / 2))
        if at != self.at:
            self.at = at
            u.SetWindowPos(self.glass.hwnd, wt.HWND(-1), *at, 0, 0, 0x0001 | 0x0010)  # not its size, and without taking the keyboard
        still = now - self.moved > 0.6 and kind == "rest" and self.alpha == 1.0
        return 45 if still else 15
