"""The ring marks of the sins, flat and sharp at any size:   python scripts/make_marks.py

Every creature in the centre (frontend/src/lib/beasts.ts) is seen from the front and its outline is traced, so the name, the microphone
and the centre always show the same animal. Writes frontend/src/lib/marks.ts. The dragon keeps the logo's own ring (make_brand.py).
"""

from __future__ import annotations

import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PAGE = Path(__file__).resolve().parents[1] / "frontend"
BEASTS = ("serpent", "fox", "grizzly", "goat", "boar", "lion")
K, EDGE, R, CX, CY = 16, 20, 35.0, 50.0, 54.0  # dots per unit, room around, and the ring in a box of 100 x 100 as make_brand.py has it
GAPE, TILT = 0.24, -0.42  # the mouth a little open, the head bent as in the page


def meshes() -> dict[str, np.ndarray]:
    with tempfile.TemporaryDirectory() as t:
        entry = PAGE / "src/lib/.marks-entry.ts"
        entry.write_text(
            "import { buildBeast } from './beasts';\nimport { writeFileSync } from 'node:fs';\n"
            f"writeFileSync(process.argv[2], JSON.stringify(Object.fromEntries({json.dumps(BEASTS)}.map((b) => [b, Array.from(buildBeast(b as never))]))));\n",
            encoding="utf-8",
        )
        try:
            js, out = Path(t) / "m.cjs", Path(t) / "m.json"
            subprocess.run(f'npx esbuild "{entry}" --bundle --platform=node --format=cjs --outfile="{js}" --log-level=error', shell=True, check=True, cwd=PAGE, capture_output=True)
            subprocess.run(["node", str(js), str(out)], check=True)
            return {k: np.array(v, np.float32).reshape(-1, 12) for k, v in json.loads(out.read_text()).items()}
        finally:
            entry.unlink()


def seen(mesh: np.ndarray) -> Image.Image:
    """The creature from the front as a black shape, with the same bends as in the shader."""

    def turned(x: np.ndarray, y: np.ndarray, a: float) -> tuple[np.ndarray, np.ndarray]:
        return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)

    x, y, part = mesh[:, 0].copy(), mesh[:, 1].copy(), mesh[:, 6]
    jaw, head = part > 1.5, part > 0.5
    jx, jy = turned(x[jaw], y[jaw], -GAPE * 1.7)
    x[jaw], y[jaw] = jx, jy - 0.16
    hx, hy = turned(x[head], y[head], TILT)
    x[head], y[head] = -hx * 0.66, 1.03 + hy * 0.66
    p = np.stack([(CX + x * R + EDGE) * K, (CY - y * R + EDGE) * K], -1).reshape(-1, 3, 2)
    im = Image.new("L", ((100 + 2 * EDGE) * K,) * 2)
    d = ImageDraw.Draw(im)
    for tri in p:
        d.polygon([tuple(q) for q in tri], fill=255)
    return im


def outlines(im: Image.Image) -> list[np.ndarray]:
    """Closed lines around everything black, holes as well, by marching along the squares between the pixels."""
    a = np.pad(np.asarray(im) > 127, 1)
    step: dict[tuple[int, int], list[tuple[int, int]]] = {}
    ys, xs = np.nonzero(a)
    for y, x in zip(ys.tolist(), xs.tolist()):  # every side that borders on nothing, always with the black on its right
        if not a[y - 1, x]:
            step.setdefault((x, y), []).append((x + 1, y))
        if not a[y, x + 1]:
            step.setdefault((x + 1, y), []).append((x + 1, y + 1))
        if not a[y + 1, x]:
            step.setdefault((x + 1, y + 1), []).append((x, y + 1))
        if not a[y, x - 1]:
            step.setdefault((x, y + 1), []).append((x, y))
    out = []
    while step:
        at = start = next(iter(step))
        line = []
        while True:
            line.append(at)
            ways = step[at]
            nxt = ways.pop()
            if not ways:
                del step[at]
            at = nxt
            if at == start:
                break
        out.append(np.array(line, np.float64) - 1)
    return out


def simple(p: np.ndarray, off: float) -> np.ndarray:
    """Fewer points, none further than *off* from the line (Douglas and Peucker)."""
    far = int(np.argmax(np.hypot(*(p - p[0]).T)))
    keep = np.zeros(len(p) + 1, bool)
    q = np.vstack([p, p[:1]])
    keep[[0, far, len(p)]] = True
    todo = [(0, far), (far, len(p))]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        d = q[b] - q[a]
        n = math.hypot(*d) or 1e-9
        away = np.abs((q[a + 1 : b, 0] - q[a, 0]) * d[1] - (q[a + 1 : b, 1] - q[a, 1]) * d[0]) / n
        i = int(np.argmax(away))
        if away[i] > off:
            keep[a + 1 + i] = True
            todo += [(a, a + 1 + i), (a + 1 + i, b)]
    return q[:-1][keep[:-1]]


def main() -> None:
    lines = [
        "// Made by scripts/make_marks.py from the creatures in beasts.ts. Change them there.",
        "import { RING_CORES, RING_PATH } from './brandShapes';",
        "import type { Beast } from './pet';",
        "",
        "type Mark = { d: string; cores: ReadonlyArray<readonly [number, number, number]> };",
        "export const MARKS: Record<Beast, Mark> = {",
        "  dragon: { d: RING_PATH, cores: RING_CORES },",
    ]
    for beast, mesh in meshes().items():
        im = seen(mesh).filter(ImageFilter.GaussianBlur(5)).point(lambda v: 255 if v > 118 else 0)  # hairs become tufts
        d = ""
        for line in outlines(im):
            x, y = line.T
            if abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1))) / 2 < (1.3 * K) ** 2:
                continue
            d += "M" + "L".join(f"{a / K - EDGE:.1f} {b / K - EDGE:.1f}" for a, b in simple(line, 0.16 * K)) + "Z"
        core = mesh[(mesh[:, 9] == 1) & (mesh[:, 5] > 0.99)].reshape(-1, 6, 12)  # the lights that look to the front
        spots = ", ".join(f"[{CX + c[:, 0].mean() * R:.1f}, {CY - c[:, 1].mean() * R:.1f}, {np.ptp(c[:, 0]) / 2 * R * 0.62:.2f}]" for c in core)
        lines.append(f"  {beast}: {{ d: '{d}', cores: [{spots}] }},")
        print(beast, len(d), "characters,", len(core), "lights")
    names = "{ dragon: 'dragon', serpent: 'serpent', fox: 'fox', grizzly: 'bear', goat: 'goat', boar: 'boar', lion: 'lion' }"
    lines += ["};", "", "/** What it is called on the page. */", f"export const NAMES: Record<Beast, string> = {names};"]
    (PAGE / "src/lib/marks.ts").write_text("\n".join([*lines, ""]), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
