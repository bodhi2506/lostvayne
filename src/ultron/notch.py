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

from ultron.motion import Spring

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


def _tall(view: View, level: float) -> float:
    """The flames along the edge: higher with your voice, restless while it thinks."""
    return {"hearing": 3 + 13 * level, "thinking": 9.0, "speaking": 6.0, "starting": 4.0}.get(view.state, 0.0)


def body(view: View, w: float, h: float, level: float, tick: float, accent: tuple[int, int, int], scale: float, tall: float) -> np.ndarray:
    """The blade, its flames and the seal, without words (premultiplied RGBA). Drawn anew for every picture, so it has to be quick."""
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
    if tall > 0.3:
        room = half - cut
        count = int(room / 5.5) | 1
        for colour, share, phase in (((*accent, 150), 1.0, 0.0), ((255, 226, 190, 210), 0.5, 1.7)):
            pts = [at(room, h - 1)]
            for i in range(count, -count - 1, -1):  # counted from the middle: they stay where they are while it grows
                x = i * 5.5
                if abs(x) < room:
                    lick = tall * share * (0.35 + 0.65 * abs(math.sin(tick * 0.42 + i * 1.9 + phase))) if i % 2 else 0.0
                    pts.append(at(x, h - 1 + lick * (1 - 0.55 * abs(x) / half) * min(1.0, (room - abs(x)) / 16)))
            d.polygon([*pts, at(-room, h - 1)], colour)
    d.polygon([at(-half, 0), at(half, 0), *(at(*p) for p in edge)], (*LACQUER, 242))
    awake = min(1.0, max(0.0, (h - REST[1]) / 28))
    glow = awake + (1 - awake) * (0.45 + 0.3 * math.sin(tick * 0.12))
    line = tuple(round(a * (glow if view.lit else 0.35) + 90 * (0 if view.lit else 0.65)) for a in accent)
    d.line([at(*p) for p in edge], (*line, 255), max(1, round(1.6 * k)), joint="curve")
    r = min(15.0, h / 2 - 5)
    if r > 2:  # it grows out of the edge and goes back into it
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
    return np.array(im.convert("RGBa").reduce(2))


@lru_cache(maxsize=16)
def words(title: str, lines: tuple[str, ...], buttons: tuple[str, ...], w: float, h: float, accent: tuple[int, int, int], scale: float, over: int) -> np.ndarray | None:
    """Everything that is written on it, for its full size (premultiplied). Slow to draw, so it is drawn once and then only moved and faded."""
    from PIL import Image, ImageDraw

    if not (title or lines or buttons):
        return None
    k = 2 * scale
    im = Image.new("RGBA", (round(w * scale) * 2, round(h * scale) * 2))
    d = ImageDraw.Draw(im)
    cut, r = min(16.0, h * 0.42), min(15.0, h / 2 - 5)
    left = cut + 17 + r + 11
    room = w - cut - left - 6
    big, small = _font("bahnschrift.ttf", round(16 * k)), _font("segoeui.ttf", round(13.5 * k))
    d.text((left * k, 21 * k), _fit(d, title, big, room * k), (*BONE, 255), big, anchor="lm")
    for i, text in enumerate(lines):
        d.text((left * k, (42 + i * 19) * k), _fit(d, text, small, (room + 6) * k), (*ASH, 255), small, anchor="lm")
    for i, (b, box) in enumerate(zip(buttons, button_boxes(View(buttons=buttons), w, h), strict=True)):
        x0, y0, x1, y1 = (box[0] + w / 2) * k, box[1] * k, (box[2] + w / 2) * k, box[3] * k
        d.rectangle((x0, y0, x1, y1), (*(round(v * (0.42 if i == over else 0.16) + 18) for v in accent), 255))
        d.text(((x0 + x1) / 2, (y0 + y1) / 2), b, (*BONE, 255), small, anchor="mm")
    return np.asarray(im.convert("RGBa").reduce(2)).astype(np.uint16)


def lay(on: np.ndarray, layer: np.ndarray | None, alpha: float, w: float, h: float, scale: float) -> None:
    """Puts the words on the blade, hanging from its left corner, and never over its edge."""
    if layer is None or alpha <= 0.01:
        return
    left = round(on.shape[1] / 2 - w / 2 * scale)
    skip = max(0, -left)
    wide = min(layer.shape[1] - skip, on.shape[1] - left - skip, round((w - 6) * scale) - skip)
    high = min(layer.shape[0], on.shape[0], round((h - 2) * scale))
    if wide <= 0 or high <= 0:
        return
    top = layer[:high, skip : skip + wide]
    if alpha < 1:
        top = top * round(alpha * 256) >> 8
    under = on[:high, left + skip : left + skip + wide]
    under[...] = top + under * (255 - top[..., 3:]) // 255


def draw(view: View, w: float, h: float, level: float, tick: float, accent: tuple[int, int, int], scale: float = 1.0, over: int = -1) -> np.ndarray:
    """One picture of it at rest in this size (premultiplied RGBA), as large as the window; it hangs from the middle of its top edge."""
    part = body(view, w, h, level, tick, accent, scale, _tall(view, level))
    lay(part, words(view.title, view.lines, view.buttons, w, h, accent, scale, over), 1.0, w, h, scale)
    return _placed(part, (round(H * scale), round(W * scale)))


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
        self.clock = time.perf_counter
        self.shape = Spring(0.30, 0.84)  # quick, soft at both ends, and it swings over by a hair
        self.shape.jump(*REST)
        self.now, self.moving, self.looked = self.clock(), False, 0.0
        self.tall = self.level = 0.0
        self.ink: np.ndarray | None = None  # the words of now, and those that are just fading away
        self.gone: np.ndarray | None = None
        self.ink_alpha = self.gone_alpha = 0.0
        self.said: tuple = ()
        draw(View("text", "speaking", "Speaking", ("Aa",)), 150, 61, 0, 0, (255, 70, 50), scale)  # loads the letters now, not in the first movement
        self.view, self.kept, self.kept_at = View(), View(), 0.0
        self.edge_at = self.inside_at = 0.0  # when the pointer came to the edge, and was last inside
        self.open, self.tick, self.last, self.full = False, 0.0, None, False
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

    # -- one picture

    def step(self) -> int:
        """Moves on by the time that has passed. Returns after how many milliseconds the next picture is needed."""
        now = self.clock()
        dt, self.now = min(0.05, max(0.0, now - self.now)), now
        self.tick += dt * 20
        if not self.app.s.get("pill", True):
            self._hide()
            return 200
        if now - self.looked > 1 or not self.looked:
            self.looked, self.full = now, self._covered()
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
            self._hide()
            return 100
        accent = _colour(mode.get("accent"))
        self._move(view, dt)
        self._write(view, accent, over, dt)
        busy = view.state in ("hearing", "thinking", "speaking")
        key = (view, over, accent, int(self.tick) // 12 if view.kind == "rest" else 0)
        if self.moving or busy or not self.shown or key != self.last:
            self.last = key
            self._paint(view, accent)
        return 15 if self.moving else 33 if busy else 50

    def _hide(self) -> None:
        if self.shown:
            self.win.withdraw()
            self.shown = False
        self.shape.jump(*REST)
        self.wide, self.high = map(float, REST)
        self.ink = self.gone = None
        self.said, self.tall, self.moving = (), 0.0, False

    def _move(self, view: View, dt: float) -> None:
        w, h = view.size
        level = getattr(self.app, "level", 0.0)
        s = self.shape
        # At rest it looks up only every 50 ms: counted as movement, that would be a leap at the start.
        s.step(w, h, dt if self.moving else min(dt, 0.016))
        self.level += (level - self.level) * (1 - math.exp(-dt / 0.06))
        tall = _tall(view, self.level)
        self.tall += (tall - self.tall) * (1 - math.exp(-dt / 0.07))
        there = max(abs(w - s.x), abs(h - s.y)) < 0.4 and max(abs(s.vx), abs(s.vy)) < 12
        if there:
            s.jump(w, h)
        self.wide, self.high = s.x, max(5.0, s.y)
        fading = self.gone is not None or (self.ink is not None and self.ink_alpha < 1)
        self.moving = not there or fading or abs(tall - self.tall) > 0.5 and view.state not in ("hearing", "thinking", "speaking")

    def _write(self, view: View, accent: tuple[int, int, int], over: int, dt: float) -> None:
        """The old words fade away, and then the new ones come, when there is room for them."""
        w, h = view.size
        said = (view.title, view.lines, view.buttons, accent)
        if said != self.said:
            if self.ink is not None:
                self.gone, self.gone_alpha = self.ink, self.ink_alpha
            self.said, self.ink_alpha, self.moving = said, 0.0, True
        self.ink = words(*said[:3], w, h, accent, self.scale, over)
        if self.gone is not None:
            self.gone_alpha -= dt / 0.09
            if self.gone_alpha <= 0:
                self.gone = None
        elif min(self.wide / w, self.high / h) > 0.7:
            self.ink_alpha = min(1.0, self.ink_alpha + dt / 0.14)

    def _paint(self, view: View, accent: tuple[int, int, int]) -> None:
        if not self.shown:
            self.win.deiconify()
            self.shown = True
        self.glass.hwnd = wt.HWND(int(self.win.frame(), 16))
        u = self.glass.u
        style = u.GetWindowLongW(self.glass.hwnd, -20)
        want = (style & ~THROUGH if self.open else style | THROUGH) | 0x80000 | 0x80 | 0x08000000  # layered, no taskbar button, never takes the keyboard
        if want != style:
            u.SetWindowLongW(self.glass.hwnd, -20, want)
        part = body(view, self.wide, self.high, self.level, self.tick, accent, self.scale, self.tall)
        lay(part, self.gone, self.gone_alpha, self.wide, self.high, self.scale)
        lay(part, self.ink, self.ink_alpha, self.wide, self.high, self.scale)
        self.glass.patch(part, max(0, (self.w - part.shape[1]) // 2), 0)


def _sin(mode: dict) -> str:
    if mode.get("label"):
        return f"{mode['label']} mode"
    return f"{str(mode.get('beast', 'dragon')).capitalize()}'s Sin of {str(mode.get('name', 'wrath')).capitalize()}"
