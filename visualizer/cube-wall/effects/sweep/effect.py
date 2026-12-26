import numpy as np

from library import BOOTH, CENTRES, HEIGHT, N, WIDTH, quaternion

ABOUT = "A blade of light crosses the wall once a bar, and every cube it cuts turns over. The lasers are the blade"
LASERS = "sweep"
LASER_COLOURS = ((1, 1, 1), (1, 0.3, 0.1))
KICKS, SNARES = "x.......x.......", ""
SETTINGS = {"way": 0, "bars_each": 1.0, "blade": (1.0, 1.3, 1.9), "wake": (0.08, 0.30, 1.5)}  # way: 0 right, 1 down, 2 left, 3 up, 4 changes each time


def blade(now, bar=None):
    """(across or up, where the blade is in metres, +1 or -1)"""
    turn, x = divmod((now.bar if bar is None else bar) / now.bars_each, 1)
    way = int(turn) % 4 if now.way == 4 else int(now.way)
    if way % 2:
        return 2, (HEIGHT + 0.3) * (1 - x if way == 1 else x) - 0.15, -1 if way == 1 else 1
    return 0, (WIDTH + 0.6) * ((x if way == 0 else 1 - x) - 0.5), 1 if way == 0 else -1


def behind(now):
    """Metres each cube is behind the blade. Below 0, it is still ahead."""
    axis, at, sign = blade(now)
    return (at - CENTRES[:, axis]) * sign, axis, sign


def uniforms(now):
    axis, at, sign = blade(now)
    return {"cut": (float(axis == 0), at, sign)}


def pose(now):
    d, axis, sign = behind(now)
    s = np.clip(d / 1.3 + 0.1, 0, 1)
    s = 1 - (1 - s) ** 2
    s[BOOTH] = 0
    p = CENTRES - np.outer(np.sin(np.pi * s), [0, 0.42, 0])
    p[BOOTH] = CENTRES[BOOTH]
    return p, quaternion(np.tile([0, 0, 1.0] if axis == 0 else [1.0, 0, 0], (N, 1)), sign * s * np.pi / 2), np.ones(N)
