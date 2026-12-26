import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, quaternion

ABOUT = "The wall cracks open on each kick and slams shut. Light burns in the crack"
LASERS = "hits"
SETTINGS = {
    "gap": 0.75,  # metres each half moves
    "upright": 1,  # 1: a crack from top to bottom, 0: from side to side
    "zigzag": 0.35,  # how ragged the crack is, in metres
    "heat": (2.0, 0.55, 0.10),
    "skin": (0.06, 0.05, 0.40),
}
KICKS, SNARES = "x.......x.......", ""


def crack(now):
    """Metres of every cube from the crack, with its side as the sign."""
    a, b = (0, 2) if now.upright else (2, 0)
    return CENTRES[:, a] - CENTRES[BOOTH, a] - now.zigzag * np.sign(np.sin(CENTRES[:, b] * 3.1 + 0.5 + now.kicks * 1.3)) - 0.01


def open_(now):
    x = now.kick_ago
    return float((1 - np.exp(-x * 24)) * np.exp(-x * 2.6)) if x < 3 else 0.0


def uniforms(now):
    return {"wide": open_(now)}


def data(now):
    return np.column_stack([crack(now), np.zeros((N, 3))])


def pose(now):
    d, k = crack(now), open_(now)
    p = CENTRES.copy()
    p[:, 0 if now.upright else 2] += np.sign(d) * now.gap * k
    p[:, 1] -= 0.5 * k * np.exp(-np.abs(d) * 1.4)
    p[BOOTH] = CENTRES[BOOTH] - [0, 0.8 * k, 0]
    if not now.upright:
        p[:, 2] = np.maximum(p[:, 2], CENTRES[:, 2] * 0.55 + 0.1)
    turn = -np.sign(d) * 0.5 * k * np.exp(-np.abs(d) * 0.8)
    turn[BOOTH] = 0
    return p, quaternion(np.tile([0, 0, 1.0] if now.upright else [1.0, 0, 0], (N, 1)), turn), np.ones(N)
