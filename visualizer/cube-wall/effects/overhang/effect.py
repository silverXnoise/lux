import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, UP, quaternion, smooth

ABOUT = "The top of the wall leans out over the crowd like a wave about to break, and its shadow slides down over everything below. Each kick brings it lower"
LEVEL = 0.65
LASERS = "rim"
SETTINGS = {
    "low": 0.2,  # how far it leans as the clip starts, 0 to 1
    "high": 1.0,  # and as it ends
    "reach": 1.9,  # metres
    "light": (1.5, 1.7, 1.9),  # from above
    "under": (1.9, 0.10, 0.03),  # from below, on what hangs over
}


def lean(now):
    return now.low + (now.high - now.low) * now.done + 0.12 * float(np.exp(-now.kick_ago * 5))


def pose(now):
    k = lean(now)
    curl = np.clip((UP - 0.42) / 0.58, 0, 1) ** 1.5 * k
    p = CENTRES.copy()
    p[:, 1] -= now.reach * curl * (0.85 + 0.3 * RANDOM[:, 0])
    p[:, 2] -= 0.45 * curl ** 2
    turn = 0.75 * curl
    turn[BOOTH], p[BOOTH] = 0, CENTRES[BOOTH]
    return p, quaternion(np.tile([1.0, 0, 0], (N, 1)), turn), np.ones(N)
