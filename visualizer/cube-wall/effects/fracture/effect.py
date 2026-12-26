import numpy as np

from library import BOOTH, CENTRES, FAR, N, RANDOM, SWARM_AXIS, quaternion

ABOUT = "Dark stone cracks open from the big cube. Every kick drives the cracks further, and something red burns inside them"
LEVEL = 0.6
LASERS = "ripple"
LASER_COLOURS = ((1, 0.08, 0.03), (1, 1, 1))
SETTINGS = {
    "low_end": 0.8,  # metres the cracks reach as the clip starts
    "high_end": 4.5,  # and as it ends
    "wide": 0.030,  # metres
    "heave": 0.35,  # metres the stone lifts on a kick
    "burn": (1.9, 0.30, 0.04),
    "light": (1.3, 1.5, 1.7),
}


def reach(now):
    return now.low_end + (now.high_end - now.low_end) * now.done + 0.5 * float(np.exp(-now.kick_ago * 4))


def uniforms(now):
    return {"reach": reach(now)}


def pose(now):
    k = np.exp(-now.kick_ago * 5) * np.clip((reach(now) - FAR) / 1.5, 0, 1)
    p = CENTRES.copy()
    p[:, 1] -= now.heave * k * RANDOM[:, 0] * 1.5
    p[BOOTH] = CENTRES[BOOTH] - [0, 0.3 * np.exp(-now.kick_ago * 6), 0]
    return p, quaternion(SWARM_AXIS, 0.22 * k * (RANDOM[:, 1] - 0.5) * (np.arange(N) != BOOTH)), np.ones(N)
