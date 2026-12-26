"""The pictures in README.md: python scripts/readme_pictures.py   (Lostvayne must be running)

Drawn from the filmed dragon and from the page itself with made-up data, never from the screen of this PC.
"""

import io
import sys
import time
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
OUT = ROOT / "assets/readme"
CHROME = ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist", "--mute-audio", "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]
APPS = {"apps": [{"app": "Editor", "minutes": 74}, {"app": "Browser", "minutes": 41}, {"app": "Music", "minutes": 18}]}


def night(w: int, h: int) -> Image.Image:
    im = Image.open(ROOT / "app/ui/scene/sky.webp").convert("RGB").resize((w, round(w * 9 / 16)))
    return Image.blend(im.crop((0, 0, w, h)), Image.new("RGB", (w, h), (7, 5, 12)), 0.35)


def paste(on: Image.Image, frame, x: int, y: int) -> None:
    """The frames have premultiplied colours."""
    a = Image.fromarray(frame[..., 3])
    dark = Image.composite(Image.new("RGB", a.size), on.crop((x, y, x + a.width, y + a.height)), a)
    on.paste(ImageChops.add(dark, Image.fromarray(frame[..., :3])), (x, y))


def dragons() -> None:
    from ultron.modes import MODES
    from ultron.orb_window import Film, Seals, overlay

    big, small = ImageFont.truetype("bahnschrift.ttf", 25), ImageFont.truetype("segoeui.ttf", 17)
    film, size = Film(), 230

    def strip(cells, path: Path) -> None:
        w = night(size * len(cells) + 20, size + 84)
        d = ImageDraw.Draw(w)
        for i, (layers, title, text, colour) in enumerate(cells):
            for layer in layers:
                paste(w, layer, 10 + i * size, 8)
            d.text((10 + (i + 0.5) * size, size + 22), title, colour, big, "mm")
            d.text((10 + (i + 0.5) * size, size + 50), text, "#d9c6dd", small, "mm")
        w.save(path, optimize=True)
        print(path.name, w.size, path.stat().st_size // 1024, "KB")

    seals = Seals()
    for tick in range(30):
        ring = seals.draw(size, min(tick, 21) / 40, tick)
    look = [("birth", 20, "Starting", "seven seals ignite"), ("idle", 8, "Waiting", "say its name"), ("hearing", 12, "Listening", "follows your voice"),
            ("thinking", 14, "Thinking", "burns black"), ("speaking", 10, "Speaking", "talk over it to stop"), ("holding", 6, "On hold", "“wait a sec”")]  # fmt: skip
    cells = [([film.frame(m, i, size)] + ([ring] if m == "birth" else []), a, b, "#f8e9e2") for m, i, a, b in look]
    cells.append(([film.frame("paused", 0, size), overlay(size, False, True, "")], "Muted", "every microphone off", "#f8e9e2"))
    strip(cells, OUT / "widget.png")
    cells = []
    for name, m in MODES.items():
        film.wear(m["accent"])
        cells.append(([film.frame("speaking", 10 + 3 * len(cells), size)], name.capitalize(), m["title"], m["accent"]))
    strip(cells, OUT / "modes.png")


def page() -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True, args=CHROME)
        g = b.new_page(viewport={"width": 1366, "height": 768}, device_scale_factor=1.25)
        g.route("**/v1/ultron/apps*", lambda r: r.fulfill(json=APPS))
        g.goto("http://127.0.0.1:8010/lostvayne", wait_until="load")
        time.sleep(6)
        g.screenshot(path=OUT / "main.png")
        with Image.open(OUT / "main.png") as im:
            im.convert("RGB").save(OUT / "main.webp", quality=88, method=6)
        (OUT / "main.png").unlink()
        print("main.webp", (OUT / "main.webp").stat().st_size // 1024, "KB")
        g.close()
        # the launch screen, with a start that always takes the same time
        g = b.new_page(viewport={"width": 1000, "height": 562})
        g.add_init_script("""window.__share = 0; window.__TAURI__ = { core: { invoke: async (c) => c === 'status'
          ? { text: __share < .3 ? 'Waking the AI models' : __share < .75 ? 'Starting its mind' : 'Opening the page', progress: __share, left: Math.ceil(30 * (1 - __share)), ready: false, error: '' }
          : null }, event: { listen: async () => () => 0 } };""")
        g.goto(serve(ROOT / "app/ui"), wait_until="load")
        time.sleep(4)
        frames = []
        for i in range(48):
            g.evaluate(f"__share = {min(1, i / 44)}")
            frames.append(Image.open(io.BytesIO(g.screenshot(type="jpeg", quality=92))).convert("RGB"))
        b.close()
    frames[0].save(OUT / "launch.webp", save_all=True, append_images=frames[1:], duration=130, loop=0, quality=62, method=4)
    frames[40].save(OUT / "launch-still.webp", quality=88, method=6)
    print("launch.webp", len(frames), "frames", (OUT / "launch.webp").stat().st_size // 1024, "KB")


def serve(folder: Path) -> str:
    import functools
    import http.server
    import threading

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{s.server_port}/index.html"


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    dragons()
    page()
