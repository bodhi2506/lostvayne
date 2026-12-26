"""Does finding a file by voice really work without the internet? Run this with Wi-Fi off:

    .venv/Scripts/python.exe scripts/offline_check.py

It lets Windows speak a few sentences into a file (not out loud), has them recognised on this PC, and looks for test files in
a temporary folder, through the same two addresses the Lostvayne window uses. It also watches that no other window moves,
hides or loses the keyboard. With the internet on it refuses, because then it would prove nothing. "--rehearse" runs it anyway.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as w
import io
import logging
import os
import socket
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
FILES = ("Budget 2026.xlsx", "Holiday plan.docx", "Letter to Maria version 1.docx", "Letter to Maria version 2.docx", "cloud-keys.env")


def online() -> bool:
    for host in ("1.1.1.1", "8.8.8.8"):
        try:
            socket.create_connection((host, 443), 2).close()
            return True
        except OSError:
            pass
    return False


def windows() -> tuple[int, dict[int, tuple]]:
    """Which window has the keyboard, and for each open one whether it is minimised and where it is. No titles."""
    u, out = ctypes.windll.user32, {}

    @ctypes.WINFUNCTYPE(ctypes.c_bool, w.HWND, w.LPARAM)
    def each(h, _):
        if u.IsWindowVisible(h) and u.GetWindowTextLengthW(h):
            r = w.RECT()
            u.GetWindowRect(h, ctypes.byref(r))
            out[h] = (bool(u.IsIconic(h)), r.left, r.top, r.right, r.bottom)
        return True

    u.EnumWindows(each, 0)
    return u.GetForegroundWindow(), out


def last_input() -> int:
    """When the mouse or the keyboard was last touched."""

    class Info(ctypes.Structure):
        _fields_ = [("size", w.UINT), ("tick", w.DWORD)]

    i = Info(8, 0)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(i))
    return i.tick


def main() -> int:
    rehearsal = "--rehearse" in sys.argv
    if online() and not rehearsal:
        print("The internet is still on. Switch Wi-Fi off (and unplug the cable), then run this again.")
        return 2
    logging.disable(logging.WARNING)
    with tempfile.TemporaryDirectory(prefix="lostvayne-check-") as tmp:
        for name in FILES:
            (Path(tmp) / name).write_text("test", encoding="utf-8")
        for line in (Path(__file__).resolve().parents[1] / "env" / "settings.env").read_text(encoding="utf-8").splitlines():
            key, eq, value = line.strip().partition("=")  # only the places on this PC; the file with the keys is not read
            if eq and not key.startswith("#"):
                os.environ.setdefault(key.strip(), value.strip())
        os.environ["ULTRON_FIND_FOLDER"] = tmp
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from ultron import parakeet
        from ultron.server.api_routes import speech_router
        from ultron.server.ultron_brain import ultron_router
        from ultron.ultron_voice import _windows, wav_bytes

        print("Loading the speech recognition of this PC...")
        if parakeet.shared() is None:
            print("The speech recognition was not found. env/settings.env must name its folder: ULTRON_PARAKEET_DIR=...")
            return 2
        app = FastAPI()
        app.state.speech_backend = object()  # only asked when the recognition of this PC is missing
        app.include_router(ultron_router)
        app.include_router(speech_router)
        web, bad = TestClient(app, base_url="http://127.0.0.1:8010"), 0

        def hear(sentence: str) -> str:
            sound = wav_bytes(_windows(sentence, 0), 22050) if sentence else wav_bytes(__import__("numpy").zeros(22050, "float32"), 22050)
            return web.post("/v1/speech/transcribe", files={"file": ("a.wav", io.BytesIO(sound), "audio/wav")}).raise_for_status().json()["text"]

        def ask(**body: object) -> dict:
            return web.post("/v1/ultron/find", json=body).raise_for_status().json()

        def check(what: str, ok: bool, more: str = "") -> None:
            nonlocal bad
            bad += not ok
            print(f"  {'ok  ' if ok else 'FAIL'} {what}{'  ' + more if more else ''}")

        print("Please don't touch the mouse or the keyboard for half a minute.")
        time.sleep(2)
        before, touched, started = windows(), last_input(), time.time()
        said = hear("Find the holiday plan file.")
        a = ask(said=said)
        check("a clear name is found", a["state"] == "done" and [f["name"] for f in a["files"]] == ["Holiday plan.docx"], f"heard: {said}")
        said = hear("Find the file called budget twenty twenty six.")
        a = ask(said=said)
        check("a number in the name", a["state"] == "done" and [f["name"] for f in a["files"]] == ["Budget 2026.xlsx"], f"heard: {said}")
        said = hear("Find the letter to Maria file.")
        a = ask(said=said)
        check("two similar names are a question", a["state"] == "clarifying" and len(a["files"]) == 2, f"heard: {said}")
        said = hear("The second one.")
        a = ask(said=said)
        check("the answer picks one", a["state"] == "done" and [f["name"] for f in a["files"]] == ["Letter to Maria version 2.docx"], f"heard: {said}")
        a = ask(said=hear("Find the letter to Maria file."))
        check("cancel ends it", ask(cancel=True)["state"] == "idle" and ask(id=a["id"], pick=1)["state"] == "idle", "and a late answer does nothing")
        check("silence finds nothing", ask(said=hear(""))["state"] == "idle")
        said = hear("Find the file.")
        check("without a name it asks again", ask(said=said)["state"] == "clarifying", f"heard: {said}")
        ask(cancel=True)
        check("a place is refused", ask(said="find the file called ..\\..\\Windows\\win.ini")["state"] == "blocked")
        check("key files stay hidden", not ask(said="find the cloud keys file")["files"])
        ask(cancel=True)
        from ultron import ultron_voice

        t = time.time()
        sound, rate = ultron_voice.synth(ultron_voice.private("The letter to your landlord is open."))
        heard = web.post("/v1/speech/transcribe", files={"file": ("a.wav", io.BytesIO(wav_bytes(sound, rate)), "audio/wav")}).json()["text"]
        kind = "Kitten" if rate == 24000 else "Windows"
        check(f"this PC speaks by itself ({kind})", "landlord" in heard.lower(), f"{time.time() - t:.1f} s, heard: {heard}")
        after = windows()
        moved = [h for h, was in before[1].items() if h in after[1] and after[1][h] != was]
        steady = before[0] == after[0] and not moved
        check("no window moved, hid or lost the keyboard", steady, "" if steady else "(you used the PC meanwhile: please run it again)" if last_input() != touched else "(nobody touched the PC)")
        if not rehearsal:
            check("the internet stayed off", not online())
        print(f"{'REHEARSAL, with the internet on: ' if rehearsal else ''}{'everything passed' if not bad else f'{bad} failed'} in {time.time() - started:.0f} s")
        return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
