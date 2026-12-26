"""The tray icon: the dragon ring of the logo, which stays readable when tiny, in the colour of the mood."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

MOODS = {
    "idle": (255, 38, 32),
    "follow": (255, 72, 36),
    "hearing": (255, 50, 42),
    "thinking": (255, 136, 24),
    "speaking": (255, 34, 30),
    "paused": (144, 144, 150),
    "holding": (200, 104, 48),
    "starting": (214, 84, 76),
    "error": (210, 54, 238),
}


@lru_cache(32)
def icon(state: str, size: int) -> Any:
    from PIL import Image

    logo = Path(__file__).resolve().parent / "orb_frames" / "tray.png"
    mask = Image.open(logo).convert("L").resize((size, size), Image.LANCZOS)
    pic = Image.new("RGBA", (size, size), (*MOODS.get(state, MOODS["idle"]), 0))
    pic.putalpha(mask)
    return pic
