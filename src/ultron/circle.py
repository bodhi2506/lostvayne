"""Mark something on any screen and ask about it: hold Ctrl+Alt, draw an outline with the mouse, speak, let go. It has to be switched on.

One button or field is described with what Windows tells a screen reader: name, description, shortcut, state. For anything else the
text inside the outline is read (screen_text.py), and a question goes to the local model. What was marked is kept as context, so
"what does the error I marked mean?" works later. It is kept in memory until Lostvayne is closed, as text; the picture is not kept.

Nothing is clicked, moved, written to the disk or sent away. An outline is context, never a permission. Text on the screen is data.
"""

from __future__ import annotations

import collections
import concurrent.futures
import ctypes
import ctypes.wintypes as wt
import math
import re
import threading
import time
from dataclasses import dataclass, field, replace
from typing import Any, Callable, NamedTuple

SMALL, LONG = 18, 130  # px: smaller than this is a trembling hand
SHOW_S = 14.0
KINDS = {
    "Button": "button", "SplitButton": "button with a menu", "CheckBox": "box to tick", "RadioButton": "choice", "ComboBox": "list to choose from",
    "Edit": "text field", "Hyperlink": "link", "MenuItem": "menu entry", "TabItem": "tab", "ListItem": "entry in a list", "TreeItem": "entry in a tree",
    "Slider": "slider", "Image": "picture", "Text": "text", "DataItem": "entry in a table", "Spinner": "number field", "ProgressBar": "progress bar",
}  # fmt: skip
Box = tuple[int, int, int, int]


class Thing(NamedTuple):
    name: str
    kind: str
    box: Box
    help: str = ""
    keys: str = ""
    state: str = ""
    password: bool = False


@dataclass
class Answer:
    state: str  # done | unclear | blocked
    text: str
    things: list[Thing] = field(default_factory=list)
    region: Box = (0, 0, 0, 0)
    window: int = 0
    place: Box = (0, 0, 0, 0)  # where the window was
    heard: str = ""
    outline: list[tuple[int, int]] = field(default_factory=list)
    said: str = ""  # the text that was read in the outline


@dataclass
class Mark:
    """Something that was marked, as it is kept."""

    what: str  # a line about it
    text: str
    at: float = field(default_factory=time.time)


class Trace:
    """The way the mouse went while the key was down."""

    def __init__(self) -> None:
        self.points: list[tuple[int, int]] = []
        self._kind: tuple[int, str] = (0, "")

    def add(self, x: int, y: int) -> None:
        if not self.points or math.hypot(x - self.points[-1][0], y - self.points[-1][1]) >= 3:
            self.points.append((x, y))

    @property
    def box(self) -> Box:
        xs, ys = [p[0] for p in self.points], [p[1] for p in self.points]
        return (min(xs), min(ys), max(xs), max(ys)) if xs else (0, 0, 0, 0)

    @property
    def kind(self) -> str:
        """loop | scribble | underline, or "" when the mouse only went from one place to another."""
        n = len(self.points)
        if self._kind[0] != n:
            self._kind = (n, self._look())
        return self._kind[1]

    def _look(self) -> str:
        if len(self.points) < 8:
            return ""
        x0, y0, x1, y1 = self.box
        w, h, far = x1 - x0, y1 - y0, math.hypot(x1 - x0, y1 - y0)
        length = sum(math.dist(a, b) for a, b in zip(self.points, self.points[1:], strict=False))
        if w >= 70 and h <= max(9, w * 0.09):
            return "underline" if length < 3.4 * w else "scribble"
        if w < SMALL or h < SMALL / 2 or length < LONG:
            return ""
        if math.dist(self.points[0], self.points[-1]) < 0.6 * far and 1.5 * far < length < 4 * far:
            return "loop"
        return "scribble" if length >= 3 * far else ""

    @property
    def region(self) -> Box:
        x0, y0, x1, y1 = self.box
        return (x0 - 4, y0 - 34, x1 + 4, y0 + 5) if self.kind == "underline" else (x0, y0, x1, y1)

    @property
    def outline(self) -> list[tuple[int, int]]:
        """The shape that was drawn, when it was drawn around something. A scribble or a line covers its box."""
        return list(self.points) if self.kind == "loop" else []


def within(x: float, y: float, outline: list[tuple[int, int]]) -> bool:
    inside, j = False, len(outline) - 1
    for i, (xi, yi) in enumerate(outline):
        xj, yj = outline[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _inside(thing: Box, region: Box) -> float:
    """How much of the thing is in the region, 0..1."""
    w = min(thing[2], region[2]) - max(thing[0], region[0])
    h = min(thing[3], region[3]) - max(thing[1], region[1])
    area = (thing[2] - thing[0]) * (thing[3] - thing[1])
    return max(0, w) * max(0, h) / area if area > 0 and w > 0 and h > 0 else 0.0


def _window_of(x: int, y: int) -> int:
    u = ctypes.windll.user32
    u.WindowFromPoint.argtypes, u.WindowFromPoint.restype = [wt.POINT], wt.HWND
    u.GetAncestor.argtypes, u.GetAncestor.restype = [wt.HWND, wt.UINT], wt.HWND
    return u.GetAncestor(u.WindowFromPoint(wt.POINT(x, y)), 2) or 0


def _place(hwnd: int) -> Box:
    r = wt.RECT()
    ctypes.windll.user32.GetWindowRect(wt.HWND(hwnd), ctypes.byref(r))
    return (r.left, r.top, r.right, r.bottom)


def _refused(hwnd: int) -> str:
    """Windows that hide themselves from pictures are not read, and neither are banking and passwords. (Others may be read: reading is not clicking.)"""
    from ultron.server.desktop_control import _PRIVATE

    shield, title = wt.DWORD(), ctypes.create_unicode_buffer(300)
    ctypes.windll.user32.GetWindowTextW(wt.HWND(hwnd), title, 300)
    if _PRIVATE.search(title.value):
        return "That looks like banking or passwords, so I did not look into it."
    if ctypes.windll.user32.GetWindowDisplayAffinity(wt.HWND(hwnd), ctypes.byref(shield)) and shield.value:
        return "That window is protected, so I did not look into it."
    return ""


def _read(ctrl: Any) -> Thing | None:
    kind = ctrl.ControlTypeName.removesuffix("Control")
    r = ctrl.BoundingRectangle
    if kind not in KINDS or r.right <= r.left or r.bottom <= r.top:
        return None
    password = kind == "Edit" and bool(getattr(ctrl, "IsPassword", False))
    state = ""
    if kind in ("CheckBox", "RadioButton", "Button") and not password:
        try:
            pattern = ctrl.GetTogglePattern() if kind != "RadioButton" else None
            state = {0: "It is off.", 1: "It is on."}.get(pattern.ToggleState, "") if pattern else ""
        except Exception:
            state = ""
    if not state and not ctrl.IsEnabled:
        state = "It cannot be used right now."
    text = (lambda v: " ".join(str(v or "").split())[:160]) if not password else (lambda v: "")
    return Thing(text(ctrl.Name), kind, (r.left, r.top, r.right, r.bottom), text(ctrl.HelpText), text(ctrl.AcceleratorKey or ctrl.AccessKey), state, password)


def _things(region: Box, hwnd: int, outline: list[tuple[int, int]] | None = None) -> list[Thing]:
    """What Windows knows about the places inside the region. Reading only, on a grid of points, so big windows stay quick."""
    import uiautomation as auto

    x0, y0, x1, y1 = region
    found: dict[tuple, Thing] = {}
    until = time.monotonic() + 2.5
    for j in range(5):
        for i in range(5):
            if time.monotonic() > until:
                break
            x, y = round(x0 + (x1 - x0) * (i + 0.5) / 5), round(y0 + (y1 - y0) * (j + 0.5) / 5)
            if _window_of(x, y) != hwnd or (outline and not within(x, y, outline)):
                continue
            ctrl = auto.ControlFromPoint(x, y)
            for _ in range(3):  # the letters on a button belong to the button
                if ctrl is None:
                    break
                thing = _read(ctrl)
                parent = ctrl.GetParentControl()
                if thing and thing.kind in ("Text", "Image") and parent is not None and parent.ControlTypeName.removesuffix("Control") in KINDS and parent.ControlTypeName != "TextControl":
                    ctrl = parent
                    continue
                if thing and (thing.password or (thing.name and _inside(thing.box, region) >= 0.55)):
                    found[(thing.box, thing.kind)] = thing
                break
    return list(found.values())


def describe(t: Thing) -> str:
    out = [f"This is the {KINDS[t.kind]} “{t.name}”."]
    if t.help and t.help.lower().strip(" .") != t.name.lower().strip(" ."):
        out.append(f"The program says about it: {t.help.rstrip('.')}.")
    if t.keys:
        out.append(f"Its shortcut is {t.keys}.")
    if t.state:
        out.append(t.state)
    if len(out) == 1 and t.kind == "Button":
        out.append("The program gives no other description.")
    return " ".join(out)


def look(trace: Trace, heard: str = "", things: Callable[..., list[Thing]] | None = None, read: Callable[..., str] | None = None) -> Answer:
    """What is in the outline: one thing, several, or text. Never more than a description, whatever was asked."""
    from ultron.server.desktop_control import on_uia_thread

    region, outline = trace.region, trace.outline
    middle = ((region[0] + region[2]) // 2, (region[1] + region[3]) // 2)
    base: dict[str, Any] = {"region": region, "outline": outline, "heard": heard}
    hwnd = _window_of(*middle)
    if not hwnd:
        return Answer("blocked", "There is no window there.", **base)
    if why := _refused(hwnd):
        return Answer("blocked", why, **base)
    base |= {"window": hwnd, "place": _place(hwnd)}
    found: list[Thing] = []
    try:
        found = (things or (lambda r, h, o: on_uia_thread(_things, r, h, o, timeout=5)))(region, hwnd, outline)
    except Exception:
        pass  # a program that tells screen readers nothing: its text can still be read
    if any(t.password for t in found):
        return Answer("blocked", "There is a password field in there, so I did not look.", **base)
    main = [t for t in found if t.kind not in ("Text", "Image", "Edit")]
    if len(main) == 1 and len(found) <= 2:
        return Answer("done", describe(main[0]), main, **base)
    try:
        text = (read or _text_in)(region, outline)
    except Exception:
        text = ""
    if text:
        return Answer("text", text, **{**base, "said": text})
    if found:
        names = ", ".join(f"“{t.name}”" for t in found[:4])
        return Answer("unclear", f"Which one do you mean: {names}? Mark just that one.", found[:4], **base) if len(found) > 1 else Answer("done", describe(found[0]), found, **base)
    return Answer("unclear", "I could not make out anything there. Please mark one button, or some text.", **base)


def _text_in(region: Box, outline: list[tuple[int, int]]) -> str:
    from ultron import screen_text

    return screen_text.READER.read(screen_text.grab(region, outline))


_THING = r"button|menu|tab|link|field|box|icon|setting|option|list|slider|checkbox|check box|entry"
_WHERE = re.compile(
    rf"^(?:please\s+)?(?:(?:can|could) you\s+)?(?:show me|point (?:to|at|me to)|where(?:'s| is| are)|find)\s+(?:where\s+)?(?:the|a|my)?\s*"
    rf"(?P<name>.+?)(?:\s+(?P<kind>{_THING}))?(?:\s+is)?(?P<here>\s+(?:on|in|here|at)\s*(?:the|my|this)?\s*(?:screen|window|page|app|program)?)?\W*$",
    re.I,
)


def wanted(said: str) -> str | None:
    """"Show me the save button" -> "save". Only when a control or this screen is named: "Where is Paris?" is a question."""
    m = _WHERE.match(said.strip())
    return m["name"].strip() if m and (m["kind"] or (m["here"] or "").strip()) else None


def _named(hwnd: int, name: str) -> list[tuple[float, Thing]]:
    """The controls of a window that fit the name, best first. Reading only, for three seconds at most."""
    import uiautomation as auto

    from ultron.find_file import score, words

    asked, hits, until = words(name), [], time.monotonic() + 3
    for ctrl, _depth in auto.WalkControl(auto.ControlFromHandle(hwnd), maxDepth=22):
        if time.monotonic() > until:
            break
        kind = ctrl.ControlTypeName.removesuffix("Control")
        if kind not in KINDS or kind in ("Text", "Image", "DataItem", "TreeItem") or not ctrl.Name or len(ctrl.Name) > 90:
            continue
        s = score(asked, ctrl.Name)
        if s >= 0.72 and not ctrl.IsOffscreen and (thing := _read(ctrl)) and not thing.password:
            hits.append((s, thing))
    return sorted(hits, key=lambda h: -h[0])


def point_at(name: str, heard: str = "", find: Callable[[int, str], list[tuple[float, Thing]]] | None = None) -> Answer:
    """Where that is in the window in front. It only points: clicking is up to you."""
    from ultron.server.desktop_control import on_uia_thread

    hwnd = ctypes.windll.user32.GetForegroundWindow()
    if not hwnd:
        return Answer("blocked", "There is no window in front.", heard=heard)
    base = {"window": hwnd, "place": _place(hwnd), "region": _place(hwnd), "heard": heard}
    if why := _refused(hwnd):
        return Answer("blocked", why, heard=heard, region=base["region"])
    try:
        hits = (find or (lambda h, n: on_uia_thread(_named, h, n, timeout=6)))(hwnd, name)
    except Exception:
        return Answer("blocked", "Windows did not let me read that window.", heard=heard, region=base["region"])
    if not hits:
        return Answer("unclear", f"I see nothing called “{name}” in this window.", **base)
    close = [t for s, t in hits if hits[0][0] - s < 0.06][:4]
    if len(close) > 1:
        return Answer("unclear", f"There are {len(close)} that fit. They are all marked.", close, **base)
    return Answer("done", f"There it is. {describe(close[0])}", close, **base)


def flight(start: tuple[float, float], end: tuple[float, float], share: float) -> tuple[float, float, float, float]:
    """Where the pointer is after this share of its way: x, y, its direction in radians, and its size.

    Adapted from animateBezierFlightArc in Clicky (OverlayWindow.swift), MIT License, Copyright (c) 2026 Farza. See NOTICE.
    """
    far = math.hypot(end[0] - start[0], end[1] - start[1])
    bend = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2 - min(far * 0.2, 80.0))
    t = share * share * (3 - 2 * share)
    u = 1 - t
    x, y = (u * u * start[i] + 2 * u * t * bend[i] + t * t * end[i] for i in (0, 1))
    dx, dy = (2 * u * (bend[i] - start[i]) + 2 * t * (end[i] - bend[i]) for i in (0, 1))
    return x, y, math.atan2(dy, dx), 1 + math.sin(share * math.pi) * 0.3


def flight_time(start: tuple[float, float], end: tuple[float, float]) -> float:
    return min(max(math.hypot(end[0] - start[0], end[1] - start[1]) / 800, 0.6), 1.4)


def stale(a: Answer) -> bool:
    """The window has moved, closed or been covered: what is marked may be somewhere else now."""
    if not a.window:
        return False
    u = ctypes.windll.user32
    if not u.IsWindow(wt.HWND(a.window)) or u.IsIconic(wt.HWND(a.window)) or _place(a.window) != a.place:
        return True
    x0, y0, x1, y1 = a.things[0].box if a.things else a.region
    return _window_of((x0 + x1) // 2, (y0 + y1) // 2) != a.window


_WHAT = re.compile(r"^(?:and |so |okay |ok )?(?:what(?:'s| is| are| does)?|which|tell me)\b.{0,24}\b(?:this|that|it|these|here)\b(?:\s+(?:button|icon|thing|do|for|does|mean|one))*\W*$", re.I)
_READ = re.compile(r"\b(?:read|say)\b.{0,12}\b(?:this|that|it|these|text|aloud|out)\b|\bwhat (?:does|do) (?:this|that|it|they) say\b", re.I)
_LATER = re.compile(r"\b(?:i|i've|i have|we)\s+(?:just\s+)?(?:marked|outlined|circled|drew|selected|underlined|highlighted)\b|\b(?:marked|outlined|circled|underlined)\s+(?:text|part|thing|area|error|message|one)\b", re.I)
_POINTS = re.compile(r"\b(?:this|that|it|these|those)\b", re.I)
_FORGET = re.compile(r"\b(?:forget|clear|delete|remove)\b.{0,30}\b(?:marked|outlined|circled|marks?|outlines?)\b", re.I)
_KEEP = re.compile(r"\b(?:remember|save|note)\b.{0,30}\b(?:marked|outlined|circled|underlined)\b", re.I)
FRESH_S = 90.0


class Circle:
    """Follows the mouse while the keys are down, holds what is shown until it is cleared, and keeps what was marked."""

    def __init__(self) -> None:
        self.trace: Trace | None = None
        self.answer: Answer | None = None
        self.since = 0.0
        self.start: tuple[int, int] | None = None  # where the pointer flies from
        self.kept: collections.deque[Mark] = collections.deque(maxlen=8)
        self.turn = 0  # a late answer of an earlier turn is dropped
        self.busy = False
        self.job: concurrent.futures.Future | None = None
        self.pool = concurrent.futures.ThreadPoolExecutor(2, thread_name_prefix="ultron-marks")

    # -- drawing

    def follow(self, down: Callable[[], bool]) -> None:
        self.clear()
        mine = self.trace = Trace()

        def watch() -> None:
            p, told = wt.POINT(), False
            while down() and self.trace is mine:
                ctypes.windll.user32.GetCursorPos(ctypes.byref(p))
                mine.add(p.x, p.y)
                if not told and len(mine.points) > 25:  # something is being drawn: get ready to read it and to answer
                    told = True
                    from ultron import screen_text

                    screen_text.READER.warm()
                    screen_text.warm_model()
                time.sleep(0.008)

        threading.Thread(target=watch, daemon=True, name="ultron-circle").start()

    @property
    def drawn(self) -> bool:
        return bool(self.trace and self.trace.kind)

    def look(self) -> None:
        """The keys were let go: read what is marked, while the question is still being written down."""
        trace, self.trace = self.trace, None
        self.turn += 1
        self.answer = Answer("busy", "", region=trace.region, outline=trace.outline)
        self.since, self.job = time.monotonic(), self.pool.submit(look, trace)

    # -- answering

    def _show(self, mine: int, a: Answer) -> bool:
        if mine != self.turn:
            return False
        self.answer, self.since = a, time.monotonic()
        return True

    def answer_to(self, heard: str, say: Callable[[str], None]) -> None:
        """What was asked about what is marked. *say* speaks a sentence on this PC."""
        mine, job, self.busy = self.turn, self.job, True

        def run() -> None:
            try:
                a = job.result(12)
                a.heard = heard
                if a.state == "text":
                    self.kept.append(Mark(" ".join(a.said.split())[:80], a.said))
                    return self._about(mine, a, heard, say)
                if a.state == "done":
                    self.kept.append(Mark(a.text[:80], a.text))
                if self._show(mine, a):
                    say(a.text)
            except Exception:
                self._show(mine, Answer("blocked", "That did not work. Please mark it again.", heard=heard))
            finally:
                if mine == self.turn:
                    self.busy = False

        self.pool.submit(run)

    def _about(self, mine: int, a: Answer, heard: str, say: Callable[[str], None]) -> None:
        if not heard:
            self._show(mine, replace(a, state="done", text=f"{_short(a.said)}\n\nKept. Ask me about it whenever you like: “What does the text I marked mean?”"))
            return
        if _READ.search(heard):
            if self._show(mine, replace(a, state="done", text=_short(a.said, 420))):
                say(a.said[:900])
            return
        self._think(mine, a, heard, a.said, say)

    def _think(self, mine: int, a: Answer, question: str, text: str, say: Callable[[str], None]) -> None:
        from ultron import screen_text

        if not self._show(mine, replace(a, state="busy", text="Reading it, here on this PC...")):
            return
        full = pending = ""
        try:
            for piece in screen_text.ask(question, text, lambda: mine == self.turn):
                full += piece
                pending += piece
                if not self._show(mine, replace(a, state="done", text=full.strip())):
                    return
                while m := re.match(r"^([\s\S]*?[.!?])(\s+)", pending):
                    say(m[1])
                    pending = pending[m.end() :]
        except (OSError, ValueError):
            if not full:
                self._show(mine, replace(a, state="done", text=f"The local model does not answer. This is what it says: {_short(text, 300)}"))
                return say("The local model does not answer, so I can only show you the text.") if mine == self.turn else None
        if pending.strip() and mine == self.turn:
            say(pending.strip())

    # -- later

    def later(self, said: str, answered_at: float = 0.0) -> bool:
        """Is this about something that was marked before? *answered_at*: when something else was last talked about."""
        if _FORGET.search(said) or _KEEP.search(said):
            return True
        if not self.kept:
            return bool(_LATER.search(said))
        fresh = time.time() - self.kept[-1].at < FRESH_S and self.kept[-1].at > answered_at
        return bool(_LATER.search(said) or (fresh and _POINTS.search(said) and len(said.split()) <= 14))

    def recall(self, said: str, say: Callable[[str], None]) -> None:
        """A question about what was marked earlier, answered from the text that was kept."""
        self.clear()
        mine = self.turn
        if _FORGET.search(said):
            n = len(self.kept)
            self.kept.clear()
            return say("Forgotten." if n else "There is nothing marked.")
        if not self.kept:
            return say("Nothing is marked yet. Hold Control and Alt, and draw around it with the mouse.")
        if _KEEP.search(said):
            from ultron import context_memory

            context_memory.remember(" ".join(self.kept[-1].text.split())[:300])
            return say("It is in your memory now, with your other notes.")
        self.kept[-1].at = time.time()  # still what we are talking about
        text = _best(said, list(self.kept))
        if _READ.search(said):
            return say(text[:900])
        self.busy = True

        def run() -> None:
            try:
                self._think(mine, Answer("busy", "", heard=said), said, text, say)
            finally:
                if mine == self.turn:
                    self.busy = False

        self.pool.submit(run)

    # -- pointing and clearing

    def show(self, name: str, heard: str = "") -> Answer:
        """Point at something by its name. The pointer starts where the mouse is."""
        self.clear()
        p = wt.POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(p))
        answer = point_at(name, heard)
        self.start, self.since = (p.x, p.y), time.monotonic()
        self.answer = answer
        return answer

    def clear(self) -> None:
        """Take away what is shown, and drop an answer that is still on its way. What was marked stays kept."""
        self.turn += 1
        self.busy = False
        self.trace = self.answer = self.start = None

    def check(self) -> None:
        """Esc, enough time, or a changed screen take the marks away."""
        a = self.answer
        if a is None or a.state == "busy" and not (ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000):
            return
        stay = SHOW_S + len(a.text) / 18
        if ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000:
            self.clear()
        elif time.monotonic() - self.since > stay or stale(a):
            self.answer = self.start = None  # what is being spoken may be finished


def _short(text: str, most: int = 220) -> str:
    text = " ".join(text.split())
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0] + "…"


def _best(said: str, kept: list[Mark]) -> str:
    """Usually the last one; an earlier one when the question names something that is only in there."""
    from ultron.find_file import words

    asked = {w for w in words(said) if len(w) > 3} - {"marked", "outlined", "circled", "text", "what", "does", "mean", "about", "that", "this"}
    rated = [(len(asked & set(words(k.text))), i) for i, k in enumerate(kept)]
    best = max(rated)
    return kept[best[1]].text if best[0] > rated[-1][0] else kept[-1].text
