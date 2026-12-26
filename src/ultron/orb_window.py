"""The floating dragon: a borderless window with real per-pixel transparency, at any size.

scripts/film_orb.py films the pictures; this shows them. Frames are painted with
Windows' UpdateLayeredWindow, so smoke and glow blend into any wallpaper.
"""

from __future__ import annotations

import ctypes
import io
import json
import logging
import threading
import time
from ctypes import wintypes as wt
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

import numpy as np

from ultron.motion import fine

log = logging.getLogger("ultron.desktop")
NAME = "LOSTVAYNE"
ALPHA = {"paused": 0.8}
SIZES = {"Mini": 76, "Small": 110, "Medium": 150, "Large": 220, "Huge": 320}  # pixels on a normal screen
KEEP = 110_000_000  # bytes of ready pictures; the rest is unpacked when it is needed
FADE = 7  # frames to melt from one state into the next


class _Blend(ctypes.Structure):
    _fields_ = [(n, ctypes.c_ubyte) for n in ("op", "flags", "alpha", "format")]


class _Head(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_uint32), ("w", ctypes.c_int32), ("h", ctypes.c_int32),
        ("planes", ctypes.c_uint16), ("bits", ctypes.c_uint16), ("rest", ctypes.c_uint32 * 6),
    ]  # fmt: skip


class Glass:
    """Paints premultiplied RGBA arrays onto a window."""

    def __init__(self, hwnd: int, w: int, h: int):
        self.hwnd, self.w, self.h = wt.HWND(hwnd), w, h
        self.u, self.g = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
        self.u.GetDC.restype, self.u.GetDC.argtypes = wt.HDC, [wt.HWND]
        self.g.CreateCompatibleDC.restype = wt.HDC
        self.g.CreateCompatibleDC.argtypes = [wt.HDC]
        self.g.CreateDIBSection.restype = wt.HBITMAP
        self.g.CreateDIBSection.argtypes = [
            wt.HDC, ctypes.c_void_p, wt.UINT, ctypes.c_void_p, wt.HANDLE, wt.DWORD,
        ]  # fmt: skip
        self.g.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
        self.g.DeleteDC.argtypes, self.g.DeleteObject.argtypes = [wt.HDC], [wt.HGDIOBJ]
        self.u.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
        self.u.UpdateLayeredWindow.argtypes = [
            wt.HWND, wt.HDC, ctypes.c_void_p, ctypes.c_void_p, wt.HDC,
            ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, wt.DWORD,
        ]  # fmt: skip
        self.u.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
        self.u.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_long]
        self.screen = self.u.GetDC(None)
        self.dc = self.g.CreateCompatibleDC(self.screen)
        head, bits = _Head(40, w, -h, 1, 32), ctypes.c_void_p()
        self.bmp = self.g.CreateDIBSection(
            self.dc, ctypes.byref(head), 0, ctypes.byref(bits), None, 0
        )
        self.g.SelectObject(self.dc, self.bmp)
        self.px = np.ctypeslib.as_array(
            ctypes.cast(bits, ctypes.POINTER(ctypes.c_ubyte)), (h, w, 4)
        )

    spot: tuple[int, int, int, int] | None = None  # the part that patch() has filled

    def close(self) -> None:
        self.g.DeleteDC(self.dc)
        self.g.DeleteObject(self.bmp)
        self.u.ReleaseDC(None, self.screen)

    def show(self, rgba: np.ndarray, alpha: float = 1.0) -> bool:
        style = self.u.GetWindowLongW(self.hwnd, -20)
        want = 0x80000 | 0x80 | 0x08000000  # layered, no taskbar button, never takes the keyboard from your work
        if style & want != want:  # Tk resets this at times
            self.u.SetWindowLongW(self.hwnd, -20, style | want)
        self.px[..., :3], self.px[..., 3] = rgba[..., 2::-1], rgba[..., 3]
        self.spot = None
        return self._update(alpha)

    def patch(self, rgba: np.ndarray, left: int, top: int) -> bool:
        """Only this part of an otherwise empty window: what moves is drawn without touching the rest of a whole screen."""
        old = self.spot
        if old is None:
            self.px[...] = 0
        else:
            self.px[old[1] : old[3], old[0] : old[2]] = 0
        h, w = min(rgba.shape[0], self.h - top), min(rgba.shape[1], self.w - left)
        self.px[top : top + h, left : left + w, :3] = rgba[:h, :w, 2::-1]
        self.px[top : top + h, left : left + w, 3] = rgba[:h, :w, 3]
        self.spot = (left, top, left + w, top + h)
        return self._update(1.0)

    def _update(self, alpha: float) -> bool:
        size, origin = (ctypes.c_long * 2)(self.w, self.h), (ctypes.c_long * 2)(0, 0)
        blend = _Blend(0, 0, int(alpha * 255), 1)
        return bool(
            self.u.UpdateLayeredWindow(
                self.hwnd, self.screen, None, size, self.dc, origin, 0, ctypes.byref(blend), 2
            )
        )


def label(w: int, h: int) -> np.ndarray:
    """The name in glowing letters, as a premultiplied RGBA strip."""
    from PIL import Image, ImageDraw, ImageFont

    W, H = w * 3, h * 3
    logo = Path(__file__).resolve().parent / "orb_frames" / "word.png"
    if logo.is_file():  # the logo's own lettering
        word = Image.open(logo).convert("L")
        wide = int(W * 0.80)
        word = word.resize((wide, wide * word.height // word.width), Image.LANCZOS)
        mask = Image.new("L", (W, H), 0)
        mask.paste(word, ((W - wide) // 2, max(0, (H - word.height) // 2)))
        return _glowing(mask, w, h)
    try:
        font = ImageFont.truetype("bahnschrift.ttf", int(H * 0.52))
    except OSError:
        font = ImageFont.truetype("segoeuib.ttf", int(H * 0.52))
    mask = Image.new("L", (W, H), 0)
    d, gap = ImageDraw.Draw(mask), H * 0.09
    x = (W - sum(d.textlength(ch, font) for ch in NAME) - gap * (len(NAME) - 1)) / 2
    for ch in NAME:
        d.text((x, H * 0.16), ch, 255, font)
        x += d.textlength(ch, font) + gap
    return _glowing(mask, w, h)


def _glowing(mask, w: int, h: int) -> np.ndarray:
    from PIL import ImageFilter

    H = h * 3
    ink = np.asarray(mask, float)[..., None] / 255
    glow = np.asarray(mask.filter(ImageFilter.GaussianBlur(H * 0.10)), float)[..., None] / 255
    rgb = ink * np.array([1, 0.30, 0.22]) + glow * (1 - ink) * np.array([0.55, 0.03, 0.02])
    full = np.concatenate([rgb, np.maximum(ink, glow * 0.85)], -1)
    return (full.reshape(h, 3, w, 3, 4).mean((1, 3)) * 255).astype(np.uint8)


class Film:
    """The filmed moods, at the size they are needed in."""

    ORDER = ("idle", "hearing", "speaking", "follow", "thinking", "paused", "holding", "starting", "error", "birth")
    # The creatures of the other sins were filmed in five moods. Waking up and errors stay with the dragon
    LIKE = {"follow": "hearing", "holding": "idle"}

    def __init__(self, folder: Path | None = None):
        self.folder = folder or Path(__file__).resolve().parent / "orb_frames"
        self.dragon: dict[str, tuple[bytes, np.ndarray]] = {}
        for mood in self.ORDER:
            with np.load(self.folder / f"{mood}.npz") as z:
                self.dragon[mood] = z["data"].tobytes(), z["at"]
        self.reels = self.dragon
        self.beast = "dragon"
        self.ready: dict[tuple[str, int], np.ndarray] = {}
        self.size = 0
        self.dye: np.ndarray | None = None  # how the filmed red becomes the colour of the mode
        self.colour = "#ff2a1f"

    def length(self, mood: str) -> int:
        return len(self.reels[mood][1]) - 1

    def _reels_of(self, beast: str) -> dict[str, tuple[bytes, np.ndarray]]:
        try:
            with np.load(self.folder / f"beast-{beast}.npz") as z:
                own = {k[:-3]: (z[f"{k[:-3]}_data"].tobytes(), z[k]) for k in z.files if k.endswith("_at")}
        except (OSError, KeyError, ValueError):
            return self.dragon
        return {**self.dragon, **own, **{mood: own[like] for mood, like in self.LIKE.items() if like in own}}

    def wear(self, colour: str, beast: str = "dragon") -> None:
        """Everything was filmed in red. Its red turns into *colour*; violet smoke and white light stay as they are."""
        if colour == self.colour and beast == self.beast:
            return
        if beast != self.beast:
            self.beast = beast
            self.reels = self.dragon if beast == "dragon" else self._reels_of(beast)
        want = np.array([int(colour[i : i + 2], 16) for i in (1, 3, 5)]) / 255
        filmed = np.array([[1.0, 0.16, 0.12], [0.55, 0.16, 0.86], [1.0, 1.0, 1.0]])
        become = np.array([want, filmed[1], filmed[2]])
        self.colour = colour
        self.dye = None if colour == "#ff2a1f" else np.linalg.solve(filmed, become).astype(np.float32)
        size, self.size = self.size, 0
        self.prepare(size)

    def _unpack(self, mood: str, i: int, size: int) -> np.ndarray:
        from PIL import Image

        data, at = self.reels[mood]
        with Image.open(io.BytesIO(data[at[i] : at[i + 1]])) as im:
            both = np.asarray(im if im.height == size else im.resize((size * 2, size), Image.BILINEAR, reducing_gap=1.5))
        out = np.empty((size, size, 4), np.uint8)
        out[..., :3], out[..., 3] = both[:, :size], both[:, size:, 1]
        if self.dye is not None:
            out[..., :3] = np.clip(out[..., :3].astype(np.float32) @ self.dye, 0, 255)
        np.minimum(out[..., :3], out[..., 3:], out=out[..., :3])  # premultiplied colours never exceed the alpha
        return out

    def frame(self, mood: str, i: int, size: int) -> np.ndarray:
        ready = self.ready.get((mood, size))
        i %= self.length(mood)
        return ready[i] if ready is not None else self._unpack(mood, i, size)

    def prepare(self, size: int) -> None:
        """Unpacks the most used moods in the background, so that showing them costs nothing."""
        if size == self.size:
            return
        self.size = size
        self.ready = {}

        def go() -> None:
            room = KEEP
            for mood in self.ORDER[:-1]:
                n = self.length(mood)
                room -= n * size * size * 4
                if room < 0:
                    return
                reel = np.empty((n, size, size, 4), np.uint8)
                for i in range(n):
                    if self.size != size:
                        return  # it was resized meanwhile
                    reel[i] = self._unpack(mood, i, size)
                    time.sleep(0.002)
                if self.size == size:
                    self.ready[mood, size] = reel

        threading.Thread(target=go, daemon=True, name="ultron-orb").start()


def _over(top: np.ndarray, base: np.ndarray) -> np.ndarray:
    """*top* laid over *base*; both premultiplied RGBA."""
    a = top[..., 3:].astype(np.uint16)
    return (top + (base.astype(np.uint16) * (255 - a) + 127) // 255).clip(0, 255).astype(np.uint8)


def buttons(size: int) -> dict[str, tuple[float, float, float]]:
    """Name: centre and radius of the round buttons that show while the pointer is on the dragon."""
    r = min(17.0, max(12.0, size * 0.082))
    y = size - r - 2
    if size < 104:
        return {"mute": (size / 2, y, r)}
    gap = r * 2 + 6
    return {"smaller": (size / 2 - gap, y, r), "mute": (size / 2, y, r), "bigger": (size / 2 + gap, y, r)}


@lru_cache(24)
def overlay(size: int, open_: bool, muted: bool, hot: str) -> np.ndarray:
    """The buttons, as premultiplied RGBA."""
    from PIL import Image, ImageDraw

    k = 3
    im = Image.new("RGBA", (size * k, size * k))
    d = ImageDraw.Draw(im)
    for name, (x, y, r) in buttons(size).items():
        if not (open_ or (muted and name == "mute")):
            continue
        x, y, r = x * k, y * k, r * k
        on = name == "mute" and muted
        fill = (196, 26, 18, 255) if on else (74, 14, 14, 250) if hot == name else (22, 5, 7, 240)
        d.ellipse((x - r, y - r, x + r, y + r), fill, (255, 140, 100, 235), round(1.2 * k))
        ink, u, w = (255, 240, 226, 255), r / 10, round(max(1.5, r / k * 0.13) * k)
        if name == "mute":
            d.rounded_rectangle((x - 2.3 * u, y - 6 * u, x + 2.3 * u, y + 1.4 * u), 2.3 * u, ink)
            d.arc((x - 4.3 * u, y - 4.6 * u, x + 4.3 * u, y + 3.6 * u), 0, 180, ink, w)
            d.line((x, y + 3.6 * u, x, y + 6 * u), ink, w)
            if on:
                d.line((x - 5.6 * u, y - 5.6 * u, x + 5.6 * u, y + 5.6 * u), (196, 26, 18, 255), w * 3)
                d.line((x - 5.6 * u, y - 5.6 * u, x + 5.6 * u, y + 5.6 * u), ink, w)
        else:
            d.line((x - 4.4 * u, y, x + 4.4 * u, y), ink, w)
            if name == "bigger":
                d.line((x, y - 4.4 * u, x, y + 4.4 * u), ink, w)
    return _premultiplied(im.resize((size, size), Image.LANCZOS))


def _premultiplied(im: Any) -> np.ndarray:
    a = np.asarray(im).astype(np.uint16)
    return np.concatenate([a[..., :3] * a[..., 3:] // 255, a[..., 3:]], -1).astype(np.uint8)


class Seals:
    """While it starts: a crown of black flame with the seven seals of the sins. They ignite one by one, and
    lightning jumps to the next. The last one, at the top, is the dragon: wrath."""

    BURST = 10  # frames a seal flares when it ignites
    COLD, BLACK = (92, 74, 118), (9, 3, 14)
    VIOLET, EMBER, HOT = (168, 72, 255), (255, 62, 34), (255, 236, 206)

    def __init__(self) -> None:
        self.sins = json.loads((Path(__file__).resolve().parent / "orb_frames" / "sins.json").read_text())
        self.count = len(self.sins)
        self.lit_at: dict[int, int] = {}
        rng = np.random.default_rng(7)
        self.spikes = rng.uniform(0.35, 1.0, 98)
        self.phase = rng.uniform(0, 2 * np.pi, 98)

    def angle(self, i: float) -> float:
        """Clockwise from the top; the last seal is the top one."""
        return 2 * np.pi * (i + 1) / self.count - np.pi / 2

    def draw(self, size: int, progress: float, tick: int) -> np.ndarray:
        from PIL import Image, ImageDraw, ImageFont

        k = 3 if size < 200 else 2
        n, c = size * k, size * k / 2
        im = Image.new("RGBA", (n, n))
        d = ImageDraw.Draw(im)
        done = progress * self.count + 1e-6
        for i in range(int(done)):
            self.lit_at.setdefault(i, tick)
        rng = np.random.default_rng(tick // 2)

        def at(a: float, r: float) -> tuple[float, float]:
            return c + np.cos(a) * r * n, c + np.sin(a) * r * n

        # the crown: low and cold where nothing burns yet, tall and restless behind the last seal
        m = len(self.spikes)
        inner, outer = [], []
        for j in range(m * 2 + 1):
            share = j / (m * 2)
            a = 2 * np.pi * share - np.pi / 2
            s = j // 2 % m
            burns = np.clip((done / self.count - share) * 14, 0, 1)
            tall = self.spikes[s] * (0.75 + 0.25 * np.sin(tick * 0.55 + self.phase[s]))
            lean = 0.05 * burns
            outer.append(at(a + (lean if j % 2 else 0), 0.405 + (0.018 + (0.022 + 0.062 * burns) * tall) * (j % 2)))
            inner.append(at(a, 0.392))
            if j % 2 and burns > 0.4:
                tip = outer[-1]
                back = at(a, 0.408)
                d.line((back, tip), (*self.VIOLET, 190), round(1.6 * k))
        d.polygon(outer + inner[::-1], (*self.BLACK, 242))
        d.line(outer, (*self.VIOLET, 150), k)
        d.line([p for p, j in zip(inner, range(m * 2 + 1)) if j / (m * 2) <= done / self.count], (*self.EMBER, 255), round(1.3 * k))
        # lightning from the last burning seal to the next one
        last, nxt = int(done) - 1, min(int(done), self.count - 1)
        if done < self.count and tick % 9 < 6:
            a0, a1 = self.angle(last), self.angle(last + (nxt - last) * (0.45 + 0.55 * (done % 1)))
            way = [at(a0 + (a1 - a0) * t, 0.425 + rng.uniform(-0.042, 0.042) * (0 < t < 1)) for t in np.linspace(0, 1, 9)]
            for width, colour in ((5, (*self.VIOLET, 120)), (2.6, (206, 150, 255, 220)), (1.1, (255, 250, 255, 255))):
                d.line(way, colour, round(width * k), "curve")
        r = 0.066
        for i, sin in enumerate(self.sins):
            x, y = at(self.angle(i), 0.428)
            lit = i in self.lit_at
            flare = max(0.0, 1 - (tick - self.lit_at[i]) / self.BURST) if lit else 0.0
            big = r * n * (1 + 0.45 * flare)
            if flare:
                d.ellipse((x - big * 1.5, y - big * 1.5, x + big * 1.5, y + big * 1.5), (*self.VIOLET, int(130 * flare)))
                for q in range(7):
                    b = rng.uniform(0, 2 * np.pi)
                    d.line((x, y, x + np.cos(b) * big * 1.7, y + np.sin(b) * big * 1.7), (255, 246, 255, int(230 * flare)), k)
            edge = tuple(int(e + (h - e) * flare) for e, h in zip(self.EMBER, self.HOT)) if lit else self.COLD
            d.ellipse((x - big, y - big, x + big, y + big), (*((46, 6, 20) if lit else self.BLACK), 252), (*edge, 255), round(1.5 * k))
            ink = tuple(int(e + (255 - e) * flare) for e in self.HOT) if lit else self.COLD
            g = big * 0.0152
            d.polygon([(x + px * g, y + py * g) for px, py in sin["shape"]], (*ink, 255))
            for hole in sin["holes"]:
                d.polygon([(x + px * g, y + py * g) for px, py in hole], (*((46, 6, 20) if lit else self.BLACK), 255))
        font = ImageFont.truetype("bahnschrift.ttf", max(11, round(size * 0.105)) * k)
        d.text((c, c), f"{round(progress * 100)}%", (255, 244, 230, 255), font, anchor="mm", stroke_width=2 * k, stroke_fill=(16, 2, 14, 235))
        return _premultiplied(im.resize((size, size), Image.BILINEAR, reducing_gap=2.0))

    def end(self, size: int, age: float) -> np.ndarray:
        """All seven burn: a wave runs outward. *age* 0 to 1."""
        from PIL import Image, ImageDraw

        k = 2
        n, c = size * k, size * k / 2
        im = Image.new("RGBA", (n, n))
        d = ImageDraw.Draw(im)
        for late, colour in ((0.0, self.HOT), (0.12, self.VIOLET), (0.24, self.EMBER)):
            t = (age - late) / (1 - late)
            if 0 < t < 1:
                r = (0.10 + 0.39 * (1 - (1 - t) ** 3)) * n
                d.ellipse((c - r, c - r, c + r, c + r), None, (*colour, int(255 * (1 - t))), max(1, round(size * 0.035 * (1 - t) * k)))
        return _premultiplied(im.resize((size, size), Image.BILINEAR))


class DragonWidget:
    """Always-on-top dragon. Click = open Lostvayne, drag = move, wheel or buttons = size, right-click = menu."""

    def __init__(self, app: Any, open_hud: Callable, save: Callable):
        import tkinter as tk

        self.app, self.open_hud, self.save = app, open_hud, save
        self.scale = ctypes.windll.user32.GetDpiForSystem() / 96
        self.film = Film()
        self.size = self.goal = self._real(app.s.get("orb_size", SIZES["Medium"]))
        self.named = bool(app.s.get("orb_name", False))
        self.root = tk.Tk()
        self.root.withdraw()
        self.win = tk.Toplevel(self.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        x, y = app.s.get("widget_pos") or (
            self.root.winfo_screenwidth() - self.size - 24,
            self.root.winfo_screenheight() - self.size - 60,
        )
        self.glass: Glass | None = None
        self._place(x, y)
        self.tick, self.press, self.shown = 0, None, None
        self.state, self.fade, self.born = "", 0, 0
        self.near = 0.0  # when the pointer was last on it
        self.seals: Seals | None = Seals()
        self.crown: np.ndarray | None = None
        self.opened = 0  # the frame in which the start was finished
        self.hot = ""
        self.last: np.ndarray | None = None
        self.before: np.ndarray | None = None
        self.film.prepare(self.size)
        self.pick = tk.IntVar(value=app.s.get("orb_size", SIZES["Medium"]))
        self.show_name = tk.BooleanVar(value=self.named)
        self.muted = tk.BooleanVar(value=False)
        self.menu = tk.Menu(self.win, tearoff=0, postcommand=self._before_menu)
        self.menu.add_command(label="Open Lostvayne", command=open_hud)
        self.menu.add_checkbutton(label="Mute microphone", accelerator="Ctrl+Alt+M", variable=self.muted, command=app.mute)
        sizes = tk.Menu(self.menu, tearoff=0)
        for name, px in SIZES.items():
            sizes.add_radiobutton(label=name, value=px, variable=self.pick, command=lambda px=px: self.resize(px))
        self.menu.add_cascade(label="Size (or turn the mouse wheel)", menu=sizes)
        from ultron import modes

        self.mode = tk.StringVar(value=modes.current()["name"])
        self.kinds = tk.Menu(self.menu, tearoff=0)
        self._fill_modes()
        self.menu.add_cascade(label="Mode", menu=self.kinds)
        self.menu.add_checkbutton(label="Show the name", variable=self.show_name, command=self._name)
        self.show_pill = tk.BooleanVar(value=app.s.get("pill", True))
        self.menu.add_checkbutton(label="Show the live notch at the top", variable=self.show_pill, command=self._pill)
        self.beside = tk.StringVar(value=app.s.get("blade", "keys"))
        swords = tk.Menu(self.menu, tearoff=0)
        for name, how in (("Always", "always"), ("While I hold Ctrl+Alt, and until it has answered", "keys"), ("Never", "never")):
            swords.add_radiobutton(label=name, value=how, variable=self.beside, command=self._pill)
        self.menu.add_cascade(label="Sword beside the mouse", menu=swords)
        self.while_muted = tk.BooleanVar(value=app.s.get("hold_only", False))
        self.menu.add_checkbutton(label="Holding Ctrl+Alt also works while muted", variable=self.while_muted, command=self._pill)
        self.can_circle = tk.BooleanVar(value=app.s.get("circle", False))
        self.menu.add_checkbutton(label="Mark and point (hold Ctrl+Alt and draw around anything, or say \"Show me the Save button\")", variable=self.can_circle, command=self._pill)
        self.menu.add_separator()
        self.menu.add_separator()
        self.menu.add_command(label="Hide this widget", command=app.toggle_widget)
        self.menu.add_command(label="Switch Lostvayne off", command=lambda: threading.Thread(target=app.quit, daemon=True).start())
        from ultron.notch import Notch

        self.notch = Notch(app, self.root, self.scale, open_hud)
        from ultron.marks import Marks

        self.marks = Marks(app, self.root)
        from ultron.side_blade import SideBlade

        self.blade = SideBlade(app, self.root, self.scale)
        self.win.bind("<ButtonPress-1>", self._down)
        self.win.bind("<B1-Motion>", self._drag)
        self.win.bind("<ButtonRelease-1>", self._up)
        self.win.bind("<Button-3>", self._open_menu)
        self.win.bind("<MouseWheel>", lambda e: self.resize(self.app.s.get("orb_size", 150) * (1.12 if e.delta > 0 else 1 / 1.12)))
        self._frame()
        self._beat("notch", self.notch.step)
        self._beat("marks", self._marks_step)
        self._beat("sword", self.blade.step)

    def _fill_modes(self) -> None:
        """Again every time the menu opens: the user may have made a mode, or removed it, on the page."""
        from ultron import modes

        self.kinds.delete(0, "end")
        for m in modes.everything():
            self.kinds.add_radiobutton(label=f"{modes.label(m)}: {m['about']}", value=m["name"], variable=self.mode, command=lambda: self._choose(self.mode.get()))

    def _open_menu(self, e) -> None:
        self.glass.u.SetForegroundWindow(self.glass.hwnd)  # or the menu would stay open after a click elsewhere
        self.menu.tk_popup(e.x_root, e.y_root)

    # -- size and place

    def _real(self, size: float) -> int:
        return round(min(SIZES["Huge"], max(SIZES["Mini"], size)) * self.scale)

    @property
    def height(self) -> int:
        return self.size + (round(self.size * 0.17) if self.named else 0)

    def _place(self, x: int, y: int) -> None:
        """Puts the window there, but always wholly on a screen, and gives it a surface of its size."""
        m = ctypes.windll.user32.GetSystemMetrics  # every monitor counts
        vx, vy, vw, vh = m(76), m(77), m(78), m(79)
        x = min(max(vx, round(x)), vx + vw - self.size)
        y = min(max(vy, round(y)), vy + vh - self.height)
        self.win.geometry(f"{self.size}x{self.height}+{x}+{y}")
        self.win.update_idletasks()
        if self.glass is None or (self.glass.w, self.glass.h) != (self.size, self.height):
            if self.glass:
                self.glass.close()
            self.glass = Glass(int(self.win.frame(), 16), self.size, self.height)
            yy, xx = np.mgrid[: self.size, : self.size] / self.size - 0.5
            self.touch = (xx**2 + yy**2 < 0.23).astype(np.uint8)  # the empty middle stays clickable
            self.word = label(self.size, self.height - self.size) if self.named else None

    def resize(self, size: float) -> None:
        size = min(SIZES["Huge"], max(SIZES["Mini"], round(size)))
        self.app.s["orb_size"] = size
        self.pick.set(size)
        self.goal = self._real(size)

    def _grow(self) -> None:
        """One step of the way to the new size, around the same centre."""
        step = (self.goal - self.size) * 0.45
        old, was = self.size, (self.win.winfo_x(), self.win.winfo_y())
        self.size = self.goal if abs(step) < 2 else round(self.size + step)
        self._place(was[0] + (old - self.size) / 2, was[1] + (old - self.size) / 2)
        self.before = self.last = None
        if self.size == self.goal:
            self.film.prepare(self.size)
            self._remember()

    def _remember(self) -> None:
        self.app.s["widget_pos"] = [self.win.winfo_x(), self.win.winfo_y()]
        self.save(self.app.s)

    def _pill(self) -> None:
        self.app.s["pill"], self.app.s["circle"], self.app.s["hold_only"] = self.show_pill.get(), self.can_circle.get(), self.while_muted.get()
        self.app.s["blade"] = self.beside.get()
        self.save(self.app.s)

    def _name(self) -> None:
        self.named = self.app.s["orb_name"] = self.show_name.get()
        self._place(self.win.winfo_x(), self.win.winfo_y())
        self._remember()

    # -- the mouse

    def _choose(self, name: str) -> None:
        from ultron import modes

        self.app.mode = modes.choose(name)

    def _before_menu(self) -> None:
        self._fill_modes()
        self.mode.set((getattr(self.app, "mode", None) or {}).get("name", self.mode.get()))
        self.muted.set(not self.app.s["listening"])
        self.pick.set(self.app.s.get("orb_size", 150))

    def _button_at(self, x: float, y: float) -> str:
        if time.time() - self.near > 1.2 and self.app.s["listening"]:
            return ""  # they are not showing
        for name, (bx, by, r) in buttons(self.size).items():
            if (x - bx) ** 2 + (y - by) ** 2 <= (r + 2) ** 2:
                return name
        return ""

    def _down(self, e) -> None:
        self.press = [e.x_root, e.y_root, self.win.winfo_x(), self.win.winfo_y(), False, self._button_at(e.x, e.y)]

    def _drag(self, e) -> None:
        if not self.press or self.press[5]:
            return
        x0, y0, wx, wy, moved, _ = self.press
        dx, dy = e.x_root - x0, e.y_root - y0
        if moved or abs(dx) + abs(dy) > 4:
            self.press[4] = True
            self.win.geometry(f"+{wx + dx}+{wy + dy}")

    def _up(self, e) -> None:
        press, self.press = self.press, None
        if not press:
            return
        if press[5]:
            if self._button_at(e.x, e.y) == press[5]:
                self._pushed(press[5])
        elif press[4]:
            self._remember()
        else:
            self.open_hud()

    def _pushed(self, name: str) -> None:
        if name == "mute":
            self.app.mute()
            return
        now = self.app.s.get("orb_size", 150)
        steps = sorted(SIZES.values(), reverse=name == "smaller")
        self.resize(next((s for s in steps if (s < now if name == "smaller" else s > now)), now))

    # -- the picture

    def _frame(self) -> None:
        if self.app.done:
            self.root.destroy()
            return
        try:
            self._show()
        except Exception:
            log.exception("Showing the dragon failed")
        self.root.after(50, self._frame)  # the speed the frames were filmed at

    def _beat(self, what: str, step: Callable[[], int]) -> None:
        """The notch, the sword and the marks each have a beat of their own: the dragon's 20 pictures a second are too few for
        something that glides or follows the hand. *step* says after how many milliseconds it wants to be drawn again."""
        if self.app.done:
            return
        began, wait = time.perf_counter(), 500
        try:
            wait = step()
        except Exception:
            log.exception("Showing the %s failed", what)
        fine(what, wait < 20)
        self.root.after(max(1, wait - round((time.perf_counter() - began) * 1000)), self._beat, what, step)

    def _marks_step(self) -> int:
        self.marks.step()
        return 14 if self.marks.quick else 60

    def _show(self) -> None:
        visible = self.app.s.get("widget", True)
        if visible != self.shown:
            (self.win.deiconify if visible else self.win.withdraw)()
            self.shown = visible
        if not visible:
            return
        if self.size != self.goal:
            self._grow()
        self.tick += 1
        if self.tick % 40 == 0:
            self.win.attributes("-topmost", True)
            if self.glass.u.IsIconic(self.glass.hwnd):  # another program minimised everything; it has no taskbar button to come back
                self.glass.u.ShowWindow(self.glass.hwnd, 4)  # without taking the keyboard
        if mode := getattr(self.app, "mode", None):
            self.film.wear(mode["accent"], mode.get("beast", "dragon"))
        launch = getattr(self.app, "launch", None)
        starting = launch is not None and not (launch.ready or launch.over)  # as the window: finished at the same moment
        state = "starting" if starting else self.app.state or "starting"
        if self.born < self.film.length("birth"):  # its lights catch fire one by one
            now, self.born, self.state = self.film.frame("birth", self.born, self.size), self.born + 1, "birth"
        else:
            now = self.film.frame(state if state in self.film.reels else "idle", self.tick, self.size)
            if state != self.state:  # melt into the new pose instead of jumping
                self.state, self.fade, self.before = state, FADE, self.last
            if self.fade and self.before is not None:
                k = self.fade * 256 // FADE
                now = ((now.astype(np.uint16) * (256 - k) + self.before.astype(np.uint16) * k) >> 8).astype(np.uint8)
                self.fade -= 1
        self.last = now
        x, y = self.win.winfo_pointerx() - self.win.winfo_x(), self.win.winfo_pointery() - self.win.winfo_y()
        half = self.size / 2
        if (x - half) ** 2 + (y - half) ** 2 < half * half or (self._button_at(x, y) and self.near):
            self.near = time.time()
        open_ = time.time() - self.near < 0.7
        muted = not self.app.s["listening"]
        picture = now
        if starting and self.seals:
            if self.tick % 3 == 0 or self.crown is None or self.crown.shape[0] != self.size:
                self.crown = self.seals.draw(self.size, launch.window, self.tick)  # not every frame: the start needs the processor
            picture = _over(self.crown, picture)
        elif self.seals:
            self.opened = self.opened or self.tick
            age = (self.tick - self.opened) / 16
            if launch is None or launch.error or age >= 1:
                self.seals = self.crown = None  # never needed again
            else:
                if age < 0.5:
                    crown = self.seals.draw(self.size, 1.0, self.tick)
                    picture = _over((crown * (1 - 2 * age)).astype(np.uint8), picture)
                picture = _over(self.seals.end(self.size, age), picture)
        if open_ or muted:
            picture = _over(overlay(self.size, open_, muted, self._button_at(x, y) if open_ else ""), picture)
        picture = np.concatenate([picture[..., :3], np.maximum(picture[..., 3], self.touch)[..., None]], -1)
        if self.word is not None:
            picture = np.concatenate([picture, self.word])
        # Tk may give the window a new handle when it is shown again
        self.glass.hwnd = wt.HWND(int(self.win.frame(), 16))
        self.glass.show(picture, ALPHA.get(state, 1.0))

    def run(self) -> None:
        self.root.mainloop()
