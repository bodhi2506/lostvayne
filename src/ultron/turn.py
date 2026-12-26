"""Has the speaker finished, or only paused for breath?

Two judges, both offline: the words ("...and the" wants more) and the sound of the voice
(Smart Turn v3.2, BSD-2, https://github.com/pipecat-ai/smart-turn). A wrong "finished" costs
nothing much, because the listener keeps recording and joins on whatever comes next; a wrong
"more is coming" only costs a short wait. Without the model file the words decide alone.
"""

from __future__ import annotations

import logging
import os
import re
import threading
from pathlib import Path
from typing import Any

import numpy as np

from ultron.speech_learn import unfinished

from ultron.core.paths import get_config_dir

log = logging.getLogger("ultron.desktop")
SR = 16000
WINDOW = 8 * SR  # what the model looks at
# Measured on 50 clips (Indian English voices cut mid-sentence): judged 0.2 s after the last word,
# 0.35 lets 4 of 29 pauses through. After 0.9 s of silence nearly twice as many fool it.
KEEP_QUIET = 0.2
ENOUGH = 0.35

_ORDER = re.compile(
    r"^\W*(?:open|close|play|pause|stop|mute|unmute|next|skip|lock|minimi[sz]e|maximi[sz]e|yes|no|send|cancel|go|listen|hello|hey|hi|thanks)\b",
    re.I,
)
_lock = threading.Lock()
_loaded: tuple[Any, Any] | None = None
_tried = False


def _model() -> tuple[Any, Any] | None:
    """(onnx session, feature extractor), loaded once, or None when the file is missing or broken."""
    global _loaded, _tried
    with _lock:
        if _tried:
            return _loaded
        _tried = True
        path = Path(os.environ.get("ULTRON_TURN_MODEL") or get_config_dir() / "models/smart-turn-v3.2-cpu.onnx")
        if not path.is_file():
            log.info("No Smart Turn model at %s; the words alone decide when you are done", path)
            return None
        try:
            import onnxruntime as ort
            from faster_whisper.feature_extractor import FeatureExtractor

            options = ort.SessionOptions()
            options.intra_op_num_threads = options.inter_op_num_threads = 1  # speech to text needs the other core
            session = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
            _loaded = session, FeatureExtractor(chunk_length=8)
        except Exception:
            log.warning("Smart Turn did not load; the words alone decide when you are done", exc_info=True)
        return _loaded


def ending(audio: np.ndarray, quiet: float = 0.0) -> float | None:
    """How much the voice sounds finished, 0 to 1. *quiet*: seconds of silence at the end."""
    model = _model()
    if model is None:
        return None
    spare = int((quiet - KEEP_QUIET) * SR)
    if spare > 0:
        audio = audio[:-spare]
    if len(audio) < SR // 5:
        return None
    x = audio[-WINDOW:].astype(np.float32)
    x = np.pad(x, (WINDOW - len(x), 0))
    x = (x - x.mean()) / np.sqrt(x.var() + 1e-7)
    session, features = model
    try:
        mel = features(x, padding=0)[None, :, : WINDOW // 160].astype(np.float32)
        return float(np.ravel(session.run(None, {"input_features": mel})[0])[0])
    except Exception:
        log.warning("Smart Turn failed on this sentence", exc_info=True)
        return None


def finished(text: str, score: float | None) -> bool:
    """True when it is time to answer *text*, whose voice got *score* from ending()."""
    if not text.strip():
        return True  # a clap or a cough: there is no rest to wait for
    if unfinished(text):
        return False
    if score is None or score >= ENOUGH:
        return True
    # Short orders and clear questions are often said flatly.
    return text.rstrip().endswith("?") or (len(text.split()) <= 3 and bool(_ORDER.match(text)))
