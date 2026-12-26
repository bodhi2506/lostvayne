"""Turns a coloured drawing into a panel of a manga. Used for our own figures and for pictures the user brings."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageFilter


def ink(im: Image.Image, size: tuple[int, int], lift: float = 0.55) -> Image.Image:
    """As if drawn with a pen: solid blacks, dots for the half tones, bare paper for the light, and lines where shapes meet.
    *lift*: how much dark parts are brightened to show what is in them. A black mask with burning eyes needs hardly any."""
    w, h = size
    im = im.resize((w * 2, h * 2), Image.LANCZOS)
    solid = np.asarray(im.getchannel("A")).astype(np.float32) / 255
    paper = Image.new("RGB", im.size, "white")
    paper.paste(im, (0, 0), im)
    grey = paper.convert("L")
    shade = np.asarray(grey).astype(np.float32) / 255
    wide = np.asarray(grey.filter(ImageFilter.GaussianBlur(w * 0.09))).astype(np.float32) / 255
    shade = np.clip(shade + (0.46 - wide) * lift, 0, 1)  # dark clothes keep their folds
    fine = np.asarray(grey.filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32) / 255
    soft = np.asarray(grey.filter(ImageFilter.GaussianBlur(4.5))).astype(np.float32) / 255
    line = np.clip((soft - fine) * 9 - 0.28, 0, 1)
    y, x = np.mgrid[: h * 2, : w * 2]
    step = 13.0
    u, v = (x + y) / step, (x - y) / step
    dots = (np.cos(np.pi * u) * np.cos(np.pi * v) + 1) / 2
    half = np.clip((shade - 0.20) / 0.34, 0, 1)  # 0: black, 1: paper
    tone = np.clip((half * 1.15 - (1 - dots) * 0.9) * 7 + 0.5, 0, 1)
    tone = np.where(shade > 0.56, 1, np.where(shade < 0.19, 0, tone))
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
