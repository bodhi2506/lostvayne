"""Your own pictures: a figure and a mark for each mode, chosen by you and only for you.

They stay in the data folder of this PC (~/.openultron/pictures). They are never part of the project folder, are not sent
anywhere, and only this PC's own page can ask for them. Whatever comes in is opened with limits and written anew, so nothing
but the picture itself is kept: no notes of the camera, no place, no hidden parts of the file.
"""

from __future__ import annotations

import io
import re
import threading
from pathlib import Path
from typing import Any

from ultron import modes
from ultron.core.paths import get_config_dir

KINDS = ("figure", "mark")
PARTS = ("figure", "eyes", "bust", "blade", "mark")
MOST_BYTES = 20_000_000
MOST_DOTS = 40_000_000
TALL, MARK = 1240, 512
# What the ink panels show of a standing figure: how far below its eyes, width, both as shares of its height; and the size of the panel
CUTS = {"eyes": (0.0, 0.13, (760, 170)), "bust": (0.060, 0.30, (500, 450)), "blade": (0.440, 0.42, (360, 420))}
_LOCK = threading.Lock()


def folder() -> Path:
    home = (get_config_dir() / "pictures").resolve()
    if Path(__file__).resolve().parents[3] in home.parents:
        raise ValueError("The data folder is inside the project folder, where pictures could be published. Nothing was saved.")
    return home


def _path(mode: str, part: str) -> Path:
    if part not in PARTS or not re.fullmatch(r"[a-z]{2,12}", mode) or mode not in {m["name"] for m in modes.everything()}:
        raise KeyError(part)
    return folder() / f"{mode}-{part}.webp"


def listed() -> dict[str, dict[str, Any]]:
    """For the page: which modes have a picture, how wide it is for its height, and a number that changes with it."""
    from PIL import Image

    out: dict[str, dict[str, Any]] = {}
    try:
        found = sorted(folder().glob("*.webp"))
    except ValueError:
        return out
    for f in found:
        mode, _, part = f.stem.partition("-")
        if part in KINDS:
            try:
                with Image.open(f) as im:
                    out.setdefault(mode, {})[part] = {"aspect": round(im.width / im.height, 4), "v": f.stat().st_mtime_ns // 1_000_000}
            except (OSError, ValueError):
                continue
    return out


def read(mode: str, part: str) -> bytes:
    return _path(mode, part).read_bytes()


def remove(mode: str, kind: str) -> None:
    if kind not in KINDS:
        raise KeyError(kind)
    with _LOCK:
        for part in ("figure", *CUTS) if kind == "figure" else ("mark",):
            _path(mode, part).unlink(missing_ok=True)


def forget(mode: str) -> None:
    """The mode is being removed. Nothing to say if it never had a picture."""
    try:
        for kind in KINDS:
            remove(mode, kind)
    except (KeyError, ValueError, OSError):
        pass


def _opened(data: bytes) -> Any:
    from PIL import Image, ImageOps

    if len(data) > MOST_BYTES:
        raise ValueError("That picture is larger than 20 MB. Please take a smaller one.")
    try:
        im = Image.open(io.BytesIO(data), formats=("PNG", "JPEG", "WEBP"))
        if im.width * im.height > MOST_DOTS:
            raise ValueError("That picture has too many dots. Please take a smaller one.")
        im = ImageOps.exif_transpose(im).convert("RGBA")
    except ValueError:
        raise
    except Exception as exc:  # whatever Pillow finds wrong with it
        raise ValueError("I can't read that file as a picture. PNG, JPG and WebP work.") from exc
    if min(im.size) < 64:
        raise ValueError("That picture is too small. It needs at least 64 dots on each side.")
    im.thumbnail((2000, 1600), Image.LANCZOS)
    return im


def _pockets(room: Any, all_: int) -> None:
    """Background can also be shut in, between an arm and the body. Such a pocket is larger than an eye and smaller than a shirt."""
    import numpy as np
    from PIL import ImageDraw

    for _ in range(80):
        at = room.tobytes().find(b"\xff")
        if at < 0:
            return
        spot = (at % room.width, at // room.width)
        ImageDraw.floodfill(room, spot, 64)
        area = int((np.asarray(room) == 64).sum())
        ImageDraw.floodfill(room, spot, 128 if all_ * 0.0012 < area < all_ * 0.03 else 0)


def cut_out(im: Any) -> Any:
    """Frees the figure from its background: as it is when it is already transparent, by colour when the background is plain,
    and with soft edges when there is a whole scene behind it."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    a = np.asarray(im).astype(np.float32)
    if (a[..., 3] < 16).mean() > 0.02:
        return im
    rgb = a[..., :3]
    edge = np.concatenate([rgb[:3].reshape(-1, 3), rgb[: im.height * 2 // 3, :3].reshape(-1, 3), rgb[: im.height * 2 // 3, -3:].reshape(-1, 3)])
    ground = np.median(edge, 0)
    if (np.abs(edge - ground).max(1) < 26).mean() > 0.62:
        far = np.abs(rgb - ground).max(-1)
        # Only what is joined to the edge is background: the white of an eye stays. Looked at small, that takes no time.
        k = max(1, max(im.size) // 380)
        small = Image.fromarray(((far < 30) * 255).astype(np.uint8)).resize((im.width // k, im.height // k), Image.BILINEAR).point(lambda v: 255 if v > 150 else 0)
        room = Image.new("L", (small.width + 2, small.height + 2), 255)
        room.paste(small, (1, 1))
        ImageDraw.floodfill(room, (0, 0), 128)
        _pockets(room, small.width * small.height)
        outside = room.crop((1, 1, small.width + 1, small.height + 1)).point(lambda v: 255 if v == 128 else 0).filter(ImageFilter.MaxFilter(5)).resize(im.size, Image.BILINEAR)
        soft = np.clip((far - 14) / 34, 0, 1)
        alpha = np.where(np.asarray(outside) > 90, soft, 1)
        a[..., :3] = np.where((alpha > 0.02)[..., None], np.clip((rgb - ground * (1 - alpha[..., None])) / np.maximum(alpha[..., None], 0.02), 0, 255), 0)
        a[..., 3] = alpha * 255
        if 0.02 < (alpha > 0.5).mean() < 0.97:
            return Image.fromarray(a.astype(np.uint8), "RGBA")
        a = np.asarray(im).astype(np.float32)
    y, x = np.mgrid[: im.height, : im.width]
    near = np.minimum(np.minimum(x, im.width - 1 - x) / (im.width * 0.16), np.minimum(y / (im.height * 0.10), (im.height - 1 - y) / (im.height * 0.16)))
    a[..., 3] = np.clip(near, 0, 1) ** 1.4 * 255
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def _trimmed(im: Any) -> Any:
    box = im.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    if not box or min(box[2] - box[0], box[3] - box[1]) < 32:
        raise ValueError("I found nothing in that picture that stands out from its background.")
    return im.crop(box)


def _save(im: Any, path: Path, quality: int) -> None:
    new = path.with_suffix(".new")
    im.save(new, "WEBP", quality=quality, method=4)
    new.replace(path)


def _eyes(im: Any) -> tuple[float, float]:
    """Where the eyes most likely are: a little below the first row in which a piece as wide as a skull stands in one block. A raised
    weapon is thinner. Wings are not, and then the user shows it with a tap."""
    import numpy as np

    solid = np.asarray(im.getchannel("A")).astype(np.float32) / 255
    win = round(TALL * 0.055)
    if im.width <= win:
        return im.width / 2, TALL * 0.08
    block = np.array([np.convolve(row, np.ones(win), "same") for row in solid[: round(TALL * 0.2)]])
    rows = np.where(block.max(1) > win * 0.97)[0]
    if not len(rows):
        return im.width / 2, TALL * 0.08
    band = block[rows[0] : rows[0] + round(TALL * 0.05)].sum(0)
    return float(np.average(np.arange(im.width), weights=band >= band.max() * 0.97)), rows[0] + TALL * 0.058


def _panels(mode: str, im: Any, x: float, y: float) -> None:
    from ultron.ink import ink

    for name, (below, wide, size) in CUTS.items():
        w, h = wide * TALL, wide * TALL * size[1] / size[0]
        left = (x if name != "blade" else im.width / 2) - w / 2
        top = max(0, y + below * TALL - h / 2)
        _save(ink(im.crop((round(left), round(top), round(left + w), round(top + h))), size), _path(mode, name), 76)


def eyes_at(mode: str, x: float, y: float) -> None:
    """The user tapped on the eyes, given as shares of width and height: the panels are cut again."""
    from PIL import Image

    if not (0 <= x <= 1 and 0 <= y <= 1):
        raise ValueError("That is outside the picture.")
    path = _path(mode, "figure")
    with _LOCK:
        with Image.open(path) as f:
            im = f.convert("RGBA")
        _panels(mode, im, x * im.width, y * im.height)
        path.touch()  # a new number, so that the page asks again


def keep(mode: str, kind: str, data: bytes) -> None:
    """Takes a picture for *mode* and makes everything from it that the page shows."""
    from PIL import Image

    if kind not in KINDS:
        raise KeyError(kind)
    target = _path(mode, kind)
    im = _trimmed(cut_out(_opened(data)))
    with _LOCK:
        target.parent.mkdir(parents=True, exist_ok=True)
        if kind == "mark":
            side = round(max(im.size) * 1.04)
            square = Image.new("RGBA", (side, side))
            square.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
            _save(square.resize((MARK, MARK), Image.LANCZOS), target, 90)
            return
        if im.width > im.height * 1.6:
            raise ValueError("That picture is very wide. A standing figure works best.")
        im = im.resize((max(1, round(TALL * im.width / im.height)), TALL), Image.LANCZOS)
        _panels(mode, im, *_eyes(im))
        _save(im, target, 86)
