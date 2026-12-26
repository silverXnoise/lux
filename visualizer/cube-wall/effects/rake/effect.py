import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, WIDTH, quaternion, smooth

ABOUT = "One hard lamp skims across a wall of dark stone, so close that every cube throws a long shadow. The cubes shift behind the dark"
LEVEL = 0.55
LASERS = "none"
SETTINGS = {
    "bars_each": 4.0,  # for the lamp to cross
    "way": 1,  # 1 to the right, -1 to the left, 2 upward, -2 downward
    "relief": 0.55,  # metres the cubes stand out
    "near": 0.45,  # metres from the front cubes to the lamp
    "reach": 1.3,  # metres
    "pulse": 0.4,  # how much a kick adds
    "light": (1.5, 1.7, 1.9),
}


def cross(now):
    """How far the lamp has crossed, 0 to 1, and which crossing it is."""
    n, x = divmod(now.bar / now.bars_each, 1)
    return x, int(n)


def depth(n):
    r = np.random.default_rng(n + 60).random(N)
    out = np.where(r > 0.55, (r - 0.55) / 0.45, 0) ** 0.8
    out[BOOTH] = 0.35
    return out


def uniforms(now):
    x, _ = cross(now)
    s = (x - 0.5) * (1 if now.way > 0 else -1)
    at = (s * (WIDTH + 2.5), 1.9) if abs(now.way) == 1 else (0.6, 2.2 + s * 6.8)
    return {"at": at}


def pose(now):
    x, n = cross(now)
    k = smooth(x, 0.0, 0.12)
    p = CENTRES.copy()
    p[:, 1] -= now.relief * (depth(n) * k + depth(n - 1) * (1 - k))
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
