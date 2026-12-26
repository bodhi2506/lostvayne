"""Draws the figures of the sins that are still missing: python scripts/draw_figures.py [sin ...] [--again]

Uses a public app on Hugging Face (Qwen-Image, Apache-2.0) with your own free key, from env/huggingface.env ("Add Hugging Face Key.cmd").
Only the descriptions below are sent. The drawing is cut out and saved as assets/art/figures/<sin>.png; look at it before you use it.
They are our own characters, and they stay so: see assets/art/figures/README.md.
"""

from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path

import httpx
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
TO, KEY = ROOT / "assets/art/figures", ROOT / "env/huggingface.env"
USED_UP = "The free drawings of today are used up."
APP = "https://mcp-tools-qwen-image-fast.hf.space"
START = "Dark fantasy anime key visual of an original character for an action game, full body, standing upright, facing the viewer, the whole figure from hair to boots inside the picture with a margin on every side. "
END = (
    " Serious, dangerous, adult. Low-key dramatic lighting: deep black shadows, dark colours, bold black ink outlines, sharp graphic cel shadow shapes, thin intense {rim} rim light on hair and clothes, "
    "very high contrast, finely detailed costume, professional game splash art. The figure is a cut-out floating on a plain, perfectly flat, uniform bright {back} background that fills the whole picture: "
    "no floor, no ground, no cast shadow, no frame, no border, no scenery, no text, no logo."
)
# colour of the light, colour behind the figure, who it is
WHO: dict[str, tuple[str, str, str]] = {
    "sloth": (
        "ice blue",
        "green",
        "A tall, broad, quiet adult man with heavy sleepy eyelids. A dark brown bear pelt worn as hood and cloak, the bear's head resting on his hair, black-blue hair, short beard, pale blue eyes. A deep blue padded tunic with big round buttons and leather straps, bandaged forearms, fur-lined boots. Upright beside him floats a very long spear with a broad leaf-shaped blade glowing ice blue, small glowing leaves of light around the blade.",
    ),
    "lust": (
        "pink",
        "green",
        "A slender adult nobleman archer, perfectly calm and polite. Long straight black hair with deep pink ends, thin silver glasses, pink eyes, curled dark ram horns set in a silver circlet. A floor-length, high-collared black and wine-red court coat with silver embroidery, fully buttoned, black gloves, polished boots. In one hand he holds a tall bow made of pure glowing pink light upright at his side.",
    ),
    "gluttony": (
        "violet",
        "green",
        "A tall adult woman, a scholar sorceress, amused and all-knowing. Chin-length silver-violet hair, violet eyes, a small red mark on the side of her neck. A long heavy violet cloak with a wide dark fur collar held by two curved ivory tusks, over a closed dark scholar's robe with silver star charts, a book satchel, boots. Above her raised open palm floats a glowing violet orb full of stars with thin brass rings around it, a few loose book pages in the air.",
    ),
    "pride": (
        "golden",
        "blue",
        "A huge, powerful adult king in his forties, sun-bronzed, utterly sure of himself, chin raised. A swept-back white-gold mane of hair and a full short beard, golden eyes. A long white coat with a thick mane of white fur at the collar and gold trim, worn over black and gold plate armour with a lion's head on the breastplate. One hand rests on an enormous ornate single-bladed golden axe that stands upright beside him, a small sun burning inside its blade.",
    ),
}  # fmt: skip


def draw(sin: str, seed: int) -> Image.Image:
    rim, back, who = WHO[sin]
    key = re.search(r"^HF_TOKEN=(\S+)", KEY.read_text(encoding="utf-8"), re.M) if KEY.is_file() else None
    if not key:
        raise SystemExit('There is no key yet: double-click "Add Hugging Face Key.cmd" first.')
    ask = {"data": [START + who + END.format(rim=rim, back=back), seed, False, "2:3", 1.0, 8]}
    with httpx.Client(timeout=120, follow_redirects=True, headers={"Authorization": f"Bearer {key[1]}"}) as c:
        r = c.post(f"{APP}/gradio_api/call/generate_image", json=ask)
        r.raise_for_status()
        kind, out = "", ""
        with c.stream("GET", f"{APP}/gradio_api/call/generate_image/{r.json()['event_id']}") as s:
            for line in s.iter_lines():
                if line.startswith("event:"):
                    kind = line[6:].strip()
                elif line.startswith("data:") and kind in ("complete", "error"):
                    out = line[5:].strip()
                    break
        if kind != "complete":
            raise SystemExit(f"{sin}: Hugging Face said no. {USED_UP if 'quota' in out.lower() or out == 'null' else out[:200]}")
        found = re.search(r'"url": ?"(https://[^"]+)"', out)
        if not found or not found[1].startswith(APP):
            raise SystemExit(f"{sin}: no picture came back.")
        return Image.open(io.BytesIO(c.get(found[1]).content)).convert("RGB")


def cut(im: Image.Image, back: str) -> Image.Image:
    """The figure on nothing, twice as large. What is left of a floor or a frame goes as well, when it does not touch the figure."""
    from scipy import ndimage

    a = np.asarray(im).astype(np.float32) / 255
    n = 1 if back == "green" else 2
    rest = np.max(np.delete(a, n, -1), -1)
    k = (a[..., n] - rest) / np.maximum(a[..., n], 0.06)
    solid = 1 - np.clip((k - 0.10) / 0.34, 0, 1)
    solid = solid * solid * (3 - 2 * solid)
    lab, count = ndimage.label(solid > 0.3)
    size = ndimage.sum(solid > 0.3, lab, range(1, count + 1))
    big = np.isin(lab, [i + 1 for i in range(count) if size[i] > 400])
    solid = np.where(ndimage.binary_dilation(big, iterations=2), solid, 0)
    a[..., n] = np.minimum(a[..., n], rest)
    out = Image.fromarray((np.dstack([a, solid]) * 255 + 0.5).astype(np.uint8), "RGBA")
    out = out.crop(out.getchannel("A").point(lambda v: 255 * (v > 40)).getbbox())
    return out.resize((out.width * 2, out.height * 2), Image.LANCZOS).filter(ImageFilter.UnsharpMask(2.2, 70, 2))


def main() -> None:
    again, asked = "--again" in sys.argv, [a for a in sys.argv[1:] if a in WHO]
    seed = next((int(a) for a in sys.argv[1:] if a.isdigit()), 11)
    for sin in asked or WHO:
        target = TO / f"{sin}.png"
        if target.exists() and not again:
            print(sin, "is there already (--again draws it anew)")
            continue
        im = draw(sin, seed)
        cut(im, WHO[sin][1]).save(target, optimize=True)
        print(sin, "drawn:", json.dumps(Image.open(target).size))


if __name__ == "__main__":
    main()
