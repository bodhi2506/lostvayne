"""Voice remote control: which apps are open, and quick window / tab commands.

Everything here is read-only or harmless (show, minimize, scroll, switch tab).
Closing apps and risky keys stay in pc_control / desktop_control, which ask first.
Common sentences are matched in plain code, so they work at once and offline.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as w
import re
import webbrowser
from typing import Any, NamedTuple
from urllib.parse import quote_plus

import psutil

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "app_status",
            "description": "Check whether an app is open on the user's PC right now, or list all open app windows (empty name). Use this, never a website, for questions like 'is Chrome open?'.",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "window_control",
            "description": "Show (switch to), minimize, maximize or restore an app's window, or show the desktop.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["show", "minimize", "maximize", "restore", "desktop"],
                    },
                    "app": {
                        "type": "string",
                        "description": "App name; empty = the window in front",
                    },
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "quick_key",
            "description": "Browser/app shortcut in the window in front (or in `app`): new tab, next tab, scroll, back, refresh...",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string"},
                    "app": {"type": "string"},
                },
                "required": ["command"],
            },
        },
    },
]
NAMES = {t["function"]["name"] for t in TOOLS}

# What the user says -> (key combo, what Lostvayne answers). Nothing here loses work.
_KEYS = {
    "new tab": ("ctrl+t", "New tab."),
    "next tab": ("ctrl+tab", "Next tab."),
    "previous tab": ("ctrl+shift+tab", "Previous tab."),
    "reopen tab": ("ctrl+shift+t", "Reopened the tab."),
    "refresh": ("f5", "Refreshed."),
    "go back": ("alt+left", "Going back."),
    "go forward": ("alt+right", "Going forward."),
    "scroll down": ("pagedown", "Scrolling down."),
    "scroll up": ("pageup", "Scrolling up."),
    "scroll to top": ("ctrl+home", "At the top."),
    "scroll to bottom": ("ctrl+end", "At the bottom."),
    "full screen": ("f11", "Full screen."),
    "press enter": ("enter", "Pressed enter."),
    "press escape": ("esc", "Pressed escape."),
    "press space": ("space", "Pressed space."),
    "press tab": ("tab", "Pressed tab."),
    "copy": ("ctrl+c", "Copied."),
    "paste": ("ctrl+v", "Pasted."),
    "undo": ("ctrl+z", "Undone."),
    "select all": ("ctrl+a", "Selected everything."),
}


class Win(NamedTuple):
    hwnd: int
    title: str
    exe: str


def _is_ultron(title: str) -> bool:
    return title.strip().lower() in {"lostvayne", "ultron"} or title.startswith("Lostvayne - ")


def open_windows() -> list[Win]:
    """Real app windows, front to back, without Lostvayne's own."""
    user32, dwm = ctypes.windll.user32, ctypes.windll.dwmapi
    user32.GetWindowLongW.argtypes = [w.HWND, ctypes.c_int]
    out: list[Win] = []

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def each(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or user32.GetWindowLongW(hwnd, -20) & 0x80:
            return True  # hidden, or a tool window (tray helpers, overlays)
        cloaked = ctypes.c_int(0)
        dwm.DwmGetWindowAttribute(w.HWND(hwnd), 14, ctypes.byref(cloaked), 4)
        size = user32.GetWindowTextLengthW(hwnd)
        if cloaked.value or not size:
            return True
        title = ctypes.create_unicode_buffer(size + 1)
        user32.GetWindowTextW(hwnd, title, size + 1)
        pid = w.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        try:
            exe = psutil.Process(pid.value).name().lower().removesuffix(".exe")
        except psutil.Error:
            exe = ""
        if title.value != "Program Manager" and not _is_ultron(title.value):
            out.append(Win(int(hwnd), title.value, exe))
        return True

    user32.EnumWindows(each, 0)
    return out


def _friendly(exe: str) -> str:
    from ultron.server.app_tracker import _NAMES

    return _NAMES.get(exe, exe.replace("_", " ").title() if exe else "Unknown app")


def _windows_of(name: str, wins: list[Win]) -> list[Win]:
    from ultron.server.pc_control import _ALIASES

    want = name.lower().strip().removesuffix(".exe")
    exe = _ALIASES.get(want, want).rstrip(":")
    return [
        x
        for x in wins
        if x.exe == exe
        or want == _friendly(x.exe).lower()
        or (x.exe == "applicationframehost" and want in x.title.lower())
        or (len(want) >= 4 and (want in x.exe or want in _friendly(x.exe).lower()))
    ]


def status(name: str) -> dict[str, Any]:
    wins = open_windows()
    if not name.strip():
        apps: dict[str, int] = {}
        for x in wins:
            label = x.title if x.exe == "applicationframehost" else _friendly(x.exe)
            apps[label] = apps.get(label, 0) + 1
        return {"open_apps": apps}
    from ultron.server.pc_control import _match_processes

    mine = _windows_of(name, wins)
    return {
        "app": name,
        "open": bool(mine),
        "windows": [x.title[:80] for x in mine[:6]],
        "running_in_background": bool(not mine and _match_processes(name)),
    }


def _spoken_status(name: str) -> str:
    s = status(name)
    if "open_apps" in s:
        apps = [f"{n} ({c} windows)" if c > 1 else n for n, c in s["open_apps"].items()]
        if not apps:
            return "No app windows are open right now."
        return f"You have {len(apps)} apps open: {', '.join(apps[:10])}."
    label = name[:1].upper() + name[1:]
    if s["open"]:
        n = len(s["windows"])
        return f"Yes, {label} is open, with {n} window{'s' if n > 1 else ''}. The front one is: {s['windows'][0]}."
    if s["running_in_background"]:
        return f"{label} has no open window, but it is still running in the background."
    return f"No, {label} is not open. Say open {name} if you want it."


def _target(app: str) -> Win | None:
    wins = open_windows()
    if app.strip():
        wins = _windows_of(app, wins)
    shown = [x for x in wins if not ctypes.windll.user32.IsIconic(w.HWND(x.hwnd))]
    return next(iter(shown or wins), None)


def run(name: str, args: dict[str, Any], said: str) -> Any:
    from ultron.server import desktop_control

    app = str(args.get("app", "") or "")
    if name == "app_status":
        # Window titles are written by web pages and documents, so they are untrusted.
        return {"untrusted": "the list of open windows", "data": status(str(args.get("name", "") or ""))}
    if name == "window_control":
        action = str(args.get("action", ""))
        if action == "desktop":
            desktop_control.press("win+d")
            return "Showing the desktop."
        win = _target(app)
        if win is None:
            return f"{app or 'That app'} isn't open."
        label = _friendly(win.exe)
        if action == "show":
            if desktop_control.focus(win.hwnd):
                return f"Here is {label}."
            return f"Windows wouldn't let me bring {label} to the front."
        how = {"minimize": 6, "maximize": 3, "restore": 9}.get(action)
        if how is None:
            return f"Unknown window action {action}."
        ctypes.windll.user32.ShowWindow(w.HWND(win.hwnd), how)
        return f"{label} {action}d."
    if name == "quick_key":
        command = str(args.get("command", "")).lower().strip()
        if command not in _KEYS:
            return f"I know these: {', '.join(_KEYS)}."
        win = _target(app)
        if win is None:
            return f"{app or 'No app'} isn't open."
        if not desktop_control.focus(win.hwnd):
            return f"Windows wouldn't let me switch to {_friendly(win.exe)}."
        combo, answer = _KEYS[command]
        desktop_control.press(combo)
        return answer
    return f"Unknown tool {name}"


# -- plain-code understanding ----------------------------------------------------------

_THE = r"(?:the |my |this |a )*"
_ACTIONS = [
    (re.compile(rf"(?:switch|go|change|move) (?:back )?to {_THE}(.+?)(?: window| app| browser)?", re.I), "show"),
    (re.compile(rf"(?:show|show me|bring up|focus(?: on)?) {_THE}(.+?)(?: window| app| browser)?", re.I), "show"),
    (re.compile(rf"(?:bring|put|move) {_THE}(.+?)(?: window| app| browser)? (?:to (?:the )?front|up|forward)", re.I), "show"),
    (re.compile(rf"(?:minimi[sz]e|hide) {_THE}(.*?)(?: ?window| app| browser)?", re.I), "minimize"),
    (re.compile(rf"maximi[sz]e {_THE}(.*?)(?: ?window| app| browser)?", re.I), "maximize"),
]
_DESKTOP = re.compile(r"(?:show|go to)(?: me)? (?:the |my )?desktop|minimi[sz]e (?:everything|all(?: windows)?)", re.I)
_CLOSE = re.compile(rf"(?:close|quit|exit|stop|shut|kill) {_THE}(.+?)(?: window| app| browser)?", re.I)
_LIST = re.compile(
    r"\b(?:what|which|list|tell|show|check|how many)\b.*\b(?:apps?|applications?|programs?|windows|software)\b.*\b(?:open|opened|running|active)\b"
    r"|\b(?:what|which)\b.*\b(?:open|opened|running)\b.*\b(?:pc|computer|laptop|task ?manager)\b",
    re.I,
)
_IS_OPEN = re.compile(r"\b(?:open|opened|running|closed|active|launched)\b", re.I)
# "is edge running slow", "is chrome open source": about the app, not whether it is open
_NOT_STATUS = re.compile(r"\b(?:slow|slowly|fast|well|smoothly|hot|better|source|late|low|out of)\b", re.I)
_QUESTION = re.compile(r"\b(?:is|are|if|whether|check|status|or not)\b", re.I)
_BIT = r"(?: a (?:bit|little)| more| again)?(?: more)?"
_KEY_WORDS = [
    (re.compile(p, re.I), k)
    for p, k in (
        (r"(?:open |create )?(?:a |the )?new tab", "new tab"),
        (r"(?:go to |switch to )?(?:the )?next tab", "next tab"),
        (r"(?:go to |switch to )?(?:the )?(?:previous|last) tab", "previous tab"),
        (r"re-?open (?:the |that |my )?(?:last |closed )*tab", "reopen tab"),
        (r"(?:refresh|reload)(?: (?:the |this )?(?:page|tab|website))?", "refresh"),
        (r"go back(?: (?:one|a) page)?", "go back"),
        (r"go forward", "go forward"),
        (r"close (?:the |this |that |current )*tab", "close tab"),
        (rf"(?:scroll|page|go)(?: a (?:bit|little))? down{_BIT}", "scroll down"),
        (rf"(?:scroll|page|go)(?: a (?:bit|little))? up{_BIT}", "scroll up"),
        (r"(?:press|hit) (?:the )?enter(?: key)?", "press enter"),
        (r"(?:press|hit) (?:the )?(?:escape|esc)(?: key)?", "press escape"),
        (r"(?:press|hit) (?:the )?space(?: ?bar)?", "press space"),
        (r"(?:press|hit) (?:the )?tab(?: key)?", "press tab"),
        (r"copy(?: (?:that|this|it))?", "copy"),
        (r"paste(?: (?:that|this|it))?(?: here)?", "paste"),
        (r"undo(?: (?:that|this|it))?", "undo"),
        (r"select (?:all|everything)", "select all"),
        (r"(?:scroll|go) to (?:the )?top", "scroll to top"),
        (r"(?:scroll|go) to (?:the )?(?:bottom|end)", "scroll to bottom"),
        (r"(?:go |make it )?full ?screen", "full screen"),
    )
]


_BATTERY = re.compile(r"\b(?:battery|charging|charged|plugged in)\b", re.I)
_WIFI = re.compile(
    r"(?:is|are|am|check|check if|check whether)\b.*\b(?:wi-?fi|internet|network|online)\b.*"
    r"|.*\b(?:my|the) (?:wi-?fi|internet|network)\b.*\b(?:working|connected|on|up|down)\b.*"
    r"|.*\b(?:wi-?fi|internet) (?:status|signal)\b.*",
    re.I,
)
_HOGS = re.compile(
    r"\b(?:what|which|who)\b.*\b(?:using|eating|taking|hogging|consuming|uses|takes)\b.*\b(?:memory|ram|cpu|processor)\b"
    r"|\bwhy is (?:my |the )?(?:pc|computer|laptop) (?:so |running )?slow\b",
    re.I,
)
_SEARCH_YT = re.compile(
    r"(?:search|look) (?:on |in )?youtube for (.+)|(?:search|look|find)(?: up| for)? (.+) (?:on|in) youtube|play (.+) on youtube",
    re.I,
)
_SITES = {
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "google": "https://www.google.com",
    "whatsappweb": "https://web.whatsapp.com",
    "github": "https://github.com",
    "googledrive": "https://drive.google.com",
    "googlemaps": "https://maps.google.com",
    "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com",
    "chatgpt": "https://chatgpt.com",
}
_SITE = re.compile(
    r"(?:open|go to|launch|start) (?:the |my )?(youtube|gmail|google|whatsapp web|github|google drive|google maps|facebook|instagram|chat ?gpt)(?: website| site| page)?",
    re.I,
)
_SHOT = re.compile(r"(?:take|capture|grab) (?:a |the )?(?:screen ?shot|picture of (?:my |the )?screen)|screen ?shot", re.I)


def _spoken_battery() -> str:
    b = psutil.sensors_battery()
    if b is None:
        return "I can't see a battery on this PC."
    if b.power_plugged:
        return f"The battery is at {b.percent} percent and plugged in."
    left = ""
    if 0 < b.secsleft < 86400:
        h, m = divmod(b.secsleft // 60, 60)
        left = f", about {f'{h} hours and ' if h else ''}{m} minutes left"
    return f"The battery is at {b.percent} percent, not charging{left}."


def _spoken_wifi() -> str:
    import socket

    try:
        socket.create_connection(("1.1.1.1", 443), 2).close()
        online = True
    except OSError:
        online = False
    up = [n for n, s in psutil.net_if_stats().items() if s.isup and re.search(r"wi-?fi|ethernet", n, re.I)]
    if online:
        return f"Yes, you are online, through {up[0] if up else 'your network'}."
    return f"{up[0]} is connected, but the internet is not answering." if up else "No, you are not connected to a network."


def _spoken_hogs(cpu: bool) -> str:
    """The apps using the most memory (or processor time), in plain words."""
    procs = [p for p in psutil.process_iter(["name", "memory_info"]) if p.pid > 4 and p.info["memory_info"]]
    use: dict[str, float] = {}
    if cpu:
        import time

        for p in procs:
            try:
                p.cpu_percent()
            except psutil.Error:
                pass
        time.sleep(0.7)
    for p in procs:
        try:
            n = _friendly((p.info["name"] or "").lower().removesuffix(".exe"))
            use[n] = use.get(n, 0) + (p.cpu_percent() if cpu else p.info["memory_info"].rss / 2**30)
        except psutil.Error:
            pass
    top = sorted(use.items(), key=lambda kv: -kv[1])[:3]
    mem = psutil.virtual_memory()
    if cpu:
        cores = psutil.cpu_count() or 1
        return "Using the processor most: " + ", ".join(f"{n} {v / cores:.0f} percent" for n, v in top) + "."
    return (
        f"Memory is {mem.percent:.0f} percent full. The biggest are "
        + ", ".join(f"{n} with {v:.1f} gigabytes" for n, v in top)
        + "."
    )


def tabs(app: str) -> list[str]:
    """Titles of the tabs in a browser window, read the way screen readers do."""
    from ultron.server.desktop_control import on_uia_thread

    return on_uia_thread(_read_tabs, app)


def _read_tabs(app: str) -> list[str]:
    import uiautomation as auto

    wins = [x for x in (_windows_of(app, open_windows()) if app else open_windows()) if x.exe in _BROWSERS]
    found: list[str] = []

    def walk(ctrl, depth):
        for kid in ctrl.GetChildren() if depth < 14 else ():
            if kid.ControlTypeName == "TabItemControl":
                found.append(kid.Name)
            elif kid.ControlTypeName != "DocumentControl":  # skip the web page itself
                walk(kid, depth + 1)

    with auto.UIAutomationInitializerInThread():
        for win in wins:
            walk(auto.ControlFromHandle(win.hwnd), 0)
    return found


_BROWSERS = {"chrome", "msedge", "firefox", "brave", "opera", "vivaldi"}


def _spoken_tabs(app: str) -> str:
    names = tabs(app)
    if not names:
        return "I don't see any browser tabs open."
    short = [re.sub(r" - (?:Memory usage|Part of group|Audio playing).*$", "", n)[:50] for n in names]
    more = f", and {len(short) - 5} more" if len(short) > 5 else ""
    return f"{len(short)} tab{'s' if len(short) > 1 else ''} open: {', '.join(short[:5])}{more}."


def _known_app(text: str) -> str | None:
    """The app a sentence is about, by a name people really use for it."""
    from ultron.server import pc_control
    from ultron.server.app_tracker import _NAMES

    names = {n for n in pc_control._ALIASES if n not in {"files", "cmd"}}
    names |= {v.lower() for v in _NAMES.values()}
    names |= {n for n in pc_control._start_menu_shortcuts() if 4 <= len(n) <= 30}
    names |= {n for n in pc_control.store_apps(wait=False) if 4 <= len(n) <= 30}
    names |= {x.exe for x in open_windows() if len(x.exe) >= 4}
    low = text.lower()
    hits = [n for n in names if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", low)]
    return max(hits, key=len) if hits else None


SHORT_ORDER = 12  # words


def instant(text: str) -> tuple[str, dict[str, Any]] | str | None:
    """(tool, arguments), a spoken answer, or None when this is not a remote command."""
    text = text.strip().rstrip(".!?")
    app = ""
    if m := re.fullmatch(r"(.+?) (?:in|on) (?:the |my )?([\w ]+?)(?: browser| window| app)?", text, re.I):
        if found := _known_app(m.group(2)):
            app = found
    for pat, command in _KEY_WORDS:
        if pat.fullmatch(m.group(1) if app and m else text):
            if "tab" in command and command != "press tab" and not app:  # tabs live in browsers
                app = next((_friendly(x.exe) for x in open_windows() if x.exe in _BROWSERS), "")
            if command == "close tab":  # asks for a yes first
                return "desktop_keys", {"keys": "ctrl+w", "app": app}
            return "quick_key", {"command": command, "app": app}
    if _DESKTOP.fullmatch(text):
        return "window_control", {"action": "desktop"}
    # The rules below look for words anywhere, so they are only safe on a short, plain sentence: in a
    # long one "open" and "access" once became "Access is not open".
    short = len(text.split()) <= SHORT_ORDER
    if short and _LIST.search(text):
        return _spoken_status("")
    for pat, action in _ACTIONS:
        if m := pat.fullmatch(text):
            said = re.sub(r"^(?:the|my|this|that|it|current|window)$", "", m.group(1).strip(), flags=re.I)
            if not said:
                return "window_control", {"action": action, "app": ""}
            if (found := _known_app(said)) and len(found) >= len(said) - 4:
                return "window_control", {"action": action, "app": found}
    if m := _CLOSE.fullmatch(text):
        found = _known_app(m.group(1))
        if found and len(found) >= len(m.group(1)) - 4:
            return "close_app", {"name": found}
    if short and re.search(r"\btabs?\b", text, re.I) and re.search(r"\b(?:how many|what|which|list)\b", text, re.I):
        return _spoken_tabs(_known_app(text) or "")
    if _BATTERY.search(text) and len(text.split()) <= 9:
        return _spoken_battery()
    if _WIFI.fullmatch(text) and len(text.split()) <= 10:
        return _spoken_wifi()
    if short and _HOGS.search(text):
        return _spoken_hogs("cpu" in text.lower() or "processor" in text.lower())
    if m := _SEARCH_YT.fullmatch(text):
        q = quote_plus(next(g for g in m.groups() if g))
        webbrowser.open(f"https://www.youtube.com/results?search_query={q}")
        return "Searching YouTube."
    if m := _SITE.fullmatch(text):
        site = m.group(1).lower().replace(" ", "")
        webbrowser.open(_SITES[site])
        return f"Opening {m.group(1)}."
    if _SHOT.fullmatch(text):
        from ultron.server import desktop_control

        desktop_control.press("win+printscreen")
        return "Screenshot saved in your Pictures folder, under Screenshots."
    if m := re.fullmatch(r"type (?:out |the words? )?(.{1,300})", text, re.I):
        win = _target("")  # never Lostvayne's own window, which is in front while you talk to it
        return "desktop_type", {"text": m.group(1), "app": win.title if win else ""}
    if not short or _NOT_STATUS.search(text):
        return None
    if _IS_OPEN.search(text) and _QUESTION.search(text) and (found := _known_app(text)):
        if not re.match(r"(?:please )?(?:open|launch|start|close|quit)\b", text, re.I):
            return _spoken_status(found)
    return None
