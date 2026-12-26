"""Four more figures out of our own three drawings. Used by scripts/make_figures.py.

Sloth, Lust, Gluttony and Pride have no drawing of their own yet. Until they do, one of our wardens puts on their colours and the
mask of their beast (the seal shapes from sins.json, made solid). As soon as assets/art/figures/<sin>.png exists, that one is used.
"""

from __future__ import annotations

import colorsys
import json
import math
from pathlib import Path

import numpy as np
from make_figures import clean
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "assets/art/figures"
SEALS = {s["beast"]: s for s in json.loads((ROOT / "src/ultron/orb_frames/sins.json").read_text(encoding="utf-8"))}
EYES = {"lion": (2, 3)}  # which holes of a seal are its eyes, as in frontend/src/lib/pet.ts
S = 3  # drawn this much larger, then made small

# hue from, hue to (degrees), least colour, -> new hue, times colour, times light, plus light; and only here: left, top, right, bottom
Dye = tuple[float, float, float, float, float, float, float, tuple[float, float, float, float] | None]
# The serpent on Envy's shoulder belongs to Envy: everything outside the plate goes (points in the drawing of 989 x 1880)
SERPENT = ((480, 211), (440, 223), (423, 224), (398, 237), (380, 255), (365, 272), (357, 290), (350, 314), (340, 338), (333, 357), (332, 372), (324, 386), (312, 398), (298, 412), (225, 425), (225, 140), (488, 140))  # fmt: skip
# mask: beast, middle x, middle y, width, lean, how far it is turned away (1: straight ahead), as shares of the drawing's height
WEAR: dict[str, dict] = {
    "sloth": {
        "of": "greed", "accent": "#4aa8ff", "mask": ("grizzly", 0.3085, 0.0900, 0.118, -7, 0.95), "buckle": (0.2735, 0.4030, 0.092),
        "dyes": (
            (2, 45, 0.28, 212, 0.20, 1.95, 0.04, (0.19, 0.100, 0.46, 0.225)),  # the fur
            (340, 30, 0.35, 210, 0.16, 1.70, 0.05, (0.20, 0.0, 0.42, 0.100)),  # the hair
            (338, 22, 0.55, 212, 0.86, 1.05, 0.0, None), (24, 75, 0.55, 200, 0.62, 1.10, 0.04, None),
        ), "skin": True,
    },
    "lust": {
        "of": "envy", "accent": "#ff4fa3", "mask": ("goat", 0.3165, 0.0640, 0.155, 0, 1.0), "stone": (0.128, 0.878, 0.225), "without": SERPENT,
        "dyes": ((85, 190, 0.10, 328, 0.94, 1.45, 0.015, None),),
    },
    "gluttony": {
        "of": "envy", "accent": "#a45cff", "mask": ("boar", 0.3165, 0.0665, 0.145, 0, 1.0), "stone": (0.128, 0.878, 0.205), "without": SERPENT, "mirror": True,
        "dyes": ((85, 190, 0.10, 268, 0.94, 1.45, 0.015, None),),
    },
    "pride": {
        "of": "wrath", "accent": "#ffd25e", "mask": ("lion", 0.3080, 0.0930, 0.150, 5, 0.86), "mirror": True,
        "dyes": ((225, 345, 0.22, 43, 0.86, 1.10, 0.0, None), (345, 14, 0.55, 40, 0.9, 1.15, 0.05, None)),
    },
}


def dye(im: Image.Image, dyes: tuple[Dye, ...], keep_skin: bool = False) -> Image.Image:
    a = np.asarray(im).astype(np.float32) / 255
    rgb, solid = a[..., :3], a[..., 3:]
    top, low = rgb.max(-1), rgb.min(-1)
    span = np.maximum(top - low, 1e-5)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    hue = np.where(top == r, ((g - b) / span) % 6, np.where(top == g, (b - r) / span + 2, (r - g) / span + 4)) * 60
    colour = span / np.maximum(top, 1e-5)
    skin = (r > 0.46) & (colour < 0.56) & (hue > 5) & (hue < 38) if keep_skin else np.zeros(r.shape, bool)
    out, done = rgb.copy(), np.zeros(r.shape, bool)
    y, x = np.mgrid[: im.height, : im.width] / im.height
    for start, end, least, new, sat, light, plus, where in dyes:
        near = (hue - start) % 360 <= (end - start) % 360
        if where:
            near &= (x > where[0]) & (y > where[1]) & (x < where[2]) & (y < where[3])
        k = np.clip((colour - least) / 0.12, 0, 1) * np.clip((top - 0.04) / 0.06, 0, 1) * (near & ~done & ~skin)
        done |= k > 0
        c, v = np.clip(colour * sat, 0, 1), np.clip(top * light + plus * (top > 0.1), 0, 1)
        full = np.array(colorsys.hsv_to_rgb(new / 360, 1, 1), np.float32)
        out += (v[..., None] * (1 - c[..., None] * (1 - full)) - out) * k[..., None]
    return Image.fromarray((np.concatenate([np.clip(out, 0, 1), solid], -1) * 255).astype(np.uint8), "RGBA")


def _mix(a: tuple, b: tuple, k: float) -> tuple[int, ...]:
    return tuple(round(x + (y - x) * k) for x, y in zip(a, b))


def mane(size: int, accent: str) -> Image.Image:
    """Flames of hair all around the lion's mask, three rows, the front one the brightest."""
    glow = tuple(int(accent[i : i + 2], 16) for i in (1, 3, 5))
    im = Image.new("RGBA", (size, size))
    d = ImageDraw.Draw(im)
    rnd = np.random.default_rng(4)
    for row, (long, tone) in enumerate(((0.50, 0.20), (0.44, 0.42), (0.37, 0.72))):
        n = 30 - row * 4
        for i in range(n):
            a, r, bend = math.tau * (i + row * 0.5) / n, size * long * rnd.uniform(0.82, 1.0), rnd.uniform(0.05, 0.16)
            way = [(t, side * (0.12 * (1 - t) + 0.02 * (t < 0.99))) for side, ts in ((1, np.linspace(0.45, 1, 7)), (-1, np.linspace(1, 0.45, 7))) for t in ts]
            lock = [(size / 2 + math.cos(a + bend * t * t + off) * r * t, size / 2 + math.sin(a + bend * t * t + off) * r * t) for t, off in way]
            d.polygon(lock, fill=(*_mix((26, 14, 6), glow, tone), 255))
            d.line(lock, fill=(24, 12, 4, 255), width=max(1, size // 260))
    return im


def mask(beast: str, width: int, accent: str, stone: bool = False) -> Image.Image:
    """The seal as a thing to wear: black lacquer in two planes, a bright rim, burning eyes. *stone*: carved, for a hammer."""
    seal = SEALS[beast]
    pts = np.array(seal["shape"], np.float64)
    size = width * S
    k = size / np.ptp(pts[:, 0])
    pad = round(size * 0.16)
    at = lambda p: [((x - pts[:, 0].min()) * k + pad, (y - pts[:, 1].min()) * k + pad) for x, y in p]  # noqa: E731
    w, h = size + 2 * pad, round(np.ptp(pts[:, 1]) * k) + 2 * pad
    glow = tuple(int(accent[i : i + 2], 16) for i in (1, 3, 5))
    dark, lit, rim = ((66, 66, 72), (124, 124, 130), (26, 26, 30)) if stone else (_mix((9, 7, 12), glow, 0.05), _mix((44, 38, 52), glow, 0.20), _mix(glow, (255, 246, 230), 0.25))
    shape = Image.new("L", (w, h))
    ImageDraw.Draw(shape).polygon(at(pts), fill=255)
    solid = np.asarray(shape.filter(ImageFilter.GaussianBlur(size * 0.028))).astype(np.float32) / 255
    y, x = np.mgrid[:h, :w]
    mid = (0 - pts[:, 0].min()) * k + pad
    gy, gx = np.gradient(solid)
    slope = -(gx * -0.62 + gy * -0.78) * size * 0.07  # light from above left, on rounded edges
    plane = np.where(x < mid, 0.42, 0.10) + 0.22 * np.clip(1 - y / h, 0, 1)
    shade = np.clip(plane + slope, 0, 1)
    shade = np.where(shade > 0.62, 1.0, np.where(shade > 0.36, 0.55, np.where(shade > 0.17, 0.22, 0.0)))  # hard tones, as the rest is drawn
    tone = Image.fromarray((shade * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(S * 0.7))
    face = Image.composite(Image.new("RGB", (w, h), lit), Image.new("RGB", (w, h), dark), tone)
    d = ImageDraw.Draw(face)
    d.line([(mid, pad + size * 0.10), (mid, h - pad - size * 0.08)], fill=_mix(dark, lit, 0.55), width=round(size * 0.010))
    eyes = [seal["holes"][i] for i in EYES.get(beast, (0, 1))]
    others = [q for q in seal["holes"] if q not in eyes]
    for hole in others:
        d.polygon(at(hole), fill=(30, 30, 34) if stone else _mix(dark, glow, 0.30))
    d.line([*at(pts), at(pts)[0]], fill=(10, 8, 12) if not stone else rim, width=round(size * 0.030), joint="curve")
    band = np.clip((solid - 0.640) * 40, 0, 1) * np.clip((0.765 - solid) * 40, 0, 1) * (np.asarray(shape) > 0)  # a line just inside the edge
    inner = Image.fromarray((band * 255).astype(np.uint8))
    face.paste(Image.new("RGB", (w, h), rim), (0, 0), inner.point(lambda v: round(v * (0.30 if stone else 0.9))))
    out = Image.merge("RGBA", (*face.split(), shape.filter(ImageFilter.MaxFilter(3))))
    light = Image.new("L", (w, h))
    q = ImageDraw.Draw(light)
    for e in eyes:
        q.polygon(at(e), fill=255)
    for blur, much in ((size * 0.05, 0.9), (size * 0.018, 0.8)):
        halo = light.filter(ImageFilter.GaussianBlur(blur)).point(lambda v, m=much: min(255, round(v * m * 1.6)))
        lay = Image.merge("RGBA", (*Image.new("RGB", (w, h), glow).split(), halo))
        out = Image.alpha_composite(out, lay)
    out.paste(Image.new("RGBA", (w, h), (*_mix(glow, (255, 255, 255), 0.72), 255)), (0, 0), light)
    return out


def put(im: Image.Image, m: Image.Image, x: float, y: float, lean: float = 0, wide: float = 1) -> None:
    m = m.resize((round(m.width * wide / S), round(m.height / S)), Image.LANCZOS).rotate(-lean, Image.BICUBIC, expand=True)
    im.alpha_composite(m, (max(0, round(x - m.width / 2)), max(0, round(y - m.height / 2))))


def dressed(sin: str) -> Image.Image:
    """The drawing for *sin*, made from the one it borrows."""
    w = WEAR[sin]
    im = Image.open(ART / f"{w['of']}.png").convert("RGBA")
    if w["of"] == "wrath":
        im = clean(im)
    h = im.height
    if "without" in w:
        hole = Image.new("L", im.size)
        ImageDraw.Draw(hole).polygon(w["without"], fill=255)
        im.putalpha(Image.fromarray(np.minimum(np.asarray(im.getchannel("A")), 255 - np.asarray(hole.filter(ImageFilter.GaussianBlur(1.1))))))
    im = dye(im, w["dyes"], w.get("skin", False))
    beast, x, y, wide, lean, turned = w["mask"]
    room = round(max(0, (wide * 0.75 - y) * h))  # horns and ears may be taller than the drawing
    if room:
        taller = Image.new("RGBA", (im.width, h + room))
        taller.paste(im, (0, room))
        im = taller
    if "stone" in w:
        px, py, pr = w["stone"][0] * h, w["stone"][1] * h + room, 0.086 * h  # a plate over the serpent that was carved there
        plate = Image.new("RGBA", (im.width * 2, im.height * 2))
        pen = ImageDraw.Draw(plate)
        for r, tone in ((pr, (20, 20, 24)), (pr * 0.965, (96, 96, 102)), (pr * 0.90, (30, 30, 34)), (pr * 0.88, (58, 58, 64))):
            pen.ellipse([(px - r) * 2, (py - r) * 2, (px + r) * 2, (py + r) * 2], fill=(*tone, 255))
        im.alpha_composite(plate.resize(im.size, Image.LANCZOS))
        put(im, mask(beast, round(w["stone"][2] * h), w["accent"], stone=True), w["stone"][0] * h, w["stone"][1] * h + room)
    if "buckle" in w:
        put(im, mask(beast, round(w["buckle"][2] * h), w["accent"]), w["buckle"][0] * h, w["buckle"][1] * h + room, 4)
    if beast == "lion":
        put(im, mane(round(wide * h * 1.62) * S, w["accent"]), x * h, y * h + room, lean, turned)
    put(im, mask(beast, round(wide * h), w["accent"]), x * h, y * h + room, lean, turned)
    im = im.transpose(Image.FLIP_LEFT_RIGHT) if w.get("mirror") else im
    return im.crop(im.getbbox())
