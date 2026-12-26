"""Learns how this user speaks, from their own spoken corrections.

"No, I said open Jarvis"       -> compares with what was heard, remembers the difference,
                                  and carries out the corrected sentence.
"When I say X, I mean Y"       -> remembers X -> Y.
"Forget that correction"       -> drops the newest one.

Stored only on this PC (speech.json). The right-hand words also become hints for
the speech recognizer, so each correction makes the next sentence easier to hear.
"""

from __future__ import annotations

import difflib
import os
import re
import time
from pathlib import Path

from ultron.core.paths import get_config_dir
from ultron.safe_file import read_json, write_json

MAX = 300
_I_SAID = re.compile(
    r"^\W*(?:no|nope|wrong|not that)?\W*(?:(?:actually|but)\W+)?i (?:said|meant)\W+(?P<right>.+?)\W*$",
    re.I,
)
_MEANS = re.compile(
    r"^\W*(?:when|if|whenever) i say\W+(?P<heard>.+?)\W+(?:i|it) means?\W+(?P<right>.+?)\W*$",
    re.I,
)
_FORGET = re.compile(r"^\W*(?:forget|undo|remove) (?:that|the last) correction\W*$", re.I)
# Mishearings of Ultron's own words, seen while testing the recognizers.
_CLAUDE_HEARD = r"(?:quad|quod|clod|clot|plot|clock|clawed|claud|claude|cloud|clout|blood)"
_BUILT_IN = [
    (re.compile(r"\b(?:lost|loss|lust|last) ?(?:vayne|vein|vain|vane|vayn|wayne|bane)\b", re.I), "Lostvayne"),
    # the name alone, however it was heard: "He loves him", "Hey Lords Finn!"
    (
        re.compile(
            r"^\W*(?:hey|he|hi|hello|okay|ok)?\W*(?:lords?|lost|last|loss|lust|loves?) ?"
            r"(?:finn?|vin|vein|win|wing|when|him|thing|vain|rain|bean|wayne)\b(?=\W*$|,)",
            re.I,
        ),
        "Lostvayne",
    ),
    (re.compile(rf"\b{_CLAUDE_HEARD} ?(?:mode|mold|mould|mod|mowed)\b", re.I), "Claude mode"),
    (re.compile(rf"\b{_CLAUDE_HEARD} ?(?:code|cote|coat|court|cod|chord|gold) mode\b", re.I), "Claude mode"),
    (
        re.compile(rf"\b(launch|open|start|go to|go into|switch to|enter|use) {_CLAUDE_HEARD} ?(?:code|cote|coat|court|cod)\b", re.I),
        r"\1 Claude Code",
    ),
    # "force exit Claude mode" once came out as "four C exit bar mode"
    (re.compile(r"^\W*(?:\w+\W+){0,3}(?:exit|leave|quit)\b(?:\W+\w+){0,2}\W+(?:mode|mod|mold)\W*$", re.I), "exit Claude mode"),
    (re.compile(r"\b(?:zarvis|jarvus)\b", re.I), "Jarvis"),
]
# Answers that grant permission must always come from the user's real words.
_NEVER = re.compile(
    r"^(?:yes|yeah|yep|ok|okay|sure|send|confirm|allow|approve|approved|go ahead|do it)$", re.I
)


_DANGLING = re.compile(
    r"\b(?:which|that|and|or|but|to|for|the|a|an|of|with|like|from|in|on|at|by|about|because|so|if|when|where|"
    r"my|your|some|into|related|want|need|is|are|can|please|just)\W*$",
    re.I,
)


def unfinished(text: str) -> bool:
    """The speaker paused in the middle: more is coming."""
    return len(text.split()) >= 3 and not text.rstrip().endswith("?") and bool(_DANGLING.search(text))


def call_me(text: str) -> str:
    """Say the user's name (ULTRON_CALL_ME in cloud-keys.env) wherever Ultron would say "sir"."""
    name = os.environ.get("ULTRON_CALL_ME", "").strip()
    return re.sub(r"\bsir\b", lambda _: name, text, flags=re.I) if name else text


def _words(s: str) -> list[str]:
    return re.findall(r"[^\W_]+(?:'[^\W_]+)?", s)


def _norm(s: str) -> str:
    return " ".join(_words(s)).lower()


class Learner:
    def __init__(self, path: Path | None = None):
        self.path = path or get_config_dir() / "speech.json"
        self.last = ""  # the previous sentence, as the recognizer heard it
        self.last_at = 0.0
        self.fixes: dict[str, str] = {}
        self.words: list[str] = []  # names and terms this user says often
        self._seen = -1.0
        self._sync()

    def _sync(self) -> None:
        """Pick up corrections taught through the other ear (HUD or desktop orb)."""
        try:
            at = self.path.stat().st_mtime
        except OSError:
            at = 0.0
        if at == self._seen:
            return
        try:
            d = read_json(self.path)
        except OSError:
            return  # not now; what is known stays, and the next sentence looks again
        self._seen = at
        if d is None:
            if not at:  # the file was removed: start again
                self.fixes, self.words = {}, []
            return
        try:
            self.fixes, self.words = {str(k): str(v) for k, v in d.get("fixes", {}).items()}, [str(w) for w in d.get("words", [])]
        except (TypeError, AttributeError):
            pass  # somebody changed it by hand: keep what is known

    def _save(self) -> None:
        write_json(self.path, {"fixes": self.fixes, "words": self.words})
        self._seen = self.path.stat().st_mtime

    def _add(self, heard: str, right: str) -> bool:
        heard, right = _norm(heard), " ".join(_words(right))
        if not heard or not right or heard == right.lower() or _NEVER.match(right):
            return False
        self.fixes.pop(heard, None)
        self.fixes[heard] = right  # newest last
        while len(self.fixes) > MAX:
            self.fixes.pop(next(iter(self.fixes)))
        return True

    def learn(self, heard: str, right: str) -> int:
        """Remember what differs between the two sentences. Returns how many fixes were added."""
        h, r = _words(heard), _words(right)
        match = difflib.SequenceMatcher(None, [w.lower() for w in h], [w.lower() for w in r])
        added = 0
        if match.ratio() >= 0.5:
            for op, a, b, c, d in match.get_opcodes():
                # Short everyday words ("a", "the") are too common to replace everywhere.
                if op == "replace" and len("".join(h[a:b])) >= 4:
                    added += self._add(" ".join(h[a:b]), " ".join(r[c:d]))
        if not added:  # nothing distinctive: remember the sentence as a whole
            added = int(len("".join(h)) >= 4 and self._add(heard, right))
        if added:
            self._save()
        return added

    def vocabulary(self) -> list[str]:
        """What the speech model should expect to hear from this user."""
        self._sync()
        return list(dict.fromkeys([*self.fixes.values(), *self.words]))  # the most important last: a long list is cut in front

    def fix(self, text: str) -> str:
        """Apply every learned fix once (longest first, whole words only)."""
        for pat, right in _BUILT_IN:
            text = pat.sub(right, text)
        if not self.fixes:
            return text
        keys = sorted(self.fixes, key=len, reverse=True)
        pat = r"(?<!\w)(?:" + "|".join(
            r"[\W_]+".join(re.escape(w) for w in k.split()) for k in keys
        ) + r")(?!\w)"  # fmt: skip
        return re.sub(pat, lambda m: self.fixes.get(_norm(m.group(0)), m.group(0)), text, flags=re.I)

    def hints(self, base: str) -> str:
        """Recognizer prompt: the fixed words plus the newest ones this user taught."""
        extra = [v for v in reversed(self.fixes.values()) if len(v) <= 40][:15]
        return base.rstrip(".") + "".join(f", {v}" for v in dict.fromkeys(extra)) + "."

    def process(self, text: str) -> tuple[str, str]:
        """(sentence to act on, something to say). Either may be empty."""
        self._sync()
        if _FORGET.match(text):
            if not self.fixes:
                return "", "There is no correction to forget."
            heard, right = self.fixes.popitem()
            self._save()
            return "", f"Forgotten. I no longer change {heard} to {right}."
        if m := _MEANS.match(text):
            if self._add(m["heard"], m["right"]):
                self._save()
                return "", f"Learned. When I hear {m['heard']}, I'll take it as {m['right']}."
            return "", "I can't learn that one, sir."
        if (m := _I_SAID.match(text)) and self.last and time.time() - self.last_at < 120:
            right = self.fix(m["right"])
            learned = self.learn(self.last, right)
            self.last = ""
            return right, "Got it, I'll remember that." if learned else ""
        self.last, self.last_at = text, time.time()
        return self.fix(text), ""
