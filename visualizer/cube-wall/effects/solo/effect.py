import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, quaternion, smooth

ABOUT = "Everything goes black but the big cube. It hangs in front of the wall and turns under one lamp, slowly, and each kick knocks it round"
LEVEL = 0.65
LASERS = "none"
SETTINGS = {
    "turn": 0.10,  # turns in a measure
    "knock": 0.0,  # turns more on each kick
    "out": 0.9,  # metres in front of the wall
    "light": (1.5, 1.7, 1.9),
    "rim": (0.0, 0.0, 0.0),  # a second light behind it
}


def pose(now):
    first = np.searchsorted(now.show.beats["kicks"], now.clip.start - 1e-6)
    n = now.kicks - first
    k = max(0, n - 1) + 1 - (1 - min(1.0, now.kick_ago / 0.35)) ** 3 if n > 0 else 0
    p, turn = CENTRES.copy(), np.zeros(N)
    s = smooth(now.t, 0, 0.5)
    p[BOOTH] += [0, -now.out * s, (0.25 + 0.10 * np.sin(now.t * 0.9)) * s]
    turn[BOOTH] = 2 * np.pi * (now.turn * now.bar + now.knock * k) + 0.5 * s
    axis = SWARM_AXIS.copy()
    axis[BOOTH] = np.array([0.35, 0.25, 0.9]) / np.linalg.norm([0.35, 0.25, 0.9])
    return p, quaternion(axis, turn), np.ones(N)
