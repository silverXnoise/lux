import numpy as np

from library import BOOTH, CELL, CENTRES, N, UP, WIDTH, quaternion

ABOUT = "The columns stand like tall towers in a slow wind, and sway from the foot up, each a little after the one beside it. A warm light comes up from the ground. Each note lights one of them, and a kick throws them all"
LEVEL = 0.62
LASERS = "marks"
LASER_COLOURS = ((1, 0.72, 0.36), (0.5, 0.65, 1))
SETTINGS = {
    "swing": 0.22,  # metres at the top
    "bars_each": 2.0,  # for one sway there and back
    "after": 0.5,  # how far behind the last column is, in sways
    "throw": 0.10,  # metres, from each kick
    "ground": (1.35, 0.55, 0.13),
    "air": (0.10, 0.145, 0.27),
    "call": (1.9, 1.55, 1.05),
}
COL = np.clip(((CENTRES[:, 0] + WIDTH / 2) / CELL).astype(int), 0, 18)


def called(turn):
    """The column a note lights."""
    return int(np.random.default_rng(int(turn) + 40).integers(0, 19))


def data(now):
    """How brightly each column is lit. The last three notes are still fading."""
    out = np.zeros((19, 4))
    at = now.show.beats["notes"]
    for k in range(now.notes - 1, max(-1, now.notes - 7), -1):
        ago = now.seconds_in - at[k]
        if at[k] >= now.clip.start - 1e-6:
            out[called(k), 0] = max(out[called(k), 0], np.exp(-ago * 2.6) * min(1, ago / 0.02 + 0.3))
    return out


def pose(now):
    side = CENTRES[:, 0] / WIDTH + 0.5
    a = 2 * np.pi * (now.bar / now.bars_each - now.after * side)
    k = now.throw * np.exp(-now.kick_ago * 3.5) * np.sin(min(now.kick_ago, 3) * 11) * (1 if now.kicks % 2 else -1)
    s = now.swing * np.sin(a) + k
    p = CENTRES.copy()
    p[:, 0] += s * UP ** 1.6
    p[:, 1] -= (0.10 + 0.5 * now.swing * (1 + np.sin(a * 0.5 + COL * 2.4))) * UP + 0.35 * data(now)[COL, 0] * UP
    turn = np.arctan(1.6 * s * np.maximum(UP, 0.05) ** 0.6 / 4.47)
    p[BOOTH], turn[BOOTH] = CENTRES[BOOTH], 0
    return p, quaternion(np.tile([0.0, 1.0, 0.0], (N, 1)), turn), np.ones(N)


def marks(now):
    d = data(now)[:, 0]
    out = []
    for c in np.argsort(-d)[:2]:
        for i in np.flatnonzero((COL == c) & (np.arange(N) != BOOTH)):
            out.append((int(i), float(d[c] * UP[i])))
    return sorted(out, key=lambda m: -m[1])[:8]
