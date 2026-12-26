"""Seven modes, one for each sin: a colour and a way of answering. The user can change every one of them.

Said ("Pride mode"), clicked (the seals on the page, the menu of the floating dragon) or set in the settings.
A mode changes only how Lostvayne looks and talks. What needs a yes is decided elsewhere and is the same in all of them.
"""

from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from typing import Any

from ultron.core.paths import get_config_dir

FIRST = "wrath"
LENGTHS = {
    "short": "Answer in one or two short sentences.",
    "normal": "Answer in two to four sentences.",
    "detailed": "Answer fully, in up to ten sentences, with the reasons and an example.",
}
MANNER_MAX = 300
MODES: dict[str, dict[str, str]] = {
    "wrath": {"beast": "dragon", "title": "Assault Mode", "accent": "#ff2a1f", "length": "short", "about": "Direct and fast",
              "manner": "Be direct and decisive, like a captain in the field. No small talk, no hedging."},
    "envy": {"beast": "serpent", "title": "The Rival", "accent": "#2fe39a", "length": "normal", "about": "Compares and picks the best",
             "manner": "When there is a choice, compare the two or three best options and say which one wins and why."},
    "greed": {"beast": "fox", "title": "The Collector", "accent": "#ff8a1f", "length": "normal", "about": "Brings back more: names, numbers, sources",
              "manner": "Collect as much of value as fits: concrete names, numbers and where they come from. Leave nothing useful out."},
    "sloth": {"beast": "grizzly", "title": "The Quiet One", "accent": "#4aa8ff", "length": "short", "about": "As few words as possible, calm lights",
              "manner": "Say as little as possible, calmly. Often a few words are enough. Never offer extras."},
    "lust": {"beast": "goat", "title": "The Charmer", "accent": "#ff4fa3", "length": "normal", "about": "Warm and friendly",
             "manner": "Be warm, friendly and encouraging, with a little light humour. Always stay decent."},
    "gluttony": {"beast": "boar", "title": "The Scholar", "accent": "#a45cff", "length": "detailed", "about": "Explains everything properly",
                 "manner": "Explain things thoroughly and in order, like a patient teacher: what it is, why it is so, and an example."},
    "pride": {"beast": "lion", "title": "The Perfectionist", "accent": "#ffd25e", "length": "normal", "about": "Polished words, for letters and texts",
              "manner": "Use polished, precise and formal language. When you write a text for the user, make it excellent and mention one thing that could still be better."},
}  # fmt: skip
_CHANGEABLE = {"accent", "length", "manner"}
_lock = threading.Lock()

_SINS = "|".join(MODES)
_BEASTS = {m["beast"]: k for k, m in MODES.items()} | {"bear": "sloth"}
_ASK = re.compile(
    rf"^\W*(?:(?:okay|ok|please|now|hey)\W+)*(?:(?:switch|change|go|turn)(?: over)? (?:in)?to |use |activate |enter |start |set (?:the )?mode to |i want )?(?:the )?(?:sin of )?"
    rf"({_SINS}|{'|'.join(_BEASTS)}|assault|normal)(?: sin)? mode(?:\W+(?:on|please|now))*\W*$",
    re.I,
)
_WHICH = re.compile(r"^\W*(?:which|what)(?: sin)? modes?(?: are you in| is (?:on|active|this)| do you have| are there| can you do| are available)?\W*$", re.I)


def _file() -> Path:
    return get_config_dir() / "modes.json"


def _read() -> dict[str, Any]:
    try:
        d = json.loads(_file().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(d: dict[str, Any]) -> None:
    new = _file().with_suffix(".new")
    new.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    new.replace(_file())


def _clean(change: dict[str, Any]) -> dict[str, str]:
    """Only what may be changed, and only in a form that makes sense."""
    out: dict[str, str] = {}
    if re.fullmatch(r"#[0-9a-fA-F]{6}", str(change.get("accent", ""))):
        out["accent"] = str(change["accent"]).lower()
    if change.get("length") in LENGTHS:
        out["length"] = change["length"]
    if isinstance(change.get("manner"), str) and change["manner"].strip():
        out["manner"] = " ".join(change["manner"].split())[:MANNER_MAX]
    return out


def everything() -> list[dict[str, Any]]:
    changes = _read().get("changes") or {}
    out = []
    for name, m in MODES.items():
        own = _clean(changes.get(name) or {})
        out.append({"name": name, **m, **own, "changed": any(own[k] != m[k] for k in own)})
    return out


def current() -> dict[str, Any]:
    name = _read().get("current")
    return next((m for m in everything() if m["name"] == name), everything()[0])


def choose(name: str) -> dict[str, Any]:
    if name not in MODES:
        raise ValueError("There is no such mode.")
    with _lock:
        _write({**_read(), "current": name})
    return current()


def change(name: str, fields: dict[str, Any] | None) -> None:
    """New colour, length or manner for a mode; None gives it back its own."""
    if name not in MODES:
        raise ValueError("There is no such mode.")
    with _lock:
        d = _read()
        changes = dict(d.get("changes") or {})
        if fields is None:
            changes.pop(name, None)
        else:
            changes[name] = {**_clean(changes.get(name) or {}), **_clean({k: v for k, v in fields.items() if k in _CHANGEABLE})}
        _write({**d, "changes": changes})


def prompt() -> str:
    """What the model is told about the mode."""
    m = current()
    return (
        f" Your manner now ({m['name']}, only a way of talking): {m['manner']} {LENGTHS[m['length']]} "
        "This never changes facts, your rules, or what needs the user's yes, and you do not talk about it."
    )


def handle(said: str) -> str | None:
    """The answer to "Pride mode" and "Which mode are you in?", or None when it is about something else."""
    if _WHICH.match(said):
        m = current()
        rest = ", ".join(k for k in MODES if k != m["name"])
        return f"{m['name'].capitalize()}: {m['title']}. {m['about']}. You can also say {rest}, and then mode."
    ask = _ASK.match(said)
    if not ask:
        return None
    word = ask[1].lower()
    m = choose({"assault": FIRST, "normal": FIRST}.get(word) or _BEASTS.get(word, word))
    return f"{m['name'].capitalize()} mode. {m['about']}, sir."
