import numpy as np

from library import BOOTH, CENTRES, FAR, N, quaternion

ABOUT = "The wall is black liquid metal. A slow, heavy swell rolls through it, every cube tips with the slope, and one lamp glints off them. Each kick drops a stone in it"
LEVEL = 0.6
LASERS = "spin"
SETTINGS = {
    "swell": 0.55,  # metres
    "bars_each": 2.0,  # for one wave
    "drop": 0.6,  # metres, the ring from each kick
    "light": (1.6, 1.8, 2.0),
}


def height(p, now):
    a = 2 * np.pi * now.bar / now.bars_each
    x, z = p[:, 0], p[:, 1]
    h = 0.5 + 0.5 * np.sin(1.35 * x + 0.7 * z - a) * np.cos(0.9 * z - 0.45 * x + a * 0.5)
    far = np.hypot(x - CENTRES[BOOTH, 0], z - CENTRES[BOOTH, 2])
    ring = np.exp(-((far - 0.6 - 4.2 * now.kick_ago) / 0.55) ** 2) * np.exp(-now.kick_ago * 1.3)
    return now.swell * h + now.drop * ring


def pose(now):
    f = CENTRES[:, [0, 2]]
    h = height(f, now)
    e = 0.05
    gx, gz = (height(f + [e, 0], now) - h) / e, (height(f + [0, e], now) - h) / e
    p = CENTRES.copy()
    p[:, 1] -= h
    axis = np.column_stack([-gz, np.zeros(N), gx])
    size = np.linalg.norm(axis, axis=1)
    turn = np.arctan(size) * 0.75
    turn[BOOTH] *= 0.5
    return p, quaternion(axis / np.maximum(size, 1e-6)[:, None], turn), np.ones(N)
