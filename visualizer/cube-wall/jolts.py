"""What the sound does to the cubes, whatever effect is playing.

`ripple`: each low thump sends a wave out from the big cube, through every cube to the edges.
`glitch`: each high click knocks the wall apart for a blink, a few cubes for a faint one, most for a loud one.

Both are heard in the track itself, so rolls and stutters come through as they sound.
"""

import subprocess

import numpy as np

from library import BOOTH, CENTRES, FAR, N, RANDOM, quaternion, times

ROWS = 256  # where these start among the numbers sent to the picture: one row a cube, after the effect's own
RATE, STEP = 22050, 55  # samples a second, and between two looks at the sound
SPEED, WIDTH_, FADE = 4.4, 0.34, 0.75  # a wave: metres a second, metres thick, seconds it lasts
HOLD = 0.085  # seconds the wall stays apart for the loudest click
FREE = (np.arange(N) != BOOTH).astype(float)
OUT = CENTRES - CENTRES[BOOTH]
OUT[:, 1] = 0
OUT /= np.maximum(np.linalg.norm(OUT, axis=1), 1e-6)[:, None]
CLUMP = np.floor(CENTRES[:, [0, 2]] / 0.85 + 50).astype(int)  # cubes that go together
_found = {}


# --- Heard in the track -------------------------------------------------------
def _onsets(x, low, high, window, rise, gap, floor, back):
    """[(second, how loud 0 to 1)] for every sudden start between two pitches."""
    n = (len(x) - window) // STEP
    f = np.fft.rfftfreq(window, 1 / RATE)
    of, bell, e = (f >= low) & (f < high), np.hanning(window), np.empty(n)
    for a in range(0, n, 4000):
        i = np.arange(a, min(n, a + 4000))
        e[i] = (np.abs(np.fft.rfft(x[i[:, None] * STEP + np.arange(window)] * bell)[:, of]) ** 2).sum(1)
    db, k, m = 10 * np.log10(e + 1e-9), int(back * RATE / STEP), int(0.03 * RATE / STEP)
    up = np.zeros(n)
    up[k:] = db[k:] - db[:-k]
    top, out, last = np.percentile(db, 99.5), [], -9.0
    for i in np.flatnonzero(up > rise):
        t = (i * STEP + window / 2) / RATE
        if up[i] < up[max(0, i - m // 2):i + m // 2].max() or t - last <= gap:
            continue
        loud = 1 - (top - db[i:i + m].max()) / floor
        if loud > 0:
            out.append((t - back / 2, min(1.0, loud)))
            last = t
    return np.array(out, float).reshape(-1, 2)


def heard(track):
    """The track's (thumps, clicks)."""
    if track not in _found:
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(track), "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
                             capture_output=True, check=True).stdout
        x = np.frombuffer(raw, np.int16) / 32768
        _found[track] = _onsets(x, 28, 72, 1024, 4, 0.05, 21, 0.03), _onsets(x, 5500, 10500, 256, 8, 0.1, 28, 0.012)  # a roll shakes it ten times a second, no more
    return _found[track]


def _hits(now, which, window):
    """[(number, seconds ago, how loud)] of the thumps (0) or the clicks (1) that still show."""
    own = (now.clip.ripple_hits, now.clip.glitch_hits)[which]
    if own is not None:
        all_ = np.column_stack([own, np.ones(len(own))])
    elif now.show.track:
        all_ = heard(now.show.track)[which]
    else:
        all_ = np.column_stack([now.show.beats["kicks" if which == 0 else "notes"]] * 2)
        all_[:, 1] = 1
    a, b = np.searchsorted(all_[:, 0], [now.seconds_in - window, now.seconds_in + 1e-6], "right")
    return [(n, now.seconds_in - all_[n, 0], all_[n, 1]) for n in range(a, b)]


# --- What the cubes do --------------------------------------------------------
def wave(now):
    """How far every cube stands out (metres), and how bright the crest on it is, 0 to 1."""
    out, crest = np.zeros(N), np.zeros(N)
    if now.clip.ripple <= 0:
        return out, crest
    for _, ago, loud in _hits(now, 0, 2.0):
        x = FAR - 0.15 - SPEED * ago  # above 0: the wave isn't here yet
        k = loud ** 1.4 * np.exp(-ago / FADE) * min(1.0, ago / 0.03 + 0.4)
        first = np.exp(-(x / WIDTH_) ** 2)
        second = np.exp(-((x + 1.55) / WIDTH_) ** 2)
        out += k * (first - 0.55 * np.exp(-((x + 0.80) / WIDTH_) ** 2) + 0.35 * second)
        crest = np.maximum(crest, k * (first ** 1.5 + 0.25 * second))
    s = now.clip.ripple
    out = np.tanh(out * 1.1) * 0.85 * s
    out[BOOTH] = np.clip(out[BOOTH] * 0.4, -0.2, 0.3)
    return out, crest * min(1.5, s)


def breaks(now):
    """How far apart every cube is, 0 (whole) to 1, where it is thrown, how it is turned, and a number for its look."""
    amount, move, axis, seed = np.zeros(N), np.zeros((N, 3)), np.tile([0.0, 0, 1], (N, 1)), np.zeros(N)
    if now.clip.glitch <= 0:
        return amount, move, axis, seed
    for n, ago, loud in _hits(now, 1, 0.2):  # the newest one wins
        hold = 0.045 + HOLD * loud
        k = 1.0 if ago < hold else 0.4 if ago < hold + 0.05 else 0.0  # it snaps, and never eases
        if not k:
            continue
        r = np.random.default_rng([n, 73])
        group = r.random((120, 120))[CLUMP[:, 0], CLUMP[:, 1]]
        on = 0.65 * group + 0.35 * r.random(N) < 0.17 + 0.55 * loud ** 3.5
        on[BOOTH] = False
        size = now.clip.glitch * k * (0.30 + 0.70 * loud)
        way = r.normal(size=(N, 3)) * [0.55, 0, 0.55] + OUT * 0.8
        way[:, 1] = -(0.35 + 1.3 * r.random(N))
        amount = np.where(on, np.minimum(1.0, k * (0.35 + 0.65 * loud)), amount)
        move = np.where(on[:, None], way * 0.62 * size, move)
        a = r.normal(size=(N, 3))
        axis = np.where(on[:, None], a / np.linalg.norm(a, axis=1)[:, None], axis)
        seed = np.where(on, n % 97 + 1, seed)
    return amount, move, axis, seed


def shaken(now, pose):
    """The effect's own cubes, with the sound going through them."""
    p, q, solid = (np.array(x, float) for x in pose)
    out, _ = wave(now)
    p[:, 1] -= out
    amount, move, axis, _ = breaks(now)
    if amount.any():
        p += move
        q = times(quaternion(axis, now.clip.glitch * amount * FREE * (0.35 + 0.9 * RANDOM[:, 3])), q)
    return p, q, solid


def rows(now):
    """For the picture: how bright each cube's crest is, how far apart it is, and a number for its look."""
    amount, _, _, seed = breaks(now)
    return np.column_stack([wave(now)[1], amount, seed, np.zeros(N)])


def boxes(now):
    """The cubes a click has thrown out, the furthest first, for the lasers: [(cube, how bright)]."""
    amount, move, _, _ = breaks(now)
    far = np.linalg.norm(move, axis=1)
    return [(i, float(amount[i])) for i in np.argsort(-far) if amount[i] > 0.45]
