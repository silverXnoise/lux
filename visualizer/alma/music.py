"""The track's timing: `visualizer/alma.mp3`, a steady 88 BPM.

Bars are counted from the first downbeat, which is START seconds into the file.
`python music.py` checks the hits below against the sound itself.
"""

import subprocess
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TRACK = HERE.parent / "alma.mp3"
DIST = HERE / "dist"
RATE = 22050

BPM = 88
BEAT = 60 / BPM
BAR = 4 * BEAT
START = 0.375  # seconds of file before bar 0
BARS = 85.5  # the sound has died away by here; the rest of the file is silent
LENGTH = START + BARS * BAR

# (name, first bar): what the music does, and the scene that goes with it.
SECTIONS = [("Stars", 0),      # a low drone
            ("Assemble", 8),   # the bass drops out and it builds
            ("Shadows", 12),   # drums come in
            ("Machine", 24),   # same groove, second half
            ("Windows", 36),   # breakdown: only a few hits
            ("Fire", 44),      # the big drop
            ("Circuit", 56),   # the drop, second half
            ("Scatter", 68),   # last hit, and a long tail
            ("Smoke", 70)]     # the drone again, fading
FIRST = [bar for _, bar in SECTIONS] + [BARS]


def section(bar):
    """Section number, from 1, at a bar (which may be part way through)."""
    return max(1, int(np.searchsorted(FIRST, bar + 1e-6, "right"))) if bar < BARS else len(SECTIONS)


def _hits():
    """(kicks, snares) in bars. The sixteenths come from folding the track by bar."""
    kicks, snares = [], []
    for bar in [*range(12, 36), *range(44, 68)]:
        kicks.append(bar)
        snares.append(bar + 8 / 16)
    for bar in range(36, 44, 2):
        kicks += [bar, bar + 14 / 16, bar + 1, bar + 1 + 4 / 16]
        snares.append(bar + 1 + 8 / 16)
    kicks.append(68)
    return np.array(sorted(kicks), float), np.array(sorted(snares), float)


KICKS, SNARES = _hits()
HITS = np.sort(np.concatenate([KICKS, SNARES]))


def since(hits, bar):
    """(how many hits so far, seconds since the last one)."""
    n = int(np.searchsorted(hits, bar + 1e-6, "right"))
    return n, (bar - hits[n - 1]) * BAR if n else 99.0


def sound():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(TRACK), "-ac", "1", "-ar", str(RATE),
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16) / 32768


def meters(fps, columns=32):
    """Per video frame: loudness 0..1, and a 32-column spectrum 0..1."""
    x, size = sound(), 2048
    frames = int(LENGTH * fps)
    window, f = np.hanning(size), np.fft.rfftfreq(size, 1 / RATE)
    edges = np.geomspace(35, 10500, columns + 1)
    # Low columns are narrower than one FFT bin, so read the spectrum in between.
    centres = np.sqrt(edges[1:] * edges[:-1])
    x = np.concatenate([np.zeros(size // 2), x, np.zeros(size)])
    power = np.empty((frames, columns))
    loud = np.empty(frames)
    for i in range(frames):
        part = x[round(i / fps * RATE):][:size] * window
        s = np.abs(np.fft.rfft(part))
        for c in range(columns):
            inside = (f >= edges[c]) & (f < edges[c + 1])
            power[i, c] = s[inside].max() if inside.any() else np.interp(centres[c], f, s)
        loud[i] = np.sqrt((part ** 2).mean())
    db = 20 * np.log10(power + 1e-4)
    top = np.percentile(db, 98, axis=0)
    level = np.clip((db - top + 30) / 30, 0, 1)
    for i in range(1, frames):  # rise at once, fall gently
        level[i] = np.maximum(level[i], level[i - 1] - 2.6 / fps)
    loud = np.clip((20 * np.log10(loud + 1e-6) + 42) / 24, 0, 1)
    k = np.ones(max(1, fps // 4)) / max(1, fps // 4)
    return np.convolve(loud, k, "same"), level


def check():
    """How far each hit is from the nearest sharp rise in the sound."""
    x = sound()
    spectrum, f = np.fft.rfft(x), np.fft.rfftfreq(len(x), 1 / RATE)
    hop = 110
    for name, hits, lo, hi in (("kick", KICKS, 35, 400), ("snare", SNARES, 140, 3500)):
        y = np.fft.irfft(np.where((f >= lo) & (f < hi), spectrum, 0), len(x))
        n = len(y) // hop
        env = np.sqrt((y[:n * hop].reshape(n, hop) ** 2).mean(1))
        rise = np.maximum(0, np.convolve(env, np.ones(2) / 2, "same")[2:] - np.convolve(env, np.ones(2) / 2, "same")[:-2])
        off = []
        for h in hits:
            at = (START + h * BAR) * RATE / hop
            part = rise[max(0, int(at) - 16):int(at) + 24]
            strong = np.flatnonzero(part > 0.5 * part.max())[0]
            off.append((strong + 1 + max(0, int(at) - 16) - at) * hop / RATE * 1000)
        print(f"{name}: {len(hits)} hits, sound rises {np.median(off):+.0f} ms from the grid "
              f"(middle 80%: {np.percentile(off, 10):+.0f} to {np.percentile(off, 90):+.0f})")


if __name__ == "__main__":
    check()
