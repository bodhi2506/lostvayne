"""The marks on the screen: the outline while it is drawn, then a ring around the thing or the outline itself, and a card beside it.

A see-through window over the screen the mouse is on. Clicks go through it and it never takes the keyboard.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import math
import textwrap
import time
from typing import Any

import numpy as np

from ultron.circle import Answer, Box, flight, flight_time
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


def _smooth(points: list[tuple[int, int]], times: int = 2) -> list[tuple[float, float]]:
    """The hand's line without its corners (Chaikin)."""
    pts = np.asarray(points, float)
    for _ in range(times):
        if len(pts) < 3:
            break
        a, b = pts[:-1], pts[1:]
        cut = np.empty((2 * len(a), 2))
        cut[::2], cut[1::2] = a * 0.75 + b * 0.25, a * 0.25 + b * 0.75
        pts = np.vstack([pts[:1], cut, pts[-1:]])
    return [tuple(p) for p in pts]


def stroke(points: list[tuple[int, int]], screen: Box, scale: float, accent: tuple[int, int, int], closed: bool = False) -> tuple[np.ndarray, int, int]:
    """The drawn line as a burning trace: (picture of only that part, left, top). Fast enough to follow the hand."""
    from PIL import Image, ImageDraw

    pad = round(12 * scale)
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    x0, y0 = max(screen[0], min(xs) - pad), max(screen[1], min(ys) - pad)
    x1, y1 = min(screen[2], max(xs) + pad), min(screen[3], max(ys) + pad)
    im = Image.new("RGBA", (max(1, x1 - x0), max(1, y1 - y0)))
    d = ImageDraw.Draw(im)
    line = [(x - x0, y - y0) for x, y in (_smooth([*points, points[0]]) if closed else _smooth(points, 1))]
    if closed and len(line) > 2:
        d.polygon(line, (*accent, 26))
    for colour, wide in (((*accent, 70), 13), ((*accent, 255), 5), ((255, 240, 222, 255), 1.8)):
        d.line(line, colour, max(1, round(wide * scale)), joint="curve" if closed or wide > 6 else None)
    if not closed:  # the burning tip
        x, y = line[-1]
        r = 5 * scale
        d.ellipse((x - r, y - r, x + r, y + r), (255, 244, 228, 255), (*accent, 255), max(1, round(2 * scale)))
    return _ready(im), x0 - screen[0], y0 - screen[1]


def _ready(im) -> np.ndarray:
    out = np.asarray(im).astype(np.uint16)
    out[..., :3] = out[..., :3] * out[..., 3:] // 255
    return out.astype(np.uint8)


def paint(screen: Box, scale: float, accent: tuple[int, int, int], answer: Answer, tick: int = 0) -> np.ndarray:
    """What was marked and the card with the answer, as large as the screen (premultiplied RGBA)."""
    from PIL import Image, ImageDraw, ImageFont

    x0, y0, x1, y1 = screen
    im = Image.new("RGBA", (x1 - x0, y1 - y0))
    d = ImageDraw.Draw(im)
    k = scale
    boxes = [t.box for t in answer.things] or [answer.region]
    whole = boxes == [(0, 0, 0, 0)] or (not answer.things and not answer.outline and boxes[0][2] - boxes[0][0] > 0.8 * (x1 - x0))
    if not answer.outline and not whole:
        for b in boxes:
            pad = round(5 * k)
            box = (b[0] - x0 - pad, b[1] - y0 - pad, b[2] - x0 + pad, b[3] - y0 + pad)
            d.rounded_rectangle(box, 7 * k, None, (0, 0, 0, 170), round(6 * k))
            d.rounded_rectangle(box, 7 * k, None, (*accent, 255), round(3 * k))
    if answer.text or answer.heard:
        try:
            big, small = ImageFont.truetype("bahnschrift.ttf", round(17 * k)), ImageFont.truetype("segoeui.ttf", round(14 * k))
        except OSError:
            big = small = ImageFont.load_default(round(15 * k))
        rows = [(f"I heard “{answer.heard[:70]}”", small, (190, 178, 176))] if answer.heard else []
        rows += [(t, big, (244, 235, 226)) for part in answer.text.split("\n") for t in (textwrap.wrap(part, 48) or [""])][:11]
        rows += [("Esc clears this. Nothing was clicked or sent.", small, (190, 178, 176))]
        wide = round(max(d.textlength(t, f) for t, f, _ in rows) + 36 * k)
        tall = round(sum(f.size * 1.42 for _, f, _ in rows) + 24 * k)
        if whole:  # an answer about something from before belongs to no place: it hangs below the notch
            left, top = (im.width - wide) // 2, round(70 * k)
        else:
            area = (min(b[0] for b in boxes) - x0, min(b[1] for b in boxes) - y0, max(b[2] for b in boxes) - x0, max(b[3] for b in boxes) - y0)
            left = max(8, min(area[0], im.width - wide - 8))
            top = area[3] + round(16 * k)
            if top + tall > im.height - 8:  # no room below: above it, or beside it when it is as high as the screen
                top = area[1] - tall - round(16 * k)
            if top < 8:
                top = max(8, min(area[1], im.height - tall - 8))
                left = area[2] + round(16 * k) if area[2] + wide + 24 * k < im.width else max(8, area[0] - wide - round(16 * k))
        left, top = max(8, min(left, im.width - wide - 8)), max(8, min(top, im.height - tall - 8))
        d.rectangle((left, top, left + wide, top + tall), (13, 9, 11, 246))
        d.rectangle((left, top, left + wide, top + round(3 * k)), (*accent, 255))
        y = top + 14 * k
        for text, font, colour in rows:
            d.text((left + 18 * k, y), text, (*colour, 255), font)
            y += font.size * 1.42
    out = _ready(im)
    if answer.outline:
        part, left, top = stroke(answer.outline, screen, scale, accent, closed=True)
        spot = out[top : top + part.shape[0], left : left + part.shape[1]]
        free = spot[..., 3:] < 200  # the card stays on top
        np.copyto(spot, part[: spot.shape[0], : spot.shape[1]], where=free)
    return out


def blade(screen: Box, scale: float, accent: tuple[int, int, int], x: float, y: float, turn: float, size: float, trail: list[tuple[float, float]]) -> tuple[np.ndarray, int, int]:
    """The pointer on its way: a small sword, point first, with a burning trail. (picture of only that part, left, top)"""
    from PIL import Image, ImageDraw

    pad = round(70 * scale)
    xs, ys = [x, *(p[0] for p in trail)], [y, *(p[1] for p in trail)]
    left, top = round(max(screen[0], min(xs) - pad)), round(max(screen[1], min(ys) - pad))
    right, bottom = round(min(screen[2], max(xs) + pad)), round(min(screen[3], max(ys) + pad))
    whole, screen = screen, (left, top, max(left + 1, right), max(top + 1, bottom))
    im = Image.new("RGBA", (screen[2] - screen[0], screen[3] - screen[1]))
    d = ImageDraw.Draw(im)
    k = scale * size * 1.25
    for i in range(1, len(trail)):
        share = i / len(trail)
        d.line([(trail[i - 1][0] - screen[0], trail[i - 1][1] - screen[1]), (trail[i][0] - screen[0], trail[i][1] - screen[1])], (*accent, round(190 * share)), max(1, round(7 * share * scale)))
    c, s = math.cos(turn), math.sin(turn)
    at = lambda a, b: (x - screen[0] + (a * c - b * s) * k, y - screen[1] + (a * s + b * c) * k)  # noqa: E731
    d.polygon([at(*p) for p in ((0, 0), (-10, -5), (-31, -4), (-31, 4), (-10, 5))], (246, 236, 224, 255), (20, 10, 14, 255))
    d.polygon([at(*p) for p in ((-1, 0), (-10, 5), (-31, 4), (-31, 0))], (178, 164, 172, 255))
    d.polygon([at(*p) for p in ((-31, -10), (-35, -10), (-35, 10), (-31, 10))], (*accent, 255))
    d.polygon([at(*p) for p in ((-35, -3), (-48, -3), (-48, 3), (-35, 3))], (26, 14, 19, 255), (*accent, 255))
    return _ready(im), left - whole[0], top - whole[1]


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
        self.win.withdraw()  # shown at once, a new window would take the keyboard from your work
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.geometry(f"{w}x{h}{self.screen[0]:+d}{self.screen[1]:+d}")
        self.win.update_idletasks()
        self.glass = Glass(int(self.win.frame(), 16), w, h)
        self._through()
        self.win.deiconify()
        self.win.update_idletasks()
        self.glass.hwnd = wt.HWND(int(self.win.frame(), 16))
        self.drawn = None

    def close(self) -> None:
        if self.win is not None:
            self.glass.close()
            self.win.destroy()
            self.win = self.glass = None

    def _accent(self) -> tuple[int, int, int]:
        return _colour((getattr(self.app, "mode", None) or {}).get("accent"))

    def _fly(self, c: Any, answer: Answer) -> bool:
        """One picture of the flight; False once it has arrived."""
        b = answer.things[0].box
        end = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        share = (time.monotonic() - c.since) / flight_time(c.start, end)
        if share >= 1:
            return False
        if self.win is None:
            self._open(round(end[0]), round(end[1]))
        self.drawn = None
        trail = [flight(c.start, end, max(0.0, share - 0.02 * i))[:2] for i in range(14, -1, -1)]
        self._through()
        self.glass.patch(*blade(self.screen, self.scale, self._accent(), *flight(c.start, end, share), trail))
        return True

    def _through(self) -> None:
        u = self.glass.u
        u.SetWindowLongW(self.glass.hwnd, -20, u.GetWindowLongW(self.glass.hwnd, -20) | THROUGH | 0x80000 | 0x80 | 0x08000000)

    @property
    def quick(self) -> bool:
        """Something moves: many pictures a second are needed."""
        c = self.app.circle
        return c.trace is not None or (c.start is not None and self.win is not None and self.drawn is None)

    def step(self) -> None:
        c = self.app.circle
        c.check()
        trace, answer = c.trace, c.answer
        if answer is None and (trace is None or len(trace.points) < 4):
            return self.close()
        if trace is not None:
            points = list(trace.points)
            if self.win is None:
                self._open(*points[0])
            if self.drawn != len(points):
                self.drawn = len(points)
                self._through()
                self.glass.patch(*stroke(points, self.screen, self.scale, self._accent()))
            return
        if c.start and answer.things and self._fly(c, answer):
            return
        key = (id(answer), answer.text, answer.heard)
        if self.win is None:
            self._open(*(answer.things[0].box if answer.things else answer.region)[:2])
        if key == self.drawn:
            return
        self.drawn = key
        self._through()
        self.glass.show(paint(self.screen, self.scale, self._accent(), answer))
