"""NVIDIA Parakeet speech recognition, fully offline (sherpa-onnx).

About 3x faster than Whisper base.en on a 2-core laptop. Used by the desktop orb
and by the HUD page when ULTRON_PARAKEET_DIR (cloud-keys.env) points at the model;
otherwise load() returns None and Whisper is used.
"""

from __future__ import annotations

import io
import logging
import os
import re
import threading
import time
from pathlib import Path
from typing import Any, Iterable, NamedTuple

import numpy as np

from ultron import turn
from ultron.core.paths import get_config_dir

log = logging.getLogger("ultron.desktop")
SR = 16000
HOTWORDS = ("Lost Vein", "Hey Lost Vein", "Okay Lost Vein", "Lost Vein project", "Claude mode", "Pilot mode", "Claude", "GitHub", "Hermes", "Jarvis")
_BABBLE = re.compile(r"\b([\w']+)(?:\W+\1\b){3,}", re.I)  # "Claude Claude Claude Claude": music, heard through the word list
_ORDER = re.compile(r"^\W*(?:stop|quiet|enough|cancel|never ?mind|wait\b.{0,14}|hold on\b.{0,12}|hang on\b.{0,12}|(?:one|just a|just one) (?:sec|second|minute|moment)|ruko|bas|chup)\W*$", re.I)
LEVEL = 0.12  # how loud the voice should reach the model
MOST = 12.0  # a whisper is raised this much at most, so that silence stays silence


def _boost(folder: Path, taught: Iterable[str]) -> dict[str, Any]:
    """Options that make Ultron's own words, and ones the user taught, easier to hear."""
    own = [v for v in taught if re.fullmatch(r"[A-Za-z' ]{3,30}", v)][-40:]
    # One file per process: the orb and the server may start at the same moment.
    words = get_config_dir() / f"hotwords-{os.getpid()}.txt"
    vocab = get_config_dir() / f"parakeet-bpe-{os.getpid()}.vocab"
    words.write_text("\n".join(dict.fromkeys([*HOTWORDS, *own])) + "\n", encoding="utf-8")
    pieces = [
        line.rsplit(" ", 1)[0]
        for line in (folder / "tokens.txt").read_text(encoding="utf-8").splitlines()
    ]
    vocab.write_text(
        "".join(f"{t}\t{-i}\n" for i, t in enumerate(pieces) if not t.startswith("<blk")),
        encoding="utf-8",
    )
    return {
        "decoding_method": "modified_beam_search",
        "hotwords_file": str(words),
        # Measured: 2 finds "Ultron" in 15 of 18 hard clips (11 without); 3 and up
        # starts hearing it in other people's sentences.
        "hotwords_score": 2.0,
        "modeling_unit": "bpe",
        "bpe_vocab": str(vocab),
    }


def load(taught: Iterable[str] = ()) -> Any:
    """The recognizer, or None when the model is not set up or fails to load."""
    folder = Path(os.environ.get("ULTRON_PARAKEET_DIR", "") or "missing")
    if not (folder / "encoder.int8.onnx").is_file():
        return None
    boost: dict[str, Any] = {}
    try:
        import sherpa_onnx

        boost = _boost(folder, taught)
        model = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=str(folder / "encoder.int8.onnx"),
            decoder=str(folder / "decoder.int8.onnx"),
            joiner=str(folder / "joiner.int8.onnx"),
            tokens=str(folder / "tokens.txt"),
            num_threads=2,  # measured faster than 4 on a 2-core laptop
            model_type="nemo_transducer",
            **boost,
        )
        transcribe(model, np.zeros(SR, np.float32))  # the first run is slow; do it now
        return model
    except Exception:
        log.warning("Parakeet did not load; using Whisper", exc_info=True)
        return None
    finally:
        for key in ("hotwords_file", "bpe_vocab"):
            if key in boost:
                Path(boost[key]).unlink(missing_ok=True)


def louder(audio: np.ndarray) -> np.ndarray:
    """The voice at a steady level, with a moment of quiet before it.

    Measured on the user's own recording: a quiet laptop microphone turned "voice model" into "forest model".
    """
    n = SR // 50
    if len(audio) < n * 4:
        return audio
    level = np.sqrt(np.mean(audio[: len(audio) // n * n].reshape(-1, n) ** 2, axis=1))
    voice = level[level > 0.25 * level.max()]
    gain = min(MOST, LEVEL / (float(np.sqrt(np.mean(voice**2))) + 1e-6), 0.98 / (float(np.abs(audio).max()) + 1e-6))
    return np.concatenate([np.zeros(SR // 5, np.float32), (audio * max(1.0, gain)).astype(np.float32)])


def transcribe(model: Any, audio: np.ndarray) -> str:
    stream = model.create_stream()
    stream.accept_waveform(SR, louder(audio))
    model.decode_stream(stream)
    text = stream.result.text.strip()
    return "" if _BABBLE.search(text) else text


# -- shared copy for the server (the HUD page uploads recorded audio) ---------------

_lock = threading.Lock()
_model: Any = None
_tried = False


def shared() -> Any:
    global _model, _tried
    with _lock:
        if not _tried:
            from ultron.speech_learn import Learner

            _model, _tried = load(Learner().vocabulary()), True
        return _model


TURN_S = 12  # so much of one sentence is heard in one go; more would make the answer slow
KEEP_S = 0.35  # of the silence after a piece: pauses should not use up the room for words


class _Turn(NamedTuple):
    """A sentence with pauses in it, so far."""

    at: float
    sure: str  # what was said before the sound below
    sound: np.ndarray
    text: str  # what the sound says


_turns: dict[str, _Turn] = {}


def hear_upload(data: bytes, quiet: float = 0.0, turn_id: str = "") -> tuple[str, bool] | None:
    """(text, has the speaker finished) for a recording ending in *quiet* seconds of silence.

    Recordings with the same *turn_id* are parts of one sentence. They are heard together, because a scrap by
    itself is easily misheard; the text is then always that of the whole sentence so far.

    None when Parakeet is not available.
    """
    model = shared()
    if model is None:
        return None
    from faster_whisper.audio import decode_audio

    audio = decode_audio(io.BytesIO(data), sampling_rate=SR)
    spare = int((quiet - KEEP_S) * SR)
    if spare > 0:
        audio, quiet = audio[:-spare], KEEP_S
    now = time.time()
    for old in [k for k, t in _turns.items() if now - t.at > 90]:
        _turns.pop(old, None)
    turn_so_far = _turns.get(turn_id)
    if len(audio) < SR // 5:
        return (f"{turn_so_far.sure} {turn_so_far.text}".strip() if turn_so_far else ""), True
    sure = ""
    if turn_so_far and len(audio) < 1.9 * SR:  # "stop" must not wait until the whole sentence is heard again
        with _lock:
            order = transcribe(model, np.concatenate([audio, np.zeros(SR // 4, np.float32)]))
        if _ORDER.match(order):
            _turns.pop(turn_id, None)
            return order, True
    if turn_so_far:
        if len(turn_so_far.sound) + len(audio) <= TURN_S * SR:
            sure, audio = turn_so_far.sure, np.concatenate([turn_so_far.sound, audio])
        else:  # long enough: those words stand, and a new stretch begins
            sure = f"{turn_so_far.sure} {turn_so_far.text}".strip()
    text, done = _alone(model, audio, quiet)
    if turn_id:
        _turns[turn_id] = _Turn(now, sure, audio, text)
    return f"{sure} {text}".strip(), done


def heard_whole(turn_id: str) -> bool:
    """Whether the last text for this sentence covers all of it, not only the last recording."""
    return turn_id in _turns


def _alone(model: Any, audio: np.ndarray, quiet: float) -> tuple[str, bool]:
    with _lock:
        text = transcribe(model, np.concatenate([audio, np.zeros(SR // 4, np.float32)]))
    score = turn.ending(audio, quiet)
    done = turn.finished(text, score)
    log.info("Heard %d words, sounds finished: %s -> %s", len(text.split()), "?" if score is None else f"{score:.2f}", done)
    return text, done
