import numpy as np

from library import BOOTH, CENTRES, HEIGHT, N, WIDTH, quaternion, smooth

ABOUT = "The wall fills like a balloon. It hangs limp, then swells out in one great curve of long panels, lit from below, and each kick is a burst of flame"
LEVEL = 0.7
LASERS = "rim"
LASER_COLOURS = ((1, 0.62, 0.25), (0.6, 0.8, 1))
SETTINGS = {
    "fill": 0.3,  # how full as the clip starts, 0 limp to 1 tight
    "fill_end": 1.0,
    "deep": 1.5,  # metres it stands out when it is full
    "panels": 9,
    "roll": 0.0,  # how far the panels go round in a bar, in panels
    "fire": (2.0, 0.85, 0.25),
    "one": (1.25, 0.42, 0.20),
    "two": (1.15, 0.98, 0.72),
    "shade": (0.05, 0.075, 0.17),
}
MID = np.array([0.0, HEIGHT * 0.56])


def full(now):
    return now.fill + (now.fill_end - now.fill) * float(smooth(now.done, 0, 1)) + 0.07 * np.exp(-now.kick_ago * 4) * min(1.0, now.kick_ago / 0.05)


def uniforms(now):
    return {"full_": full(now), "round_": now.roll * now.bar}


def _out(x, z, now):
    f = full(now)
    u, v = (x - MID[0]) / (WIDTH * 0.53), (z - MID[1]) / (HEIGHT * 0.62)
    dome = np.sqrt(np.clip(1 - np.minimum(u * u + v * v, 1), 0, 1))
    t = now.seconds_in
    limp = 0.30 * np.sin(1.7 * x + 1.4 * t + 0.8 * np.sin(1.1 * z - t)) * np.cos(0.9 * z - 0.9 * t)
    return now.deep * f * dome + (1 - min(1, f)) * limp


def pose(now):
    p = CENTRES.copy()
    x, z = p[:, 0], p[:, 2]
    out = _out(x, z, now)
    dx, dz = (_out(x + 0.1, z, now) - out) / 0.1, (_out(x, z + 0.1, now) - out) / 0.1
    p[:, 1] -= out
    axis = np.column_stack([dz, np.zeros(N), dx])  # each stone lies along the curve
    size = np.linalg.norm(axis, axis=1)
    turn = -np.arctan(np.minimum(size, 0.8)) * 0.8
    axis = np.where(size[:, None] > 1e-6, axis / np.maximum(size, 1e-6)[:, None], [0.0, 0.0, 1.0])
    p[BOOTH], turn[BOOTH] = CENTRES[BOOTH] - [0, out[BOOTH], 0], 0
    return p, quaternion(axis * [-1, 1, 1], turn), np.ones(N)
