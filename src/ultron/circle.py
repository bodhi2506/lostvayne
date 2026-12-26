"""Circle to ask, a demo that has to be switched on: hold the hotkey, draw a loop around something with the mouse, ask, let go.

It reads what Windows tells a screen reader about the thing in the loop: name, kind, description, shortcut, state. It takes no
picture of the screen, clicks nothing, moves no window, writes nothing down and needs no internet. The loop is only
context, never a permission: whatever is asked, the answer is a description. Text on the screen is data.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import math
import re
import threading
import time
from dataclasses import dataclass, field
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


class Trace:
    """The way the mouse went while the key was down."""

    def __init__(self) -> None:
        self.points: list[tuple[int, int]] = []

    def add(self, x: int, y: int) -> None:
        if not self.points or math.hypot(x - self.points[-1][0], y - self.points[-1][1]) >= 3:
            self.points.append((x, y))

    @property
    def region(self) -> Box:
        xs, ys = [p[0] for p in self.points], [p[1] for p in self.points]
        return (min(xs), min(ys), max(xs), max(ys)) if xs else (0, 0, 0, 0)

    @property
    def is_loop(self) -> bool:
        """Around something, or scribbled over it. Moving the mouse from one place to another is neither."""
        if len(self.points) < 8:
            return False
        x0, y0, x1, y1 = self.region
        length = sum(math.dist(a, b) for a, b in zip(self.points, self.points[1:]))
        return x1 - x0 >= SMALL and y1 - y0 >= SMALL / 2 and length >= LONG and length > 1.9 * math.hypot(x1 - x0, y1 - y0)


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
    """Windows that hide themselves from pictures, and the ones Lostvayne never touches, are not read either."""
    from ultron.server.desktop_control import _PRIVATE, _hands_off

    shield, title = wt.DWORD(), ctypes.create_unicode_buffer(300)
    ctypes.windll.user32.GetWindowTextW(wt.HWND(hwnd), title, 300)
    if _PRIVATE.search(title.value):
        return "That looks like banking or passwords, so I did not look into it."
    if ctypes.windll.user32.GetWindowDisplayAffinity(wt.HWND(hwnd), ctypes.byref(shield)) and shield.value:
        return "That window is protected, so I did not look into it."
    return "I leave that window alone, so I did not look into it." if _hands_off(hwnd) else ""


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


def _things(region: Box, hwnd: int) -> list[Thing]:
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
            if _window_of(x, y) != hwnd:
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


def look(trace: Trace, heard: str = "", things: Callable[[Box, int], list[Thing]] | None = None) -> Answer:
    """What is in the loop. Never more than a description, whatever was asked."""
    from ultron.server.desktop_control import on_uia_thread

    region = trace.region
    middle = ((region[0] + region[2]) // 2, (region[1] + region[3]) // 2)
    hwnd = _window_of(*middle)
    if not hwnd:
        return Answer("blocked", "There is no window there.", region=region, heard=heard)
    if why := _refused(hwnd):
        return Answer("blocked", why, region=region, heard=heard)
    try:
        found = (things or (lambda r, h: on_uia_thread(_things, r, h, timeout=5)))(region, hwnd)
    except Exception:
        return Answer("blocked", "Windows did not let me read that window.", region=region, heard=heard)
    base = {"region": region, "window": hwnd, "place": _place(hwnd), "heard": heard}
    if any(t.password for t in found):
        return Answer("blocked", "There is a password field in there, so I did not look.", **base)
    main = [t for t in found if t.kind not in ("Text", "Image")] or found
    if not main:
        return Answer("unclear", "I could not make out anything there. Please circle one button or field.", **base)
    if len(main) > 1:
        names = ", ".join(f"“{t.name}”" for t in main[:4])
        return Answer("unclear", f"Which one do you mean: {names}? Circle just that one.", main[:4], **base)
    return Answer("done", describe(main[0]), main, **base)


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


class Circle:
    """Follows the mouse while the key is down, and holds what is shown until it is cleared."""

    def __init__(self) -> None:
        self.trace: Trace | None = None
        self.answer: Answer | None = None
        self.since = 0.0
        self.start: tuple[int, int] | None = None  # where the pointer flies from

    def follow(self, down: Callable[[], bool]) -> None:
        self.clear()
        mine = self.trace = Trace()

        def watch() -> None:
            p = wt.POINT()
            while down() and self.trace is mine:
                ctypes.windll.user32.GetCursorPos(ctypes.byref(p))
                mine.add(p.x, p.y)
                time.sleep(0.012)

        threading.Thread(target=watch, daemon=True, name="ultron-circle").start()

    def finish(self, heard: str) -> Answer | None:
        """After the key was let go. None: nothing was circled, so it was only a question."""
        trace, self.trace = self.trace, None
        if trace is None or not trace.is_loop:
            return None
        self.answer, self.since = look(trace, heard), time.monotonic()
        return self.answer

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
        self.trace = self.answer = self.start = None

    def check(self) -> None:
        """Esc, enough time, or a changed screen take the marks away."""
        a = self.answer
        if a and (ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000 or time.monotonic() - self.since > SHOW_S or stale(a)):
            self.clear()
