"""Seven modes, one for each sin: a colour and a way of answering. The user can change every one of them, and make an eighth.

Said ("Pride mode"), clicked (the seals on the page, the menu of the floating dragon) or set in the settings.
A mode changes only how Lostvayne looks and talks. What needs a yes is decided elsewhere and is the same in all of them.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from collections.abc import Callable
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
OWN = "own"  # the eighth: made by the user, who also gives it a name ("label") and a seal
_OWN_DEFAULT = {"beast": "dragon", "accent": "#38e1ff", "length": "normal", "manner": "Be natural and helpful, the way a good friend is."}
_CHANGEABLE = {"accent", "length", "manner"}
_TAKEN = {"assault", "normal", "claude", "pilot", "hermes", "dark", "light", "mute", "quiet", "stop", "wait", "the", "my", "own", "my own", "which", "what", "bear"}
_lock = threading.Lock()

_SINS = "|".join(MODES)
_BEASTS = {m["beast"]: k for k, m in MODES.items()} | {"bear": "sloth"}
_BEFORE = r"^\W*(?:(?:okay|ok|please|now|hey)\W+)*(?:(?:switch|change|go|turn)(?: over)? (?:in)?to |use |activate |enter |start |set (?:the )?mode to |i want )?(?:the )?"
_AFTER = r" mode(?:\W+(?:on|please|now))*\W*$"
_ASK = re.compile(rf"{_BEFORE}(?:sin of )?({_SINS}|{'|'.join(_BEASTS)}|assault|normal)(?: sin)?{_AFTER}", re.I)
_WHICH = re.compile(r"^\W*(?:which|what)(?: sin)? modes?(?: are you in| is (?:on|active|this)| do you have| are there| can you do| are available)?\W*$", re.I)


def _file() -> Path:
    return get_config_dir() / "modes.json"


def _patient(do: Callable[[], Any]) -> Any:
    """Windows refuses to swap a file while another part of Lostvayne reads it, and to read it during the swap."""
    for _ in range(60):  # a read lasts a fraction of a millisecond; one second is far more than enough
        try:
            return do()
        except PermissionError:
            time.sleep(0.016)
    return do()


def _load() -> dict[str, Any]:
    """Raises when the file is there but cannot be read, so that a change never replaces what it has not seen."""
    try:
        d = json.loads(_patient(lambda: _file().read_text(encoding="utf-8")))
    except (FileNotFoundError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _read() -> dict[str, Any]:
    try:
        return _load()
    except OSError:
        return {}


def _write(d: dict[str, Any]) -> None:
    new = _file().with_name(f"modes.{os.getpid()}.new")
    new.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    _patient(lambda: new.replace(_file()))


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


def _label(text: Any) -> str:
    """A name that can be said, and that means nothing else yet."""
    name = " ".join(re.sub(r"[^\w ]|_", " ", str(text or "")).split())
    name = " ".join(re.sub(r"(?i) mode$", "", name).split()[:3])[:18].strip()
    if len(name) < 2:
        raise ValueError("Give your mode a name of two letters or more.")
    if name.lower() in _TAKEN or name.lower() in MODES or name.lower() in _BEASTS:
        raise ValueError(f"“{name}” already means something else. Please choose another name.")
    return name


def _own(d: dict[str, Any]) -> dict[str, Any] | None:
    own = d.get("own")
    try:
        label = _label(own["label"])
    except (KeyError, TypeError, ValueError):
        return None
    m = {**_OWN_DEFAULT, **_clean(own)}
    if own.get("beast") in _BEASTS:
        m["beast"] = next(v["beast"] for k, v in MODES.items() if k == _BEASTS[own["beast"]])
    return {"name": OWN, "label": label, "title": "Your own mode", "about": "Made by you", **m, "changed": False}


def label(m: dict[str, Any]) -> str:
    return m.get("label") or m["name"].capitalize()


def everything() -> list[dict[str, Any]]:
    d = _read()
    changes, out = d.get("changes") or {}, []
    for name, m in MODES.items():
        own = _clean(changes.get(name) or {})
        out.append({"name": name, **m, **own, "changed": any(own[k] != m[k] for k in own)})
    return out + [m for m in [_own(d)] if m]


def current() -> dict[str, Any]:
    name = _read().get("current")
    return next((m for m in everything() if m["name"] == name), everything()[0])


def choose(name: str) -> dict[str, Any]:
    if name not in {m["name"] for m in everything()}:
        raise ValueError("There is no such mode.")
    with _lock:
        _write({**_load(), "current": name})
    return current()


def change(name: str, fields: dict[str, Any] | None) -> None:
    """New colour, length or manner for a mode; None gives it back its own. The user's own mode is made and removed here."""
    if name == OWN:
        with _lock:
            d = _load()
            if fields is None:
                d.pop("own", None)
                _write(d)
                return
            made = {**(d.get("own") or {}), **_clean(fields), **{k: v for k, v in fields.items() if k == "beast" and v in _BEASTS}}
            made["label"] = _label(fields.get("label", made.get("label")))
            _write({**d, "own": made})
        return
    if name not in MODES:
        raise ValueError("There is no such mode.")
    with _lock:
        d = _load()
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
        f" Your manner now ({label(m)}, only a way of talking): {m['manner']} {LENGTHS[m['length']]} "
        "This never changes facts, your rules, or what needs the user's yes, and you do not talk about it."
    )


def handle(said: str) -> str | None:
    """The answer to "Pride mode" and "Which mode are you in?", or None when it is about something else."""
    if _WHICH.match(said):
        m = current()
        rest = ", ".join(label(k) if k["name"] == OWN else k["name"] for k in everything() if k["name"] != m["name"])
        return f"{label(m)}: {m['title']}. {m['about']}. You can also say {rest}, and then mode."
    own = _own(_read())
    if own and re.match(rf"{_BEFORE}(?:{re.escape(own['label'])}|my(?: own)?|own){_AFTER}", said, re.I):
        choose(OWN)
        return f"{own['label']} mode, sir."
    ask = _ASK.match(said)
    if not ask:
        return None
    word = ask[1].lower()
    m = choose({"assault": FIRST, "normal": FIRST}.get(word) or _BEASTS.get(word, word))
    return f"{m['name'].capitalize()} mode. {m['about']}, sir."
