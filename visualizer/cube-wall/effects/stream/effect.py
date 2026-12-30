import numpy as np

from library import BOOTH, CELL, CENTRES, HEIGHT, N, SWARM_AXIS, WIDTH, quaternion

ABOUT = "The gaps between the cubes are roads. White lights stream one way through them and red ones the other, and the cubes draw back a little as they pass"
LEVEL = 0.68
LASERS = "stream"
LASER_COLOURS = ((1, 0.86, 0.62), (1, 0.10, 0.05))
SETTINGS = {
    "roads": 7,  # how many level ones carry traffic
    "upright": 4,  # and how many upright ones
    "speed": 1.0,  # wall widths in a bar, for the slowest
    "full": 0.55,  # how full the roads are
    "steps": 0.0,  # 1 moves the lights on in sixteenths, 0 smoothly
    "draw": 0.28,  # metres the cubes draw back
    "head": (2.0, 1.72, 1.3),
    "tail": (1.9, 0.10, 0.03),
    "stone_": (0.075, 0.105, 0.20),
}
GAP = 1.7  # metres between places for a light


def roads(now):
    """[(upright or not, where, way, how far it has gone)], a new choice of gaps for each clip."""
    rng = np.random.default_rng(int(now.clip.first) + 9)
    beat = now.show_bar * 16
    if now.steps:
        k = np.floor(beat)
        beat = k + 1 - (1 - min(1.0, (beat - k) / 0.6)) ** 3
    out = []
    for upright, many, all_ in ((0, now.roads, 10), (1, now.upright, 18)):
        for j, k in enumerate(rng.permutation(np.arange(1, all_ + 1))[:int(many)]):
            way = 1 if j % 2 else -1
            gone = beat / 16 * WIDTH * now.speed * (0.75 + 0.5 * rng.random()) * (0.6 if upright else 1)
            out.append((upright, (k * CELL - WIDTH / 2) if upright else k * CELL, way, gone + 7 * j))
    return out


def lights(now):
    """Every light on the wall: (upright, where, way, its front)."""
    out = []
    for n, (upright, at, way, gone) in enumerate(roads(now)):
        lo, hi = (0, HEIGHT) if upright else (-WIDTH / 2, WIDTH / 2)
        k = np.arange(np.floor((min(lo * way, hi * way) - gone) / GAP) - 1, np.ceil((max(lo * way, hi * way) - gone) / GAP) + 2)
        k = k[(k * 0.6180339 + n * 0.2763) % 1 <= now.full]
        out += [(upright, at, way, (x * GAP + gone) * way) for x in k]
    return out[:120]


def data(now):
    return np.array(lights(now) or [(0, -9, 1, 99)], float)


def pose(now):
    p = CENTRES.copy()
    d = data(now)
    back = np.zeros(N)
    for upright, at, way, tip in d:
        across, along = (p[:, 0], p[:, 2]) if upright else (p[:, 2], p[:, 0])
        behind = (tip - along) * way
        back = np.maximum(back, np.exp(-((across - at) / 0.30) ** 2) * np.exp(-((behind - 0.25) / 0.45) ** 2))
    back[BOOTH] = 0
    p[:, 1] += now.draw * back - 0.10 * np.exp(-now.kick_ago * 6)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
