"""The figures of the sins for the page, and the ink panels cut from them: python scripts/make_figures.py

Put a cut-out drawing (transparent, standing, one per sin) into assets/art/figures/<sin>.png and add it to CUTS. What comes out:
frontend/public/scene/figures/<sin>.webp, and three panels in ink on white, <sin>-eyes, -bust and -blade, which the page prints
on paper in the colour of the mode. Modes without a drawing of their own borrow the Warden (see frontend/src/lib/figure.ts).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from make_brand import _flow

ROOT = Path(__file__).resolve().parents[1]
FROM, TO = ROOT / "assets/art/figures", ROOT / "frontend/public/scene/figures"
TALL = 1240
# Which part of the drawing a panel shows: middle x, middle y, width, all as a share of the drawing's height; and the size of the panel
SIZE = {"eyes": (760, 170), "bust": (500, 450), "blade": (360, 420)}
READY = {"wrath-eyes": (ROOT / "assets/art/eyes.png", (0.5, 0.47, 0.98))}  # drawn in ink already: middle x, middle y, width, as shares of its width
CUTS = {
    "wrath": {"eyes": (0.300, 0.0925, 0.135), "bust": (0.330, 0.150, 0.330), "blade": (0.215, 0.555, 0.300)},
    "greed": {"eyes": (0.306, 0.094, 0.118), "bust": (0.325, 0.150, 0.300), "blade": (0.545, 0.085, 0.230)},
    "envy": {"eyes": (0.3185, 0.0640, 0.105), "bust": (0.300, 0.140, 0.260), "blade": (0.130, 0.875, 0.250)},
}


def ink(im: Image.Image, size: tuple[int, int]) -> Image.Image:
    """As if drawn with a pen: solid blacks, dots for the half tones, bare paper for the light, and lines where shapes meet."""
    w, h = size
    im = im.resize((w * 2, h * 2), Image.LANCZOS)
    solid = np.asarray(im.getchannel("A")).astype(np.float32) / 255
    paper = Image.new("RGB", im.size, "white")
    paper.paste(im, (0, 0), im)
    grey = paper.convert("L")
    l = np.asarray(grey).astype(np.float32) / 255
    wide = np.asarray(grey.filter(ImageFilter.GaussianBlur(w * 0.09))).astype(np.float32) / 255
    l = np.clip(l + (0.46 - wide) * 0.55, 0, 1)  # dark clothes keep their folds
    fine = np.asarray(grey.filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32) / 255
    soft = np.asarray(grey.filter(ImageFilter.GaussianBlur(4.5))).astype(np.float32) / 255
    line = np.clip((soft - fine) * 9 - 0.28, 0, 1)
    y, x = np.mgrid[: h * 2, : w * 2]
    step = 13.0
    u, v = (x + y) / step, (x - y) / step
    dots = (np.cos(np.pi * u) * np.cos(np.pi * v) + 1) / 2
    half = np.clip((l - 0.20) / 0.34, 0, 1)  # 0: black, 1: paper
    tone = np.clip((half * 1.15 - (1 - dots) * 0.9) * 7 + 0.5, 0, 1)
    tone = np.where(l > 0.56, 1, np.where(l < 0.19, 0, tone))
    out = np.minimum(tone, 1 - line)
    out = np.where(solid > 0.5, out, 1)
    # Lines of speed on the empty paper, all towards the middle
    cx, cy = w, h * 0.9
    angle = np.arctan2(y - cy, x - cx)
    far = np.hypot((x - cx) / w, (y - cy) / h)
    rays = np.sin(angle * 61) * 0.5 + np.sin(angle * 97 + 1.3) * 0.3 + np.sin(angle * 151 + 4) * 0.2
    speed = np.clip((rays - 1.05 + far * 0.62) * 14, 0, 1)
    out = np.where(solid > 0.5, out, 1 - speed)
    edge = np.asarray(im.getchannel("A").filter(ImageFilter.MaxFilter(5))).astype(np.float32) / 255 - solid
    out = np.minimum(out, 1 - np.clip(edge * 1.4, 0, 1))
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).resize(size, Image.LANCZOS)


def clean(im: Image.Image) -> Image.Image:
    """Takes the last green of the background out of fair hair."""
    a = np.asarray(im).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    strong = (np.max(a[..., :3], -1) - np.min(a[..., :3], -1)) / np.maximum(np.max(a[..., :3], -1), 1) > 0.3
    a[..., 1] = np.where(strong & (r >= b) & (g > r * 0.72), r * 0.72, np.where(strong & (g > r) & (g > b), np.maximum(r, b), g))
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def _noise(w: int, h: int, across: float, along: float, seed: int) -> np.ndarray:
    """Smooth noise from 0 to 1, its spots *across* wide and *along* high."""
    small = np.random.default_rng(seed).random((max(2, round(h / along)), max(2, round(w / across)))).astype(np.float32)
    return np.asarray(Image.fromarray(small).resize((w, h), Image.BICUBIC))


# The marks of the battle form: living darkness that swallows the arm, climbs over shoulder and neck and reaches for the eye.
# Where it may be (middle x, y, radius x, y, as shares of the drawing) and between which heights it climbs (from, to)
MARKS = {"wrath": (((0.505, 0.285, 0.075, 0.125),), (0.385, 0.075))}
# On the face they are drawn by hand, as flames along neck, jaw and cheek: points x, y and the width there
FLAMES = {
    "wrath": (
        ((0.437, 0.156, 0.026), (0.431, 0.137, 0.021), (0.4225, 0.121, 0.014), (0.411, 0.110, 0.008), (0.4005, 0.1035, 0.0)),
        ((0.424, 0.158, 0.020), (0.413, 0.142, 0.014), (0.402, 0.128, 0.008), (0.3885, 0.1195, 0.0)),
        ((0.443, 0.140, 0.016), (0.439, 0.119, 0.012), (0.431, 0.102, 0.007), (0.4275, 0.081, 0.0)),
        ((0.420, 0.120, 0.006), (0.4155, 0.103, 0.005), (0.4085, 0.0915, 0.0)),
    )
}


def marks(im: Image.Image, where: tuple, climb: tuple[float, float], flames: tuple) -> Image.Image:
    """Red: how early the ink comes to this height. Green: whether there is ink here at all, with soft edges."""
    w, h = im.size
    a = np.asarray(im).astype(np.float32) / 255
    r, g, b, solid = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    top = np.maximum(r, 1e-3)
    skin = (solid > 0.8) & (r > g) & (g > b * 0.98) & (r > 0.32) & ((r - b) / top < 0.52) & ((r - b) / top > 0.10)
    y, x = np.mgrid[:h, :w]
    x, y = x / w, y / h
    allowed = np.zeros((h, w), bool)
    for cx, cy, rx, ry in where:
        allowed |= ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 < 1
    up = np.clip((climb[0] - y) / (climb[0] - climb[1]), 0, 1)  # 0 at the hand, 1 at the eye
    torn = 1 - np.abs(2 * _noise(w, h, 21, 88, 5) - 1) * 0.62 - np.abs(2 * _noise(w, h, 9, 34, 11) - 1) * 0.38  # long ridges, as veins and flames are
    need = 0.30 + 0.50 * np.clip(up * 1.55, 0, 1)  # solid at the hand, thin tongues further up
    ink_ = np.clip((torn - need) * 9, 0, 1)
    drawn = Image.new("L", (w, h))
    pen = ImageDraw.Draw(drawn)
    for flame in flames:
        pen.polygon([(px * w, py * h) for px, py in _flow(list(flame))], fill=255)
    face = np.asarray(drawn).astype(np.float32) / 255 * ((solid > 0.8) & (r > 0.25) & ((r - b) / top < 0.56))
    shape = Image.fromarray((np.maximum(np.where(skin & allowed, ink_, 0), face) * 255).astype(np.uint8))
    shape = shape.filter(ImageFilter.MedianFilter(9)).filter(ImageFilter.GaussianBlur(2.2))
    early = Image.fromarray(((1 - up * 0.92) * 255).astype(np.uint8))
    return Image.merge("RGB", (early, shape, Image.new("L", (w, h))))


def main() -> None:
    TO.mkdir(parents=True, exist_ok=True)
    for sin, cuts in CUTS.items():
        im = clean(Image.open(FROM / f"{sin}.png").convert("RGBA")) if sin == "wrath" else Image.open(FROM / f"{sin}.png").convert("RGBA")
        if sin in MARKS:
            m = marks(im, *MARKS[sin], FLAMES[sin])
            m.resize((round(TALL * im.width / im.height), TALL), Image.LANCZOS).save(path := TO / f"{sin}-marks.webp", quality=88, method=6)
            print(path.name, path.stat().st_size // 1024, "KB")
        im.resize((round(TALL * im.width / im.height), TALL), Image.LANCZOS).save(path := TO / f"{sin}.webp", quality=84, method=6)
        print(path.name, path.stat().st_size // 1024, "KB")
        for name, (cx, cy, wide) in cuts.items():
            w, h = SIZE[name]
            if f"{sin}-{name}" in READY:
                src, (mx, my, share) = READY[f"{sin}-{name}"]
                pen = Image.open(src).convert("L")
                pw, ph = share * pen.width, share * pen.width * h / w
                top = min(max(0, my * pen.height - ph / 2), pen.height - ph)
                pen.crop((round(mx * pen.width - pw / 2), round(top), round(mx * pen.width + pw / 2), round(top + ph))).resize((w, h), Image.LANCZOS).save(TO / f"{sin}-{name}.webp", quality=72, method=6)
                continue
            half_w, half_h = wide / 2 * im.height, wide / 2 * im.height * h / w
            box = tuple(round(v) for v in (cx * im.height - half_w, cy * im.height - half_h, cx * im.height + half_w, cy * im.height + half_h))
            ink(im.crop(box), (w, h)).save(path := TO / f"{sin}-{name}.webp", quality=72, method=6)
            print(path.name, path.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
