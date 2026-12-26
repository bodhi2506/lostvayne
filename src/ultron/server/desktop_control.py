"""Lostvayne desktop control: real mouse clicks and key presses in any Windows app.

Lostvayne finds *where* to click with Windows UI Automation (the accessibility
tree screen readers use: every button's name and on-screen rectangle), then
moves the real mouse there and clicks, like a person would. That also works on
the browser's own prompts (e.g. Edge's "Open DevTools?") and native apps.

Safety (OWASP LLM06): clicking anything that sounds destructive or outbound
(delete, send, buy, install, ...) and risky key combos (Alt+F4, Shift+Delete,
...) are only *prepared* ({"confirm": ...}) and run after the user's "yes".
Password fields (flagged by Windows itself) are never typed into. Command windows, the registry,
Claude and Lostvayne's own approval pop-ups are never typed into or clicked (_hands_off): that would
run commands, or say yes, in the user's place. Enter asks first where it would send something.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as w
import re
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, NamedTuple

import psutil

# Windows' accessibility objects belong to the thread that made them. Released after
# that thread has shut COM down, they crash the whole server, so all of this work
# happens on one thread that lives as long as the process.
def _start_com() -> None:
    import comtypes

    comtypes.CoInitializeEx()


_UIA = ThreadPoolExecutor(1, thread_name_prefix="ultron-uia", initializer=_start_com)


def on_uia_thread(fn: Any, *args: Any, timeout: float = 25) -> Any:
    return _UIA.submit(fn, *args).result(timeout)


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "desktop_elements",
            "description": "List the buttons, links, menus and fields visible in a desktop app window (any app, incl. the browser's own prompts). Use before desktop_click.",
            "parameters": {
                "type": "object",
                "properties": {
                    "app": {
                        "type": "string",
                        "description": "App name, e.g. Edge, File Explorer, Settings, Notepad; empty = the active window",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "desktop_click",
            "description": "Really click (with the mouse) a button/link/menu item by its visible name in a desktop app window.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "app": {"type": "string"},
                    "double": {"type": "boolean"},
                    "right": {"type": "boolean"},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "desktop_type",
            "description": "Type text with the real keyboard into a field (by its name) or the focused field of a desktop app.",
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "field": {"type": "string"},
                    "app": {"type": "string"},
                },
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "desktop_keys",
            "description": "Press a real key or shortcut in a desktop app, e.g. 'f12', 'ctrl+s', 'ctrl+shift+i', 'enter', 'alt+tab'.",
            "parameters": {
                "type": "object",
                "properties": {"keys": {"type": "string"}, "app": {"type": "string"}},
                "required": ["keys"],
            },
        },
    },
]
NAMES = {t["function"]["name"] for t in TOOLS}

_RISKY = re.compile(
    r"\b(delete|remove|erase|format|uninstall|install|send|post|publish|submit|buy|pay|purchase|order|"
    r"transfer|empty recycle|reset|sign out|log ?out|shut ?down|restart|turn off|allow|grant|accept|agree)\b",
    re.I,
)
_RISKY_KEYS = {
    "alt+f4",
    "ctrl+w",
    "ctrl+shift+w",
    "shift+delete",
    "delete",
    "ctrl+shift+delete",
    "ctrl+alt+delete",
    "win+l",
}
_RISKY_SETS = {frozenset(combo.split("+")) for combo in _RISKY_KEYS}
_COMMAND_APPS = {
    "cmd", "powershell", "powershell_ise", "pwsh", "windowsterminal", "wt", "conhost", "openconsole", "mintty", "bash", "wsl",
    "putty", "regedit", "mmc", "msconfig", "consent",
}  # fmt: skip
_APPROVAL_APPS = {"claude", "python", "pythonw"}  # their pop-ups ask the user for permission
_SUBMIT_KEYS = {"enter", "return", "ctrl+enter", "ctrl+return"}
_TEXT_BOXES = {"Edit", "Document", "ComboBox"}
_OUTBOUND = re.compile(
    r"\b(send|post|publish|submit|reply|tweet|comment|share|buy|pay|purchase|place order|check ?out|transfer)\b", re.I
)
_SEARCH_BOX = re.compile(r"search|address|find|filter|url|go to", re.I)
_PRIVATE = re.compile(
    r"\b(?:net ?banking|(?:online|internet) banking|bank|pay ?pal|google pay|gpay|phonepe|paytm|bhim|razorpay|wallet|checkout|payment|"
    r"1password|bitwarden|lastpass|keepass\w*|password manager|credential manager|zerodha|kite|groww|upstox|binance|coinbase)\b",
    re.I,
)
PILOT = False  # Pilot mode is driving: the pointer glides, and private windows are off limits as well


def HALT() -> bool:
    """Pilot sets this to its stop switch for a run: once true, no more real input."""
    return False


def _risky(combo: str) -> bool:
    """press() takes the keys in any order and spelling, so "f4+alt" and "control+w" count as well."""
    names = {"control": "ctrl", "del": "delete"}
    return frozenset(names.get(k, k) for k in combo.split("+") if k) in _RISKY_SETS


def _hands_off(hwnd: int) -> str:
    """Why this window must not be typed into or clicked, or "" when it may be."""
    size = _user32.GetWindowTextLengthW(hwnd)
    title = ctypes.create_unicode_buffer(size + 1)
    _user32.GetWindowTextW(hwnd, title, size + 1)
    pid = w.DWORD()
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    try:
        exe = psutil.Process(pid.value).name().lower().removesuffix(".exe")
    except psutil.Error:
        exe = ""  # Windows won't say whose it is
    if exe in _COMMAND_APPS or (exe == "explorer" and title.value.strip().lower() == "run"):
        return "I don't type or click in command or system windows, because that could run commands without your approval."
    if exe in _APPROVAL_APPS or re.fullmatch(r"pythonw?[\d.]*|lostvayne", exe):  # the Store's Python is "python3.12"
        return "I won't touch that window: it is where you give permission, so only you may click there."
    if PILOT and _PRIVATE.search(title.value):
        return "I don't operate banking, payment or password windows. Please do that part yourself."
    return ""

_VK = {
    "ctrl": 0x11,
    "control": 0x11,
    "shift": 0x10,
    "alt": 0x12,
    "win": 0x5B,
    "enter": 0x0D,
    "return": 0x0D,
    "esc": 0x1B,
    "escape": 0x1B,
    "tab": 0x09,
    "space": 0x20,
    "backspace": 0x08,
    "delete": 0x2E,
    "del": 0x2E,
    "up": 0x26,
    "down": 0x28,
    "left": 0x25,
    "right": 0x27,
    "pageup": 0x21,
    "pagedown": 0x22,
    "home": 0x24,
    "end": 0x23,
    "insert": 0x2D,
    "printscreen": 0x2C,
}
_VK.update({f"f{i}": 0x6F + i for i in range(1, 13)})

_user32 = ctypes.windll.user32
_kernel32 = ctypes.windll.kernel32


# -- real input --------------------------------------------------------------------


def focus(hwnd: int) -> bool:
    """Bring a window to the foreground reliably.

    Windows only lets the app that owns the foreground take focus. Attaching
    our thread's input to the foreground thread for a moment makes us part of
    that owner, so SetForegroundWindow is honoured (no Alt-key trick needed).
    """
    if _user32.IsIconic(hwnd):
        _user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    fg = _user32.GetForegroundWindow()
    if fg == hwnd:
        return True
    me = _kernel32.GetCurrentThreadId()
    fg_thread = _user32.GetWindowThreadProcessId(fg, None)
    target_thread = _user32.GetWindowThreadProcessId(hwnd, None)
    for t in {fg_thread, target_thread} - {me}:
        _user32.AttachThreadInput(me, t, True)
    try:
        _user32.BringWindowToTop(hwnd)
        _user32.SetForegroundWindow(hwnd)
        _user32.SetFocus(hwnd)
    finally:
        for t in {fg_thread, target_thread} - {me}:
            _user32.AttachThreadInput(me, t, False)
    time.sleep(0.15)
    if _user32.GetForegroundWindow() != hwnd:  # last resort: the Alt-tap unlock
        _user32.keybd_event(0x12, 0, 0, 0)
        _user32.keybd_event(0x12, 0, 2, 0)
        _user32.SetForegroundWindow(hwnd)
        time.sleep(0.15)
    return _user32.GetForegroundWindow() == hwnd


def press(combo: str) -> None:
    """Press e.g. 'f12', 'ctrl+shift+i' with real key events."""
    keys = [k.strip().lower() for k in combo.split("+") if k.strip()]
    vks = []
    for k in keys:
        if k in _VK:
            vks.append(_VK[k])
        elif len(k) == 1 and k.isalnum():
            vks.append(ord(k.upper()))
        else:
            raise ValueError(f"Unknown key: {k}")
    if HALT():
        return
    for vk in vks:
        _user32.keybd_event(vk, 0, 0, 0)
    for vk in reversed(vks):
        _user32.keybd_event(vk, 0, 2, 0)


def _glide(x: int, y: int) -> None:
    """Move the pointer there visibly, so the user sees where it is about to click."""
    pt = (ctypes.c_long * 2)()
    _user32.GetCursorPos(pt)
    x0, y0, steps = pt[0], pt[1], 20
    for i in range(1, steps + 1):
        if HALT():
            return
        k = i / steps
        k = k * k * (3 - 2 * k)
        _user32.SetCursorPos(int(x0 + (x - x0) * k), int(y0 + (y - y0) * k))
        time.sleep(0.015)


def click_at(x: int, y: int, *, double: bool = False, right: bool = False) -> None:
    """Move the real mouse to screen point (x, y) and click."""
    down, up = (0x0008, 0x0010) if right else (0x0002, 0x0004)
    if PILOT:
        _glide(int(x), int(y))
    if HALT():
        return
    _user32.SetCursorPos(int(x), int(y))
    time.sleep(0.05)
    for _ in range(2 if double else 1):
        _user32.mouse_event(down, 0, 0, 0, 0)
        _user32.mouse_event(up, 0, 0, 0, 0)
        time.sleep(0.05)


def type_text(text: str, newline: str = "enter") -> None:
    """Type any Unicode text with real key events (no clipboard involved).

    *newline* is the key a line break becomes: shift+enter where Enter would send.
    """

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", w.WORD),
            ("wScan", w.WORD),
            ("dwFlags", w.DWORD),
            ("time", w.DWORD),
            ("dwExtraInfo", ctypes.POINTER(w.ULONG)),
        ]

    class _U(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("pad", ctypes.c_byte * 32)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", w.DWORD), ("u", _U)]

    for ch in text:
        if HALT():
            return
        if ch == "\n":
            press(newline)
            continue
        for flags in (0x0004, 0x0004 | 0x0002):  # KEYEVENTF_UNICODE (+ KEYUP)
            inp = INPUT(type=1, u=_U(ki=KEYBDINPUT(0, ord(ch), flags, 0, None)))
            _user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
        time.sleep(0.005)


# -- UI Automation -----------------------------------------------------------------


def _window(app: str) -> Any:
    """Top-level window for *app* (process or title match), or the active one."""
    import uiautomation as auto

    want = (app or "").lower().strip().removesuffix(".exe")
    if not want or want in {"active", "current", "this"}:
        return auto.ControlFromHandle(_user32.GetForegroundWindow())
    alias = {
        "edge": "msedge",
        "microsoft edge": "msedge",
        "chrome": "chrome",
        "file explorer": "explorer",
        "explorer": "explorer",
        "settings": "systemsettings",
        "vs code": "code",
        "vscode": "code",
        "calculator": "calculatorapp",
        "notepad": "notepad",
        "terminal": "windowsterminal",
    }.get(want, want)
    hwnd = _find_hwnd(want, alias)
    return auto.ControlFromHandle(hwnd) if hwnd else None


# Enumerating windows through UI Automation took ~4 s per call here; the plain
# Win32 window list is milliseconds. Matches remembered per app name.
_HWNDS: dict[str, int] = {}


def _find_hwnd(want: str, alias: str) -> int | None:
    cached = _HWNDS.get(want)
    if cached and _user32.IsWindow(cached) and _user32.IsWindowVisible(cached):
        return cached
    fg = _user32.GetForegroundWindow()
    exes: dict[int, str] = {}
    best: list[int] = []

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def each(hwnd: int, _lp: int) -> bool:
        n = _user32.GetWindowTextLengthW(hwnd)
        if not n or not _user32.IsWindowVisible(hwnd):
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        _user32.GetWindowTextW(hwnd, buf, n + 1)
        pid = w.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value not in exes:
            try:
                exes[pid.value] = (
                    psutil.Process(pid.value).name().lower().removesuffix(".exe")
                )
            except psutil.Error:
                exes[pid.value] = ""
        exe = exes[pid.value]
        # UWP apps (Calculator, Settings) live in an ApplicationFrameHost window
        # titled with the app's name, so the title match covers them.
        if exe == alias or (alias and alias in exe) or want in buf.value.lower():
            if not best or hwnd == fg:
                best[:] = [hwnd]
        return True

    _user32.EnumWindows(each, 0)
    if best:
        _HWNDS[want] = best[0]
        return best[0]
    return None


_CLICKABLE = {
    "ButtonControl",
    "HyperlinkControl",
    "MenuItemControl",
    "TabItemControl",
    "ListItemControl",
    "CheckBoxControl",
    "RadioButtonControl",
    "TreeItemControl",
    "SplitButtonControl",
    "EditControl",
    "ComboBoxControl",
    "DocumentControl",
}


class _El(NamedTuple):
    name: str
    type: str
    x: int  # screen point to click (centre of the control)
    y: int
    password: bool


# Walking a window's accessibility tree over COM is slow (seconds for big
# apps), so each window is scanned once into plain data and reused for 15 s.
# ponytail: positions can go stale if the window moves within that window of
# time; a name that isn't found triggers one fresh scan.
_CACHE: dict[int, tuple[float, list[_El]]] = {}
_TTL_S = 15


def _snapshot(win: Any, fresh: bool = False) -> list[_El]:
    import uiautomation as auto

    hwnd, now = win.NativeWindowHandle, time.monotonic()
    hit = _CACHE.get(hwnd)
    if hit and not fresh and now - hit[0] < _TTL_S:
        return hit[1]
    els: list[_El] = []
    for ctrl, _depth in auto.WalkControl(win, maxDepth=25):
        if ctrl.ControlTypeName in _CLICKABLE and ctrl.Name:
            r = ctrl.BoundingRectangle
            if r.right <= r.left or r.bottom <= r.top or ctrl.IsOffscreen:
                continue
            kind = ctrl.ControlTypeName.removesuffix("Control")
            els.append(
                _El(
                    ctrl.Name,
                    kind,
                    (r.left + r.right) // 2,
                    (r.top + r.bottom) // 2,
                    kind == "Edit" and bool(getattr(ctrl, "IsPassword", False)),
                )
            )
            if len(els) >= 400:
                break
    _CACHE[hwnd] = (now, els)
    return els


def _elements(win: Any, limit: int = 80) -> list[_El]:
    return _snapshot(win, fresh=True)[:limit]


def _find(win: Any, name: str) -> _El | None:
    want = name.lower().strip()
    for fresh in (False, True):
        exact = partial = None
        for el in _snapshot(win, fresh=fresh):
            label = el.name.lower().strip()
            if label == want:
                exact = el
                break
            if partial is None and want in label:
                partial = el
        if exact or partial:
            return exact or partial
    return None


def _texts(win: Any, limit: int = 15) -> list[str]:
    """Short texts the window shows ("Display is 42"): results are not controls, so they would be invisible."""
    import uiautomation as auto

    if win.ClassName == "Chrome_WidgetWin_1":  # a web page: the browser tools read those
        return []
    out: list[str] = []
    for n, (c, _depth) in enumerate(auto.WalkControl(win, maxDepth=15)):
        if n > 400 or len(out) >= limit:
            break
        name = (c.Name or "").strip()
        if c.ControlTypeName == "TextControl" and len(name) <= 120 and any(ch.isalnum() for ch in name) and name not in out:
            out.append(name)
    return out


def _enter_sends(win: Any) -> str:
    """What Enter here could send or submit, or "".

    In a text box (not a search or address box) Enter sends or submits on a web page, and in an app that
    shows a Send or Post button. Not in Calculator, a list, a search box or Notepad.
    ponytail: goes by names, so an app without a visible Send button slips through.
    """
    import uiautomation as auto

    f = auto.GetFocusedControl()
    if f is None or f.ControlTypeName not in ("EditControl", "DocumentControl"):
        return ""
    name = (f.Name or "").strip()
    if _SEARCH_BOX.search(name):
        return ""
    if win.ClassName == "Chrome_WidgetWin_1":  # a browser, or an app made like one
        if f.ControlTypeName == "DocumentControl" and name and name in (win.Name or ""):
            return ""  # the page itself, not a box in it
        return f"the text box “{name[:40]}”" if name else "this text box"
    send = next((e.name for e in _snapshot(win) if e.type not in _TEXT_BOXES and _OUTBOUND.search(e.name)), "")
    return f"the “{send[:40]}” button" if send else ""


# -- tools -------------------------------------------------------------------------


def run(name: str, args: dict[str, Any], said: str) -> Any:
    return on_uia_thread(_run, name, args, said)


def _run(name: str, args: dict[str, Any], said: str) -> Any:
    import uiautomation as auto

    with auto.UIAutomationInitializerInThread():
        app = str(args.get("app", "") or "")
        if name == "desktop_keys":
            combo = str(args.get("keys", "")).strip().lower().replace(" ", "")
            if _risky(combo):
                if combo == "ctrl+w":
                    return {
                        "confirm": f"Close the current tab in {app or 'the front window'}? Say yes to close it, or cancel.",
                        "action": "keys",
                        "args": {"keys": combo, "app": app},
                    }
                return {
                    "confirm": f"I'm about to press {combo} in {app or 'the active window'}. That can close or delete "
                    "things. Say yes to press it, or cancel.",
                    "action": "keys",
                    "args": {"keys": combo, "app": app},
                }
            if combo in _SUBMIT_KEYS and (win := _window(app)) is not None:
                if why := _hands_off(win.NativeWindowHandle):
                    return why
                focus(win.NativeWindowHandle)
                if why := _enter_sends(win):
                    return {
                        "confirm": f"I'm about to press {combo} in {win.Name}. With {why} there, that may send "
                        "or submit what is typed. Say yes to press it, or cancel.",
                        "action": "keys",
                        "args": {"keys": combo, "app": app},
                    }
            return _execute("keys", {"keys": combo, "app": app})

        win = _window(app)
        if win is None:
            return f"I can't see a window for {app}. Is it open?"

        if name == "desktop_elements":
            if PILOT and (why := _hands_off(win.NativeWindowHandle)):
                return why  # not even read: Pilot's model is online
            items = [{"name": e.name[:60], "type": e.type} for e in _elements(win)]
            page = {"window": win.Name, "elements": items}
            if PILOT and (texts := _texts(win)):
                page["text"] = texts
            return {"page": page}  # untrusted, like a web page

        if why := _hands_off(win.NativeWindowHandle):
            return why

        if name == "desktop_click":
            target = str(args.get("name", "")).strip()[:100]
            ctrl = _find(win, target) if target else None
            if ctrl is None:
                return f"I couldn't find “{target}” in {win.Name}. Try desktop_elements to see what's there."
            payload = {
                "name": target,
                "app": app,
                "double": bool(args.get("double")),
                "right": bool(args.get("right")),
            }
            if _RISKY.search(ctrl.name or target):
                return {
                    "confirm": f"I'm about to click “{ctrl.name}” in {win.Name}. That may delete, send, buy, install "
                    "or change something. Say yes to click it, or cancel.",
                    "action": "click",
                    "args": payload,
                }
            return _execute("click", payload)

        if name == "desktop_type":
            text, field = (
                str(args.get("text", ""))[:2000],
                str(args.get("field", "") or "").strip(),
            )
            if re.search(r"pass(word|code)|\bpin\b|otp|cvv|card number", field, re.I):
                return "I don't type passwords, PINs, codes or card numbers. Please type that yourself."
            if field:
                ctrl = _find(win, field)
                if ctrl is None:
                    return f"I couldn't find a field called {field} in {win.Name}."
                if ctrl.password:
                    return "That's a password field, so I won't type into it. Please type it yourself."
                focus(win.NativeWindowHandle)
                click_at(ctrl.x, ctrl.y)
            elif not focus(win.NativeWindowHandle):
                return f"Windows wouldn't let me focus {win.Name}."
            focused = auto.GetFocusedControl()
            if focused is not None and getattr(focused, "IsPassword", False):
                return "The focused field is a password field, so I won't type into it."
            if PILOT and any(e.password for e in _snapshot(win)):
                return "I won't type here: a password field is on the screen. Please do that part yourself."
            # Where the keys really go, which another window may have taken over by now.
            if why := _hands_off(_user32.GetForegroundWindow()):
                return why
            # A line break must not send a half-typed message.
            type_text(text, "shift+enter" if "\n" in text and _enter_sends(win) else "enter")
            return f"Typed into {field or win.Name}."

    return f"Unknown desktop tool {name}"


def execute(action: str, args: dict[str, Any]) -> str:
    """Run an action the user approved."""
    return on_uia_thread(_execute, action, args)


def _execute(action: str, args: dict[str, Any]) -> str:
    import uiautomation as auto

    with auto.UIAutomationInitializerInThread():
        win = _window(args.get("app", ""))
        if action == "keys":
            if win is not None and not focus(win.NativeWindowHandle):
                return f"Windows wouldn't let me focus {win.Name}."
            if why := _hands_off(_user32.GetForegroundWindow()):
                return why
            press(args["keys"])
            if args["keys"] == "ctrl+w":
                return "Closed the tab. Say reopen tab to get it back."
            return f"Pressed {args['keys']}" + (
                f" in {win.Name}." if win is not None else "."
            )
        if action == "click":
            if win is None:
                return "That window is gone."
            ctrl = _find(win, args["name"])
            if ctrl is None:
                return f"“{args['name']}” is no longer there."
            if why := _hands_off(win.NativeWindowHandle):
                return why
            focus(win.NativeWindowHandle)
            click_at(
                ctrl.x,
                ctrl.y,
                double=args.get("double", False),
                right=args.get("right", False),
            )
            return f"Clicked “{ctrl.name}” in {win.Name}."
    return f"Unknown desktop action {action}"


if __name__ == "__main__":  # read-only self-check: what's in the active window?
    import uiautomation as auto

    with auto.UIAutomationInitializerInThread():
        win = _window("")
        print("active window:", win.Name if win else None)
        print([e.name for e in _elements(win, 15)] if win else [])
        print(
            "press parse:",
            [k for k in ("f12", "ctrl+shift+i", "alt+f4")],
            "risky alt+f4:",
            "alt+f4" in _RISKY_KEYS,
        )
