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
SECTIONS = [("Breath", 0),     # a rumble, then chords that swell every two bars
            ("Gather", 8),     # the rumble drops out and the chords grow
            ("Spin", 12),      # drums come in
            ("Machine", 24),   # same groove, second half
            ("Windows", 36),   # breakdown: only a few hits
            ("Fire", 44),      # the big drop
            ("Flip", 56),      # the drop, second half: the loudest part
            ("Tumble", 68),    # last hit, and a long tail
            ("Rest", 70)]      # the rumble again with a few soft notes, fading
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
# The soft notes over the ending.
NOTES = np.array([70.4375, 70.9375, 72.4375, 72.6875, 72.9375, 73.9375, 74.25, 74.4375, 74.9375, 75.8125, 75.9375,
                  76.9375, 77.5, 77.9375, 78.4375, 78.9375, 79.9375, 80.75, 80.9375, 82.5, 84.0])


def since(hits, bar):
    """(how many hits so far, seconds since the last one)."""
    n = int(np.searchsorted(hits, bar + 1e-6, "right"))
    return n, (bar - hits[n - 1]) * BAR if n else 99.0


def sound():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(TRACK), "-ac", "1", "-ar", str(RATE),
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16) / 32768


def breath(bar):
    """0 (empty) to 1 (full): in as each pair of bars begins, out before the next, with a small one between."""
    slow = 0.5 + 0.5 * np.cos(np.pi * (bar - 0.25))
    quick = 0.5 + 0.5 * np.cos(2 * np.pi * (bar - 0.2))
    return float(0.78 * slow + 0.22 * quick)


def intensity(fps):
    """How loud the track sounds, 0..1 per video frame. It climbs until the last hit.

    Low rumble counts for little, as it does to the ear. Each section is measured
    by itself, so the light steps up exactly where the music does.
    """
    x = sound()
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    y = np.fft.irfft(np.fft.rfft(x) * f ** 2 / (f ** 2 + 300 ** 2), len(x)) ** 2
    total = np.concatenate([[0], np.cumsum(y)])
    out = np.empty(int(LENGTH * fps))
    for i in range(len(out)):
        bar = max(0.0, (i / fps - START) / BAR)
        n = section(bar)
        a, b = max(bar - 1, FIRST[n - 1]), min(max(bar + 1, FIRST[n - 1] + 1), FIRST[n])
        u, v = (min(len(y), int((START + q * BAR) * RATE)) for q in (a, b))
        out[i] = 10 * np.log10((total[v] - total[u]) / max(1, v - u) + 1e-9)
    return np.clip((out + 53) / 28, 0, 1) ** 2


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
