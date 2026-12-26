"""The live notch at the top edge of the screen: a blade of black lacquer with the seal of the sin that is on.

At rest it is a thin ember. It opens while something is going on: what you said, what is being answered, a question that waits.
Push the mouse against the top edge and it shows the last words and three buttons. Otherwise clicks go through it, and it never
takes the keyboard. The idea of a living notch is from HeyClicky; everything drawn here is our own.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import math
import textwrap
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

W, H = 470, 190
REST = (96, 7)
THROUGH = 0x20  # clicks go to what is below
LINGER_S, DWELL_S, SIN_S = 0.8, 0.28, 2.6
LABELS = {"starting": "Waking up", "hearing": "Listening", "thinking": "Thinking", "speaking": "Speaking", "holding": "On hold", "error": "No microphone", "waiting": "Say yes or no"}
BUTTONS = ("Open window", "Mute", "Be quiet")
BONE, ASH, LACQUER = (244, 235, 226), (184, 172, 170), (12, 8, 11)


@dataclass(frozen=True)
class View:
    kind: str = "rest"  # rest | word | text | open | sin
    state: str = ""
    title: str = ""
    lines: tuple[str, ...] = ()
    buttons: tuple[str, ...] = ()
    beast: str = "dragon"
    lit: bool = True

    @property
    def size(self) -> tuple[float, float]:
        if self.kind == "rest":
            return REST
        wide = max([len(self.title) * 9.4] + [len(x) * 7.1 for x in self.lines])
        return (min(W - 20, max(410 if self.buttons else 150, 84 + wide)), (42 if not self.lines else 40 + 19 * len(self.lines)) + (44 if self.buttons else 0))


@lru_cache(maxsize=1)
def _seals() -> dict[str, dict]:
    return {s["beast"]: s for s in json.loads((Path(__file__).resolve().parent / "orb_frames" / "sins.json").read_text())}


@lru_cache(maxsize=8)
def _font(name: str, size: int):
    from PIL import ImageFont

    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.load_default(size)


def button_boxes(view: View, w: float, h: float) -> list[tuple[float, float, float, float]]:
    """Where the buttons are, from the middle of the top edge (no scale)."""
    if not view.buttons:
        return []
    each = (w - 56) / len(view.buttons)
    return [(-w / 2 + 28 + i * each, h - 42, -w / 2 + 28 + (i + 1) * each - 8, h - 10) for i in range(len(view.buttons))]


def draw(view: View, w: float, h: float, level: float, tick: int, accent: tuple[int, int, int], scale: float = 1.0, over: int = -1) -> np.ndarray:
    """One picture of it (premultiplied RGBA), always as large as the window; the notch hangs from the middle of its top edge."""
    from PIL import Image, ImageDraw

    k = 2 * scale
    n, m = min(round(W * scale), round((w + 6) * scale) + 1) // 2 * 2 * 2, min(round(H * scale), round((h + 22) * scale)) * 2  # only what there is to see
    im = Image.new("RGBA", (n, m))
    d = ImageDraw.Draw(im)
    c = n / 2

    def at(x: float, y: float) -> tuple[float, float]:
        return c + x * k, y * k

    half, cut = w / 2, min(16.0, h * 0.42)
    edge = [(half - cut, h), (12.0, h), (0.0, h + min(5.0, h * 0.4)), (-12.0, h), (-half + cut, h)]  # the point of the blade
    calm = view.kind == "rest" or view.state in ("holding", "waiting", "error", "")
    if not calm:  # flames along the edge: higher with your voice, restless while it thinks
        tall = {"hearing": 3 + 13 * level, "thinking": 9.0, "speaking": 6.0}.get(view.state, 4.0)
        for colour, share, phase in (((*accent, 150), 1.0, 0.0), ((255, 226, 190, 210), 0.5, 1.7)):
            pts = [at(half - cut, h - 1)]
            count = max(6, int(w / 11))
            for i in range(count * 2 + 1):
                x = half - cut - (w - 2 * cut) * i / (count * 2)
                lick = tall * share * (0.35 + 0.65 * abs(math.sin(tick * 0.42 + i * 1.9 + phase))) if i % 2 else 0.0
                pts.append(at(x, h - 1 + lick * (1 - 0.55 * abs(x) / half)))
            d.polygon([*pts, at(-half + cut, h - 1)], colour)
    d.polygon([at(-half, 0), at(half, 0), *(at(*p) for p in edge)], (*LACQUER, 242))
    glow = 0.45 + 0.3 * math.sin(tick * 0.12) if view.kind == "rest" else 1.0
    line = tuple(round(a * (glow if view.lit else 0.35) + 90 * (0 if view.lit else 0.65)) for a in accent)
    d.line([at(*p) for p in edge], (*line, 255), max(1, round(1.6 * k)), joint="curve")
    whole = (round(H * scale), round(W * scale))
    if view.kind == "rest" or h < 30:
        return _placed(_small(im), whole)

    r = min(15.0, h / 2 - 5)
    x, y = -half + cut + 17, min(22.0, h / 2)
    pulse = 1 + (0.10 * level if view.state == "hearing" else 0.05 * math.sin(tick * 0.5) if view.state == "thinking" else 0)
    if view.state == "thinking":  # a spark runs around the seal
        a = tick * 0.35
        d.arc([*at(x - r - 3.5, y - r - 3.5), *at(x + r + 3.5, y + r + 3.5)], math.degrees(a), math.degrees(a) + 110, (255, 226, 190, 255), round(1.6 * k))
    d.ellipse([*at(x - r * pulse, y - r * pulse), *at(x + r * pulse, y + r * pulse)], (*(round(v * 0.22) for v in accent), 255), (*line, 255), round(1.3 * k))
    seal = _seals().get(view.beast) or _seals()["dragon"]
    g = r * pulse * 0.0152
    d.polygon([at(x + px * g, y + py * g) for px, py in seal["shape"]], (*(BONE if view.lit else ASH), 255))
    for hole in seal["holes"]:
        d.polygon([at(x + px * g, y + py * g) for px, py in hole], (*(round(v * 0.22) for v in accent), 255))

    left, room = x + r + 11, half - cut - (x + r + 11) - 6
    big, small = _font("bahnschrift.ttf", round(16 * k)), _font("segoeui.ttf", round(13.5 * k))
    d.text(at(left, 21), _fit(d, view.title, big, room * k), (*BONE, 255), big, anchor="lm")
    for i, text in enumerate(view.lines):
        d.text(at(left, 42 + i * 19), _fit(d, text, small, (room + 6) * k), (*ASH, 255), small, anchor="lm")
    for i, (b, box) in enumerate(zip(view.buttons, button_boxes(view, w, h), strict=True)):
        d.rectangle([*at(box[0], box[1]), *at(box[2], box[3])], (*(round(v * (0.42 if i == over else 0.16) + 18) for v in accent), 255))
        d.text(at((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), b, (*BONE, 255), small, anchor="mm")
    return _placed(_small(im), whole)


def _placed(part: np.ndarray, whole: tuple[int, int]) -> np.ndarray:
    """The picture in the middle of the top edge of an empty one."""
    out = np.zeros((*whole, 4), np.uint8)
    h, w = min(part.shape[0], whole[0]), min(part.shape[1], whole[1])
    left = (whole[1] - w) // 2
    out[:h, left : left + w] = part[:h, :w]
    return out


def _fit(d: Any, text: str, font: Any, room: float) -> str:
    if d.textlength(text, font) <= room:
        return text
    while text and d.textlength(text + "…", font) > room:
        text = text[:-1]
    return text.rstrip() + "…"


def _small(im: Any) -> np.ndarray:
    a = np.asarray(im).astype(np.uint16)
    a[..., :3] = a[..., :3] * a[..., 3:] // 255
    h, w = a.shape[0] // 2, a.shape[1] // 2
    return ((a[0 : h * 2 : 2, 0 : w * 2 : 2] + a[1 : h * 2 : 2, 0 : w * 2 : 2] + a[0 : h * 2 : 2, 1 : w * 2 : 2] + a[1 : h * 2 : 2, 1 : w * 2 : 2]) // 4).astype(np.uint8)


def _plain(text: str) -> str:
    from ultron.ultron_voice import PRIVATE

    return " ".join(str(text or "").replace(PRIVATE, "").split())


def _colour(accent: Any) -> tuple[int, int, int]:
    try:
        return tuple(int(str(accent).lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return (255, 70, 50)


class Notch:
    """Lives in the widget's thread, because Tk only works in one."""

    def __init__(self, app: Any, root: Any, scale: float, open_window: Any = None):
        import tkinter as tk

        from ultron.orb_window import Glass

        self.app, self.scale, self.open_window = app, scale, open_window or (lambda: None)
        self.win = tk.Toplevel(root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.w, self.h = round(W * scale), round(H * scale)
        self.left = (root.winfo_screenwidth() - self.w) // 2
        self.win.geometry(f"{self.w}x{self.h}+{self.left}+0")
        self.win.update_idletasks()
        self.glass = Glass(int(self.win.frame(), 16), self.w, self.h)
        self.win.bind("<ButtonRelease-1>", self._click)
        self.shown, self.wide, self.high = False, *map(float, REST)
        self.view, self.kept, self.kept_at = View(), View(), 0.0
        self.edge_at = self.inside_at = 0.0  # when the pointer came to the edge, and was last inside
        self.open, self.tick, self.last, self.full = False, 0, None, False
        self.mode, self.sin_until = self._mode(), 0.0

    def _mode(self) -> dict:
        return getattr(self.app, "mode", None) or {}

    # -- what to show

    def _now(self) -> View:
        a, mode = self.app, self._mode()
        lit = a.s.get("listening", True)
        base = {"beast": mode.get("beast", "dragon"), "lit": lit}
        asked = a.state in ("follow", "idle") and getattr(a, "asked", lambda: False)()
        launch = getattr(a, "launch", None)
        if launch is not None and not launch.over and not self.open:
            text = launch.text if not launch.ready else "Tuning my own ears. In the window you can speak already."
            return View("text", "starting", "Waking up" if not launch.ready else "Nearly there", (text,), **base)
        title, line, until = getattr(a, "hint", ("", "", 0.0))
        if time.time() < until and not self.open:
            return View("text", "", title, (line,), **base)
        state = "waiting" if asked else a.state if a.state in LABELS else ""
        heard, says = _plain(getattr(a, "words", "")), _plain(getattr(getattr(a, "mouth", None), "now", ""))
        if self.open:
            lines = [f"You: {heard}"] if heard else []
            lines += textwrap.wrap(f"Lostvayne: {_plain(getattr(a, 'said', ''))}", 54)[:3] if getattr(a, "said", "") else []
            tip = "Ctrl+Alt+M opens the microphone again." if not lit else "Say “Lost Vein”, clap twice, or hold Ctrl+Alt+Space."
            title = "Muted" if not lit else LABELS.get(state) or _sin(mode)
            return View("open", state, title, tuple(lines or [tip]), (BUTTONS[0], BUTTONS[1] if lit else "Unmute", BUTTONS[2]), **base)
        if time.time() < self.sin_until:
            return View("sin", "speaking", _sin(mode), (str(mode.get("title", "")),) if mode.get("title") else (), **base)
        if state == "speaking" and says:
            return View("text", state, LABELS[state], tuple(textwrap.wrap(says, 52)[:3]), **base)
        if state in ("thinking", "holding") and heard:
            return View("text", state, LABELS[state], (f"“{heard}”",), **base)
        return View("word", state, LABELS[state], **base) if state else View(**base)

    # -- the mouse

    def _pointer(self) -> tuple[float, float]:
        """From the middle of the top edge, without the scale."""
        p = wt.POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(p))
        return (p.x - self.left - self.w / 2) / self.scale, p.y / self.scale

    def _hover(self) -> int:
        """Opens it when the pointer rests against the edge; which button it is over, or -1."""
        x, y = self._pointer()
        now = time.time()
        if self.open:
            if abs(x) <= self.wide / 2 + 10 and y <= self.high + 12:
                self.inside_at = now
            elif now - self.inside_at > 0.35:
                self.open = False
        elif y <= 1 and abs(x) < max(REST[0], self.wide) / 2 and not self.full:
            self.edge_at = self.edge_at or now
            if now - self.edge_at > DWELL_S:
                self.open, self.inside_at = True, now
        else:
            self.edge_at = 0.0
        if not self.open:
            return -1
        return next((i for i, b in enumerate(button_boxes(self.view, self.wide, self.high)) if b[0] <= x <= b[2] and b[1] <= y <= b[3]), -1)

    def _click(self, _event: Any) -> None:
        over = self._hover() if self.open and self.view.buttons else -1
        if over == 0:
            self.open_window()
        elif over == 1:
            self.app.mute()
        elif over == 2:
            self.app.mouth.stop()

    def _covered(self) -> bool:
        """A film or a game fills the whole screen: nothing hangs into the picture then."""
        u, r = self.glass.u, wt.RECT()
        front = u.GetForegroundWindow()
        name = ctypes.create_unicode_buffer(40)
        u.GetClassNameW(wt.HWND(front), name, 40)
        if not front or name.value in ("Progman", "WorkerW", "Shell_TrayWnd"):
            return False
        u.GetWindowRect(wt.HWND(front), ctypes.byref(r))
        m = u.GetSystemMetrics
        return r.left <= 0 and r.top <= 0 and r.right >= m(0) and r.bottom >= m(1) and not u.GetWindowLongW(wt.HWND(front), -16) & 0xC00000

    # -- every 50 ms

    def step(self) -> None:
        self.tick += 1
        if not self.app.s.get("pill", True):
            if self.shown:
                self.win.withdraw()
                self.shown = False
            return
        if self.tick % 20 == 1:
            self.full = self._covered()
        mode = self._mode()
        if mode.get("name") != self.mode.get("name"):
            self.mode, self.sin_until = mode, time.time() + SIN_S
        over = self._hover()
        view = self._now()
        if view.kind != "rest":
            self.kept, self.kept_at = view, time.time()
        elif time.time() - self.kept_at < LINGER_S and self.kept.kind != "open":
            view = self.kept
        self.view = view
        if view.kind == "rest" and self.full:
            if self.shown:
                self.win.withdraw()
                self.shown = False
            return
        w, h = view.size
        self.wide += (w - self.wide) * 0.42
        self.high += (h - self.high) * 0.42
        still = abs(w - self.wide) < 1 and abs(h - self.high) < 1
        if still:
            self.wide, self.high = w, h
        busy = view.state in ("hearing", "thinking", "speaking")
        key = (view, over, round(self.wide), round(self.high), mode.get("accent"), self.tick // 2 if busy else self.tick // 12 if view.kind == "rest" else 0)
        if self.shown and still and key == self.last:
            return
        self.last = key
        if not self.shown:
            self.win.deiconify()
            self.shown = True
        self.glass.hwnd = wt.HWND(int(self.win.frame(), 16))
        u = self.glass.u
        style = u.GetWindowLongW(self.glass.hwnd, -20)
        want = style & ~THROUGH if self.open else style | THROUGH
        if want != style:
            u.SetWindowLongW(self.glass.hwnd, -20, want)
        # Text only once it is nearly as large as it needs to be, or it would run over the edge
        ready = View("word", view.state, "", (), (), view.beast, view.lit) if view.kind != "rest" and (self.wide < w * 0.8 or self.high < h * 0.8) else view
        self.glass.show(draw(ready, self.wide, self.high, getattr(self.app, "level", 0.0), self.tick, _colour(mode.get("accent")), self.scale, over))


def _sin(mode: dict) -> str:
    if mode.get("label"):
        return f"{mode['label']} mode"
    return f"{str(mode.get('beast', 'dragon')).capitalize()}'s Sin of {str(mode.get('name', 'wrath')).capitalize()}"
