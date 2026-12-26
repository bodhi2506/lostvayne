"""Make the launch music: a dark, original hybrid of orchestra and electronic drums, and a voice: "Launching Lostvayne".

  .venv/Scripts/python.exe scripts/make_launch_sound.py

launch.mp3 is INTRO seconds of build-up, then a part that repeats for as long as the start takes; open.mp3 is the hit
when the window opens. Every note is computed here, nothing is sampled. The voice is Lostvayne's own (ultron_voice).
"""

from functools import lru_cache
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt

SR = 44100
BPM = 120
BEAT = 60 / BPM
BAR = 4 * BEAT
INTRO = 4 * BAR  # 8 s; app/ui/launch.js knows these two numbers as well
LOOP = 16 * BAR  # 32 s
LONG = INTRO + 2 * LOOP  # the second round has the echoes of the first in it: that one is kept
OUT = Path(__file__).resolve().parents[1] / "app/ui"
rng = np.random.default_rng(7)
midi = lambda n: 440 * 2 ** ((n - 69) / 12)  # noqa: E731


def put(track: np.ndarray, sound: np.ndarray, at: float, gain: float = 1.0) -> None:
    i = int(at * SR)
    n = min(len(sound), len(track) - i)
    if n > 0:
        track[i : i + n] += sound[:n] * gain


def band(x: np.ndarray, low: float | None, high: float | None) -> np.ndarray:
    if low and high:
        return sosfilt(butter(2, [low, high], "band", fs=SR, output="sos"), x)
    return sosfilt(butter(2, low or high, "high" if low else "low", fs=SR, output="sos"), x)


@lru_cache(None)
def kick() -> np.ndarray:
    t = np.arange(int(0.34 * SR)) / SR
    return np.sin(2 * np.pi * (48 * t + 150 / 34 * (1 - np.exp(-34 * t)))) * np.exp(-t * 9) + rng.normal(0, 0.25, len(t)) * np.exp(-t * 420)


@lru_cache(None)
def snare() -> np.ndarray:
    t = np.arange(int(0.30 * SR)) / SR
    return band(rng.normal(0, 1, len(t)) * np.exp(-t * 17), 700, 9000) * 0.55 + np.sin(2 * np.pi * (188 * t + 3 * (1 - np.exp(-40 * t)))) * np.exp(-t * 21) * 0.6


@lru_cache(None)
def drum(note: float = 62, long: float = 5.0) -> np.ndarray:
    """A big war drum."""
    t = np.arange(int(1.1 * SR)) / SR
    skin = np.sin(2 * np.pi * (note * t + 2.6 * (1 - np.exp(-22 * t)))) * np.exp(-t * long)
    return np.tanh(1.7 * skin) + band(rng.normal(0, 1, len(t)) * np.exp(-t * 60), 200, 3000) * 0.35


def saws(note: int, seconds: float, spread: float = 0.011, voices: int = 7) -> np.ndarray:
    t = np.arange(int(seconds * SR)) / SR
    out = np.zeros(len(t))
    for k in np.linspace(-1, 1, voices):
        out += 2 * ((midi(note) * (1 + spread * k) * t + rng.random()) % 1) - 1
    return out / voices


def sweep(x: np.ndarray, start: float, end: float) -> np.ndarray:
    """A low-pass that opens (or closes) over the length of the sound."""
    out, cut, parts = np.zeros(len(x)), np.geomspace(start, end, 40), np.array_split(np.arange(len(x)), 40)
    state = np.zeros((1, 2))
    for c, idx in zip(cut, parts):
        out[idx], state = sosfilt(butter(2, c, "low", fs=SR, output="sos"), x[idx], zi=state)
    return out


@lru_cache(None)
def thunder() -> np.ndarray:
    t = np.arange(int(3.2 * SR)) / SR
    crack = band(rng.normal(0, 1, len(t)), 300, None) * np.exp(-t * 26) * 0.5
    roll = band(rng.normal(0, 1, len(t)), 28, 170) * np.exp(-t * 1.25) * (1 + 0.6 * np.sin(2 * np.pi * 3.1 * t + np.sin(9 * t))) * 1.5
    return crack + roll


def spoken(text: str) -> np.ndarray:
    from ultron import ultron_voice

    x, sr = ultron_voice.synth(text, None)
    x = np.asarray(x, float)
    x = x.mean(axis=1) if x.ndim > 1 else x
    g = np.gcd(int(sr), SR)
    x = resample_poly(x / np.abs(x).max(), SR // g, int(sr) // g)
    loud = np.flatnonzero(np.abs(x) > 0.03)
    return x[loud[0] : loud[-1]]


@lru_cache(None)
def strings(note: int, seconds: float) -> np.ndarray:
    """One short stroke of many bows."""
    x = saws(note, seconds, 0.007, 5) + 0.5 * saws(note + 12, seconds, 0.006, 3)
    t = np.arange(len(x)) / SR
    return band(x * np.minimum(1, t / 0.008) * np.exp(-t * 10), 240, 5200)


@lru_cache(None)
def choir(notes: tuple[int, ...], seconds: float) -> np.ndarray:
    """Voices on "ah": rich tones through the resonances of a mouth."""
    t = np.arange(int(seconds * SR)) / SR
    x = sum(saws(n, seconds, 0.013, 7) for n in notes) / len(notes) * (1 + 0.012 * np.sin(2 * np.pi * 5.1 * t))
    mouth = 1.0 * band(x, 560, 860) + 0.62 * band(x, 1000, 1330) + 0.20 * band(x, 2350, 2950) + 0.3 * band(x, None, 420)
    return mouth * np.minimum(1, t / 0.22) * np.minimum(1, (seconds - t) / 0.25).clip(0)


@lru_cache(None)
def brass(note: int, seconds: float) -> np.ndarray:
    x = saws(note, seconds, 0.006, 5) + saws(note - 12, seconds, 0.005, 3)
    t = np.arange(len(x)) / SR
    return np.tanh(1.6 * sweep(x, 3400, 420) * np.minimum(1, t / 0.02) * np.minimum(1, (seconds - t) / 0.06).clip(0))


@lru_cache(None)
def growl(note: int, seconds: float = 0.21) -> np.ndarray:
    t, f = np.arange(int(seconds * SR)) / SR, midi(note)
    x = np.tanh(2.6 * np.sin(2 * np.pi * f * t) + 1.1 * np.sin(4 * np.pi * f * t + 1.8 * np.sin(np.pi * f * t)))
    return x * np.minimum(1, t / 0.006) * np.minimum(1, (seconds - t) / 0.03)


@lru_cache(None)
def lead_tone(note: int, seconds: float) -> np.ndarray:
    x = saws(note, seconds + 0.12, 0.010, 7)
    t = np.arange(len(x)) / SR
    return band(x * np.minimum(1, t / 0.012) * np.exp(-t * 1.6) * np.minimum(1, (t[-1] - t) / 0.08), 300, 7800)


def hall(x: np.ndarray, seconds: float, amount: float) -> np.ndarray:
    n = int(seconds * SR)
    room = rng.normal(0, 1, n) * np.exp(-np.arange(n) / SR * 6.2 / seconds)
    wet = fftconvolve(x, room)[: len(x)]
    return x + amount * wet * np.abs(x).max() / (np.abs(wet).max() + 1e-9)


def compose() -> np.ndarray:
    n = int((LONG + 3) * SR)
    drums, low, music, voices, air, voice = (np.zeros(n) for _ in range(6))
    ducks: list[float] = []
    boom, crack, war = kick(), snare(), drum()
    hat = band(rng.normal(0, 1, SR // 12), 7200, None) * np.exp(-np.arange(SR // 12) / SR * 55)
    # -- the way in: a heartbeat, a growl, and voices that come closer
    for bar in range(4):
        at = bar * BAR
        put(drums, war, at, 0.62)
        put(drums, war, at + 1.5 * BEAT, 0.34)
        put(voices, choir(((45, 57, 60), (45, 57, 60), (41, 57, 60), (40, 56, 59))[bar], BAR + 0.2), at, 0.30 + 0.12 * bar)
    up = np.arange(int(2 * BAR * SR)) / SR / (2 * BAR)
    put(air, sweep(rng.normal(0, 1, len(up)), 240, 9000) * up**2.4, 2 * BAR, 0.22)
    k, step = 2 * BAR, BEAT / 2
    while k < INTRO - 0.26:  # the drums run faster and faster, then one breath of silence
        put(drums, crack, k, 0.10 + 0.34 * ((k - 2 * BAR) / (2 * BAR)) ** 1.6)
        step = BEAT / 2 if k < 3 * BAR else BEAT / 4 if k < 3.5 * BAR else BEAT / 8
        k += step
    # -- the part that repeats: A minor with its sharp seventh. Two times eight bars; the lead joins the second time
    roots = (33, 33, 29, 28, 33, 36, 29, 28)
    chords = ((57, 60, 64), (57, 60, 64), (53, 57, 60), (52, 56, 59), (57, 60, 64), (55, 60, 64), (53, 57, 62), (52, 56, 62))
    run = (0, 12, 7, 12, 3, 12, 7, 12, 0, 12, 8, 12, 7, 12, 3, 2)
    lead = (((0, 76, 1.5), (1.5, 77, 0.5), (2, 76, 1), (3, 72, 1)), ((0, 74, 1), (1, 72, 1), (2, 71, 1), (3, 72, 1)), ((0, 69, 2.5), (2.5, 72, 0.5), (3, 77, 1)), ((0, 76, 2), (2, 80, 1), (3, 83, 1)),
            ((0, 84, 1.5), (1.5, 83, 0.5), (2, 81, 1), (3, 76, 1)), ((0, 79, 2), (2, 76, 1), (3, 72, 1)), ((0, 77, 1), (1, 76, 1), (2, 74, 1), (3, 69, 1)), ((0, 68, 1.5), (1.5, 71, 0.5), (2, 74, 1), (3, 76, 1)))  # fmt: skip
    for turn in range(2):
        for bar in range(16):
            at, b, second = INTRO + turn * LOOP + bar * BAR, bar % 8, bar >= 8
            for beat in range(4):
                put(drums, boom, at + beat * BEAT, 0.95)
                ducks.append(at + beat * BEAT)
                if beat % 2:
                    put(drums, crack, at + beat * BEAT, 0.62)
                put(drums, hat, at + (beat + 0.5) * BEAT, 0.20)
                put(drums, hat, at + (beat + 0.75) * BEAT, 0.08)
            for hit, loud in ((0, 0.62), (0.75, 0.34), (2.75, 0.40), (3.5, 0.32)):
                put(drums, war, at + hit * BEAT, loud * 0.72)
            if bar % 8 == 7:
                for q in range(8):
                    put(drums, crack, at + (2 + q / 4) * BEAT, 0.16 + 0.05 * q)
            # the bass growls in eighths, off the kick
            for q in range(8):
                put(low, growl(roots[b] + (12 if q in (3, 6) else 0)), at + q / 2 * BEAT, 0.42)
            # strings race above it
            for q in range(16):
                put(music, strings(roots[b] + 24 + run[q], 0.16), at + q * BEAT / 4, 0.33 if q % 4 == 0 else 0.22)
            put(voices, choir(tuple(c for c in chords[b]) + (chords[b][0] - 12,), BAR + 0.18), at, 0.50 if second else 0.36)
            for hit, length in ((0, 0.9), (1.5, 0.45), (2.5, 0.8)):
                put(music, brass(roots[b] + 24, length * BEAT), at + hit * BEAT, 0.20)
            if second:
                for start, note, length in lead[b]:
                    x = lead_tone(note, length * BEAT)
                    for echo in range(3):
                        put(music, x, at + (start + echo * 0.75) * BEAT, 0.30 * 0.36**echo)
        put(air, thunder(), INTRO + turn * LOOP, 0.34)
        put(air, thunder(), INTRO + turn * LOOP + 8 * BAR, 0.24)
    duck = np.ones(n)
    for at in ducks:
        i, m = int(at * SR), int(0.24 * SR)
        duck[i : i + m] = np.minimum(duck[i : i + m], 0.30 + 0.70 * (np.arange(m) / m) ** 1.1)
    put(voice, spoken("Launching Lost Vein."), 1.15, 1.0)
    deep = band(voice, 110, None) + 0.4 * band(voice, 1800, 7000)
    voice = hall(deep, 1.6, 0.16)
    speaking = fftconvolve(np.abs(deep), np.ones(4410) / 4410, "same")
    room = 1 - 0.76 * np.clip(speaking / 0.08, 0, 1)
    voices, music = hall(voices, 2.4, 0.42), hall(music, 1.3, 0.20)
    sides = []
    for sign in (1, -1):
        wide = sign * (0.30 * np.roll(voices, 523) + 0.20 * np.roll(music, 389))
        sides.append(drums * (0.25 + 0.75 * room) * 0.80 + low * duck * 0.72 + ((music * 0.92 + voices * 0.95 + wide) * duck + air * 0.8) * room + 2.0 * voice)
    return np.stack(sides, 1)


def master(x: np.ndarray, peak: float = 0.86) -> np.ndarray:
    x = np.tanh(x * 1.05)
    return (x * peak / np.abs(x).max()).astype(np.float32)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    x = master(compose())
    i, m = int(INTRO * SR), int(LOOP * SR)
    # the start, then the second round, and a little of the next one so that a player may be late
    sf.write(OUT / "launch.mp3", np.concatenate([x[:i], x[i + m : i + 2 * m], x[i + m : i + m + SR // 2]]), SR)
    n = int(3.6 * SR)
    hit = np.zeros(n)
    put(hit, kick(), 0, 1.0)
    put(hit, drum(52, 3.0), 0, 1.1)
    put(hit, thunder(), 0, 0.7)
    put(hit, choir((45, 57, 60, 64, 69), 2.6), 0, 0.8)
    put(hit, sum(brass(q, 1.6) for q in (45, 52, 57)) / 3, 0, 0.6)
    hit = hall(hit, 2.4, 0.25) * np.minimum(1, (n - np.arange(n)) / SR / 1.6)
    sf.write(OUT / "open.mp3", master(np.stack([hit, np.roll(hit, 211)], 1), 0.8), SR)
    for name in ("launch.mp3", "open.mp3"):
        print(name, (OUT / name).stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
