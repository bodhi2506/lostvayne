"""Lostvayne's voice: an online neural voice plus a metallic, layered effect, or a voice on this PC.

Used by the desktop app, the HUD (/v1/ultron/speak) and Telegram voice notes. The user picks it in the settings (voice.json).
ponytail: plain numpy/scipy filters (comb + doubling + ring mod), no DSP library.
Tune the defaults with ULTRON_VOICE / ULTRON_PITCH / ULTRON_FX (0 = clean, 0.4 = soft, the default, 1 = metallic).

What is marked PRIVATE, like a description of the screen, is only ever spoken on this PC.
"""

from __future__ import annotations

import asyncio
import io
import logging
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

from ultron import voice_line
from ultron.core.paths import get_config_dir
from ultron.safe_file import read_json, write_json

log = logging.getLogger("ultron.desktop")
VOICE = os.environ.get("ULTRON_VOICE", "en-US-ChristopherNeural")
PITCH = os.environ.get("ULTRON_PITCH", "-7Hz")
RATE = os.environ.get("ULTRON_RATE", "-4%")
PRIVATE = "\u2063"  # an invisible sign in front of a sentence that must not leave this PC
LOCAL, LOCAL_WOMAN = "this-pc", "this-pc-woman"
SPEAKERS = {LOCAL: 2, LOCAL_WOMAN: 3}  # of the Kitten voice: the deepest one, and a clear woman's voice
VOICES: dict[str, tuple[str, str]] = {
    "en-US-ChristopherNeural": ("Christopher", "Deep and calm, as it came"),
    "en-US-AndrewNeural": ("Andrew", "Warm and natural"),
    "en-US-BrianNeural": ("Brian", "Casual and sincere"),
    "en-US-GuyNeural": ("Guy", "Lively, with passion"),
    "en-US-AvaNeural": ("Ava", "Expressive and caring"),
    "en-US-EmmaNeural": ("Emma", "Cheerful and clear"),
    "en-GB-RyanNeural": ("Ryan", "British, like a butler"),
    "en-GB-SoniaNeural": ("Sonia", "British, friendly"),
    "en-IN-PrabhatNeural": ("Prabhat", "Indian English"),
    "en-IN-NeerjaNeural": ("Neerja", "Indian English, friendly"),
    "hi-IN-SwaraNeural": ("Swara", "For answers in Hindi"),
    "bn-IN-BashkarNeural": ("Bashkar", "For answers in Bengali"),
    "bn-IN-TanishaaNeural": ("Tanishaa", "For answers in Bengali"),
    LOCAL: ("This PC", "Works without the internet; nothing is sent"),
    LOCAL_WOMAN: ("This PC, a woman", "Works without the internet; nothing is sent"),
}


def settings() -> dict[str, Any]:
    """The chosen voice, how strong the effect is (0..1), and the speed in percent."""
    try:
        d = read_json(get_config_dir() / "voice.json") or {}
    except OSError:
        d = {}
    out: dict[str, Any] = {"voice": VOICE, "fx": float(os.environ.get("ULTRON_FX", "0.4")), "rate": int(re.sub(r"[^-\d]", "", RATE) or 0)}
    return {**out, **_valid(d)}


def _valid(d: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if d.get("voice") in VOICES:
        out["voice"] = d["voice"]
    for key, low, high in (("fx", 0.0, 1.0), ("rate", -30, 30)):
        if isinstance(d.get(key), (int, float)) and not isinstance(d[key], bool):
            out[key] = type(low)(min(high, max(low, d[key])))
    return out


def choose(change: dict[str, Any]) -> dict[str, Any]:
    now = {**(read_json(get_config_dir() / "voice.json") or {}), **_valid(change)}
    write_json(get_config_dir() / "voice.json", now)
    if now.get("voice") in SPEAKERS:
        warm()
    return settings()


def offered() -> dict[str, tuple[str, str]]:
    """The voices to choose from: the second one of this PC needs the Kitten model."""
    return {k: v for k, v in VOICES.items() if k != LOCAL_WOMAN or offline_model()}


def stays_here(text: str, voice: str | None = None) -> bool:
    """Is this spoken by this PC itself?"""
    return PRIVATE in text or (voice or settings()["voice"]) in SPEAKERS


def fx(audio: np.ndarray, sr: int, amount: float | None = None) -> np.ndarray:
    """Metallic resonance + a second, slightly late voice + a faint digital buzz."""
    from scipy.signal import butter, lfilter

    k = float(os.environ.get("ULTRON_FX", "0.4")) if amount is None else amount
    x = audio.mean(axis=1) if audio.ndim > 1 else audio
    x = x.astype(np.float32)
    if k <= 0:
        return x
    d = int(sr * 0.0085)  # ~118 Hz comb = hollow metal-mask ring
    a = np.zeros(d + 1)
    a[0], a[d] = 1.0, -0.5
    comb = lfilter([1.0], a, x)
    late = np.concatenate([np.zeros(int(sr * 0.021), np.float32), x])[
        : len(x)
    ]  # layered "many voices"
    b, a2 = butter(2, 260 / (sr / 2))
    low = lfilter(b, a2, x)
    t = np.arange(len(x)) / sr
    ring = x * np.sin(2 * np.pi * 46 * t)
    y = x + k * (0.32 * comb + 0.28 * late + 0.55 * low + 0.12 * ring)
    if k < 1:  # soften the sharp "s" and "t" sounds
        b, a2 = butter(1, 5200 / (sr / 2))
        y = 0.45 * y + 0.55 * lfilter(b, a2, y)
    peak = float(np.max(np.abs(y))) or 1.0
    return (y / peak * (0.9 if k >= 1 else 0.78)).astype(np.float32)


def spoken(text: str) -> str:
    """Spelled Lostvayne, said "lost vein". Its old name, from a folder or a web address
    a reply mentions, is never said."""
    return re.sub(r"/?\b(?:lostvayne|(?:open)?ultron)\b", "Lost Vein", text.replace(PRIVATE, ""), flags=re.I)


def private(text: str) -> str:
    """Marks every sentence, because an answer is spoken and split sentence by sentence."""
    return PRIVATE + re.sub(r"(?<=[.!?…])(\s+)(?=\S)", rf"\1{PRIVATE}", text.strip())


def for_cloud(text: str) -> str:
    """An earlier answer as a cloud model may see it: without what was private in it."""
    before, mark, _ = text.partition(PRIVATE)
    return f"{before.rstrip()} (A private answer. It stays on this PC.)".strip() if mark else text


def synth(text: str, voice: str | None = None, amount: float | None = None, rate: int | None = None) -> tuple[np.ndarray, int]:
    """Text -> (mono float32 audio with the Lostvayne effect, sample rate). Private text and the voice of this PC need no internet."""
    now = settings()
    voice, amount, rate = voice or now["voice"], now["fx"] if amount is None else amount, now["rate"] if rate is None else rate
    if stays_here(text, voice):
        return offline(text, amount, rate, SPEAKERS.get(voice, SPEAKERS[LOCAL]))
    import edge_tts
    import soundfile as sf

    pitch, speed = PITCH if voice == VOICE else "+0Hz", f"{rate:+d}%"
    if len(text) < 900:
        try:
            data, sr = sf.read(io.BytesIO(voice_line.say(spoken(text), voice, speed, pitch)), dtype="float32")
            return fx(data, sr, amount), sr
        except Exception as exc:
            log.info("The open line to the voice failed (%s); once more in the ordinary way", type(exc).__name__)

    async def grab() -> bytes:
        buf = b""
        async for chunk in edge_tts.Communicate(spoken(text), voice, rate=speed, pitch=pitch).stream():
            if chunk["type"] == "audio":
                buf += chunk["data"]
        return buf

    data, sr = sf.read(io.BytesIO(asyncio.run(grab())), dtype="float32")
    return fx(data, sr, amount), sr


_offline_lock = threading.Lock()
_model: Any = None


def offline_model() -> Path | None:
    """The folder of a Kitten voice (github.com/KittenML/KittenTTS, packed for sherpa-onnx), when there is one."""
    d = os.environ.get("ULTRON_OFFLINE_VOICE", "").strip()
    return Path(d) if d and (Path(d) / "voices.bin").is_file() else None


def _neural() -> tuple[Any, Any] | None:
    """(the voice, what turns words into sounds), loaded once."""
    global _model
    folder = offline_model()
    if folder is None or _model is not None:
        return _model
    import espeakng_loader
    import sherpa_onnx as so
    from phonemizer.backend import EspeakBackend
    from phonemizer.backend.espeak.wrapper import EspeakWrapper

    net = next(iter(sorted(folder.glob("*.onnx"))))
    part = so.OfflineTtsKittenModelConfig(model=str(net), voices=str(folder / "voices.bin"), tokens=str(folder / "tokens.txt"))
    voice = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(kitten=part, num_threads=2), max_num_sentences=1))
    EspeakWrapper.set_library(espeakng_loader.get_library_path())
    EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
    _model = voice, EspeakBackend("en-us", preserve_punctuation=True, with_stress=True)
    return _model


def expect() -> None:
    """Somebody has begun to talk, so an answer will be spoken soon."""
    if settings()["voice"] not in SPEAKERS:
        voice_line.LINE.warm()


def warm() -> None:
    """Loading takes several seconds, so it begins before the first word is needed."""

    def load() -> None:
        with _offline_lock:
            try:
                _kitten("Ready.", 0, SPEAKERS[LOCAL])
            except Exception:
                log.warning("The neural voice of this PC did not load", exc_info=True)

    if offline_model() and _model is None:
        threading.Thread(target=load, daemon=True, name="ultron-warm-voice").start()


def _bare(audio: np.ndarray, sr: int) -> np.ndarray:
    """Without the silence that the voice puts around every sentence."""
    loud = np.flatnonzero(np.abs(audio) > 0.012)
    return audio[max(0, loud[0] - sr // 40) : loud[-1] + sr // 16] if len(loud) else audio[:0]


def _kitten(text: str, rate: int, speaker: int) -> tuple[np.ndarray, int]:
    import sherpa_onnx as so

    voice, sounds = _neural()  # type: ignore[misc]
    parts = [p for p in re.split(r"(?<=[.!?…;:])\s+", text) if re.search(r"\w", p)]
    out: list[np.ndarray] = []
    for part in sounds.phonemize(parts, strip=True):  # one by one: made together, there is a stray sound between two sentences
        how = so.GenerationConfig()
        how.sid, how.speed = speaker, 1 + rate / 100
        how.phoneme_codepoints = [[ord(c) for c in " ".join(re.findall(r"\w+|[^\w\s]", part))]]  # words and punctuation apart, as it has learned them
        got = voice.generate(part, how)
        out += [np.zeros(got.sample_rate // 5, np.float32)] if out else []
        out.append(_bare(np.asarray(got.samples, np.float32), got.sample_rate))
    return np.concatenate(out) if out else np.zeros(0, np.float32), voice.sample_rate


def offline(text: str, amount: float = 0.0, rate: int = 0, speaker: int = SPEAKERS[LOCAL]) -> tuple[np.ndarray, int]:
    """Made on this PC: the neural voice when there is one, otherwise the voice of Windows."""
    text = spoken(text)
    if offline_model():
        with _offline_lock:
            try:
                audio, sr = _kitten(text, rate, speaker)
                if len(audio) > sr // 10:
                    return fx(audio, sr, amount), sr
                log.warning("The neural voice of this PC stayed silent; using the one of Windows")
            except Exception:
                log.warning("The neural voice of this PC failed; using the one of Windows", exc_info=True)
    return fx(_windows(text, rate), 22050, amount), 22050


def _start_com() -> None:
    import comtypes

    comtypes.CoInitialize()


# One thread for as long as the app runs: Windows' objects that outlive their thread can crash the whole server.
_SAPI = ThreadPoolExecutor(1, thread_name_prefix="ultron-sapi", initializer=_start_com)


def _windows(text: str, rate: int) -> np.ndarray:
    return _SAPI.submit(_sapi, text, rate).result(timeout=60)


def _sapi(text: str, rate: int) -> np.ndarray:
    import comtypes.client

    voice, stream = comtypes.client.CreateObject("SAPI.SpVoice"), comtypes.client.CreateObject("SAPI.SpMemoryStream")
    stream.Format.Type = 22  # 22 kHz, 16 bit, mono
    voice.AudioOutputStream = stream
    voice.Rate = round(rate / 10)
    voice.Speak(text)
    return np.frombuffer(bytes(stream.GetData()), np.int16).astype(np.float32) / 32768


def wav_bytes(
    audio: np.ndarray, sr: int, fmt: str = "WAV", subtype: str | None = None
) -> bytes:
    import soundfile as sf

    out = io.BytesIO()
    sf.write(out, audio, sr, format=fmt, subtype=subtype)
    return out.getvalue()


if __name__ == "__main__":
    import sys

    sr = 24000
    tone = np.sin(2 * np.pi * 220 * np.arange(sr) / sr).astype(np.float32) * 0.5
    y = fx(tone, sr)
    assert (
        y.shape == tone.shape and np.max(np.abs(y)) <= 0.91 and not np.allclose(y, tone)
    )
    assert np.allclose(fx(tone, sr, 0), tone)
    print("ultron fx ok")
    if len(sys.argv) > 1:  # python -m ultron.ultron_voice out.wav "text"
        a, r = synth(
            sys.argv[2] if len(sys.argv) > 2 else "I am Lostvayne. How can I help, sir?"
        )
        open(sys.argv[1], "wb").write(wav_bytes(a, r))
        print("wrote", sys.argv[1])
