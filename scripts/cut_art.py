"""Cut out and colour the drawings of the Warden: python scripts/cut_art.py <sheet.png>

The sheet holds five drawings (bust, standing figure, unleashed bust, ink strike, ink eyes). The first three stand on
bright green, which becomes transparent; the ink sketches get two colours. Saved for the page and for the launch page of the app.
The standing figure is the one of Wrath on the page: assets/art/figures/wrath.png, see make_figures.py.
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
S = Image.open(sys.argv[1]).convert("RGB")
A = ROOT / "assets/art"
PAGE, LAUNCH = ROOT / "frontend/public/scene", ROOT / "app/ui/scene"
A.mkdir(parents=True, exist_ok=True)


def key(im):
    a = np.asarray(im).astype(np.float32) / 255
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    m = np.maximum(r, b)
    k = g - m
    al = 1 - np.clip((k - 0.06) / 0.42, 0, 1)
    al = al * al * (3 - 2 * al)
    g2 = np.minimum(g, m * 0.98)
    c = np.stack([r, g2, b], -1)
    c = np.where(
        al[..., None] > 0.02,
        np.clip(
            (c - (1 - al[..., None]) * np.array([0, 0, 0]))
            / np.maximum(al[..., None], 0.35),
            0,
            1,
        ),
        0,
    )
    return Image.fromarray((np.dstack([c, al]) * 255 + 0.5).astype(np.uint8), "RGBA")


def duo(im, paper0, paper1, ink=(7, 5, 12)):
    l = np.asarray(im.convert("L")).astype(np.float32) / 255
    l = np.clip((l - 0.18) / 0.64, 0, 1)[..., None]
    h, w = l.shape[:2]
    t = ((np.mgrid[:h, :w][1] / w) * 0.6 + (np.mgrid[:h, :w][0] / h) * 0.4)[..., None]
    p = np.array(paper0) * (1 - t) + np.array(paper1) * t
    return Image.fromarray((np.array(ink) * (1 - l) + p * l).astype(np.uint8))


bust = key(S.crop((2, 2, 1342, 1672)))
full = key(S.crop((1346, 2, 2686, 1790)))
full = full.crop(full.getchannel("A").point(lambda v: 255 * (v > 20)).getbbox())
unleashed = key(S.crop((1346, 2476, 2438, 3837)))
strike = S.crop((2, 1802, 1342, 3142))
eyes = S.crop((1346, 1802, 2686, 2470))


def wide(im, w):
    return im.resize((w, round(w * im.height / im.width)), Image.LANCZOS)


art = {"warden": bust, "warden-full": full, "warden-unleashed": unleashed, "strike": strike, "eyes": eyes}
for name, im in art.items():
    im.save(A / f"{name}.png", optimize=True)
for path, im in (
    (PAGE / "strike.webp", wide(duo(strike, (226, 120, 255), (96, 30, 170)), 760)),
    (PAGE / "eyes.webp", wide(duo(eyes, (255, 205, 120), (210, 75, 255)), 900)),
    (LAUNCH / "hero.webp", wide(full, 828)),
):
    im.save(path, quality=86, method=6)
    print(path.name, im.size, path.stat().st_size // 1024, "KB")
