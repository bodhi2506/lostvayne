"""The marks of circle-to-ask on the screen: the loop while it is drawn, then a ring around the thing and a card beside it.

A see-through window over the screen the mouse is on. Clicks go through it and it never takes the keyboard.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import textwrap
from typing import Any

import numpy as np

from ultron.circle import Answer, Box
from ultron.notch import THROUGH, _colour


def screen_of(x: int, y: int) -> tuple[Box, float]:
    """The screen with this point, in real pixels, and its scale (1.0 is 100%)."""

    class Info(ctypes.Structure):
        _fields_ = [("size", wt.DWORD), ("all", wt.RECT), ("work", wt.RECT), ("flags", wt.DWORD)]

    u = ctypes.windll.user32
    u.MonitorFromPoint.argtypes, u.MonitorFromPoint.restype = [wt.POINT, wt.DWORD], wt.HMONITOR
    u.GetMonitorInfoW.argtypes = [wt.HMONITOR, ctypes.c_void_p]
    m, info, dx, dy = u.MonitorFromPoint(wt.POINT(x, y), 2), Info(), wt.UINT(96), wt.UINT(96)
    info.size = ctypes.sizeof(info)
    u.GetMonitorInfoW(m, ctypes.byref(info))
    try:
        ctypes.windll.shcore.GetDpiForMonitor(wt.HMONITOR(m), 0, ctypes.byref(dx), ctypes.byref(dy))
    except OSError:
        pass
    r = info.all
    return (r.left, r.top, r.right, r.bottom), dx.value / 96


def paint(screen: Box, scale: float, accent: tuple[int, int, int], points: list[tuple[int, int]] | None = None, answer: Answer | None = None) -> np.ndarray:
    """One picture as large as the screen (premultiplied RGBA)."""
    from PIL import Image, ImageDraw, ImageFont

    x0, y0, x1, y1 = screen
    im = Image.new("RGBA", (x1 - x0, y1 - y0))
    d = ImageDraw.Draw(im)
    k = scale
    if points and len(points) > 1:
        line = [(x - x0, y - y0) for x, y in points]
        d.line(line, (*accent, 90), round(11 * k), joint="curve")
        d.line(line, (*accent, 255), round(4 * k), joint="curve")
        d.line(line, (255, 236, 214, 255), max(1, round(1.4 * k)), joint="curve")
    if answer:
        boxes = [t.box for t in answer.things] or [answer.region]
        for b in boxes:
            pad = round(5 * k)
            box = (b[0] - x0 - pad, b[1] - y0 - pad, b[2] - x0 + pad, b[3] - y0 + pad)
            d.rounded_rectangle(box, 7 * k, None, (0, 0, 0, 170), round(6 * k))
            d.rounded_rectangle(box, 7 * k, None, (*accent, 255), round(3 * k))
        try:
            big, small = ImageFont.truetype("bahnschrift.ttf", round(17 * k)), ImageFont.truetype("segoeui.ttf", round(14 * k))
        except OSError:
            big = small = ImageFont.load_default(round(15 * k))
        rows = [(f"I heard “{answer.heard[:70]}”", small, (190, 178, 176))] if answer.heard else []
        rows += [(t, big, (244, 235, 226)) for t in textwrap.wrap(answer.text, 46)[:7]]
        rows += [("Esc clears this. Nothing was clicked, saved or sent.", small, (190, 178, 176))]
        wide = round(max(d.textlength(t, f) for t, f, _ in rows) + 36 * k)
        tall = round(sum(f.size * 1.42 for _, f, _ in rows) + 24 * k)
        area = (min(b[0] for b in boxes) - x0, min(b[1] for b in boxes) - y0, max(b[2] for b in boxes) - x0, max(b[3] for b in boxes) - y0)
        left = min(max(8, area[0]), im.width - wide - 8)
        top = area[3] + round(16 * k)
        if top + tall > im.height - 8:  # no room below: above it
            top = max(8, area[1] - tall - round(16 * k))
        d.rectangle((left, top, left + wide, top + tall), (13, 9, 11, 244))
        d.rectangle((left, top, left + wide, top + round(3 * k)), (*accent, 255))
        y = top + 14 * k
        for text, font, colour in rows:
            d.text((left + 18 * k, y), text, (*colour, 255), font)
            y += font.size * 1.42
    out = np.asarray(im).astype(np.uint16)
    out[..., :3] = out[..., :3] * out[..., 3:] // 255
    return out.astype(np.uint8)


class Marks:
    """Lives in the widget's thread. It costs nothing while there is nothing to show."""

    def __init__(self, app: Any, root: Any):
        self.app, self.root, self.win, self.glass = app, root, None, None
        self.screen: Box = (0, 0, 0, 0)
        self.scale, self.drawn = 1.0, None

    def _open(self, x: int, y: int) -> None:
        import tkinter as tk

        from ultron.orb_window import Glass

        self.screen, self.scale = screen_of(x, y)
        w, h = self.screen[2] - self.screen[0], self.screen[3] - self.screen[1]
        self.win = tk.Toplevel(self.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.geometry(f"{w}x{h}{self.screen[0]:+d}{self.screen[1]:+d}")
        self.win.update_idletasks()
        self.glass = Glass(int(self.win.frame(), 16), w, h)
        self.drawn = None

    def close(self) -> None:
        if self.win is not None:
            self.glass.close()
            self.win.destroy()
            self.win = self.glass = None

    def step(self) -> None:
        c = self.app.circle
        c.check()
        trace, answer = c.trace, c.answer
        if answer is None and (trace is None or len(trace.points) < 2):
            return self.close()
        points = list(trace.points) if trace else None
        key = (len(points) if points else 0, id(answer))
        if self.win is None:
            self._open(*(points[0] if points else answer.region[:2]))
        if key == self.drawn:
            return
        self.drawn = key
        u = self.glass.u
        style = u.GetWindowLongW(self.glass.hwnd, -20)
        u.SetWindowLongW(self.glass.hwnd, -20, style | THROUGH)
        accent = _colour((getattr(self.app, "mode", None) or {}).get("accent"))
        self.glass.show(paint(self.screen, self.scale, accent, points, answer))
