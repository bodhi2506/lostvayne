"""The status at the top edge of the screen: what Lostvayne is doing right now, in a word or two.

It is only there while something is going on, clicks go through it, and it never takes the keyboard.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import math
import time
from functools import lru_cache
from typing import Any

import numpy as np

W, H = 330, 34
LABELS = {
    "hearing": "Listening",
    "thinking": "Thinking",
    "speaking": "Speaking",
    "holding": "On hold",
    "error": "No microphone",
    "waiting": "Say yes or no",
}
LINGER_S = 0.7
THROUGH = 0x20  # clicks go to what is below


@lru_cache(maxsize=24)
def _text(label: str, words: str, scale: float) -> tuple[np.ndarray, int]:
    """The letters as a mask, twice as large, and how wide the whole pill has to be."""
    from PIL import Image, ImageDraw, ImageFont

    k = 2 * scale
    try:
        big, small = ImageFont.truetype("bahnschrift.ttf", round(15 * k)), ImageFont.truetype("segoeui.ttf", round(13 * k))
    except OSError:
        big = small = ImageFont.load_default(round(14 * k))
    im = Image.new("L", (round(W * k), round(H * k)))
    d = ImageDraw.Draw(im)
    x = 50 * k
    d.text((x, H * k / 2), label, 255, big, anchor="lm")
    x += d.textlength(label, big)
    if words:
        room, shown = (W - 16) * k - x - 12 * k, words
        while shown and d.textlength(shown + "…", small) > room:
            shown = shown[:-1]
        if shown:
            shown = shown if shown == words else shown.rstrip() + "…"
            d.text((x + 12 * k, H * k / 2), shown, 150, small, anchor="lm")
            x += 12 * k + d.textlength(shown, small)
    return np.asarray(im), min(round(W * k), round(x + 18 * k))


def draw(state: str, words: str, level: float, tick: int, accent: tuple[int, int, int], scale: float = 1.0) -> np.ndarray:
    """One picture of it (premultiplied RGBA), always W x H, the pill in the middle."""
    from PIL import Image, ImageDraw

    k = 2 * scale
    mask, wide = _text(LABELS[state], words, scale)
    n, h = round(W * k), round(H * k)
    left, cut = (n - wide) // 2, 12 * k
    im = Image.new("RGBA", (n, h))
    d = ImageDraw.Draw(im)
    d.polygon([(left, 0), (left + wide, 0), (left + wide - cut, h - 1), (left + cut, h - 1)], (13, 9, 11, 236))
    d.line([(left + cut, h - k), (left + wide - cut, h - k)], (*accent, 255), max(1, round(1.5 * k)))
    for i in range(5):  # the flame: your voice while it listens, a wave while it thinks
        if state == "hearing":
            v = 0.16 + 0.84 * min(1.0, level * (1.0 - 0.22 * abs(i - 2))) * (0.75 + 0.25 * math.sin(tick * 0.9 + i * 2.1))
        elif state in ("thinking", "speaking"):
            v = 0.28 + 0.5 * (0.5 + 0.5 * math.sin(tick * (0.28 if state == "thinking" else 0.5) - i * 0.9))
        else:
            v = 0.22
        x, tall = left + (20 + i * 4.6) * k, v * 17 * k
        d.rounded_rectangle([x, h / 2 - tall / 2, x + 2.6 * k, h / 2 + tall / 2], 1.3 * k, (*accent, 255))
    out = np.array(im, dtype=np.float32)
    ink = np.zeros((h, n), np.float32)
    ink[:, left : left + wide] = mask[:, :wide] / 255
    out[..., :3] = out[..., :3] * (1 - ink[..., None]) + np.array([244, 235, 226], np.float32) * ink[..., None]
    out[..., :3] *= out[..., 3:] / 255
    small = out[: h // 2 * 2, : n // 2 * 2].reshape(h // 2, 2, n // 2, 2, 4).mean((1, 3))
    return small.astype(np.uint8)


class Pill:
    """Lives in the widget's thread, because Tk only works in one."""

    def __init__(self, app: Any, root: Any, scale: float):
        import tkinter as tk

        from ultron.orb_window import Glass

        self.app, self.scale = app, scale
        self.win = tk.Toplevel(root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        one = draw("hearing", "", 0, 0, (255, 70, 50), scale)
        self.w, self.h = one.shape[1], one.shape[0]
        self.win.geometry(f"{self.w}x{self.h}+{(root.winfo_screenwidth() - self.w) // 2}+0")
        self.win.update_idletasks()
        self.glass = Glass(int(self.win.frame(), 16), self.w, self.h)
        self.shown, self.alpha, self.state, self.seen, self.tick = False, 0.0, "hearing", 0.0, 0

    def _now(self) -> str:
        state = self.app.state
        if state in ("follow", "idle") and getattr(self.app, "asked", lambda: False)():
            return "waiting"
        return state if state in LABELS else ""

    def step(self) -> None:
        state = self._now() if self.app.s.get("pill", True) else ""
        if state:
            self.state, self.seen = state, time.time()
        want = 1.0 if state or (time.time() - self.seen < LINGER_S and self.app.s.get("pill", True)) else 0.0
        if not want and not self.shown:
            return
        self.alpha = min(1.0, self.alpha + 0.25) if want else max(0.0, self.alpha - 0.2)
        if self.alpha <= 0:
            self.win.withdraw()
            self.shown = False
            return
        if not self.shown:
            self.win.deiconify()
            self.shown = True
        self.tick += 1
        if self.tick % 2 and self.alpha == 1.0:
            return  # 10 pictures a second are enough
        self.glass.hwnd = ctypes.wintypes.HWND(int(self.win.frame(), 16))
        u = self.glass.u
        style = u.GetWindowLongW(self.glass.hwnd, -20)
        if not style & THROUGH:
            u.SetWindowLongW(self.glass.hwnd, -20, style | THROUGH)
        words = "" if self.state in ("hearing", "waiting", "error") else getattr(self.app, "words", "")
        accent = _colour((getattr(self.app, "mode", None) or {}).get("accent"))
        self.glass.show(draw(self.state, words, getattr(self.app, "level", 0.0), self.tick, accent, self.scale), self.alpha)


def _colour(accent: Any) -> tuple[int, int, int]:
    try:
        return tuple(int(str(accent).lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return (255, 70, 50)
