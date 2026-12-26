"""Film the page's 3D dragon into the frames of the floating desktop widget.

  .venv/Scripts/python.exe scripts/film_orb.py [mood ...]      (the page must be served: ULTRON_FILM_URL)
  .venv/Scripts/python.exe scripts/film_orb.py --beast fox     (the creature of another sin: fewer moods, smaller, all in one file)

The model lives in frontend/src/lib/dragonOrb.ts and is drawn by the graphics chip in a hidden Chrome. Each mood
becomes one seamless loop in src/ultron/orb_frames: pictures of SIZE pixels, the premultiplied colours on the left
and the transparency on the right, packed as WebP. orb_frames.py shows them at any size.
"""

import base64
import io
import os
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

URL = os.environ.get("ULTRON_FILM_URL", "http://localhost:5173/")
OUT = Path(__file__).resolve().parents[1] / "src/ultron/orb_frames"
SIZE = 300
STEP = 0.05  # seconds of motion per frame
SOFT = 14  # frames over which a loop's end melts into its start
PART = 40  # frames filmed at a time
RED = "#ff2a1f"
# mood: (page state, frames, turn speed so a free tumble closes exactly, accent, voice, listening, calm, black smoke)
MOODS = {
    "idle": ("idle", 300, 1, RED, 0, 0, False, 1.0),
    "follow": ("listen", 96, 0, RED, 0, 0.12, False, 0.8),
    "hearing": ("listen", 96, 0, "#ff3b24", 0, 0.7, False, 0.7),
    "thinking": ("normal", 90, 1, RED, 0, 0, False, 1.0),
    "speaking": ("speak", 96, 0, RED, 0.8, 0, False, 0.8),
    "paused": ("idle", 30, 0, "#b9b9c2", 0, 0, True, 0.75),
    "holding": ("easy", 96, 1, "#c8632a", 0, 0, False, 1.25),
    "starting": ("wake", 96, 0, RED, 0, 0, False, 1.0),
    "error": ("error", 60, 0, "#b13ad2", 0, 0, False, 0.9),
    "birth": ("wake", 46, 0, RED, 0, 0, False, 1.0),  # played once: the lights catch fire one by one
}
# The other sins: what is seen every day. For the rest the widget takes the closest one (orb_window.py)
BEASTS = ("serpent", "fox", "grizzly", "goat", "boar", "lion")
FEWER = {"idle": 160, "hearing": 64, "thinking": 60, "speaking": 64, "paused": 16}
SMALLER = 240
OPEN = """async ([state, n, tumbles, accent, amp, listen, calm, smoke, birth, px, step, beast]) => {
  const { DragonOrb, LOOKS } = await import('/src/lib/dragonOrb.ts');
  const c = document.createElement('canvas'); c.width = c.height = px * 2;
  const orb = DragonOrb.create(c); if (!orb) throw new Error('no 3D');
  orb.wear(beast);
  const speed = LOOKS[state].speed, scale = beast === 'dragon' ? 0.92 : 0.85; // ears, horns and a mane need room
  if (tumbles) LOOKS[state].speed = 2 * Math.PI * tumbles / (n * step);
  const voice = (t, k) => k * (0.35 + 0.65 * Math.abs(Math.sin(2 * Math.PI * 3 * t)) * (0.6 + 0.4 * Math.sin(2 * Math.PI * 0.8 * t)));
  const shot = (t, dt, born) => orb.render({ t, dt, state, amp: voice(t, amp), listen: voice(t, listen), sinceWake: Infinity, sinceDone: Infinity,
    accent, pointer: [0, 0], calm, vivid: calm ? 0.45 : 1, cloud: smoke, storm: calm ? 0 : 0.6, web: calm ? 0.35 : 1, scale, born });
  for (let i = 0; i < 80; i++) shot(1 + i * step, step, birth ? 0 : beast === 'dragon' ? undefined : 1);   // settle in
  orb.free = 0;
  for (let i = 0; i < 30 && tumbles; i++) shot(5 + i * step, step);
  window.film = { orb, shot, px, step, close() { LOOKS[state].speed = speed; orb.gl.getExtension('WEBGL_lose_context')?.loseContext(); } };
}"""
SHOOT = """async ([from, to, birth]) => {
  const { orb, shot, px, step } = window.film, gl = orb.gl, big = new Uint8Array(px * px * 16), out = new Uint8Array((to - from) * px * px * 4);
  for (let i = from; i < to; i++) {
    shot(7 + i * step, step, birth ? Math.min(1, i / 38) : undefined);
    gl.readPixels(0, 0, px * 2, px * 2, gl.RGBA, gl.UNSIGNED_BYTE, big);
    let o = (i - from) * px * px * 4; const row = px * 8; // two by two pixels become one
    for (let y = px - 1; y >= 0; y--) for (let x = 0; x < px; x++) { const a = y * 2 * row + x * 8; for (let k = 0; k < 4; k++, o++) out[o] = (big[a + k] + big[a + k + 4] + big[a + row + k] + big[a + row + k + 4] + 2) >> 2; }
  }
  const z = new Response(new Blob([out]).stream().pipeThrough(new CompressionStream('deflate')));
  const b = new Uint8Array(await z.arrayBuffer()); let s = '';
  for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode(...b.subarray(i, i + 32768));
  return btoa(s);
}"""


def packed(frames: np.ndarray, quality: int = 84) -> tuple[np.ndarray, np.ndarray]:
    parts = []
    for f in frames:
        both = np.concatenate([f[..., :3], np.repeat(f[..., 3:], 3, axis=2)], axis=1)
        b = io.BytesIO()
        Image.fromarray(both).save(b, "WEBP", quality=quality, method=4)
        parts.append(b.getvalue())
    return np.frombuffer(b"".join(parts), np.uint8), np.cumsum([0, *map(len, parts)])


def shoot(page, beast: str, mood: str, n: int, size: int) -> np.ndarray:
    state, _, tumbles, accent, amp, listen, calm, smoke = MOODS[mood]
    birth = mood == "birth"
    soft = 0 if birth else SOFT
    page.evaluate(OPEN, [state, n, tumbles, accent, amp, listen, calm, smoke, birth, size, STEP, beast])
    f = np.empty((n + soft, size, size, 4), np.uint8)
    for at in range(0, n + soft, PART):
        to = min(n + soft, at + PART)
        f[at:to] = np.frombuffer(zlib.decompress(base64.b64decode(page.evaluate(SHOOT, [at, to, birth]))), np.uint8).reshape(-1, size, size, 4)
    page.evaluate("window.film.close()")
    for i in range(soft):  # the first frames grow out of the ones after the end
        k = (i + 1) / (soft + 1)
        f[i] = (f[i] * k + f[n + i] * (1 - k) + 0.5).astype(np.uint8)
    return f[:n]


def film_beast(page, beast: str) -> None:
    out: dict[str, np.ndarray] = {}
    for mood, n in FEWER.items():
        out[f"{mood}_data"], out[f"{mood}_at"] = packed(shoot(page, beast, mood, n, SMALLER), 78)
    np.savez(OUT / f"beast-{beast}.npz", **out)
    print(f"{beast}: {sum(FEWER.values())} frames, {(OUT / f'beast-{beast}.npz').stat().st_size / 1e6:.1f} MB", flush=True)


def main() -> None:
    beasts = sys.argv[2:] or BEASTS if sys.argv[1:2] == ["--beast"] else ()
    only = sys.argv[1:]
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        page = b.new_page()
        page.goto(URL, wait_until="domcontentloaded")
        for beast in beasts:
            film_beast(page, beast)
        for mood, (_, n, *_rest) in MOODS.items():
            if beasts or (only and mood not in only):
                continue
            data, at = packed(shoot(page, "dragon", mood, n, SIZE))
            np.savez(OUT / f"{mood}.npz", data=data, at=at, size=SIZE)
            print(f"{mood}: {n} frames, {len(data) / 1e6:.1f} MB", flush=True)
        b.close()


if __name__ == "__main__":
    main()
