"""The Lostvayne logo and icons, all drawn from the dragon ring's own geometry.

  .venv/Scripts/python.exe scripts/make_brand.py

Writes the page's logo shapes (frontend/src/lib/brandShapes.ts), the browser and
app icons (frontend/public), a Windows icon and an SVG logo (assets).
"""

import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import dragon_geometry as dragon

ROOT = Path(__file__).resolve().parents[1]
RED, HOT, NIGHT = (255, 42, 20), (255, 154, 60), (9, 3, 4)

# -- the ring, seen from the front, for a 100 x 100 box -----------------------------------
R = 35.0
CX, CY = 50.0, 54.0


def _at(a: float, r: float) -> tuple[float, float]:
    return CX + math.sin(a) * r * R, CY - math.cos(a) * r * R


def ring_shapes() -> tuple[list[list[tuple[float, float]]], list[tuple[float, float, float]], tuple[float, float]]:
    """(filled shapes, cores as x, y, radius, eye)"""
    ang = [math.radians(27 + 27.2 * k) for k in range(11)]
    thick = [0.168 - 0.0066 * k for k in range(11)]
    outer, inner = [], []
    steps = 150
    end = ang[-1] + 0.34
    for i in range(steps + 1):
        a = 0.06 + (end - 0.06) * i / steps
        k = (a - ang[0]) / math.radians(27.2)
        w = 0.168 - 0.0066 * max(0.0, k)
        w *= 0.80 + 0.20 * math.cos(TAU * k) if k > 0 else 0.92
        if k > 10:
            w *= max(0.0, 1 - (a - ang[-1]) / 0.34)
        outer.append(_at(a, 1 + w))
        inner.append(_at(a, 1 - w))
    shapes = [outer + inner[::-1]]
    for a, w in zip(ang, thick):  # the blades along its back
        shapes.append([_at(a - 0.10, 1 + w * 0.7), _at(a + 0.13, 1 + w * 2.3), _at(a + 0.085, 1 + w * 0.6)])

    size, tilt = 0.70, -0.42

    def head(pts):
        return [(CX - x * size * R, CY - (1.03 + y * size) * R) for x, y in dragon._turn(pts, tilt)]

    jaw = [(x, y - 0.16) for x, y in dragon._turn(dragon._JAW, -0.34)]
    shapes += [head(dragon._SKULL), head(jaw)]
    cores = [(*_at(a, 1), w * R * 0.42) for a, w in zip(ang, thick)]
    return shapes, cores, head([(-0.06, 0.14)])[0]


TAU = 2 * math.pi

# -- the letters: blades, cut like the spikes on its back. 100 high; (width, shapes) ---------
LETTERS: dict[str, tuple[float, list[list[tuple[float, float]]]]] = {
    "L": (54, [[(0, 0), (14, -6), (14, 85), (60, 85), (49, 100), (0, 100)]]),
    "S": (56, [[(58, 0), (49, 15), (21, 15), (14, 23), (14, 36), (20, 42), (45, 42), (57, 55), (57, 82), (41, 100), (-3, 100), (7, 85),
               (35, 85), (43, 77), (43, 63), (37, 57), (13, 57), (0, 44), (0, 18), (16, 0)]]),
    "T": (60, [[(-4, 0), (66, 0), (57, 15), (38, 15), (38, 88), (31, 108), (24, 88), (24, 15), (5, 15)]]),
    "V": (62, [[(-3, 0), (13, 0), (31, 66), (50, 0), (66, 0), (31, 110)]]),
    "A": (62, [[(31, -10), (66, 100), (50, 100), (31, 34), (12, 100), (-4, 100)], [(31, 62), (39, 80), (31, 89), (23, 80)]]),
    "Y": (60, [[(-4, 0), (13, 0), (31, 38), (48, 0), (64, 0), (38, 55), (38, 90), (31, 108), (24, 90), (24, 55)]]),
    "N": (60, [[(0, 100), (0, -6), (14, 2), (46, 66), (46, 0), (60, 0), (60, 106), (46, 97), (14, 34), (14, 100)]]),
    "E": (52, [[(0, 0), (58, 0), (49, 15), (14, 15), (14, 42), (46, 42), (38, 57), (14, 57), (14, 85), (57, 85), (47, 100), (0, 100)]]),
}  # fmt: skip
WORD = "LOSTVAYNE"
GAP, RING_W = 15.0, 118.0


def _path(shape: list[tuple[float, float]]) -> str:
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in shape) + "Z"


def word() -> tuple[float, list[dict]]:
    """Total width and, per letter, its x offset and path. The O is the ring (100 box scaled)."""
    x, out = 6.0, []
    for ch in WORD:
        if ch == "O":
            out.append({"ch": "O", "x": x - 4, "d": ""})
            x += RING_W - 8 + GAP * 0.4
            continue
        w, shapes = LETTERS[ch]
        kern = -11 if ch in "VAY" and out and out[-1]["ch"] in "VAY" else -3 if ch == "V" else 0
        x += kern
        out.append({"ch": ch, "x": x, "d": "".join(_path(s) for s in shapes)})
        x += w + GAP
    return x, out


# -- the fine letters at the top of the page: thick strokes against hair-thin ones, every end cut to a point, and the foot of the
# L runs under the whole name as the blade of the sword it is called after -------------------------------------------------------


def _stem(x: float, wide: float = 10.0, top: float = 0.0, foot: float = 100.0) -> list[tuple[float, float]]:
    """Upright, and flared at both ends."""
    return [(x - 5.5, top), (x + wide + 5.5, top), (x + wide, top + 9), (x + wide, foot - 9), (x + wide + 5.5, foot), (x - 5.5, foot), (x, foot - 9), (x, top + 9)]


def _flow(points: list[tuple[float, float, float]], steps: int = 14) -> list[tuple[float, float]]:
    """A stroke of the pen through (x, y, width), as an outline."""
    p = [points[0], *points, points[-1]]
    mid = []
    for i in range(1, len(p) - 2):
        for j in range(steps):
            t = j / steps
            mid.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3) for a, b, c, d in zip(*p[i - 1 : i + 3])))
    mid.append(points[-1])
    one, two = [], []
    for i, (x, y, w) in enumerate(mid):
        (x0, y0, _), (x1, y1, _) = mid[max(0, i - 1)], mid[min(len(mid) - 1, i + 1)]
        n = math.hypot(x1 - x0, y1 - y0) or 1
        dx, dy = -(y1 - y0) / n * w / 2, (x1 - x0) / n * w / 2
        one.append((x + dx, y + dy))
        two.append((x - dx, y - dy))
    return one + two[::-1]


FINE: dict[str, tuple[float, list[list[tuple[float, float]]]]] = {
    "L": (50, [_stem(0), [(8, 95.5), (44, 95.5), (54, 82), (52, 100), (8, 100)]]),
    "S": (46, [_flow([(43, 25, 1), (39, 9, 5), (25, 1.5, 4), (8, 12, 8), (7, 31, 11), (24, 48, 14), (41, 65, 12), (41, 87, 8.5), (24, 98.5, 4), (6, 92, 5), (0, 74, 1)])]),
    "T": (58, [_stem(24), [(-3, 0), (61, 0), (64, 17), (55, 4.5), (3, 4.5), (-6, 17)]]),
    "V": (62, [[(-7, 0), (17, 0), (12, 6), (34, 80), (54, 6), (47, 0), (69, 0), (60, 6), (32, 106), (2, 6)]]),
    "A": (66, [[(33, -8), (64, 94), (71, 100), (46, 100), (52, 94), (28, 18), (9, 94), (16, 100), (-5, 100), (4, 94), (31, 2)], [(12, 66), (54, 66), (49, 70.5), (11, 70.5)]]),
    "Y": (60, [[(-7, 0), (17, 0), (12, 6), (32, 47), (50, 6), (43, 0), (65, 0), (56, 6), (36, 53), (36, 91), (41.5, 100), (20.5, 100), (26, 91), (26, 55), (2, 6)]]),
    "N": (64, [[(-5, 0), (13, 0), (55, 78), (55, 9), (49, 0), (66, 0), (60, 9), (60, 108), (52, 98), (6, 14), (6, 91), (12, 100), (-6, 100), (1, 91), (1, 7)]]),
    "E": (50, [_stem(0), [(8, 0), (49, 0), (52, 17), (44, 4.5), (8, 4.5)], [(8, 46.5), (33, 46.5), (39, 38), (39, 60), (33, 51), (8, 51)], [(8, 95.5), (44, 95.5), (54, 82), (52, 100), (8, 100)]]),
}  # fmt: skip


def fine() -> tuple[float, list[dict]]:
    x, out = 8.0, []
    for i, ch in enumerate(WORD):
        if ch == "O":
            out.append({"ch": "O", "x": x - 17, "d": ""})
            x += RING_W - 17
            continue
        w, shapes = FINE[ch]
        pair = WORD[i - 1 : i + 1]
        x += {"VA": -24, "AY": -20, "TV": -6, "YN": -6}.get(pair, 0)
        out.append({"ch": ch, "x": x, "d": "".join(_path(s) for s in shapes)})
        x += w + 22
    return x - 12, out


def write_shapes() -> None:
    shapes, cores, eye = ring_shapes()
    width, letters = word()
    fine_width, fine_letters = fine()
    ring = "".join(_path(s) for s in shapes)
    ts = [
        "// Made by scripts/make_brand.py from the dragon's own geometry. Change it there.",
        f"export const RING_PATH = '{ring}';",
        "export const RING_CORES: ReadonlyArray<readonly [number, number, number]> = ["
        + ", ".join(f"[{x:.1f}, {y:.1f}, {r:.2f}]" for x, y, r in cores) + "];",
        f"export const RING_EYE = [{eye[0]:.1f}, {eye[1]:.1f}] as const;",
        f"export const WORD_WIDTH = {width:.0f};",
        f"export const RING_SCALE = {RING_W / 100:.2f};",
        "export const WORD: ReadonlyArray<{ ch: string; x: number; d: string }> = [",
        *(f"  {{ ch: '{c['ch']}', x: {c['x']:.1f}, d: '{c['d']}' }}," for c in letters),
        "];",
        f"export const FINE_WIDTH = {fine_width:.0f};",
        "/** The fine letters at the top of the page. */",
        "export const FINE: ReadonlyArray<{ ch: string; x: number; d: string }> = [",
        *(f"  {{ ch: '{c['ch']}', x: {c['x']:.1f}, d: '{c['d']}' }}," for c in fine_letters),
        "];",
        "",
    ]
    (ROOT / "frontend/src/lib/brandShapes.ts").write_text("\n".join(ts), encoding="utf-8")
    body = "".join(
        f'<g transform="translate({c["x"]:.1f} -9) scale({RING_W / 100})"><path d="{ring}"/>'
        + "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.2f}" fill="#ffd9a0"/>' for x, y, r in cores) + "</g>"
        if c["ch"] == "O" else f'<path transform="translate({c["x"]:.1f} 0)" d="{c["d"]}"/>'
        for c in letters
    )  # fmt: skip
    (ROOT / "assets/lostvayne-logo.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-6 -16 {width + 6:.0f} 132" fill="#ff2a14" role="img" aria-label="Lostvayne">{body}</svg>\n',
        encoding="utf-8",
    )


# -- icons ---------------------------------------------------------------------------------


def tile(size: int, round_corners: bool = True, room: float = 0.0) -> Image.Image:
    """The dark tile an icon sits on: night, with an ember glow from its middle."""
    big = size * 4
    glow = Image.radial_gradient("L").resize((big, big))  # 0 in the middle
    base = Image.new("RGB", (big, big), NIGHT)
    warm = Image.new("RGB", (big, big), (92, 12, 8))
    base.paste(warm, (0, 0), glow.point(lambda v: max(0, 215 - int(v * 1.25))))
    out = base.convert("RGBA")
    if round_corners:
        mask = Image.new("L", (big, big), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, big - 1, big - 1), big * 0.22, fill=255)
        out.putalpha(mask)
    return out.resize((size, size), Image.LANCZOS)


def small(size: int) -> Image.Image:
    """Up to 48 px the full dragon turns to mush: the logo's ring stays readable."""
    big = max(384, size * 12)
    s = big / 100
    shapes, _, eye = ring_shapes()
    ink = Image.new("L", (big, big), 0)
    d = ImageDraw.Draw(ink)
    grow = 0.93

    def scaled(p):
        return ((p[0] - 50) * grow + 50) * s, ((p[1] - 48.5) * grow + 50) * s

    for shape in shapes:
        d.polygon([scaled(p) for p in shape], fill=255)
    if size >= 32:
        x, y = scaled(eye)
        d.ellipse((x - 2.6 * s, y - 2.6 * s, x + 2.6 * s, y + 2.6 * s), fill=0)
    if size <= 24:  # thicken for the tiniest sizes
        ink = ink.filter(ImageFilter.MaxFilter(2 * (big // 90) + 1))
    halo = ink.filter(ImageFilter.GaussianBlur(big * 0.05)).point(lambda v: int(v * 0.75))
    fall = Image.linear_gradient("L").resize((big, big))
    paint = Image.composite(Image.new("RGB", (big, big), RED), Image.new("RGB", (big, big), HOT), fall.point(lambda v: min(255, int(v * 1.6))))
    out = tile(size * 4).resize((big, big), Image.LANCZOS)
    out.paste(Image.new("RGB", (big, big), RED), (0, 0), ImageChops.multiply(halo, out.getchannel("A")))
    out.paste(paint, (0, 0), ink)
    return out.resize((size, size), Image.LANCZOS)


def large(size: int, round_corners: bool = True, fill: float = 1.06) -> Image.Image:
    """The real 3D dragon on its tile."""
    import numpy as np

    n = round(size * fill)
    f = dragon.draw("idle", 0, n)
    rgb = np.where(f[..., 3:] > 0.004, f[..., :3] / np.maximum(f[..., 3:], 0.004), 0).clip(0, 1)
    pic = Image.fromarray((np.concatenate([rgb, f[..., 3:]], -1) * 255).astype(np.uint8), "RGBA")
    out = tile(size, round_corners)
    at = ((size - n) // 2, round((size - n) / 2 - size * 0.02))
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    layer.paste(pic, at)
    alpha = out.getchannel("A")
    out = Image.alpha_composite(out, layer)
    out.putalpha(alpha)
    return out


def write_icons() -> None:
    public = ROOT / "frontend/public"
    big = large(512)
    sizes = {n: small(n) for n in (16, 20, 24, 32, 40, 48, 64)}
    sizes |= {n: big.resize((n, n), Image.LANCZOS) for n in (128, 256)}
    for target in (public / "favicon.ico", ROOT / "assets/lostvayne.ico"):
        sizes[256].save(target, sizes=[(n, n) for n in sizes], append_images=[sizes[n] for n in sizes if n != 256])
    square = large(360, round_corners=False, fill=0.92)
    square.convert("RGB").resize((180, 180), Image.LANCZOS).save(public / "apple-touch-icon.png", optimize=True)
    for n in (192, 512):
        big.resize((n, n), Image.LANCZOS).save(public / f"pwa-{n}x{n}.png", optimize=True)
    big.save(ROOT / "assets/lostvayne-icon-512.png", optimize=True)


def write_masks() -> None:
    """The ring and the name as plain shapes, which the desktop app colours by mood."""
    out = ROOT / "src/ultron/orb_frames"
    out.mkdir(exist_ok=True)
    shapes, cores, _ = ring_shapes()
    ring = Image.new("L", (1024, 1024), 0)
    d = ImageDraw.Draw(ring)
    for shape in shapes:
        d.polygon([(x * 10.24, (y - 2) * 10.24) for x, y in shape], fill=255)
    ring.resize((128, 128), Image.LANCZOS).save(out / "tray.png")
    width, letters = word()
    k = 6
    name = Image.new("L", (int(width + 8) * k, 136 * k), 0)
    d = ImageDraw.Draw(name)
    for c in letters:
        if c["ch"] == "O":
            q = RING_W / 100
            for shape in shapes:
                d.polygon([((c["x"] + x * q + 8) * k, (y * q - 9 + 18) * k) for x, y in shape], fill=255)
        else:
            for shape in LETTERS[c["ch"]][1]:
                d.polygon([((c["x"] + x + 8) * k, (y + 18) * k) for x, y in shape], fill=255)
    name.resize((name.width // 3, name.height // 3), Image.LANCZOS).save(out / "word.png")


if __name__ == "__main__":
    write_shapes()
    write_icons()
    write_masks()
    print("brand written")
