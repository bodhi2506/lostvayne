"""Lets the user hand a task to Hermes Agent by voice: "ask Hermes to ...".

Hermes (github.com/NousResearch/hermes-agent) is a separate program. Lostvayne
starts it on demand and talks to it over ACP, JSON messages on its standard input
and output. The same rules as for Claude tasks apply:

* it may change files anywhere on the E: drive (the user's choice, 25 Dec 2026), but not its own
  rules, Lostvayne's program, the skills or key files; an existing file is copied to
  its work folder/_before-changes first, and programs and scripts need a click;
* each thing it asks permission for is shown in full and allowed once, by a click;
* commands on Claude mode's never-run list are refused without asking.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

from ultron.server import claude_mode as cm
from ultron.server.ultron_safety import log_action, redact

logger = logging.getLogger(__name__)

TIMEOUT_S = 30 * 60
TITLE = "Lostvayne - allow Hermes to do this?"
_NAME = r"(?:hermes|hermies|hermis|her mes|ermes|harmes)"
_ASK = re.compile(
    rf"^\W*(?:(?:please|can you|could you)\s+)*(?:(?:ask|tell|let|have|get|use)\s+{_NAME}\s+(?:agent\s+)?(?:to\s+|for\s+)?"
    rf"|{_NAME}\s*[,:]\s*)(?P<task>.+)$",
    re.I | re.S,
)
_STOP = re.compile(rf"^\W*(?:cancel|stop|abort|kill)\s+(?:the\s+)?{_NAME}(?:'s)?(?:\s+(?:task|job|work))?\W*$", re.I)
_STATUS = re.compile(rf"^\W*(?:what(?:'s| is) {_NAME} doing|{_NAME} status|is {_NAME} (?:done|finished|working))\W*$", re.I)


class _State:
    busy = False
    cancelled = False
    task = ""
    proc: subprocess.Popen | None = None
    session = ""  # the last conversation, so "ask Hermes to change that" has context
    used = 0.0


KEEP_S = 45 * 60  # after this long, a new request starts a new conversation
_lock = threading.RLock()


def home() -> Path:
    return Path(os.environ.get("ULTRON_HERMES_HOME") or os.environ.get("HERMES_HOME") or Path.home() / ".hermes")


def exe() -> str | None:
    for name in ("hermes.exe", "hermes.cmd"):
        if (home() / "bin" / name).is_file():
            return str(home() / "bin" / name)
    return shutil.which("hermes")


def folder() -> Path:
    return Path(os.environ.get("ULTRON_HERMES_FOLDER") or Path.home() / "Lostvayne-work")


def reach() -> Path:
    """Where Hermes may change files. New files go to folder() unless the user says otherwise."""
    return Path(os.environ.get("ULTRON_HERMES_REACH") or "E:/")


def backups() -> Path:
    return folder() / "_before-changes"


def _off_limits() -> list[Path]:
    """What keeps Hermes in check, and what other assistants follow: never its to change."""
    app = Path(__file__).resolve().parents[3]
    return [home(), app, backups(), *(Path(p) for p in os.environ.get("ULTRON_KEEP_OUT", "").split(";") if p)]


# The same places in a command, however they are written. A refused edit must not
# come back as "echo ... >> <its own settings>", waiting for a tired click.
_OFF_LIMITS_CMD = re.compile(
    r"(?:\b[a-z]:|/[a-z]|\.\.)[\\/]+(?:[\w .-]+[\\/]+)*(?:hermes|openultron|lostvayne(?![\w-])|claude-skills-(?:library|repos)|_before-changes)\b"
    r"|\bhermes_home\b|\.openultron\b|\bhermes(?:\.exe)?\s+(?:config|approvals|plugins|setup|update|uninstall|tools)\b",
    re.I,
)


def _names_a_limit(command: str) -> bool:
    """Whatever the protected folders are called on this PC: a command that goes into one is refused."""
    names = {re.escape(d.name) for d in _off_limits() if d.name}
    return bool(re.search(rf"[\\/](?:{'|'.join(names)})(?![\w.-])", command, re.I))


_KEY_FILE = re.compile(
    r"^\.env(?:\..*|rc)?$|^\.encryption-key|^cloud-keys|^id_(?:rsa|dsa|ecdsa|ed25519)|^\.?credentials|\.(?:pem|key|pfx|p12|kdbx|ppk)$", re.I
)
_RUNS = {".exe", ".dll", ".msi", ".bat", ".cmd", ".ps1", ".psm1", ".vbs", ".wsf", ".scr", ".com", ".lnk", ".url", ".reg", ".hta", ".sys"}
BACKUP_MB = 50


def _real(path: str, work: Path) -> Path | None:
    """The file a request means, or None when the path is anything but plain."""
    path = re.sub(r"^/([a-zA-Z])/", r"\1:/", path.strip())
    if not path or re.search(r"[%$~*?<>|\"\r\n]", path.replace("$RECYCLE", "")) or path.startswith(("/", "\\")):
        return None
    if ":" in (path[2:] if re.match(r"[A-Za-z]:[\\/]", path) else path):  # "C:x" or a hidden stream
        return None
    try:
        return (Path(path) if Path(path).is_absolute() else work / path).resolve()
    except (OSError, ValueError):
        return None


def _judge(path: Path, work: Path) -> str:
    """"yes", "ask" (a click) or "no" for changing this file."""
    if not cm._inside(str(path), reach()) or not cm.decide("Write", {"file_path": str(path)}, reach())[0]:
        return "no"
    parts = {x.lower() for x in path.parts}
    if any(cm._inside(str(path), d) for d in _off_limits()) or parts & {"$recycle.bin", "system volume information"}:
        return "no"
    if _KEY_FILE.search(path.name):
        return "no"
    if path.suffix.lower() in _RUNS and not cm._inside(str(path), work):
        return "ask"
    if path.is_file() and path.stat().st_size > BACKUP_MB * 2**20:
        return "ask"  # too big to copy first
    return "yes"


def _keep_copy(path: Path) -> None:
    """Save the present version of a file that is about to change."""
    if path.is_file() and path.stat().st_size <= BACKUP_MB * 2**20:
        where = backups() / time.strftime("%Y-%m-%d %H.%M.%S") / Path(*path.parts[1:])
        n = 1
        while where.exists():
            n += 1
            where = where.with_name(f"{path.stem} ({n}){path.suffix}")
        where.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, where)


def _env(work: Path) -> dict[str, str]:
    # Claude mode's list already leaves out this app's own keys and settings.
    return {
        **cm._env(),
        "HERMES_HOME": str(home()),
        "HERMES_WRITE_SAFE_ROOT": f"{reach()};{home()}",
        "PYTHONUTF8": "1",
    }


# -- permission --------------------------------------------------------------------------


_PATCHED = re.compile(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to):[ \t]*(.+?)[ \t]*$", re.M)


def _edited(call: dict[str, Any]) -> list[str]:
    """Every file an edit request touches; empty when that isn't clear."""
    paths = [str(c.get("path") or "") for c in call.get("content") or [] if isinstance(c, dict) and c.get("type") == "diff"]
    raw = call.get("rawInput") if isinstance(call.get("rawInput"), dict) else {}
    args = raw.get("arguments") if isinstance(raw.get("arguments"), dict) else {}
    body = str(args.get("patch") or "")
    if args.get("path"):
        paths.append(str(args["path"]))
    if body:
        named = _PATCHED.findall(body)
        if not named:
            return []
        paths += named
    return [] if "" in paths else paths


def _readable(call: dict[str, Any]) -> str | None:
    """The request in full and in plain text, or None when part of it is missing.

    Hermes sends 'terminal {"command": "..."}' with everything escaped, and cuts long
    ones short. A cut or garbled request can't be judged, by the user or by a rule."""
    raw = call.get("rawInput")
    command = str(raw.get("command") or "") if isinstance(raw, dict) else ""
    if not command.strip() or re.search(r"\u2026 ?\(\d+ chars\)\s*$", command):
        return None
    m = re.match(r"^([\w.-]+) (\{.*)$", command, re.S)
    if not m:
        about = str(raw.get("description") or "").strip()  # Hermes's own warning about a risky command
        return f"{about}\n\n{command}".strip()
    try:
        args = json.loads(m.group(2))
    except ValueError:
        return None
    main = next((k for k in ("command", "code") if isinstance(args.get(k), str)), None)
    rest = {k: v for k, v in args.items() if k != main}
    lines = [{"terminal": "Run a command:", "execute_code": "Run this Python code:"}.get(m.group(1), f"Use {m.group(1)}:")]
    if main:
        lines.append(args[main])
    if rest:
        lines.append("With: " + ", ".join(f"{k} = {v}" for k, v in rest.items()))
    return "\n".join(lines)


def _edit_allowed(paths: list[str], work: Path) -> bool:
    files = [_real(p, work) for p in paths]
    verdicts = {_judge(f, work) if f else "no" for f in files} or {"no"}
    ok = "no" not in verdicts
    if ok and "ask" in verdicts:
        cm._say("Hermes needs your permission. Please check the pop-up.")
        shown = "\n".join(dict.fromkeys(str(f) for f in files))
        ok = len(shown) <= 1800 and cm._click_ok(
            TITLE,
            f"Hermes wants to change this file. It is a program or script, or too big to back up first:\n\n{shown}\n\n"
            "OK = allow it once. Cancel = don't allow it.",
        )
    if ok:
        try:
            for f in dict.fromkeys(files):
                _keep_copy(f)
        except OSError as exc:  # no copy, no change
            logger.warning("Could not back up before an edit: %s", type(exc).__name__)
            ok = False
    log_action("hermes", "edit", {"files": paths}, "allowed" if ok else "refused")
    return ok


def allowed(call: dict[str, Any], work: Path) -> bool:
    if call.get("kind") == "edit":
        return _edit_allowed(_edited(call), work)
    text = _readable(call)
    if text is None or len(text) > 1800:
        log_action("hermes", "command_blocked", {"request": str(call.get("title"))[:500]}, "can't be shown in full")
        return False
    if cm._NEVER_RUN.search(text) or _OFF_LIMITS_CMD.search(text) or _names_a_limit(text):
        log_action("hermes", "command_blocked", {"request": text[:500]}, "blocked by rule")
        return False
    cm._say("Hermes needs your permission. Please check the pop-up.")
    ok = cm._click_ok(
        TITLE, f"Hermes wants to do this in {work}\n\n{text}\n\nOK = allow it once. Cancel = don't allow it."
    )
    log_action("hermes", "command", {"request": text, "folder": str(work)}, "approved" if ok else "refused")
    return ok


def _answer(params: dict[str, Any], work: Path) -> dict[str, Any]:
    options = params.get("options") or []

    def option(kind: str) -> str | None:
        return next((o.get("optionId") for o in options if o.get("kind") == kind), None)

    try:
        ok = allowed(params.get("toolCall") or {}, work)
    except Exception:
        logger.exception("Permission check failed")
        ok = False
    chosen = option("allow_once") if ok else option("reject_once")  # never "always"
    return {"outcome": {"outcome": "selected", "optionId": chosen} if chosen else {"outcome": "cancelled"}}


# -- conversation ---------------------------------------------------------------------------


class HermesError(RuntimeError):
    pass


class _Talk:
    """One ACP conversation: a request at a time, answering what the agent asks meanwhile."""

    def __init__(self, proc: subprocess.Popen, work: Path) -> None:
        self.proc, self.work, self.n = proc, work, 0
        self.updates = cm._Updates()
        self.reply = ""  # words since the last action: at the end, the answer
        self.live = False  # until the task is sent, updates are only old history

    def _send(self, obj: dict[str, Any]) -> None:
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", **obj}) + "\n")
        self.proc.stdin.flush()

    def ask(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        self.n += 1
        me = self.n
        self._send({"id": me, "method": method, "params": params})
        for line in self.proc.stdout:
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if not isinstance(msg, dict):
                continue
            if "method" in msg and "id" in msg:  # the agent asks us something
                if msg["method"] == "session/request_permission":
                    self.updates.last = time.time() + cm.POPUP_S
                    self._send({"id": msg["id"], "result": _answer(msg.get("params") or {}, self.work)})
                    self.updates.last = time.time()
                else:
                    self._send({"id": msg["id"], "error": {"code": -32601, "message": "Not available here"}})
            elif msg.get("method") == "session/update":
                self._heard((msg.get("params") or {}).get("update") or {})
            elif msg.get("id") == me:
                if "error" in msg:
                    raise HermesError(str((msg["error"] or {}).get("message") or "unknown error")[:300])
                return msg.get("result") or {}
        raise HermesError("it closed before finishing")

    def _heard(self, u: dict[str, Any]) -> None:
        if not self.live:
            return
        kind = u.get("sessionUpdate")
        if kind == "agent_message_chunk":
            self.reply += str((u.get("content") or {}).get("text") or "")
        elif kind == "tool_call":
            said, self.reply = self.reply.strip(), ""
            self.updates.doing = "working on: " + re.sub(r"\s+", " ", str(u.get("title") or "the task"))[:80]
            if said:  # words before an action are progress, not the answer
                self.updates.text = said
                if time.time() - self.updates.last >= self.updates.GAP:
                    self.updates.speak(said)


def _run(task: str, work: Path) -> str:
    program = exe()
    if program is None:
        return "Hermes is not installed on this PC."
    with _lock:
        if _State.cancelled:
            return "Hermes's task was cancelled."
        proc = _State.proc = subprocess.Popen(  # nosemgrep -- fixed program and arguments, no shell
            [program, "acp"], cwd=work, env=_env(work), creationflags=cm._NOWIN, encoding="utf-8", errors="replace",
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=1,
        )  # fmt: skip
    late = threading.Event()

    def stop() -> None:
        late.set()
        cm._kill(proc)

    clock = threading.Timer(TIMEOUT_S, stop)
    clock.daemon = True
    clock.start()
    talk = _Talk(proc, work)
    problem = ""
    try:
        talk.ask(
            "initialize",
            {"protocolVersion": 1, "clientCapabilities": {"fs": {"readTextFile": False, "writeTextFile": False}, "terminal": False}},
        )
        where = {"cwd": str(work), "mcpServers": []}
        session = _State.session if time.time() - _State.used < KEEP_S else ""
        if session:
            try:
                talk.ask("session/load", {"sessionId": session, **where})
            except HermesError:  # gone: start afresh
                session = ""
        if not session:
            session = talk.ask("session/new", where).get("sessionId")
        _State.session, _State.used = session, time.time()
        talk.reply, talk.updates.text, talk.updates.doing = "", "", ""  # drop what loading replayed
        talk.live = True
        talk.ask("session/prompt", {"sessionId": session, "prompt": [{"type": "text", "text": f"{task}\n\n({_BRIEF})"}]})
    except (HermesError, OSError) as exc:
        problem = str(exc)
    finally:
        clock.cancel()
        talk.updates.over.set()
        try:
            proc.stdin.close()
            proc.wait(10)
        except (OSError, subprocess.TimeoutExpired):
            cm._kill(proc)
    if _State.cancelled:
        return "Hermes's task was cancelled. Some files may already be changed."
    if late.is_set():
        return "Hermes ran out of time, so I stopped it. Some files may already be changed."
    if problem:
        logger.warning("Hermes failed: %s", redact(problem))
        return f"Hermes ran into a problem: {problem}."
    return f"Hermes is done. {talk.reply.strip()}"


_BRIEF = (
    "Asked by voice through the Lostvayne assistant. You may read and change files anywhere on the E: drive. Put new files "
    "in the current folder unless the user names another place, change only what the task needs, and use full paths outside "
    "the current folder. Use whichever of your skills fit, "
    "without being told. Read and write files with your file tools: those need no permission, while every "
    "terminal command or script needs a click from the user, so use those only when nothing else works. If something is refused, say so and stop: never try it another way. Before each new stage write one plain spoken sentence about what you are doing. Finish with a "
    "plain summary of at most three short sentences, no markdown, because it is read aloud."
)


def _work(task: str, work: Path) -> None:
    try:
        result = _run(task, work)
    except Exception as exc:
        logger.exception("Hermes task failed")
        result = f"I couldn't run Hermes: {type(exc).__name__}."
    result = redact(result)
    log_action("hermes", "hermes_task", {"folder": str(work), "task": task}, result)
    with _lock:
        _State.proc, _State.busy = None, False
    short = re.sub(r"\s+", " ", re.sub(r"[*`#]+", "", result)).strip()
    if len(short) > 420:
        cut = short.rfind(". ", 0, 420)
        short = short[: cut + 1 if cut > 80 else 420].strip() + " The rest is in the activity log."
    cm._say(short)


def handle(said: str) -> str | None:
    """Lostvayne's reply when this sentence is for Hermes, else None."""
    said = cm._WAKE.sub("", said.strip()).strip()
    with _lock:
        if _STATUS.match(said):
            return f"Hermes is working on: {_State.task[:120]}" if _State.busy else "Hermes is idle."
        if _STOP.match(said):
            if not _State.busy:
                return "Hermes has no task running."
            _State.cancelled = True
            if _State.proc is not None:
                cm._kill(_State.proc)
            return "Cancelling Hermes's task."
        m = _ASK.match(said)
        if not m:
            return None
        task = m.group("task").strip()
        if len(task.split()) < 2:
            return "What should Hermes do? Say it in a full sentence."
        if exe() is None:
            return "Hermes is not installed on this PC yet."
        if _State.busy:
            return f"Hermes is still working on: {_State.task[:120]}"
        work = folder()
        if not work.is_dir() or not cm.is_allowed(work) or cm.refuse_reason(work):
            return f"Hermes may only work in {work.name}, and that folder isn't approved yet."
        _State.busy, _State.cancelled, _State.task = True, False, task
        threading.Thread(target=_work, args=(task, work), daemon=True, name="hermes-task").start()
        slow = "" if time.time() - _State.used < 9 * 60 else " It takes about a minute to wake up."
        return f"Passing that to Hermes, sir.{slow}"
