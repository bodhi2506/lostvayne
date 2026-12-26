"""Small JSON files that several parts of Lostvayne read and write at the same moment: settings, modes, learned words.

A plain write empties the file first. Whoever reads it then sees nothing, believes that there is nothing, and may save that.
Here a file is always whole, and a file that cannot be read is an error and never "empty".
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any


def patient(do: Callable[[], Any]) -> Any:
    """Windows refuses to swap a file while somebody reads it, and to read it during the swap. Both last a fraction of a millisecond."""
    for _ in range(60):
        try:
            return do()
        except PermissionError:
            time.sleep(0.016)
    return do()


def read_json(path: Path) -> dict[str, Any] | None:
    """None: there is no such file, or what is in it is no use. OSError: it is there and cannot be read now, so do not replace it."""
    try:
        d = json.loads(patient(lambda: path.read_text(encoding="utf-8")))
    except (FileNotFoundError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def write_text(path: Path, text: str) -> None:
    new = path.with_name(f"{path.stem}.{os.getpid()}-{threading.get_ident()}.new")
    try:
        new.write_text(text, encoding="utf-8", newline="\n")
        patient(lambda: new.replace(path))
    finally:
        new.unlink(missing_ok=True)


def write_json(path: Path, data: dict[str, Any]) -> None:
    write_text(path, json.dumps(data, indent=1, ensure_ascii=False))
