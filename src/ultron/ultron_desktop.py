"""Lostvayne desktop app: a tray icon that keeps Lostvayne running in the background
and always listening for "Lostvayne".

Run:  .venv\\Scripts\\pythonw.exe -m ultron.ultron_desktop
(the tray menu can also make it start with Windows).

Privacy by design:
- Microphone audio never leaves this PC. The wake word (openWakeWord) and
  speech-to-text (faster-whisper) both run locally. Only the sentence you say
  after "Lostvayne" is sent, as text, to the Lostvayne server on 127.0.0.1.
- After a reply Lostvayne listens for a follow-up for a few seconds only, so
  nearby conversation isn't transcribed and sent to the cloud.
- "Private voice" in the tray speaks with the offline Windows voice, so reply
  text isn't sent to Microsoft's online neural voice either.
- The mic pauses while the HUD page is listening (no double answers), and
  "Listening" in the tray turns it off completely.
"""

from __future__ import annotations

import collections
import difflib
import ctypes
import logging
import os
import queue
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np

from ultron.core.paths import get_config_dir, keys_file
from ultron.parakeet import load as load_parakeet
from ultron.parakeet import transcribe as parakeet_transcribe
from ultron.safe_file import read_json, write_json
from ultron import speaker, turn
from ultron.open_ear import Microphone, is_voice, join_tail
from ultron.circle import wanted
from ultron.hold_keys import HoldKeys
from ultron.speech_learn import Learner, call_me
from ultron.ultron_voice import PRIVATE, expect, private

ROOT = Path(__file__).resolve().parents[2]
HOME_DIR = get_config_dir()
KEYS = keys_file()
SETTINGS = HOME_DIR / "desktop.json"
API = "http://127.0.0.1:8000"
HUD_PORT = 5173  # ensure_services moves API/HUD to free ports if other apps hold these
HUD = "http://localhost:5173/lostvayne"  # vite binds IPv6 localhost; 127.0.0.1 gives a network error
SR = 16000
CHUNK = 1280  # 80 ms, openWakeWord's frame size
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

log = logging.getLogger("ultron.desktop")
_HTTP = httpx.Client()  # shared: a new client per request costs ~0.4 s here

_DEFAULTS = {
    "listening": True,
    "private_voice": False,
    "mic": "",
    "voice": "",  # "" = Lostvayne voice
    "wake_threshold": 0.5,
    "follow_up_s": 8,
    "pause_s": 0.8,
    "clap": True,  # two claps wake it
    "orb": "dragon",  # or "classic"
    "ack": True,  # chime + "One moment, sir" while the answer is on its way
}
_HALLUCINATION = re.compile(
    r"^\W*(thank you|thanks for watching|you|bye|\.+|okay)\W*$", re.I
)
_STOP = re.compile(
    r"^\W*(stop|wait|enough|quiet|shut up|cancel|ruko|bas|chup)\b\W*$", re.I
)
# "Stop" in a longer burst: over Lostvayne's own voice it rarely arrives alone.
_STOP_WORD = re.compile(r"\b(stop|enough|shut up|ruko|bas|chup)\b", re.I)
# "Wait a sec": you talk to somebody else. Not "one moment", which is what Lostvayne itself says.
_T = r"(?:secs?|seconds?|mins?|minutes?|bit|while)"
_HOLD = re.compile(
    r"^\W*(?:(?:hey|okay|ok|oh|please|sorry|just|no|lost ?(?:vein|vayne))\W+)*"
    rf"(?:wait(?: (?:a|one|for a|just a) (?:{_T}|moment))?|hold on(?: (?:a|one|for a) (?:{_T}|moment))?|hang on(?: (?:a|one) (?:{_T}|moment))?"
    rf"|(?:one|just a|just one) {_T}|just a moment|give me (?:a|one) (?:{_T}|moment)|ek (?:sec|second|min|minute)(?: ruko)?|(?:zara )?ruko(?: zara| ek minute)?"
    r"|i'?m (?:talking|speaking) to (?:someone|somebody)(?: else)?|(?:i'?m )?not (?:talking to )?you)"
    r"(?:\W+(?:please|sir|lost ?(?:vein|vayne)|wait|now))*(?:\W+[a-z]{3,12})?\W*$",  # the last word may be a name
    re.I,
)
_BACK = re.compile(
    r"^\W*(?:(?:okay|ok|hey|alright|right|so|yes|yeah)\W+)*(?:i'?m back|i am back|(?:please )?(?:continue|resume|carry on|go on)|you can (?:continue|listen|go on)"
    r"|where were we|back to (?:you|it))\b.{0,24}$",
    re.I,
)
HOLD_S = 900  # an interrupted question is taken up again for this long
_CHANGED_MIND = re.compile(r"[.!?,]\s*(?:no,? )?(?:stop|never ?mind|forget it|leave it)\W*$", re.I)  # "Tell me a story. Stop."
# Said to nobody in particular. Only an answer when Lostvayne has just asked for a yes or no.
_FILLER = re.compile(
    r"^\W*(?:(?:yes|yeah|yep|yup|no|nope|nah|okay|ok|sure|thanks|thank you|bye|hello|hi|hey|oh|my god|wow|hmm+|uh|um|ah|right|alright|"
    r"well|good|fine|sorry|i'm sorry|please|sir)\b\W*)+$",
    re.I,
)
_YES_NO = re.compile(
    r"\bsay (?:yes|send|open)\b|(?:^|[,;] ?)(?:so |and |or )?(?:do|does|did|shall|should|would|will|can|could|may|is|are|was|were|want|ready|have|has)\b[^?]*\?$",
    re.I,
)
ECHO_S = 0.5  # the room and the sound card go on for a moment after the last word
FOLLOW_UPS = 6  # so many questions without the name; then it wants to be called again
# A complete answer by itself: act on it at once, without waiting for a longer pause.
_QUICK = re.compile(
    r"^\W*(?:(?:yes|yeah|yep|yup|no|nope|nah|okay|ok|sure|stop|cancel|go ahead|proceed|continue|do it|send it|open it|"
    r"start|confirm|please|sir|haan?|nahi|theek hai)\b\W*)+$",
    re.I,
)
_ASKED = re.compile(r"(?:\?|\bsay (?:yes|send|open)\b[^.?!]*[.!]?)\s*$", re.I)  # Lostvayne's last words want an answer
ANSWER_S = 60  # how long a plain "yes" is accepted without the name after such a question
# ponytail: speech-to-text spellings of "Lostvayne"; add more here if it misses you.
# The name is said "lost vein"; these are the ways recognizers write it down.
_ULTRON = r"((?:lost|loss|lust|last) ?(?:vayne|vein|veins|vain|vane|vayn|vien|vin|wayne|bane))"
# "vein" often comes out as "win" or "wing"; that only counts as the first words
# spoken, so "we lost when it rained" does not wake it.
_SOFT = r"(?:(?:lost|loss) ?(?:fain|fane|fame|fail|feign|vying|vane|win|wing|wind|when|van|been|swing|ring|vine|weigh|way|thing)|last (?:win|wing|thing)|lords? ?(?:finn?|vin|vein|win))"
_WAKE_PREFIX = re.compile(
    r"^\W*(hey|hi|he|okay|ok|a|an|uh|um|oh|the|and)?\W*(?:" + _ULTRON + "|" + _SOFT + r")\b\W*", re.I
)
_WAKE_ANY = re.compile(
    r"\b" + _ULTRON + r"\b|^\W*(?:(?:hey|hi|okay|ok|a|an|uh|um|oh|the|and)\W+)?" + _SOFT + r"\b|^\W*he lost her\W*$", re.I
)  # detection: "Lostvayne" anywhere in the burst
_STT_HINTS = "Lost Vein, Claude mode, exit Claude mode, folder, bug bounty, recon, scope, findings, Telegram, Gmail, calendar, reminder, YouTube, Chrome."
_VIRTUAL = re.compile(
    r"virtual|oculus|vad|stereo mix|sound mapper|hands-free|cable|voicemeeter", re.I
)


# -- settings / environment --------------------------------------------------------


def load_settings() -> dict:
    try:
        s = {**_DEFAULTS, **(read_json(SETTINGS) or {})}
        if s["voice"] == "en-GB-RyanNeural":  # the old Lostvayne voice -> Lostvayne's
            s["voice"] = ""
        return s
    except (OSError, ValueError):
        return dict(_DEFAULTS)


def save_settings(s: dict) -> None:
    write_json(SETTINGS, s)


def load_env() -> None:
    """Same environment as 'Start Lostvayne.cmd' (keys stay in memory, never logged)."""
    for k, v in {
        "OMNIROUTE_SERVER_HOST": "127.0.0.1",
        "ULTRON_NUM_CTX": "8192",
        "ULTRON_NUM_GPU": "999",
        "UV_NO_SYNC": "1",
    }.items():
        os.environ.setdefault(k, v)
    os.environ["PATH"] += os.pathsep + r"C:\Program Files\eSpeak NG"
    for file in (ROOT / "env" / "settings.env", KEYS):  # places and preferences of this PC, then the keys
        try:
            lines = file.read_text(encoding="utf-8-sig").splitlines()
        except OSError:
            if file == KEYS:
                log.warning("No key file at %s", KEYS)
            continue
        for line in map(str.strip, lines):
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if v.strip():
                    os.environ[k.strip()] = v.strip()


def _port_open(port: int) -> bool:
    # "localhost" resolves to both ::1 and 127.0.0.1, so this sees a server
    # bound to either family. Vite (the HUD) binds IPv6 localhost only, so a
    # 127.0.0.1-only check would wrongly report it down and open a dead URL.
    try:
        socket.create_connection(("localhost", port), 0.5).close()
        return True
    except OSError:
        return False


_CHILDREN: list[subprocess.Popen] = []


def _built() -> bool:
    """The page is ready-made, so the server gives it out itself: no second web server (ULTRON_DEV=1 wants one)."""
    return not os.environ.get("ULTRON_DEV") and (ROOT / "src/ultron/server/static/index.html").is_file()


def _is_ultron(port: int) -> bool:
    try:
        return (
            "available"
            in httpx.get(f"http://127.0.0.1:{port}/v1/speech/health", timeout=2).json()
        )
    except (httpx.HTTPError, ValueError, TypeError):
        return False


def _is_hud(port: int) -> bool:
    try:
        return (
            "<title>Lostvayne</title>"
            in httpx.get(f"http://{'127.0.0.1' if _built() else 'localhost'}:{port}/", timeout=2).text
        )
    except httpx.HTTPError:
        return False


def _pick_port(first: int, ours, env: str) -> int:
    """`first`, unless another app already holds it: then the next free port. `env` pins it."""
    if os.environ.get(env, "").isdigit():
        return int(os.environ[env])
    for port in range(first, first + 10):
        if not _port_open(port) or ours(port):
            return port
    return first


def _api_port() -> int:
    return _pick_port(8000, _is_ultron, "ULTRON_API_PORT")


def ensure_services(launch=None) -> None:
    """Start Ollama, OmniRoute and the Lostvayne server (hidden) unless already running."""
    global API, HUD, HUD_PORT
    out = open(HOME_DIR / "desktop-services.log", "ab")  # noqa: SIM115 -- lives as long as the children
    if not _port_open(11434):
        # Local models: Ollama loads each one on demand, so only the server is started.
        ollama = shutil.which("ollama") or str(
            Path(os.environ.get("LOCALAPPDATA", ""))
            / "Programs"
            / "Ollama"
            / "ollama.exe"
        )
        if Path(ollama).is_file():
            log.info("Starting Ollama")
            _CHILDREN.append(
                subprocess.Popen(
                    [ollama, "serve"],  # nosemgrep
                    cwd=Path.home(),
                    stdout=out,
                    stderr=out,
                    creationflags=NOWIN,
                )
            )
        else:
            log.warning("Ollama is not installed; no local models")
    if not _port_open(20128):
        omni = Path(os.environ.get("APPDATA", "")) / "npm" / "omniroute.cmd"
        log.info("Starting OmniRoute")
        _CHILDREN.append(
            subprocess.Popen(
                [str(omni), "--no-open"],  # nosemgrep
                cwd=Path.home(),
                stdout=out,
                stderr=out,
                creationflags=NOWIN,
            )
        )
    port = _api_port()
    API = f"http://127.0.0.1:{port}"
    built = _built()
    HUD_PORT = port if built else _pick_port(5173, _is_hud, "ULTRON_HUD_PORT")
    HUD = f"http://{'127.0.0.1' if built else 'localhost'}:{HUD_PORT}/lostvayne"
    if (port, HUD_PORT) != (8000, 5173):
        log.info(
            "Default ports are used by another app; Lostvayne uses API %d, HUD %d",
            port,
            HUD_PORT,
        )
    api_up = _port_open(port)
    if built:
        if not api_up:
            log.info("Starting Lostvayne server")
            serve = [str(ROOT / ".venv" / "Scripts" / "python.exe"), "-m", "ultron.cli", "serve", "--host", "127.0.0.1", "--port", str(port)]
            _CHILDREN.append(subprocess.Popen(serve, cwd=ROOT, stdout=out, stderr=out, creationflags=NOWIN))  # nosemgrep
    elif not api_up or not _is_hud(HUD_PORT):  # API up but HUD down: start the HUD only
        log.info("Starting Lostvayne %s", "HUD" if api_up else "server")
        _CHILDREN.append(
            subprocess.Popen(
                [
                    str(ROOT / ".venv" / "Scripts" / "ultron.exe"),
                    "gui",
                    "--no-browser",
                    "--api-port",
                    str(port),
                    "--frontend-port",
                    str(HUD_PORT),
                ]
                + (["--no-server"] if api_up else []),
                cwd=ROOT,
                stdout=out,
                stderr=out,
                creationflags=NOWIN,
            )
        )
    if launch:
        launch.url = HUD
    end = time.time() + 180
    while time.time() < end:
        models, server = _port_open(20128), _port_open(port)
        if launch:
            if models:
                launch.finish("models")
            if server:
                launch.finish("server")
                if _is_hud(HUD_PORT):
                    launch.finish("page")
        if models and server and (not launch or "page" in launch.done):
            return
        time.sleep(0.4)
    log.warning("Services did not come up in time")
    if launch and not launch.ready:
        launch.fail("Something did not start. Close Lostvayne from the tray and try again; desktop-services.log says why.")


def stop_services() -> None:
    import psutil

    for p in _CHILDREN:
        try:
            for c in psutil.Process(p.pid).children(recursive=True):
                c.terminate()
            p.terminate()
        except psutil.Error:
            pass


def set_autostart(on: bool) -> None:
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
        if on:
            exe = ROOT / ".venv" / "Scripts" / "pythonw.exe"
            winreg.SetValueEx(
                k, "Lostvayne", 0, winreg.REG_SZ, f'"{exe}" -m ultron.ultron_desktop'
            )
        else:
            try:
                winreg.DeleteValue(k, "Lostvayne")
            except FileNotFoundError:
                pass


def autostart_on() -> bool:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, "Lostvayne")
            return True
    except OSError:
        return False


# -- voice out ------------------------------------------------------------------------


def _chime() -> tuple[np.ndarray, int]:
    """A soft two-note "got it", played the moment the user stops talking."""
    sr = 24000
    t = np.arange(int(sr * 0.09)) / sr
    env = np.sin(np.pi * t / t[-1])
    notes = [np.sin(2 * np.pi * hz * t) * env for hz in (440, 660)]
    return (np.concatenate(notes) * 0.12).astype(np.float32), sr


ACK = "One moment, sir."
_READY_PHRASES = ("Yes, sir?", ACK)  # voiced once at startup, then instant


MORE_S = 1.8  # how much longer an unfinished sentence may pause


def _trimmed(audio: np.ndarray, sr: int) -> tuple[np.ndarray, int]:
    """Without the near second of silence at the end, in which it seemed to be still talking."""
    loud = np.abs(audio if audio.ndim == 1 else audio.max(axis=1))
    heard = np.flatnonzero(loud > 0.02 * (loud.max() or 1))
    return (audio[: heard[-1] + int(0.2 * sr)] if len(heard) else audio), sr


class Mouth:
    """Speaks sentences in order on its own thread; stop() cuts it off at once."""

    def __init__(self, settings: dict):
        self.s = settings
        self.q: queue.Queue[tuple[int, str]] = queue.Queue()
        # Sentences are synthesized one ahead of playback, so there's no gap between them.
        self.ready: queue.Queue[tuple[int, str, object]] = queue.Queue()
        self.gen = 0
        self.busy = False
        self.making = False  # turning a sentence into sound: between two sentences it is not silent
        self.last_spoke = 0.0
        self.voiced = ""  # the part of it that was really heard in the room
        self.now = ""  # the sentence of this moment, for the notch
        self.recent = ""  # what Lostvayne just said, to tell its echo from the user
        self._sapi = None
        self._cache: dict[tuple[str, str, str], object] = {}
        threading.Thread(target=self._warm, daemon=True).start()
        threading.Thread(target=self._synth, daemon=True, name="ultron-voice").start()
        threading.Thread(target=self._loop, daemon=True, name="ultron-mouth").start()

    def say(self, text: str) -> None:
        text = call_me(text)
        self.recent = f"{self.recent} {text}"[-800:]
        if re.search(r"[a-z0-9]", text, re.I):
            self.q.put((self.gen, text))

    def stop(self) -> None:
        self.gen += 1
        speaker.stop()
        if self._sapi is not None:
            try:
                self._sapi.Speak("", 3)  # SVSFlagsAsync | SVSFPurgeBeforeSpeak
            except Exception:
                pass

    def drop(self) -> None:
        """Forget sentences still to come, and cut the present one if there is one."""
        if self.speaking:
            self.stop()
        else:
            self.gen += 1

    @property
    def speaking(self) -> bool:
        return self.busy or self.making or not self.q.empty() or not self.ready.empty()

    def _edge(self, text: str) -> np.ndarray | None:
        from ultron import ultron_voice

        voice = ultron_voice.LOCAL if self.s["private_voice"] else self.s.get("voice") or ""
        key = (voice, str(ultron_voice.settings()), text)  # another voice chosen in the window counts at once
        if key in self._cache:
            return self._cache[key]
        audio = self._from_server(text, voice) or _trimmed(*ultron_voice.synth(text, voice or None))
        if text in map(call_me, _READY_PHRASES):
            self._cache[key] = audio
        return audio

    def _from_server(self, text: str, voice: str):
        """The neural voice of this PC is loaded once, in the server, and not a second time here."""
        import io

        import soundfile as sf

        from ultron import ultron_voice

        if not (ultron_voice.offline_model() and ultron_voice.stays_here(text, voice or None)):
            return None
        try:
            r = _HTTP.post(f"{API}/v1/ultron/speak", json={"text": text[:1500], "voice": voice or None}, timeout=60)
            r.raise_for_status()
            return _trimmed(*sf.read(io.BytesIO(r.content), dtype="float32"))
        except Exception as exc:
            log.warning("The server did not speak it (%s)", type(exc).__name__)
            return None

    def _warm(self) -> None:
        for phrase in map(call_me, _READY_PHRASES):
            try:
                self._edge(phrase)
            except Exception:
                return  # offline: they are voiced when needed

    def chime(self) -> None:
        if self.s.get("ack", True) and not self.speaking:
            try:
                tone, sr = _chime()
                speaker.play(tone, sr)
                self.last_spoke = time.time() + len(tone) / sr  # the chime once came back as "Yeah."
            except Exception:
                log.warning("Chime failed", exc_info=True)

    def _local(self, text: str, gen: int) -> None:
        import comtypes.client

        if self._sapi is None:
            self._sapi = comtypes.client.CreateObject("SAPI.SpVoice")
        from ultron.ultron_voice import spoken

        self._sapi.Speak(spoken(text), 1)  # async
        while gen == self.gen and not self._sapi.WaitUntilDone(100):
            pass

    def _synth(self) -> None:
        while True:
            self.making = False
            gen, text = self.q.get()
            if gen != self.gen:
                continue
            self.making = True
            audio = None
            try:
                audio = self._edge(text)
            except Exception as exc:
                log.warning("Online voice failed (%s); using the offline voice", type(exc).__name__)
            self.ready.put((gen, text, audio))

    def _loop(self) -> None:
        import comtypes

        comtypes.CoInitialize()
        while True:
            gen, text, audio = self.ready.get()
            if gen != self.gen:
                continue
            self.busy = True
            try:
                if gen == self.gen:
                    self.voiced = f"{self.voiced} {text}"[-800:]
                    self.now = text
                    if audio is not None:
                        if speaker.play(*audio, wanted=lambda now=gen: now == self.gen):
                            speaker.wait()
                    else:
                        self._local(text, gen)
            except Exception:
                log.warning("Speaking failed", exc_info=True)
            finally:
                self.busy = False
                self.last_spoke = time.time()


# -- brain --------------------------------------------------------------------------------


def _unnamed(text: str) -> str:
    """Without the name Lostvayne calls the user by: "yeah, <name>" is only a "yeah"."""
    name = call_me("sir")
    return re.sub(rf"\b{re.escape(name)}\b", "sir", text, flags=re.I) if name != "sir" else text


def _persona(text: str) -> str:
    from ultron.engine.openai_compat_engines import OmniRouteEngine

    text = OmniRouteEngine._persona(text)
    creator = os.environ.get("ULTRON_CREATOR", "").strip()
    if creator:  # swapped in on this PC only, right before speaking
        text = re.sub(
            r"\bcreated by (my|your) creator\b",
            f"created by {creator}",
            text,
            flags=re.I,
        )
    return text


class Brain:
    SYSTEM = (
        "You are Lostvayne, the user's personal AI assistant, created by your creator. Address the user as 'sir'. "
        "Your manner is calm, courteous, precise and quietly witty, and always loyal to the user. "
        "You are speaking out loud: answer in one to three short sentences, no lists or markdown."
    )

    def __init__(self, mouth: Mouth):
        self.mouth = mouth
        self.history: list[dict] = []
        self.asking = 0

    def ask(self, text: str, on_text=None) -> str:
        self.asking += 1
        try:
            return self._ask(text)
        finally:
            self.asking -= 1

    @property
    def busy(self) -> bool:
        return self.asking > 0

    asked = ""  # the question being answered
    last = ""  # the last answer
    at = 0.0  # when it was given

    def _ask(self, text: str) -> str:
        self.asked = text
        self.history.append({"role": "user", "content": text})
        messages = [
            {"role": "system", "content": self.SYSTEM},
            {"role": "user", "content": "Who are you, and are you made by NVIDIA?"},
            {
                "role": "assistant",
                "content": "I am Lostvayne, sir, an Artificial Intelligence created by your creator.",
            },
            *self.history[-12:],
        ]
        gen = self.mouth.gen
        full = pending = ""
        started, spoke = time.time(), threading.Event()

        def ack():
            if not spoke.is_set() and gen == self.mouth.gen:
                self.mouth.say(ACK)

        timer = threading.Timer(2.2, ack)  # most answers come sooner, and then "One moment" would only hold them up
        timer.daemon = True
        if self.mouth.s.get("ack", True):
            timer.start()
        try:
            with _HTTP.stream(
                "POST",
                f"{API}/v1/ultron/reply/stream",
                timeout=180,
                json={"conversation_id": "desktop", "messages": messages},
            ) as r:
                r.raise_for_status()
                for delta in r.iter_text():
                    if gen != self.mouth.gen:  # interrupted
                        break
                    if not full:
                        spoke.set()
                        log.info("Brain: first words after %.1fs", time.time() - started)
                    full += delta
                    pending += delta
                    while m := re.match(r"^([\s\S]*?[.!?…])(\s+)", pending):
                        self.mouth.say(_persona(m.group(1)))
                        pending = (PRIVATE if PRIVATE in full else "") + pending[m.end() :]
        except Exception as exc:
            log.warning("Brain request failed: %s", exc)
            full = full or "Sorry sir, I can't reach my brain right now."
            pending = pending or full
        spoke.set()
        timer.cancel()
        if gen == self.mouth.gen:
            self.mouth.say(_persona(pending))
        self.last, self.at = _persona(full.strip()), time.time()  # for the notch
        # History goes back to the cloud, so it keeps "my creator" (no name).
        self.history.append({"role": "assistant", "content": full.strip()})
        return full


# -- ears ------------------------------------------------------------------------------------


def pick_mic(wanted: str) -> int | None:
    import sounddevice as sd

    mme = next(i for i, h in enumerate(sd.query_hostapis()) if h["name"] == "MME")
    mics = [
        (i, d["name"])
        for i, d in enumerate(sd.query_devices())
        if d["max_input_channels"] > 0 and d["hostapi"] == mme
    ]
    if wanted:
        hit = next((i for i, n in mics if wanted.lower() in n.lower()), None)
        if hit is not None:
            return hit
    default = sd.default.device[0]
    if (
        default is not None
        and default >= 0
        and not _VIRTUAL.search(sd.query_devices(default)["name"])
    ):
        return default
    return next((i for i, n in mics if not _VIRTUAL.search(n)), None)


def list_mics() -> list[str]:
    import sounddevice as sd

    mme = next(i for i, h in enumerate(sd.query_hostapis()) if h["name"] == "MME")
    return [
        d["name"]
        for d in sd.query_devices()
        if d["max_input_channels"] > 0
        and d["hostapi"] == mme
        and not _VIRTUAL.search(d["name"])
    ]


class Ears:
    def __init__(self, app: UltronApp):
        self.app = app
        self.restart = threading.Event()
        self.learn = Learner()
        self.pool = ThreadPoolExecutor(1, thread_name_prefix="ultron-stt")
        self.turns = 0  # questions answered since the name, claps or the hotkey
        self.clapped = threading.Event()

    def _models(self):
        from faster_whisper import WhisperModel

        # No ready-made offline "Lostvayne" detector exists, so a tiny Whisper model checks the
        # first moment of every burst of speech (~0.3 s on an idle CPU), then base.en hears the rest.
        parakeet = load_parakeet(self.learn.vocabulary())
        if parakeet:  # faster than tiny.en here and hears better, so it does both jobs
            return parakeet, parakeet
        wake = WhisperModel("tiny.en", device="cpu", compute_type="int8", cpu_threads=2)
        stt = WhisperModel(
            os.environ.get("ULTRON_DESKTOP_STT", "base.en"),
            device="cpu",
            compute_type="int8",
            cpu_threads=min(4, os.cpu_count() or 4),
        )
        # First use loads extra parts (several seconds); do that now, not on the first question.
        self._transcribe(stt, np.zeros(SR, np.float32))
        return wake, stt

    def _transcribe(self, stt, audio: np.ndarray) -> str:
        if hasattr(stt, "create_stream"):  # Parakeet
            return parakeet_transcribe(stt, audio)
        # beam 5 + the words Lostvayne hears most: as fast as greedy here, fewer mishearings
        # ("bug boundary"). For more accuracy set ULTRON_DESKTOP_STT=small (about 4x slower on CPU).
        segs, _ = stt.transcribe(
            audio,
            language="en",
            beam_size=5,
            vad_filter=True,
            initial_prompt=self.learn.hints(_STT_HINTS),
        )
        return " ".join(seg.text for seg in segs).strip()

    def _listen(self, stt, audio: np.ndarray, quiet: float, before: tuple[str, int] = ("", 0)) -> tuple[str, bool]:
        """What was said, and whether the speaker sounds finished. *before*: what was written down at the last pause, and up to where."""
        text, upto = before
        start = upto - int(2.5 * SR)
        joined = join_tail(text, self._transcribe(stt, audio[start:])) if text and start > 2 * SR else None
        text = joined or self._transcribe(stt, audio)
        return text, turn.finished(text, turn.ending(audio, quiet))

    def _awaited(self) -> bool:
        """Lostvayne asked something a moment ago and is waiting for the answer."""
        m = self.app.mouth
        if m.speaking or self.app.brain.busy:
            return False  # the question has not been said aloud yet, so nothing can be its answer
        if time.time() - m.last_spoke >= ANSWER_S or not _ASKED.search(m.recent):
            return False
        last = [s for s in re.split(r"(?<=[.!?])\s+", m.recent.strip()) if s][-2:]
        return any(_YES_NO.search(s) for s in last)  # "Yes, sir?" and "What next?" are no yes-or-no questions

    def _dispatch(self, text: str, keep: bool = False) -> None:
        self.app.conversing = True
        self.app.mouth.recent = ""  # a question of the last answer is settled now
        if not keep:
            self.app.mouth.drop()  # one answer at a time: an older one still being made is no longer wanted
        if self.app.s.get("circle") and self.app.circle.later(text, self.app.brain.at):
            self.app.circle.recall(text, lambda t: self.app.mouth.say(private(t)))  # about something marked: it stays on this PC
            return
        if self.app.s.get("circle") and (name := wanted(text)):
            # Pointing stays on this PC: Windows says where the button is, and no model is asked.
            self.app.set_state("thinking")
            self.app.mouth.say(private(self.app.circle.show(name, text).text))
            return
        text, note = self.learn.process(text)  # the user's own corrections
        if note:
            log.info("Learned: %s", note)
            self.app.mouth.say(note)
        if text:
            threading.Thread(target=self.app.brain.ask, args=(text,), daemon=True).start()

    def _summoned(self, how: str) -> None:
        self.app.by_keys = False
        """Woken by hand (claps or the hotkey) instead of by name."""
        log.info("Woken by %s", how)
        self.app.mouth.stop()
        self.app.mouth.recent = ""
        self.app.conversing, self.app.holding = True, False
        self.turns = 0
        self.app.mouth.say("Yes, sir?")

    def _last_said(self, n: int) -> list[str]:
        return [x for x in re.split(r"(?<=[.!?])\s+", self.app.mouth.voiced.strip().lower()) if x][-n:]

    def _quick_answer(self, text: str) -> bool:
        """A "yes" right on the heels of a question. Not when the question had that word in it ("Say yes to send it"):
        then it may be the echo, and an echo must never approve anything."""
        words = set(re.findall(r"[a-z']+", text.lower()))
        return bool(_QUICK.match(text)) and self._awaited() and not words & set(re.findall(r"[a-z']+", " ".join(self._last_said(2))))

    def _own_words(self, text: str) -> bool:
        """Mostly what Lostvayne has just said: its own voice, back through the microphone."""
        words = re.findall(r"[a-z0-9']+", text.lower())
        said = re.findall(r"[a-z0-9']+", " ".join(self._last_said(3)))
        near = [w for w in words if any(w == x or (len(w) > 3 and x.startswith(w[:4])) for x in said)]
        if words and len(near) / len(words) >= 0.6:
            return True
        # Misheard, it still sounds alike: "Yes, Bobby?" came back as "Yes, voting."
        plain = " ".join(words)
        if words and len(words) <= 2 and any(x.split()[0].strip(".,?!") == words[0] and len(x.split()) <= 2 for x in self._last_said(2)):
            return True
        return any(difflib.SequenceMatcher(None, plain, " ".join(re.findall(r"[a-z0-9']+", x))).ratio() > 0.6 for x in self._last_said(4))

    def _says_stop(self, text: str) -> bool:
        """The user wants silence. Over its own voice "stop" comes with other words around it."""
        if _STOP.match(text):
            return True
        said = self.app.mouth.voiced.lower()
        return any(m[1].lower() not in said for m in _STOP_WORD.finditer(text)) and len(text.split()) <= 8

    def _begins(self, text: str) -> bool:
        """The start of something the user says, rather than an echo or a sound."""
        return len(text.split()) >= 2 and not self._own_words(text) and not _FILLER.match(_unnamed(text))

    def _says_hold(self, text: str) -> bool:
        return bool(_HOLD.match(text)) and not self._own_words(text)

    def _hold(self) -> None:
        """"Wait a sec": stop talking and searching, and leave the user's other conversation alone."""
        app = self.app
        log.info("On hold")
        interrupted = app.brain.asked if app.brain.busy or app.mouth.speaking else ""
        app.mouth.stop()
        app.mouth.recent = ""
        app.conversing, app.holding = False, True
        app.held = (interrupted, time.time())
        app.set_state("holding")

    def _back(self) -> None:
        """"I'm back": go on with what was interrupted, or just listen again."""
        app = self.app
        question, since = app.held
        app.holding, app.conversing, app.held, self.turns = False, True, ("", 0.0), 0
        log.info("Back from hold")
        if question and time.time() - since < HOLD_S:
            app.mouth.say("Welcome back, sir.")
            self._dispatch(question, keep=True)
        else:
            app.mouth.say("I'm listening, sir.")

    def _end(self, why: str) -> None:
        """Silence, and sleep until it is called again."""
        log.info("Conversation over: %s", why)
        self.app.mouth.stop()
        self.app.mouth.recent = ""
        self.app.conversing = False
        self.turns = 0

    def _meant(self, text: str) -> bool:
        """Is this, said without the name, really for Lostvayne?"""
        if _FILLER.match(_unnamed(text)) or _QUICK.match(_unnamed(text)):
            return self._awaited()
        return len(text.split()) >= 2 and not self._own_words(text)

    def is_wake(self, wake, audio: np.ndarray) -> bool:
        if hasattr(wake, "create_stream"):  # Parakeet
            heard = self._transcribe(wake, audio)
        else:
            segs, _ = wake.transcribe(
                audio,
                language="en",
                beam_size=1,
                hotwords="Lost Vein",
                without_timestamps=True,
            )
            heard = " ".join(seg.text for seg in segs)
        self.heard = heard
        hit = bool(_WAKE_ANY.search(heard))
        log.info("Wake check: %r -> %s", heard.strip()[:80], "WAKE" if hit else "no")
        return hit

    def run(self) -> None:
        import sounddevice as sd

        wake, stt = self._models()
        log.info("Ears ready")
        self.app.launch.finish("voice")
        # Only now it can hear you. Before, it said so half a minute too early, under the launch music.
        self.app.mouth.say("Lostvayne online." if self.app.s["listening"] else "Lostvayne online. Your microphone is muted.")
        while True:
            self.restart.clear()
            while not self.app.s["listening"]:
                self._muted(stt)
                time.sleep(0.03)
            dev = pick_mic(self.app.s["mic"])
            try:
                with speaker.microphone(
                    samplerate=SR,
                    channels=1,
                    dtype="int16",
                    blocksize=CHUNK,
                    device=dev,
                ) as stream:
                    log.info(
                        "Listening on %s",
                        sd.query_devices(dev)["name"]
                        if dev is not None
                        else "default mic",
                    )
                    self.clapped.clear()
                    with Microphone(stream, CHUNK, self._own_voice, self._claps) as mic:
                        self._loop(mic, wake, stt)
            except Exception:
                log.warning("Microphone error; retrying in 5 s", exc_info=True)
                self.app.set_state("error")
                time.sleep(5)

    def _only_now(self, stt) -> None:
        """Muted, but the keys may open the microphone (the user has switched that on): for as long as they are held.
        It is closed again before anything is written down or answered."""
        said, began = False, time.time()
        try:
            with speaker.microphone(samplerate=SR, channels=1, dtype="int16", blocksize=CHUNK, device=pick_mic(self.app.s["mic"])) as stream:
                log.info("Muted, open for the held keys after %.1fs", time.time() - began)
                with Microphone(stream, CHUNK, self._own_voice, lambda: None) as mic:
                    self.app.hint = ("", "", 0.0)
                    said = self._recorded(mic, stt)
        except Exception:
            log.warning("The microphone could not be opened for the held keys", exc_info=True)
            self.app.hint = ("No microphone", "Windows did not open it.", time.time() + 3)
        finally:
            log.info("Closed again")
        if isinstance(said, tuple):
            self._answered(stt, *said)

    def _muted(self, stt) -> None:
        """One step while muted: the microphone is closed, Windows shows it unused. An answer asked for with the keys is still shown."""
        app = self.app
        app.set_state("speaking" if app.mouth.speaking else "thinking" if app.brain.busy or app.circle.busy else "paused")
        if app.keys.active and app.ears_open():
            self._only_now(stt)

    def _own_voice(self) -> bool:
        mouth = self.app.mouth
        return mouth.speaking or time.time() - mouth.last_spoke < ECHO_S

    def _claps(self) -> None:
        """Two claps, noticed while something else may be going on. The loop sees it at its next step."""
        if self.app.s.get("clap", True) and self.app.s["listening"] and not self.app.hud_listening:
            self.clapped.set()

    def _checked(self, job) -> bool:
        """Waits for the writing down, but not when somebody claps meanwhile."""
        while not job.done():
            if self.clapped.wait(0.02) or self.app.keys.active:
                return False
        return job.result()

    def _loop(self, stream, wake, stt) -> None:
        s = self.app.s
        mouth = self.app.mouth
        noise = 300.0
        # The 0.4 s before the trigger: the soft start of "Ul-tron" is under the
        # loudness bar, and Whisper hears nothing without it.
        pre: collections.deque = collections.deque(maxlen=5)
        misses = 0  # sounds in a row that were not for it: music, or people talking
        while not self.restart.is_set():
            chunk = stream.read(CHUNK)[0][:, 0]
            if self.app.keys.active:  # at once, whatever it was doing; the first syllable is in the last pieces
                self.app.summon.clear()
                self._held(stream, stt, [*list(pre)[-2:], chunk])
                pre.clear()
                continue
            if self.app.summon.is_set():
                self.app.summon.clear()
                if not self.app.hud_listening and self._held(stream, stt):
                    pre.clear()
                    continue
                if not self.app.hud_listening:
                    stream.skip()
                    self._summoned("the hotkey")
                    continue
            if self.clapped.is_set():
                self.clapped.clear()
                stream.skip()
                pre.clear()
                self._summoned("two claps")
                continue
            if not s["listening"]:
                return  # closes the microphone
            if self.app.hud_listening:  # the page has the microphone: awake, but not listening twice
                self.app.set_state("idle")
                continue
            level = self._level(chunk)
            talking = self._own_voice()
            if talking:
                pre.clear()  # its own voice must not become the start of your sentence
            thinking = self.app.brain.busy or self.app.circle.busy
            holding = self.app.holding
            follow = (
                not talking
                and not thinking
                and time.time() - mouth.last_spoke < s["follow_up_s"]
                and self.app.conversing
            )
            # While Lostvayne talks its own voice reaches the mic, so only a much louder voice counts.
            loud = level > max(noise * (6 if talking else 3), 300)
            if follow and loud:
                self.app.set_state("hearing")
                self._hear(stream, stt, [*pre, chunk], noise, wake_word=False)
                pre.clear()
            elif loud:
                frames, quiet, peak, over, tail = [chunk], 0, level, talking, not mouth.speaking
                # Up to 1.6 s, or until 0.48 s of silence. Staying in needs a lower bar than
                # getting in: a quiet laptop mic dips below the trigger level mid-word.
                while len(frames) < (12 if over else 20) and quiet < 6 and not self.app.keys.active:
                    c = stream.read(CHUNK)[0][:, 0]
                    frames.append(c)
                    lv = float(np.sqrt(np.mean(c.astype(np.float32) ** 2)))
                    peak = max(peak, lv)
                    quiet = quiet + 1 if lv < max(noise * 1.8, 180) else 0
                audio = np.concatenate([*pre, *frames]).astype(np.float32) / 32768.0
                audio = np.concatenate(
                    [audio, np.zeros(SR // 4, np.float32)]
                )  # Whisper mishears clipped endings
                log.info(
                    "Wake burst %.2fs, peak %.0f, noise %.0f",
                    len(audio) / SR,
                    peak,
                    noise,
                )
                frames = [*pre, *frames]
                pre.clear()
                if not over and not is_voice(audio):  # a bang, music, a chair: nothing to write down, and the ear stays free
                    continue
                if quiet < 6 and not over:  # somebody goes on talking: the name may lie across the cut
                    pre.extend(frames[-pre.maxlen :])
                woke = self._checked(self.pool.submit(self.is_wake, wake, audio))
                if self.clapped.is_set():
                    continue
                misses = 0 if woke or self.app.conversing else misses + 1
                if misses >= 3 and not talking:  # a film, other people: only what is louder is worth a look. But a soft call is 1000 to 1600 loud
                    noise = max(noise, min(peak * 0.36, 450.0))
                if over and re.search(_ULTRON, mouth.voiced, re.I):
                    woke = False  # it said its own name
                if holding and not woke:
                    if _BACK.match(self.heard):
                        self._back()
                    continue  # you are talking to somebody else
                if (over or thinking or self.app.conversing) and self._says_hold(self.heard):
                    self._hold()
                elif (over or thinking or self.app.conversing) and self._says_stop(self.heard):
                    self._end("you said stop")
                elif not woke and ((not over and _QUICK.match(self.heard) and self._awaited()) or (over and tail and self._quick_answer(self.heard))):
                    log.info("Answer: %s", self.heard.strip()[:60])
                    self.app.set_state("thinking")
                    mouth.chime()
                    self._dispatch(self.heard.strip())
                elif over and tail and not woke and self.app.conversing and not mouth.speaking and not thinking and self._begins(self.heard):
                    # You answered while its last word was still in the room.
                    self.app.set_state("hearing")
                    self._hear(stream, stt, frames, noise, wake_word=False)
                elif woke:  # over its own voice only the name and "stop" count: anything else may be its echo
                    mouth.stop()
                    self.turns, self.app.holding = 0, False
                    self.app.set_state("hearing")
                    self._hear(stream, stt, frames, noise, wake_word=True)
            else:
                if not talking:
                    pre.append(chunk)
                    noise = noise * 0.98 + level * 0.02  # and back to normal within seconds when it gets quiet
                self.app.set_state(
                    "speaking" if mouth.speaking else "thinking" if thinking else "follow" if follow else "holding" if holding else "idle"
                )

    def _level(self, chunk) -> float:
        level = float(np.sqrt(np.mean(chunk.astype(np.float32) ** 2)))
        self.app.level = min(1.0, level / 2600)  # the status at the top moves with your voice
        return level

    def _held(self, stream, stt, before: list | None = None) -> bool:
        """The keys are kept down: record until they are released, then answer. False when Ctrl+Alt+Space was only tapped."""
        said = self._recorded(stream, stt, before)
        return self._answered(stt, *said) if isinstance(said, tuple) else said

    def _recorded(self, stream, stt, before: list | None = None) -> tuple | bool:
        """Everything that needs the microphone. Not a tuple when there is nothing to answer."""
        keys, down, frames = self.app.keys, self.app.key_down, list(before or [])
        if not keys.active:
            for _ in range(4):  # 0.3 s
                if not down():
                    return False
                frames.append(stream.read(CHUNK)[0][:, 0])
        elif hasattr(stream, "since"):  # what was said while it was still busy with something else counts from the moment of the press
            stream.since(time.time() - 0.5)
        self.app.mouth.stop()
        self.app.by_keys = True  # the sword stays beside the mouse until this is answered
        self.app.keep_page_out()
        circles = self.app.s.get("circle", False)
        if circles:
            self.app.circle.follow(down)
        self.app.conversing, self.app.holding, self.turns, self.app.words = True, False, 0, ""
        self.app.set_state("hearing")
        start = last_voice = time.time()
        known, upto, early = ("", 0), 0, None  # as in _hear: a pause is used to write down what was said so far
        while down() and time.time() - start < 60 and self.app.ears_open():
            if ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000:  # Esc: as if nothing had been said
                return self._thrown_away("Esc")
            chunk = stream.read(CHUNK)[0][:, 0]
            frames.append(chunk)
            if self._level(chunk) > 320:
                if early is not None and early.done() and early.result()[0]:
                    known = (early.result()[0], upto)
                last_voice, early = time.time(), None
            elif early is None and time.time() - last_voice > 0.25 and len(frames) * CHUNK > SR and hasattr(self, "pool"):
                sound = np.concatenate(frames).astype(np.float32) / 32768.0
                upto, early = len(sound), self.pool.submit(self._listen, stt, sound, 0.3, known)
        if keys.spoiled:
            return self._thrown_away("another key: it was a shortcut")
        frames += [stream.read(CHUNK)[0][:, 0] for _ in range(2)]  # the last syllable
        return np.concatenate(frames).astype(np.float32) / 32768.0, early, known

    def _answered(self, stt, audio: np.ndarray, early, known: tuple[str, int]) -> bool:
        self.app.set_state("thinking")
        s = self.app.s
        # The keys are up by now, so ears_open() would say no while muted: what counts is that they were allowed to listen.
        spoke = bool(s["listening"] or s.get("hold_only")) and is_voice(audio)
        circles = s.get("circle", False)
        if circles and self.app.circle.drawn:
            # What is marked, and what is asked about it, stays here: no cloud model, no log.
            self.app.circle.look()  # already now, while the question is written down
            asked = _WAKE_PREFIX.sub("", self._written(stt, audio, early, known)).strip() if spoke else ""
            self.app.words = asked[:120]
            self.app.circle.answer_to(asked, lambda text: self.app.mouth.say(private(text)))
            self.app.set_state("idle")
            return True
        self.app.circle.clear()
        if not spoke:
            self.app.set_state("idle")
            return True
        self.app.mouth.chime()
        text = _WAKE_PREFIX.sub("", self._written(stt, audio, early, known)).strip()
        log.info("Heard with the key held: %s", text[:200])
        self.app.words = text[:120]
        if text and self._says_hold(text):
            self._hold()
        elif text and _STOP.match(text) and not ("cancel" in text.lower() and self._awaited()):
            self._end("you said stop")
        elif text and not _HALLUCINATION.match(text) or text and _QUICK.match(text):
            self._dispatch(text)
        return True

    def _written(self, stt, audio: np.ndarray, early, known: tuple[str, int]) -> str:
        """The whole sentence. Most of it was written down in its pauses, so only the rest is new."""
        started = time.time()
        if early is not None:  # nothing was said after the last pause
            text = early.result()[0]
        elif known[0]:
            text = self._listen(stt, audio, 0.3, known)[0]
        else:
            text = self._transcribe(stt, audio)
        log.info("Speech to text: %.1fs after the keys were let go", time.time() - started)
        return text

    def _thrown_away(self, why: str) -> bool:
        log.info("Hold to talk: thrown away (%s)", why)
        self.app.circle.clear()
        self.app.set_state("idle")
        return True

    def _hear(self, stream, stt, frames, noise, wake_word: bool) -> None:
        s = self.app.s
        self.app.by_keys = False
        expect()
        start = last_voice = time.time()
        voiced = bool(frames)
        early = None  # transcription started during the closing silence
        known, upto = ("", 0), 0  # what was written down at the last pause

        def heard_so_far():
            return np.concatenate(frames).astype(np.float32) / 32768.0

        while time.time() - start < 25:
            if not s["listening"]:
                return  # muted in the middle of a sentence
            if self.clapped.is_set() or self.app.keys.active:
                return  # called again: the loop answers
            chunk = stream.read(CHUNK)[0][:, 0]
            frames.append(chunk)
            if self._level(chunk) > max(noise * 2.5, 260):
                if early is not None and early.done() and early.result()[0]:
                    known = (early.result()[0], upto)
                last_voice, voiced, early = time.time(), True, None  # still talking
            quiet = time.time() - last_voice
            if voiced and early is None and quiet > 0.25:
                sound = heard_so_far()
                upto, early = len(sound), self.pool.submit(self._listen, stt, sound, quiet, known)
            if early is not None and early.done() and _QUICK.match(_WAKE_PREFIX.sub("", early.result()[0])):
                break  # "yes", "stop", "go ahead": nothing more to wait for
            # A pause ends the sentence only if it sounds finished; otherwise wait for the rest of it.
            if voiced and quiet > s["pause_s"] and early is not None and early.done():
                if early.result()[1] or quiet > s["pause_s"] + MORE_S:
                    break
            if not voiced and time.time() - start > 5:
                self.app.set_state("idle")
                if wake_word:
                    self.app.mouth.say("Yes, sir?")
                    self.app.conversing = True
                return
        self.app.set_state("thinking")
        self.app.mouth.chime()
        ended = time.time()
        text = early.result()[0] if early else self._transcribe(stt, heard_so_far())
        log.info("Speech to text: %.1fs after the pause", time.time() - ended)
        text = _WAKE_PREFIX.sub("", text).strip()
        log.info("Heard: %s", text[:200])
        self.app.words = text[:120]
        if not text or (_HALLUCINATION.match(text) and not (_QUICK.match(text) and self._awaited())):
            if wake_word:
                self.app.mouth.say("Yes, sir?")
                self.app.conversing = True
            return
        if self._says_hold(text):
            self._hold()
            return
        if (_STOP.match(text) and not ("cancel" in text.lower() and self._awaited())) or _CHANGED_MIND.search(text):
            self._end("you said stop")
            return
        if not wake_word:
            if not self._meant(text):
                log.info("Not for me: %s", text[:80])
                return  # the 8 seconds go on, but start no new ones
            self.turns += 1
            if self.turns > FOLLOW_UPS:
                self._end(f"{FOLLOW_UPS} questions without the name")
                return
        self._dispatch(text)


# -- HUD window + floating widget ------------------------------------------------------------------

EDGE = next(
    (
        p
        for p in (
            Path(os.environ.get("ProgramFiles(x86)", ""))
            / "Microsoft/Edge/Application/msedge.exe",
            Path(os.environ.get("ProgramFiles", ""))
            / "Microsoft/Edge/Application/msedge.exe",
        )
        if p.is_file()
    ),
    None,
)


def open_hud() -> None:
    """Open Lostvayne's own window; without the app, Edge shows the page in a window without tabs."""
    own = ROOT / "Lostvayne.exe"
    if own.is_file():  # it shows the launch, or comes to the front when it is open already
        subprocess.Popen([str(own), "--open"], cwd=ROOT)  # nosemgrep
        return

    def go():
        # Wait for Lostvayne's own HUD. Another app (e.g. a different vite site) may hold
        # the default port, so check the page itself, not just that the port is open.
        url = HUD
        for _ in range(120):
            env = os.environ.get("ULTRON_HUD_PORT", "")
            ports = [int(env)] if env.isdigit() else [HUD_PORT, *range(5173, 5183)]
            port = next((p for p in ports if _is_hud(p)), None)
            if port:
                url = HUD if port == HUD_PORT else f"http://localhost:{port}/lostvayne"
                break
            time.sleep(1)
        if EDGE:  # fixed exe paths, arg lists, no shell (semgrep false positive)
            subprocess.Popen(
                [str(EDGE), f"--app={url}", "--window-size=1280,820"],  # nosemgrep
                creationflags=NOWIN,
            )
        else:
            webbrowser.open(url)

    threading.Thread(target=go, daemon=True, name="ultron-open-hud").start()


_MESH: dict = {}


def _mesh(shell: int = 260, inner: int = 80, links: int = 3):
    """Nodes on and inside a sphere, each wired to its nearest neighbours (fixed seed)."""
    if not _MESH:
        rng = np.random.default_rng(7)
        i = np.arange(shell)
        y = 1 - i / (shell - 1) * 2
        ring = np.sqrt(1 - y * y)
        a = np.pi * (3 - np.sqrt(5)) * i
        shell_pts = np.stack([np.cos(a) * ring, y, np.sin(a) * ring], 1) * rng.uniform(
            0.72, 1.04, (shell, 1)
        )
        d = rng.normal(size=(inner, 3))
        inner_pts = (
            d
            / np.linalg.norm(d, axis=1, keepdims=True)
            * (0.08 + rng.random((inner, 1)) ** 0.7 * 0.6)
        )
        pts = np.concatenate([shell_pts, inner_pts]).astype(np.float32)
        dist = ((pts[:, None] - pts[None]) ** 2).sum(-1)
        np.fill_diagonal(dist, 9)
        near = np.argsort(dist, 1)[:, :links]
        edges = np.array(
            sorted({(min(a, b), max(a, b)) for a, row in enumerate(near) for b in row})
        )
        _MESH.update(
            pts=pts,
            edges=edges,
            seed=rng.random(len(pts)).astype(np.float32) * 6.283,
            sparks=np.stack([rng.integers(0, len(edges), 40), rng.random(40)], 1),
        )
    return _MESH


def orb_frames(rgb, size: int = 96, n: int = 48, active: bool = False):
    """Lostvayne's mind for the floating orb: a churning red web with synapses firing, on a dark glass disc.

    Same idea as the HUD's neuralSphere.ts, pre-rendered as a seamless loop (one full turn over n frames).
    """
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    m = _mesh()
    pts, edges, seed, sparks = m["pts"], m["edges"], m["seed"], m["sparks"]
    big = size * 3
    c = big / 2
    col = np.array(rgb, np.float32)
    hot = np.array([255, 200, 170], np.float32)
    frames = []
    for i in range(n):
        th = (
            2 * np.pi * i / n
        )  # every motion below is a whole number of cycles per loop, so it loops cleanly
        R = big * 0.30 * (1 + 0.10 * np.sin(th) + (0.06 if active else 0))
        px, py, pz = pts[:, 0], pts[:, 1], pts[:, 2]
        k = (
            1
            + 0.2 * np.sin(px * 5.2 + th) * np.cos(py * 4.1 - th)
            + 0.13 * np.sin(pz * 6.3 + py * 2 + 2 * th)
            + (0.08 * np.sin(4 * th + seed * 3) if active else 0)
        )
        sw = th + 0.7 * np.sin(th + py * 2.4)
        x0, y0, z0 = px * k, py * k, pz * k
        x1 = x0 * np.cos(sw) + z0 * np.sin(sw)
        z1 = -x0 * np.sin(sw) + z0 * np.cos(sw)
        y2 = y0 * np.cos(0.35) - z1 * np.sin(0.35)
        z2 = y0 * np.sin(0.35) + z1 * np.cos(0.35)
        p = 3.2 / (3.2 - z2)
        X, Y = c + x1 * R * p, c + y2 * R * p
        img = Image.new("RGB", (big, big), (0, 0, 0))
        d = ImageDraw.Draw(img)
        # far strands first, dim; near strands bright and warmer
        order = np.argsort(z2[edges].mean(1))
        for a, b in edges[order]:
            depth = (z2[a] + z2[b]) / 4 + 0.5
            bend = 0.3 * np.sin(seed[a] * 5 + seed[b] + th)
            mx = (X[a] + X[b]) / 2 - (Y[b] - Y[a]) * bend
            my = (Y[a] + Y[b]) / 2 + (X[b] - X[a]) * bend
            u = np.linspace(0, 1, 5)
            cx = (1 - u) ** 2 * X[a] + 2 * (1 - u) * u * mx + u**2 * X[b]
            cy = (1 - u) ** 2 * Y[a] + 2 * (1 - u) * u * my + u**2 * Y[b]
            shade = col * (0.25 + 0.6 * depth) + hot * 0.25 * depth**3
            d.line(
                list(zip(cx, cy)),
                fill=tuple(np.clip(shade, 0, 255).astype(int)),
                width=1,
            )
        # synapses: currents running along strands (more and faster while Lostvayne is busy)
        count = 40 if active else 14
        for e, off in sparks[:count]:
            a, b = edges[int(e)]
            u = (off + i / n * (3 if active else 1)) % 1
            t0 = max(0.0, u - 0.6)
            d.line(
                [
                    (X[a] + (X[b] - X[a]) * t0, Y[a] + (Y[b] - Y[a]) * t0),
                    (X[a] + (X[b] - X[a]) * u, Y[a] + (Y[b] - Y[a]) * u),
                ],
                fill=(255, 170, 140),
                width=2,
            )
            hx, hy = X[a] + (X[b] - X[a]) * u, Y[a] + (Y[b] - Y[a]) * u
            d.ellipse((hx - 2.5, hy - 2.5, hx + 2.5, hy + 2.5), fill=(255, 240, 230))
        # bloom + white-hot core
        glow = img.filter(ImageFilter.GaussianBlur(big * 0.02))
        img = ImageChops.add(ImageChops.add(img, glow), glow)
        core = Image.new("RGB", (big, big), (0, 0, 0))
        r = float(big * (0.07 + 0.015 * np.sin(2 * th) + (0.03 if active else 0)))
        ImageDraw.Draw(core).ellipse((c - r, c - r, c + r, c + r), fill=(255, 230, 215))
        img = ImageChops.add(img, core.filter(ImageFilter.GaussianBlur(r * 0.8)))
        haze = Image.new("RGB", (big, big), (0, 0, 0))
        hr = big * 0.4
        ImageDraw.Draw(haze).ellipse(
            (c - hr, c - hr, c + hr, c + hr), fill=tuple(int(v * 0.35) for v in rgb)
        )
        img = ImageChops.add(img, haze.filter(ImageFilter.GaussianBlur(big * 0.12)))
        # No disc, no boundary: the mesh floats on full transparency. Alpha comes
        # from the render's own brightness, so only the glowing web/synapses/core
        # show and everything dark reads as empty space.
        out = img.convert("RGBA")
        alpha = img.convert("L").point(lambda v: 0 if v < 8 else min(255, int(v * 1.7)))
        out.putalpha(alpha)
        frames.append(out.resize((size, size), Image.LANCZOS))
    return frames


class Widget:
    """Small always-on-top orb: dim when idle, bright while you talk to Lostvayne. Click = open Lostvayne, drag = move."""

    KEY = "#010203"  # this colour is see-through on Windows
    ALPHA = {
        "idle": 0.9,
        "follow": 1.0,
        "hearing": 1.0,
        "thinking": 1.0,
        "speaking": 1.0,
        "paused": 0.55,
        "error": 0.9,
        "starting": 0.6,
    }
    ACTIVE = ("hearing", "thinking", "speaking", "follow")
    SIZE = 96

    def __init__(self, app: UltronApp):
        import tkinter as tk

        self.app = app
        self.SIZE = round(
            96 * ctypes.windll.user32.GetDpiForSystem() / 96
        )  # same look at any display scale
        self.root = tk.Tk()
        self.root.withdraw()
        self.win = tk.Toplevel(self.root)
        self.win.overrideredirect(True)
        self.win.attributes(
            "-topmost", True, "-transparentcolor", self.KEY, "-alpha", 0.4
        )
        self.win.configure(bg=self.KEY)
        self.LABEL_H = round(self.SIZE * 0.3)
        self.canvas = tk.Canvas(
            self.win,
            width=self.SIZE,
            height=self.SIZE + self.LABEL_H,
            bg=self.KEY,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack()
        self.img = self.canvas.create_image(0, 0, anchor="nw")
        # "ULTRON" under the orb — shadow first for legibility on any wallpaper.
        font = ("Segoe UI", max(10, round(self.SIZE * 0.11)), "bold")
        ty = self.SIZE + self.LABEL_H // 2
        self.canvas.create_text(
            self.SIZE // 2 + 1, ty + 1, text="LOSTVAYNE", fill="#1a0202", font=font
        )
        self.canvas.create_text(
            self.SIZE // 2, ty, text="LOSTVAYNE", fill="#ff3b2e", font=font
        )
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        x, y = app.s.get("widget_pos") or (sw - self.SIZE - 24, sh - self.SIZE - 90)
        # keep it on screen, counting every monitor (the virtual desktop)
        m = ctypes.windll.user32.GetSystemMetrics
        vx, vy, vw, vh = m(76), m(77), m(78), m(79)
        x, y = (
            min(max(vx, x), vx + vw - self.SIZE),
            min(max(vy, y), vy + vh - self.SIZE),
        )
        self.win.geometry(f"{self.SIZE}x{self.SIZE + self.LABEL_H}+{x}+{y}")
        self.frames: dict[str, list] = {}
        self.tick, self.press, self.shown = 0, None, None
        # Rendering all looks takes a few seconds, so do it off the UI thread.
        self.pil: dict[str, list] = {}

        def render():
            try:
                for st in (
                    "idle",
                    "starting",
                    "paused",
                    "hearing",
                    "speaking",
                    "thinking",
                    "follow",
                    "error",
                ):
                    self.pil[st] = orb_frames(
                        UltronApp.COLORS[st], self.SIZE, active=st in self.ACTIVE
                    )
            except Exception:
                log.exception("Orb rendering failed")

        threading.Thread(target=render, daemon=True, name="ultron-orb").start()
        self.menu = tk.Menu(self.win, tearoff=0)
        self.menu.add_command(label="Open Lostvayne", command=open_hud)
        self.menu.add_command(label="Hide this widget", command=app.toggle_widget)
        for ev, fn in (
            ("<ButtonPress-1>", self._down),
            ("<B1-Motion>", self._drag),
            ("<ButtonRelease-1>", self._up),
            ("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root)),
        ):
            self.canvas.bind(ev, fn)
        self._frame()

    def _down(self, e):
        self.press = [e.x_root, e.y_root, self.win.winfo_x(), self.win.winfo_y(), False]

    def _drag(self, e):
        x0, y0, wx, wy, moved = self.press
        dx, dy = e.x_root - x0, e.y_root - y0
        if moved or abs(dx) + abs(dy) > 4:
            self.press[4] = True
            self.win.geometry(f"+{wx + dx}+{wy + dy}")

    def _up(self, _e):
        if self.press and self.press[4]:
            self.app.s["widget_pos"] = [self.win.winfo_x(), self.win.winfo_y()]
            save_settings(self.app.s)
        else:
            open_hud()
        self.press = None

    def _frame(self):
        if self.app.done:
            self.root.destroy()
            return
        state = self.app.state or "starting"
        visible = self.app.s.get("widget", True)
        if visible != self.shown:
            (self.win.deiconify if visible else self.win.withdraw)()
            self.shown = visible
        if visible:
            self.win.attributes("-topmost", True, "-alpha", self.ALPHA[state])
            from PIL import ImageTk

            for st in (
                state,
                "idle",
            ):  # the idle look stands in until this state's frames are drawn
                if st not in self.frames and st in self.pil:
                    self.frames[st] = [ImageTk.PhotoImage(f) for f in self.pil[st]]
            frames = self.frames.get(state) or self.frames.get("idle")
            if frames:
                self.tick += 1
                i = (
                    self.tick if state in self.ACTIVE else self.tick // 2
                )  # calm states turn slowly
                self.canvas.itemconfigure(self.img, image=frames[i % len(frames)])
        self.root.after(70, self._frame)

    def run(self):
        self.root.mainloop()


# -- tray app -----------------------------------------------------------------------------------


class UltronApp:
    COLORS = {
        "idle": (255, 40, 30),
        "follow": (255, 90, 40),
        "hearing": (255, 70, 50),
        "thinking": (255, 150, 30),
        "speaking": (255, 30, 20),
        "paused": (110, 110, 110),
        "holding": (150, 60, 40),
        "error": (180, 0, 200),
        "starting": (110, 111, 110),
    }
    TIPS = {
        "idle": 'Lostvayne: say "Lostvayne"',
        "follow": "Lostvayne: listening for your follow-up",
        "hearing": "Lostvayne: hearing you",
        "thinking": "Lostvayne: thinking",
        "speaking": "Lostvayne: speaking",
        "paused": "Lostvayne: muted, the microphone is off",
        "holding": 'Lostvayne: on hold, say "I\'m back"',
        "error": "Lostvayne: microphone problem (see desktop.log)",
        "starting": "Lostvayne: starting up",
    }

    def __init__(self):
        self.s = load_settings()
        self.mouth = Mouth(self.s)
        self.brain = Brain(self.mouth)
        self.ears = Ears(self)
        self.hud_listening = False
        self.conversing = False
        self.holding = False  # "wait a sec"
        self.held: tuple[str, float] = ("", 0.0)  # the question that was interrupted, and when
        self.summon = threading.Event()  # set by the hotkey
        self.hot = 0  # the key of the hotkey
        from ultron.circle import Circle

        self.circle = Circle()  # used only when it was switched on in the widget's menu
        self.keys = HoldKeys(self._keys_held)  # Ctrl+Alt
        self.by_keys = False
        self.hint: tuple[str, str, float] = ("", "", 0.0)  # a title, a line, and until when the notch shows them
        self.level, self.words = 0.0, ""  # for the status at the top: how loud you are, and what was understood
        self.state = ""
        self.icon = None
        self.done = False
        from ultron.launch import Launch

        self.launch = Launch(HOME_DIR)
        from ultron import modes

        self.mode = modes.current()  # one of the seven; the dragon wears its colour

    def _image(self, rgb):
        from PIL import Image, ImageDraw

        state = next((k for k, v in self.COLORS.items() if v == rgb), "idle")
        if self.s.get("orb") == "dragon":
            try:
                from ultron import orb_dragon

                return orb_dragon.icon(state if state in orb_dragon.MOODS else "idle", 64)
            except Exception:
                log.exception("Drawing the tray icon failed")
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((4, 4, 60, 60), outline=rgb + (255,), width=6)
        d.ellipse((22, 22, 42, 42), fill=rgb + (255,))
        return img

    def set_state(self, state: str) -> None:
        if state == self.state or self.icon is None:
            return
        self.state = state
        self.icon.icon = self._image(self.COLORS[state])
        self.icon.title = self.TIPS[state]

    def _events(self) -> None:
        """Speak reminders / morning brief, pause while the HUD listens, and
        bring the server back if it ever stops."""
        silent = 0
        while True:
            try:
                d = _HTTP.get(
                    f"{API}/v1/ultron/events", params={"client": "desktop", "muted": int(not self.s["listening"])}, timeout=5
                ).json()
                silent = 0
                if d.get("off"):  # the off switch of the page, or "switch yourself off"
                    self.quit()
                    return
                self.mode = d.get("mode") or self.mode
                if d.get("mute") is not None and bool(d["mute"]) == self.s["listening"]:
                    self.mute(bool(d["mute"]))  # pressed on the page
                self.hud_listening = bool(d.get("hud_listening"))
                for ev in d.get("events", []):
                    if (
                        time.time() - ev.get("ts", 0) < 600
                    ):  # don't read out stale reminders
                        self.mouth.say(_persona(ev["text"]))
                        if _ASKED.search(ev["text"]):
                            self.conversing = True  # the answer needs no wake word
                        if self.icon is not None:
                            self.icon.notify(ev["text"][:250], "Lostvayne")
            except Exception:
                silent += 1
                self.hud_listening = False  # a dead server can't hold the mic
                if silent >= 8 and not _port_open(int(API.rsplit(":", 1)[1])):
                    log.warning("The server stopped; starting it again")
                    try:
                        ensure_services()
                    except Exception:
                        log.exception("Restarting the server failed")
                    silent = 0
            time.sleep(2)

    def _toggle(self, key: str):
        def fn(_icon, _item):
            self.s[key] = not self.s[key]
            save_settings(self.s)

        return fn

    def mute(self, on: bool | None = None) -> None:
        """Close or open the microphone, and be quiet at once."""
        self.s["listening"] = (not self.s["listening"]) if on is None else not on
        save_settings(self.s)
        self.conversing = self.holding = False
        if not self.s["listening"]:
            self.mouth.stop()
            self.set_state("paused")
        log.info("Microphone %s", "on" if self.s["listening"] else "muted")

        def tell() -> None:  # the page closes its microphone as well
            try:
                _HTTP.post(f"{API}/v1/ultron/mute", params={"on": not self.s["listening"], "client": "desktop"}, timeout=5)
            except httpx.HTTPError:
                pass  # the server is not up; it hears of it with the next question for news

        threading.Thread(target=tell, daemon=True).start()

    def key_down(self) -> bool:
        """Is the hotkey still held? Ctrl, Alt and the key itself."""
        held = ctypes.windll.user32.GetAsyncKeyState
        return self.keys.active or (bool(self.hot) and all(held(k) & 0x8000 for k in (0x11, 0x12, self.hot)))

    def ears_open(self) -> bool:
        """May the microphone be used now? Muted means no, unless the user lets the held keys open it."""
        return bool(self.s["listening"] or (self.s.get("hold_only") and self.keys.active))

    def _keys_held(self) -> None:
        """The very moment Ctrl+Alt is held: it shows at once, before a word is spoken."""
        if self.ears_open():
            if self.s["listening"]:
                self.set_state("hearing")
            else:  # it is opened only now, which takes a moment: "hearing" would be a lie, and your first words would be lost
                self.hint = ("One moment", "The microphone is opening.", time.time() + 4)
            expect()
        else:
            self.hint = ("Muted", "Ctrl+Alt+M opens the microphone.", time.time() + 2.2)

    def keep_page_out(self) -> None:
        """The open window has ears of its own. While the keys are held, and until it is answered, only one of the two listens."""
        if not self.hud_listening:
            return

        def tell() -> None:
            quiet_since = 0.0
            while not quiet_since or time.time() - quiet_since < 1.0:
                try:
                    _HTTP.post(f"{API}/v1/ultron/hold", params={"seconds": 3}, timeout=3)
                except Exception:
                    return
                busy = self.key_down() or self.brain.busy or self.circle.busy or self.mouth.speaking or self.state in ("hearing", "thinking")
                quiet_since = 0.0 if busy else quiet_since or time.time()
                time.sleep(0.8)

        threading.Thread(target=tell, daemon=True, name="ultron-one-ear").start()

    @property
    def said(self) -> str:
        return self.brain.last

    def asked(self) -> bool:
        """Lostvayne has asked something and waits for a yes or a no."""
        return self.conversing and not self.mouth.speaking and time.time() - self.mouth.last_spoke < 12 and self.ears._awaited()

    def _hotkey(self) -> None:
        """Ctrl+Alt+Space (or L, or J), from any app, is the same as saying the name."""
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        for name, key in (("Space", 0x20), ("L", 0x4C), ("J", 0x4A)):  # first one no other app uses
            if user32.RegisterHotKey(None, 1, 0x4000 | 0x0002 | 0x0001, key):
                log.info("Hotkey: Ctrl+Alt+%s (tap it, or hold it while you speak)", name)
                self.hot = self.keys.also = key
                break
        else:
            log.warning("Every hotkey is taken by another app")
            return
        if not user32.RegisterHotKey(None, 2, 0x4000 | 0x0002 | 0x0001, 0x4D):
            log.warning("Ctrl+Alt+M is taken by another app; mute from the widget or the tray")
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312:  # WM_HOTKEY
                self.mute() if msg.wParam == 2 else self.summon.set()

    def _set_mic(self, name: str):
        def fn(_icon, _item):
            self.s["mic"] = name
            save_settings(self.s)
            self.ears.restart.set()

        return fn

    def menu(self):
        import pystray
        from pystray import MenuItem as Item

        mics = [
            Item(
                n,
                self._set_mic(n),
                checked=lambda _i, n=n: self.s["mic"] == n,
                radio=True,
            )
            for n in list_mics()
        ]
        return pystray.Menu(
            Item("Open Lostvayne", lambda *_: open_hud(), default=True),
            Item(
                "Floating widget",
                lambda *_: self.toggle_widget(),
                checked=lambda _i: self.s.get("widget", True),
            ),
            Item("Mute microphone (Ctrl+Alt+M)", lambda *_: self.mute(), checked=lambda _i: not self.s["listening"]),
            Item(
                "Private voice (offline, robotic)",
                self._toggle("private_voice"),
                checked=lambda _i: self.s["private_voice"],
            ),
            Item(
                "Two claps wake it",
                self._toggle("clap"),
                checked=lambda _i: self.s.get("clap", True),
            ),
            Item("Microphone", pystray.Menu(*mics)),
            Item(
                "Start with Windows",
                lambda *_: set_autostart(not autostart_on()),
                checked=lambda _i: autostart_on(),
            ),
            pystray.Menu.SEPARATOR,
            Item("Switch Lostvayne off", self.quit),
        )

    def toggle_widget(self) -> None:
        self.s["widget"] = not self.s.get("widget", True)
        save_settings(self.s)

    def quit(self, *_: object) -> None:
        """Off, completely: the window, the widget, the ears, and every service that was started for them."""
        if self.done:
            return
        log.info("Switched off")
        self.done = True
        self.mouth.stop()
        self.launch.end()
        try:  # asks the window to close, as its own X does
            subprocess.run(["taskkill", "/IM", "Lostvayne.exe"], creationflags=NOWIN, capture_output=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass
        stop_services()
        if self.icon is not None:
            self.icon.stop()

    def _boot(self) -> None:
        self.set_state("starting")
        ensure_services(self.launch)
        if not self.s["listening"]:
            self.set_state("paused")  # the window says "Muted" now, and so does the widget
        threading.Thread(target=self._events, daemon=True, name="ultron-events").start()
        threading.Thread(target=self.ears.run, daemon=True, name="ultron-ears").start()
        threading.Thread(target=self._hotkey, daemon=True, name="ultron-hotkey").start()
        if self.s.get("ctrl_alt", True):
            self.keys.start()

    def run(self) -> None:
        import pystray

        self.icon = pystray.Icon(
            "ultron",
            self._image(self.COLORS["starting"]),
            "Lostvayne: starting up",
            self.menu(),
        )
        threading.Thread(target=self._boot, daemon=True, name="ultron-boot").start()
        self.icon.run_detached()  # tray runs in the background; the widget needs the main thread
        if self.s.get("orb") == "dragon":
            from ultron.orb_window import DragonWidget

            DragonWidget(self, open_hud, save_settings).run()
        else:
            Widget(self).run()


def forget_words(path: Path, days: int = 7) -> None:
    """What was overheard helps to find a fault, for a week. After that the log keeps only what the app did."""
    old = time.strftime("%Y-%m-%d", time.localtime(time.time() - days * 86400))
    spoken = re.compile(r"^(\d{4}-\d\d-\d\d) .*?: (?:Heard|Wake check|Answer|Not for me|Heard with the key held): ")
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
        kept = [x for x in lines if not ((m := spoken.match(x)) and m[1] < old)]
        if len(kept) < len(lines):
            path.write_text("".join(kept), encoding="utf-8")
    except OSError:
        pass  # another time


def main() -> None:
    HOME_DIR.mkdir(exist_ok=True)
    logging.basicConfig(
        filename=HOME_DIR / "desktop.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)  # no line per 4-second poll
    # One copy only (a second one would answer every question twice).
    ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\UltronDesktop")
    if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        if "--open" in sys.argv:  # already running: the shortcut just opens the window
            open_hud()
            time.sleep(3)
        return
    forget_words(HOME_DIR / "desktop.log")
    try:  # draw the orb at real pixels (sharp) instead of letting Windows stretch it
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass
    load_env()
    if "--open" in sys.argv:
        open_hud()
    try:
        UltronApp().run()
    except Exception:
        log.exception("Lostvayne desktop crashed")
        raise


if __name__ == "__main__":
    if "--check" in sys.argv:  # quick self-check, no mic or tray
        assert (
            _WAKE_PREFIX.sub("", "Hey Lostvayne, what's the time?").strip()
            == "what's the time?"
        )
        assert (
            _WAKE_PREFIX.match(" He Lostvayne")
            and _WAKE_PREFIX.match("Lost vane.")
            and not _WAKE_PREFIX.match("Last week")
        )
        assert _HALLUCINATION.match("Thank you.") and not _HALLUCINATION.match(
            "thank you for the help"
        )
        assert _STOP.match("stop") and not _STOP.match("stop the music")
        print("mic:", pick_mic(""), list_mics())
        print("desktop checks ok")
    else:
        main()
