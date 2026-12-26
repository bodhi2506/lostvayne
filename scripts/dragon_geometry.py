"""The dragon ring drawn in Python: make_brand.py takes the logo and the icons from it.

A dragon curled into a circle, jaws at its own tail, twelve burning cores along
its body. It is a real 3D shape: every part has a place in space, is turned,
seen in perspective, and hidden by whatever is in front of it. Nothing is a
stored picture, and every loop closes without a seam.

What it does shows what Lostvayne is doing:
  idle      it turns slowly on all three axes at once, never quite the same view twice
  hearing   it leans in and faces you; sound rings close in on its heart
  follow    it sways, waiting for your next words
  thinking  it tumbles faster on all three axes, inside two turning gyroscope rings while lights race its body
  speaking  it looks around with moving jaws; the heart bursts with the voice
  paused    grey, tipped over, asleep
  error     it twitches and tears

Frames are premultiplied RGBA, drawn once and cached on disk.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

VERSION = 5  # raise when the drawing changes, so cached frames are redrawn
TAU = 2 * math.pi
CAMERA = 4.6  # distance from the ring's centre, in ring radii


class Mood(NamedTuple):
    rgb: tuple[int, int, int]
    hot: tuple[int, int, int]  # colour of the brightest light
    wave: int  # lights walking the body per loop
    speed: int  # laps per loop
    base: float  # how lit the cores are at rest
    jaw: float  # how far the jaws open
    talk: float  # how much the jaws move
    heart: float  # brightness of the centre
    frames: int


MOODS = {
    "idle": Mood((255, 14, 8), (255, 196, 120), 2, 3, 0.72, 0.14, 0.03, 0.7, 210),
    "follow": Mood((255, 48, 12), (255, 214, 140), 2, 1, 0.85, 0.18, 0.04, 0.75, 72),
    "hearing": Mood((255, 26, 18), (255, 232, 190), 3, 1, 1.0, 0.24, 0.05, 0.9, 72),
    "thinking": Mood((255, 112, 0), (255, 240, 170), 3, 2, 0.5, 0.12, 0.03, 0.9, 90),
    "speaking": Mood((255, 10, 6), (255, 214, 140), 2, 2, 0.9, 0.20, 0.22, 1.0, 90),
    "paused": Mood((120, 120, 126), (190, 190, 196), 1, 1, 0.12, 0.0, 0.0, 0.08, 60),
    "starting": Mood((190, 60, 52), (240, 180, 165), 2, 2, 0.2, 0.05, 0.0, 0.3, 72),
    "error": Mood((186, 30, 214), (240, 200, 255), 2, 3, 0.5, 0.14, 0.05, 0.4, 60),
}

# The head seen from its side: x runs forward out of the mouth, y points away from the ring.
_SKULL = [
    (-0.62, -0.10), (-0.60, 0.15), (-0.98, 0.34), (-0.52, 0.27), (-0.86, 0.66), (-0.34, 0.36),
    (-0.42, 0.60), (-0.12, 0.38), (0.04, 0.50), (0.12, 0.35), (0.36, 0.30), (0.58, 0.30),
    (0.70, 0.44), (0.78, 0.27), (0.94, 0.16), (0.93, -0.06), (0.83, 0.07), (0.77, -0.04),
    (0.69, 0.07), (0.61, -0.05), (0.53, 0.06), (0.44, -0.04), (0.35, 0.05), (0.22, 0.00),
    (0.04, -0.10), (-0.20, -0.24),
]  # fmt: skip
# The same head without horns, for the slices away from its middle (seen edge-on,
# sliced horns would look like a comb).
_BARE = [p for p in _SKULL if p not in {(-0.98, 0.34), (-0.86, 0.66), (-0.42, 0.60), (0.04, 0.50), (0.70, 0.44)}]
_JAW = [
    (-0.16, 0.06), (0.12, 0.00), (0.24, 0.02), (0.30, 0.12), (0.37, 0.01), (0.46, 0.11),
    (0.53, 0.00), (0.62, 0.10), (0.69, 0.00), (0.80, 0.06), (0.74, -0.10), (0.52, -0.17),
    (0.44, -0.33), (0.32, -0.18), (0.10, -0.20), (-0.02, -0.34), (-0.12, -0.18),
]  # fmt: skip


def _axis_turn(x: float, y: float, z: float, a: float) -> np.ndarray:
    """Rotation by *a* around the axis (x, y, z)."""
    v = np.array([x, y, z], float)
    v /= np.linalg.norm(v)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + math.sin(a) * k + (1 - math.cos(a)) * k @ k


def pose(state: str, t: float) -> tuple[np.ndarray, float]:
    """How the ring is turned at time t (0..1 of the loop), and its scale."""
    th = TAU * t
    yaw = lambda a: _axis_turn(0, 1, 0, a)  # noqa: E731
    pitch = lambda a: _axis_turn(1, 0, 0, a)  # noqa: E731
    roll = lambda a: _axis_turn(0, 0, 1, a)  # noqa: E731
    if state == "idle":
        # All three axes at once. Whole turns at different speeds, so the path never
        # looks like a simple spin, yet ends exactly where it began.
        return yaw(2 * th) @ pitch(th) @ roll(th), 0.93
    if state == "hearing":
        lean = 0.5 + 0.5 * math.sin(2 * th)
        return yaw(0.34 * math.sin(th)) @ pitch(0.22 * lean) , 1.03 + 0.05 * lean
    if state == "follow":
        return yaw(0.75 * math.sin(th)) @ pitch(0.16 * math.sin(2 * th)), 1.0
    if state == "thinking":
        return yaw(th) @ pitch(th) @ roll(-th), 0.92
    if state == "speaking":
        nod = 0.10 * math.sin(4 * th)
        return yaw(0.62 * math.sin(th)) @ pitch(0.20 * math.sin(2 * th) + nod), 1.0 + 0.03 * abs(math.sin(4 * th))
    if state == "paused":
        return pitch(-0.95 + 0.05 * math.sin(th)) @ roll(0.3), 0.92
    if state == "starting":
        return pitch(0.30) @ yaw(TAU * t), 0.94
    jerk = 0.5 * math.sin(5 * th) * math.sin(3 * th)
    return yaw(jerk) @ roll(0.2 * math.sin(7 * th)), 1.0


def _turn(pts: Any, a: float) -> list[tuple[float, float]]:
    c, s = math.cos(a), math.sin(a)
    return [(x * c - y * s, x * s + y * c) for x, y in pts]


def draw(state: str, i: int, size: int) -> np.ndarray:
    """Frame *i* as a premultiplied RGBA float array (size x size, 0..1)."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    mood = MOODS[state]
    n = mood.frames
    big = size * 3
    cx, cy, R = big / 2, big * 0.53, big * 0.278
    t = i / n
    th = TAU * t
    turn, zoom = pose(state, t)
    rgb, hot = np.array(mood.rgb, float), np.array(mood.hot, float)
    beat = math.sin(th * (6 if state == "idle" else 2))  # breathing

    def blur(img, r):
        return img.filter(ImageFilter.GaussianBlur(float(r)))

    def see(p):
        """3D point(s) -> screen x, y, depth, perspective scale."""
        q = np.atleast_2d(p) @ turn.T
        f = CAMERA / (CAMERA - q[:, 2]) * zoom
        return cx + q[:, 0] * f * R, cy - q[:, 1] * f * R, q[:, 2], f

    def on_ring(a, r, z=0.0):  # a: radians clockwise from the top
        return np.array([math.sin(a) * r, math.cos(a) * r, z])

    def shade(v, warm=0.0):
        return tuple(int(min(255, max(0, x))) for x in (rgb * (1 - warm) + hot * warm) * v)

    flicker = 0.35 if state == "error" and (i * 7) % 11 < 3 else 1.0

    # Every part is (depth, painter); far parts are painted first. A dark part also
    # wipes the light behind it, so glowing cores are hidden by whatever is in front.
    body, near = Image.new("L", (big, big), 0), Image.new("L", (big, big), 0)
    ink, light = Image.new("RGB", (big, big), (0, 0, 0)), Image.new("RGB", (big, big), (0, 0, 0))
    db, dn, di, dl = (ImageDraw.Draw(x) for x in (body, near, ink, light))
    parts: list[tuple[float, Any]] = []

    def tint(z):  # nearer = a little lighter, so overlaps stay readable
        k = min(1.0, max(0.0, 0.5 + z * 0.42))
        glow = rgb / 255 * (2 + 26 * k * k)
        return tuple(int(v) for v in np.array([6, 2, 4]) + glow)

    def dark(z, shape, *args):
        def paint():
            for d, fill in ((db, 255), (di, tint(z)), (dl, (0, 0, 0))):
                getattr(d, shape)(*args, fill=fill)
            if z > 0:
                getattr(dn, shape)(*args, fill=255)

        parts.append((z, paint))

    def ball(p, r):
        x, y, z, f = (v[0] for v in see(p))
        r *= f * R
        dark(z, "ellipse", (x - r, y - r, x + r, y + r))

    def spike(base, tip, width):
        x, y, z, f = see(np.array([base, tip]))
        dx, dy = x[1] - x[0], y[1] - y[0]
        far = math.hypot(dx, dy) or 1.0
        w = width * R * f[0]
        ox, oy = -dy / far * w, dx / far * w
        dark((z[0] + z[1]) / 2, "polygon", [(x[0] + ox, y[0] + oy), (x[1], y[1]), (x[0] - ox, y[0] - oy)])

    def disc(centre, normal, r, v, slit=0.0):
        """A glowing core lying on the surface: a bright ring, a dark ring, a hot dot."""
        facing = (turn @ normal)[2]
        if facing < 0.06:
            return
        side = np.cross(normal, (0.0, 1.0, 0.0) if abs(normal[1]) < 0.9 else (1.0, 0.0, 0.0))
        side /= np.linalg.norm(side)
        up = np.cross(side, normal)
        q = np.linspace(0, TAU, 20, endpoint=False)
        z = see(centre)[2][0] + 0.02

        def oval(a, b):
            x, y, _, _ = see(centre + np.outer(np.cos(q) * a, side) + np.outer(np.sin(q) * b, up))
            return list(zip(x, y))

        v = v * (0.45 + 0.55 * facing)
        if slit:  # the eye
            shapes = [(oval(r * 1.25, r * slit), shade(v, 0.3)), (oval(r * 0.2, r * slit * 0.85), (0, 0, 0))]
        else:
            shapes = [
                (oval(r, r), shade(0.25 + 0.75 * v)),
                (oval(r * 0.58, r * 0.58), (0, 0, 0)),
                (oval(r * 0.30, r * 0.30), shade(0.3 + 0.9 * v, 0.7 * v)),
            ]

        def paint():
            for pts, fill in shapes:
                dl.polygon(pts, fill=fill)

        parts.append((z, paint))

    # -- the body: eleven links from neck to tail; the eye is the twelfth core
    links = 11
    ang = [math.radians(27 + 27.2 * k) for k in range(links)]
    ripple = [math.sin(2 * th * (3 if state == "idle" else 1) - k * 1.15) for k in range(links)]
    rad = [1 + 0.022 * r for r in ripple]
    lift = [0.05 * math.sin(th * (3 if state == "idle" else 1) - k * 0.9) for k in range(links)]  # it slithers
    thick = [0.168 - 0.0066 * k for k in range(links)]
    spine = [(0.03, 1.0, 0.0, 0.19), *zip(ang, rad, lift, thick), (ang[-1] + 0.30, 0.985, 0.0, 0.014)]
    for k in range(len(spine) - 1):
        (a0, r0, z0, w0), (a1, r1, z1, w1) = spine[k], spine[k + 1]
        for u in np.linspace(0, 1, 7)[:-1] if k < links else np.linspace(0, 1, 12):
            w = (w0 + (w1 - w0) * u) * (0.62 if k < links else 0.6)
            pinch = 1 - 0.40 * math.sin(math.pi * u) if k < links else 1
            ball(on_ring(a0 + (a1 - a0) * u, r0 + (r1 - r0) * u, z0 + (z1 - z0) * u), w * pinch)
    for k in range(links):
        lap = 0.0
        for j in range(mood.wave):  # comets walking head -> tail, with a fading trail
            behind = (mood.speed * t + j / mood.wave - k / 12) % 1
            lap = max(lap, math.exp(-behind * 9))
        v = min(1.0, mood.base + (1 - mood.base) * lap) * flicker
        a, r, z, w = ang[k], rad[k], lift[k], thick[k]
        p = on_ring(a, r, z)
        ball(p, w)
        grow = 1 + 0.16 * ripple[k]
        spike(on_ring(a - 0.01, r + w * 0.6, z), on_ring(a + 0.10, r + w * 2.15 * grow, z), w * 0.72)
        spike(on_ring(a, r - w * 0.6, z), on_ring(a + 0.05, r - w * 1.55, z), w * 0.5)
        for way in (-1, 1):  # side fins, seen when it turns
            spike(p + (0, 0, way * w * 0.5), on_ring(a + 0.12, r + w * 0.5, z + way * w * 1.75), w * 0.5)
            disc(p + (0, 0, way * w * 0.93), np.array([0.0, 0.0, way]), w * (0.68 + 0.08 * v), v)
        disc(on_ring(a, r - w * 0.93, z), -on_ring(a, 1.0), w * 0.5, v * 0.9)
        # and on the outer edge, beside the spine, so it burns from every side
        disc(on_ring(a - 0.07, r + w * 0.90, z), on_ring(a - 0.07, 1.0), w * 0.42, v)

    # -- the head: slices through its thickness, so it is solid from every side
    size_h = 0.66
    talk = abs(math.sin(4 * th)) * (0.55 + 0.45 * math.sin(2 * th + 1) ** 2)
    gape = mood.jaw + mood.talk * talk + 0.02 * beat
    tilt = -0.42 + mood.talk * 0.12 * talk

    def head(pts, z):
        return np.array([(-x * size_h, 1.03 + y * size_h, z) for x, y in _turn(pts, tilt)])

    jaw = [(x, y - 0.16) for x, y in _turn(_JAW, -gape * 1.7)]
    for shape, half in ((_SKULL, 0.17), (jaw, 0.12)):
        mid = np.mean(shape, axis=0)
        for zz in np.linspace(-1, 1, 11):
            k = 0.50 + 0.50 * math.sqrt(max(0.0, 1 - zz * zz * 0.96))
            cut = _BARE if shape is _SKULL and abs(zz) > 0.25 else shape
            pts = [(mid[0] + (x - mid[0]) * (0.25 + 0.75 * k), mid[1] + (y - mid[1]) * k) for x, y in cut]
            x, y, z, _ = see(head(pts, zz * half))
            dark(float(z.mean()), "polygon", list(zip(x, y)))
    lid = {"paused": 0.14, "hearing": 1.0, "speaking": 0.9}.get(state, 0.74)
    if state == "idle" and i % 70 in (34, 35, 36):
        lid = 0.1  # it blinks
    for way in (-1, 1):
        # the horns spread sideways
        a, b = head([(-0.42, 0.24)], way * 0.07)[0], head([(-1.0, 0.62)], way * 0.42)[0]
        spike(a, b, 0.05)
        eye = head([(-0.08, 0.13)], way * 0.165)[0]
        disc(eye, np.array([0.0, 0.0, way]), 0.095, max(0.4, mood.base) * flicker, slit=lid)

    for _, paint in sorted(parts, key=lambda x: x[0]):
        paint()

    # -- the heart, and the light around it
    space = Image.new("RGB", (big, big), (0, 0, 0))
    s = ImageDraw.Draw(space)
    pulse = 0.35 + 0.65 * talk if state == "speaking" else 0.5 + 0.5 * beat
    burn = mood.heart * (0.55 + 0.45 * pulse) * flicker
    hr = R * (0.13 + 0.14 * mood.heart * (0.6 + 0.4 * pulse)) * zoom
    s.ellipse((cx - hr, cy - hr, cx + hr, cy + hr), fill=shade(burn * 0.85, 0.1))
    space = blur(space, hr * 0.6)
    flame = Image.new("RGB", (big, big), (0, 0, 0))
    fd = ImageDraw.Draw(flame)
    for scale, warm, way in ((1.0, 0.15, 1), (0.66, 0.55, -2), (0.34, 1.0, 3)):
        ring = []
        way *= 3 if state == "idle" else 1
        for q in np.linspace(0, TAU, 48, endpoint=False):
            wob = 1 + 0.24 * math.sin(3 * q + way * th) + 0.16 * math.sin(5 * q - 2 * way * th)
            far = hr * 0.72 * scale * wob
            ring.append((cx + math.cos(q) * far, cy + math.sin(q) * far))
        fd.polygon(ring, fill=shade(min(1, burn * 1.15), warm))
    space = ImageChops.add(space, blur(flame, hr * 0.09))
    s = ImageDraw.Draw(space)
    thin = max(2, big // 150)

    def hoop(radius, m, v, warm=0.3, gaps=0):
        """A circle of light in space, brighter where it is nearer."""
        q = np.linspace(0, TAU, 61)
        pts = np.stack([np.cos(q) * radius, np.sin(q) * radius, np.zeros_like(q)], 1) @ m.T
        f = CAMERA / (CAMERA - pts[:, 2]) * zoom
        x, y = cx + pts[:, 0] * f * R, cy - pts[:, 1] * f * R
        for j in range(60):
            if gaps and j % gaps == 0:
                continue
            k = 0.45 + 0.55 * (pts[j, 2] / max(radius, 0.01) + 1) / 2
            s.line((x[j], y[j], x[j + 1], y[j + 1]), fill=shade(v * k, warm), width=thin)

    if state in ("hearing", "follow"):  # sound closing in, as shells around the heart
        for j in range(3):
            u = (t * 2 + j / 3) % 1
            hoop(0.80 - 0.58 * u, turn, math.sin(math.pi * u) * (0.95 if state == "hearing" else 0.5))
    if state in ("thinking", "starting"):  # a gyroscope
        v = 0.95 if state == "thinking" else 0.5
        hoop(0.70, _axis_turn(1, 0.3, 0, TAU * t + 0.5), v, 0.25, gaps=5)
        hoop(0.54, _axis_turn(0.2, 1, 0.4, -TAU * 2 * t), v, 0.45, gaps=4)
        hoop(0.38, _axis_turn(1, 1, 0, TAU * 2 * t + 1), v * 0.8, 0.7, gaps=3)
    if state == "speaking":  # the voice bursting out in every direction
        rays = np.random.default_rng(5).normal(size=(54, 3))
        rays /= np.linalg.norm(rays, axis=1, keepdims=True)
        for j, d in enumerate(rays):
            v = abs(math.sin(j * 1.7 + 4 * th) * math.sin(j * 0.6 - 2 * th)) * (0.35 + 0.65 * talk)
            x, y, z, _ = see(np.array([d * 0.34, d * (0.36 + 0.40 * v)]))
            s.line((x[0], y[0], x[1], y[1]), fill=shade((0.4 + 0.6 * v) * (0.6 + 0.4 * z[1]), 0.5 * v), width=thin)
    if state == "idle":  # embers circling the heart like small moons
        for j in range(3):
            m = _axis_turn(1, j - 1.0, 0.5, 0.9 + j) @ _axis_turn(0, 0, 1, TAU * (3 + j) * t)
            for tail in range(7):
                p = m @ _axis_turn(0, 0, 1, -tail * 0.10) @ np.array([0.46 + 0.07 * j, 0, 0])
                f = CAMERA / (CAMERA - p[2])
                x, y, r = cx + p[0] * f * R, cy - p[1] * f * R, big * 0.0062 * f * (1 - tail / 8)
                s.ellipse((x - r, y - r, x + r, y + r), fill=shade((1 - tail / 7) * (0.75 + 0.25 * p[2]), 0.6))
    rng = np.random.default_rng(11)
    for _ in range({"speaking": 26, "hearing": 12, "thinking": 14, "idle": 10, "follow": 10}.get(state, 0)):
        a, off, drift, r0 = rng.uniform(0, TAU), rng.random(), rng.uniform(-0.1, 0.1), rng.uniform(0.95, 1.1)
        u = (t * (3 if state == "idle" else 1) + off) % 1  # sparks rising off its back
        x, y, _, _ = see(on_ring(a, r0))
        x, y, r = x[0] + drift * big * u, y[0] - big * 0.12 * u, big * 0.006 * (1 - u) + 1
        s.ellipse((x - r, y - r, x + r, y + r), fill=shade(math.sin(math.pi * u), 0.5))

    fire = None
    if gape > 0.05:  # breath between the jaws
        x, y, _, f = (v[0] for v in see(head([(0.30, -0.12)], 0.0)))
        r = R * size_h * (0.05 + 0.5 * gape) * f
        fire = Image.new("RGB", (big, big), (0, 0, 0))
        ImageDraw.Draw(fire).ellipse((x - r, y - r * 0.7, x + r, y + r * 0.7), fill=shade(0.9 * flicker, 0.3))
        fire = np.asarray(blur(fire, r * 0.45), float) / 255

    # -- putting it together (premultiplied, so it glows on any wallpaper)
    m = np.asarray(blur(body, 0.8), float)[..., None] / 255
    front = np.asarray(blur(near, 0.8), float)[..., None] / 255
    halo = np.asarray(blur(body, big * 0.026), float)[..., None] / 255
    edge = np.asarray(ImageChops.subtract(blur(body, big * 0.0075), body), float)[..., None] / 255
    dim = 0.35 if state in ("paused", "starting") else 1.0
    strength = (0.5 + 0.12 * beat + 0.35 * mood.heart) * flicker * dim
    aura = np.asarray(blur(body, big * 0.062), float)[..., None] / 255  # a wide, deep second glow
    under = aura * (0.55 + 0.15 * beat) * flicker * dim * rgb * np.array([1, 0.5, 0.5]) / 255
    under = under + halo * 1.25 * strength * rgb / 255 + edge * 2.1 * flicker * (rgb * 0.82 + hot * 0.18) / 255
    centre = np.asarray(space, float) / 255
    skin = np.asarray(ink, float) / 255
    out = np.clip(under, 0, 1) * (1 - m) + skin * m + centre * (1 - front)
    alpha = np.clip(under, 0, 1).max(-1, keepdims=True) * (1 - m) + m
    glow = np.asarray(ImageChops.add(light, blur(light, big * 0.014)), float) / 255 * 1.2
    if fire is not None:
        glow = glow + fire * (1 - m * 0.75)
    out = np.clip(out + glow, 0, 1)
    full = np.concatenate([out, np.maximum(np.clip(alpha, 0, 1), out.max(-1, keepdims=True))], -1)
    if state == "error" and (i * 7) % 11 < 3:  # a torn frame
        y0 = int(big * (0.25 + 0.05 * ((i * 3) % 9)))
        full[y0 : y0 + big // 9] = np.roll(full[y0 : y0 + big // 9], big // 28, axis=1)
    return full.reshape(size, 3, size, 3, 4).mean((1, 3))
