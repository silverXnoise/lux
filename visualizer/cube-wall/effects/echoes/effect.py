import numpy as np

from library import CENTRES, N, RANDOM, SWARM_AXIS, quaternion, rings, smooth

ABOUT = "A slow, soft swell rolls out from the big cube on each deep hit, and dies away in the dark. For an ending"
LEVEL = 0.15  # brightness when there is no track to follow
LASERS = None
KICKS = "x..............."
SNARES = ""
SETTINGS = {
    "breath_bars": 2,
    "speed": 1.15,  # metres a second
    "last": 2.2,  # seconds until a swell has mostly gone
    "swell": (0.42, 0.07, 0.62),  # its colour
}


def pose(now):
    push = rings(now, now.speed, 0.95, now.last)
    p = CENTRES - np.array([0, 1.0, 0]) * (0.7 * push)[:, None]
    return p, quaternion(SWARM_AXIS, 0.5 * push * (RANDOM[:, 1] - 0.3)), smooth(now.t - 1.2 * RANDOM[:, 2], 0, 0.8) * np.ones(N)
