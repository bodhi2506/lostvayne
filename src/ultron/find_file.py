"""Find a file by voice: read-only, in one approved folder, and only on this PC.

One request at a time, with a number:  idle -> thinking -> clarifying, done or blocked.  Cancelling, a new
request or waiting too long changes the number, so a result that comes late belongs to nobody and is dropped.

What it never does: open, change or read a file, follow a link, look outside of the folder, show key files, write what
was said or found into a log, or ask a model. That is why nothing here logs and nothing here imports a network module.
"""

from __future__ import annotations

import difflib
import os
import re
import stat
import threading
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

ANSWER_S = 60.0  # how long a question waits
SEARCH_S = 8.0
MOST, DEPTH, SHOWN = 20_000, 6, 5
SURE, MAYBE, APART = 0.86, 0.7, 0.12

KINDS: dict[str, tuple[str, ...]] = {
    "pdf": (".pdf",),
    "document": (".docx", ".doc", ".odt", ".rtf", ".pdf", ".txt", ".md"),
    "word": (".docx", ".doc"),
    "spreadsheet": (".xlsx", ".xls", ".csv", ".ods"),
    "excel": (".xlsx", ".xls"),
    "presentation": (".pptx", ".ppt", ".odp"),
    "powerpoint": (".pptx", ".ppt"),
    "picture": (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".heic"),
    "photo": (".jpg", ".jpeg", ".png", ".heic"),
    "video": (".mp4", ".mkv", ".mov", ".avi", ".webm"),
    "text": (".txt", ".md"),
}
_KIND = r"pdf|word|excel|powerpoint|text|documents?|spreadsheets?|presentations?|pictures?|photos?|videos?"
_THING = rf"(?:(?P<kind>{_KIND})(?:\s+(?:file|document))?|files?)"
_NAMED = r"(?:called|named|with the name|by the name of|that is called)"
_ASKS = r"(?:please\s+)?(?:(?:can|could|would) you\s+(?:please\s+)?)?(?:find|search for|look for|locate|show me|where(?:'s| is| are))(?:\s+me)?\s+"
_ORDER = (
    re.compile(rf"^{_ASKS}(?:the|my|a|an|that)?\s*{_THING}\s+{_NAMED}\s*(?P<name>.*)$", re.I),
    re.compile(rf"^{_ASKS}(?:the|my|a|an|that)?\s*(?P<name>.+?)\s+{_THING}$", re.I),
    re.compile(rf"^{_ASKS}(?:the|my|a|an|that)?\s*{_THING}\s*(?:of|about|for|on)?\s*(?P<name>.*)$", re.I),
)
_ELSEWHERE = re.compile(r"\b(?:online|on the (?:internet|web)|on google|on github|on youtube|in (?:my )?(?:mail|email|inbox))\b", re.I)
_CANCEL = re.compile(r"^(?:cancel|stop|never ?mind|forget it|no,? (?:thanks|thank you)|none(?: of (?:them|these))?|no|nope|quit)$", re.I)
_YES = re.compile(r"^(?:yes|yeah|yep|yup|correct|right|exactly|that one|that's (?:it|the one)|haan)\b", re.I)
_EMPTY = {"it", "this", "that", "one", "thing", "something", "a", "the", "my", "um", "uh", "er", "called", "named", "file", "files"}
_KEYS = re.compile(
    r"(\.env$|\.pem$|\.key$|\.pfx$|\.p12$|\.kdbx$|id_rsa|id_ed25519|password|passwd|secret|credential|wallet|seed|recovery|cloud-keys|token)", re.I
)
_SKIP = {"_before-changes", "node_modules", "__pycache__"}
_ONES = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
_ORDINAL = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "last": -1, "1st": 1, "2nd": 2, "3rd": 3, "4th": 4, "5th": 5}


class Refused(ValueError):
    """The request is not one that may run. The text is shown to the user."""


@dataclass
class Answer:
    id: int = 0
    state: str = "idle"  # idle | thinking | clarifying | done | blocked
    heard: str = ""
    message: str = ""
    files: list[dict[str, str]] = field(default_factory=list)
    folder: str = ""
    wait: float = 0.0  # seconds left to answer


def folder() -> Path:
    return Path(os.environ.get("ULTRON_FIND_FOLDER") or os.environ.get("ULTRON_HERMES_FOLDER") or Path.home() / "Lostvayne-work")


# -- what was meant ---------------------------------------------------------------------------------------------------------


def order(said: str) -> dict[str, str] | None:
    """{"name", "kind"} when this sentence asks for a file, otherwise None. The name may be empty."""
    text = re.sub(r"\s+", " ", said).strip(" .,!?;")
    text = re.sub(r"^(?:hey |ok |okay )?(?:lost ?va(?:y|i)ne?|lost ?vein|jarvis)[ ,.!]*", "", text, flags=re.I)
    if _ELSEWHERE.search(text):
        return None
    for pattern in _ORDER:
        if m := pattern.match(text):
            kind = (m["kind"] or "").lower()
            name = re.sub(r"^(?:(?:the|my|a|an)\s+)|\s+(?:please|for me|on my (?:pc|computer|laptop)|in (?:the|my) (?:work )?folder)$", "", m["name"].strip(" .,\"'"), flags=re.I)
            return {"name": name, "kind": kind if kind in KINDS else kind.rstrip("s")}
    return None


def words(text: str) -> list[str]:
    """Budget_v2-final and "budget version two final" become comparable: lower case, no accents, numbers as digits."""
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    text = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)
    text = re.sub(r"(?<=[^\W\d_])(?=\d)|(?<=\d)(?=[^\W\d_])", " ", text).lower()
    out: list[str] = []
    number: int | None = None  # "twenty twenty six" -> 2026
    tens = False

    def flush() -> None:
        nonlocal number, tens
        if number is not None:
            out.append(str(number))
        number, tens = None, False

    for w in re.findall(r"[^\W_]+", text):
        if w in _TENS:
            if number is not None and 10 <= number <= 99:
                number = number * 100 + _TENS[w]
            else:
                flush()
                number = _TENS[w]
            tens = True
        elif w in _ONES:
            if tens and number is not None and 0 < _ONES[w] < 10:
                number, tens = number + _ONES[w], False
            elif number is not None and 10 <= number <= 99 and _ONES[w] >= 10:
                number, tens = number * 100 + _ONES[w], False
            else:
                flush()
                number = _ONES[w]
        elif w == "thousand" and number is not None:
            number, tens = number * 1000, True
            continue
        elif w == "and" and number is not None and number >= 1000:
            continue
        else:
            flush()
            out.append({"version": "v", "ver": "v"}.get(w, w))
    flush()
    return out


def score(asked: list[str], name: str) -> float:
    """0..1: how well the words fit a file name. Every asked word counts; extra words in the name cost a little."""
    have = words(name)
    if not asked or not have:
        return 0.0
    total = 0.0
    for a in asked:
        best = max(1.0 if a == h else 0.0 if a.isdigit() or h.isdigit() else 0.92 if len(a) > 3 and h.startswith(a) else difflib.SequenceMatcher(None, a, h).ratio() for h in have)
        total += best if best >= 0.6 else 0.0
    joined = difflib.SequenceMatcher(None, "".join(asked), "".join(have)).ratio()  # "week end" is "weekend"
    return max(total / len(asked), joined) - min(0.1, 0.03 * max(0, len(have) - len(asked)))


# -- the only action ----------------------------------------------------------------------------------------------------------


def _checked(args: dict[str, Any]) -> dict[str, str]:
    if set(args) != {"name", "kind"} or not all(isinstance(v, str) for v in args.values()):
        raise Refused("That request is not complete.")
    name, kind = args["name"].strip(), args["kind"]
    if re.search(r"[\\/:*?\"<>|\x00-\x1f]|\.\.", name) or re.search(r"\b(?:back ?slash|forward slash|dot dot)\b", name, re.I):
        raise Refused("I only look for names, not for places outside of the approved folder.")
    if len(name) > 80:
        raise Refused("That name is too long.")
    if kind and kind not in KINDS:
        raise Refused("I don't know that kind of file.")
    return {"name": name, "kind": kind}


def _is_link(p: Path) -> bool:
    """A symbolic link or a Windows junction (both are "reparse points")."""
    return p.is_symlink() or bool(getattr(p.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _names(root: Path, alive: Callable[[], bool]) -> list[Path]:
    """Every file below the folder, without following a link or a junction and without opening anything."""
    if not root.is_dir():
        raise Refused("The approved folder is not there.")
    if _is_link(root):
        raise Refused("The approved folder is a link to another place.")
    root = root.resolve()
    found: list[Path] = []
    todo, seen = [(root, 0)], 0
    until = time.monotonic() + SEARCH_S
    while todo:
        here, depth = todo.pop()
        try:
            entries = list(os.scandir(here))
        except OSError:
            continue
        for e in entries:
            seen += 1
            if seen > MOST or time.monotonic() > until or not alive():
                return found
            try:
                info = e.stat(follow_symlinks=False)
                hidden = getattr(info, "st_file_attributes", 0) & (stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM | stat.FILE_ATTRIBUTE_REPARSE_POINT)
                if e.is_symlink() or hidden or e.name.startswith((".", "~$")) or e.name in _SKIP or _KEYS.search(e.name):
                    continue
                if e.is_dir(follow_symlinks=False):
                    if depth < DEPTH:
                        todo.append((Path(e.path), depth + 1))
                elif e.is_file(follow_symlinks=False):
                    found.append(Path(e.path))
            except OSError:
                continue
    return found


def find_file(args: dict[str, str], alive: Callable[[], bool]) -> list[tuple[float, Path]]:
    asked, ends = words(args["name"]), KINDS.get(args["kind"], ())
    root = folder().resolve()
    hits = []
    for p in _names(folder(), alive):
        if ends and p.suffix.lower() not in ends:
            continue
        if not p.resolve().is_relative_to(root):  # a second lock on the same door
            continue
        s = max(score(asked, p.stem), score(asked, p.name))
        if s >= MAYBE:
            hits.append((s, p))
    return sorted(hits, key=lambda h: (-h[0], str(h[1]).lower()))


ACTIONS: dict[str, tuple[Callable[[dict[str, Any]], dict[str, str]], Callable[..., Any]]] = {"find_file": (_checked, find_file)}


def run(action: str, args: dict[str, Any], alive: Callable[[], bool] = lambda: True) -> Any:
    """The one way to do something: a known action with checked arguments. No second try."""
    if action not in ACTIONS:
        raise Refused("I can only look for files here.")
    check, do = ACTIONS[action]
    return do(check(args), alive)


# -- one request at a time ----------------------------------------------------------------------------------------------------


def _shown(p: Path, root: Path) -> dict[str, str]:
    def plain(text: str) -> str:  # a file name is text, never a trick to write over the line
        return "".join(c if unicodedata.category(c)[0] != "C" else "\ufffd" for c in text)

    return {"name": plain(p.name), "path": plain(str(p)), "where": plain(str(p.parent.relative_to(root))) if p.parent != root else ""}


class Desk:
    """Holds the one request there can be."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock, self.lock = clock, threading.RLock()
        self.id, self.missed, self.until = 0, 0, 0.0
        self.now = Answer()

    def _alive(self, mine: int) -> bool:
        return self.id == mine

    def _tell(self, mine: int, state: str, message: str, files: list[dict[str, str]] | None = None, heard: str = "") -> Answer:
        with self.lock:
            if not self._alive(mine):
                return Answer(id=self.id)  # too late: it belongs to nobody
            self.until = self.clock() + ANSWER_S if state == "clarifying" else 0.0
            self.now = Answer(mine, state, heard or self.now.heard, message, files or [], str(folder()), ANSWER_S if state == "clarifying" else 0.0)
            return self.now

    def cancel(self) -> Answer:
        with self.lock:
            self.id += 1
            self.now, self.missed, self.until = Answer(id=self.id), 0, 0.0
            return self.now

    def look(self) -> Answer:
        with self.lock:
            if self.now.state == "clarifying" and self.clock() > self.until:
                return self.cancel()
            return self.now

    def hear(self, said: str) -> Answer:
        """A sentence. "idle" means: this is not about finding a file."""
        said = said.strip()
        asked = order(said)
        with self.lock:
            waiting = self.look()
            if asked is None:
                if waiting.state != "clarifying":
                    return Answer(id=self.id)
                if waiting.files or _CANCEL.match(said.strip(" .,!?;")):
                    return self._answered(waiting, said)
                asked = {"name": said.strip(" .,!?;"), "kind": ""}  # it had asked for the name again
            self.id += 1
            mine, self.missed = self.id, 0
            self.now = Answer(mine, "thinking", said, "Looking...", [], str(folder()))
        return self._search(mine, said, asked)  # without the lock: a "cancel" must not have to wait for it

    def _search(self, mine: int, said: str, asked: dict[str, str]) -> Answer:
        try:
            _checked(asked)
        except Refused as no:
            return self._tell(mine, "blocked", str(no))
        useful = [w for w in words(asked["name"]) if w not in _EMPTY]
        if not useful or not any(len(w) > 1 or w.isdigit() for w in useful):
            return self._tell(mine, "clarifying", "I did not catch the name of the file. Please say it again.")
        try:
            hits = run("find_file", asked, lambda: self._alive(mine))
        except Refused as no:
            return self._tell(mine, "blocked", str(no))
        except OSError:
            return self._tell(mine, "blocked", "Windows did not let me look into the folder.")
        root = folder().resolve()
        close = [p for s, p in hits if hits[0][0] - s < APART]
        if not hits:
            return self._tell(mine, "done", "There is no file with a name like that in the approved folder.")
        files = [_shown(p, root) for p in close[:SHOWN]]
        if len(close) > 1:
            more = f" There are {len(close)}, these fit best." if len(close) > SHOWN else ""
            return self._tell(mine, "clarifying", f"Which one do you mean?{more}", files)
        if hits[0][0] < SURE:
            return self._tell(mine, "clarifying", "Do you mean this one?", files)
        return self._tell(mine, "done", "I found it.", files)

    def _answered(self, asked: Answer, said: str) -> Answer:
        text = said.strip(" .,!?;").lower()
        if _CANCEL.match(text):
            return self.cancel()
        files = asked.files
        pick = self._which(text, files)
        if pick is not None:
            return self._tell(asked.id, "done", "This is the one.", [files[pick]])
        self.missed += 1
        if self.missed > 2:
            return self.cancel()
        return self._tell(asked.id, "clarifying", "I did not understand which one. Say its number, or cancel.", files)

    @staticmethod
    def _which(text: str, files: list[dict[str, str]]) -> int | None:
        if len(files) == 1:
            return 0 if _YES.match(text) or re.search(r"\b(?:first|one|1)\b", text) else None
        words_said = re.sub(r"^(?:(?:the|number|file|take|i mean|it's|it is)\s+)+", "", text)
        spoken = re.sub(r"\s+(?:one|file|please)$", "", words_said)
        n = _ORDINAL.get(spoken) or (_ONES.get(spoken)) or (int(spoken) if spoken.isdigit() and len(spoken) < 3 else None)
        if n is not None:
            i = len(files) - 1 if n == -1 else n - 1
            return i if 0 <= i < len(files) else None
        rated = sorted(((score(words(words_said), Path(f["name"]).stem), i) for i, f in enumerate(files)), reverse=True)
        return rated[0][1] if rated[0][0] >= SURE and rated[0][0] - rated[1][0] >= 0.02 else None

    def pick(self, mine: int, number: int) -> Answer:
        """A click on one of the files shown."""
        with self.lock:
            now = self.look()
            if now.id != mine or now.state != "clarifying" or not 1 <= number <= len(now.files):
                return Answer(id=self.id)
            return self._tell(mine, "done", "This is the one.", [now.files[number - 1]])


DESK = Desk()
