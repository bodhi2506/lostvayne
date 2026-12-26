"""Paint the world behind Lostvayne: python scripts/paint_scene.py

paint_scene.js draws the sky, the ruins and the ground with code in a hidden Chrome;
this saves them as layers for the page (frontend/public/scene) and for the launch page of the app (app/ui/scene).
"""

import base64
import io
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PLACES = (ROOT / "frontend/public/scene", ROOT / "app/ui/scene")


def main() -> None:
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        for name in sys.argv[1:] or ("sky", "ruins", "ground", "brush"):
            page = b.new_page()  # a new one each time: the big canvases are gone with the old one
            page.add_script_tag(path=str(Path(__file__).with_suffix(".js")))
            url = page.evaluate("(k) => (k === 'brush' ? paint.brush() : paint[k](1920, 1080)).toDataURL('image/png')", name)
            im = Image.open(io.BytesIO(base64.b64decode(url.split(",")[1])))
            im = im.convert("RGB" if name == "sky" else "RGBA")
            for place in PLACES:
                place.mkdir(parents=True, exist_ok=True)
                im.save(place / f"{name}.webp", quality=82, method=6)
            page.close()
            print(name, im.size, (PLACES[0] / f"{name}.webp").stat().st_size // 1024, "KB")
        b.close()


if __name__ == "__main__":
    main()
