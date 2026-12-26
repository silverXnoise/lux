import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, UP, quaternion

ABOUT = "A dark, broken signal: soft shapes that tear sideways, and single cubes that show static for a moment. For quiet parts"
LEVEL = 0.5
LASERS = "none"
KICKS = SNARES = ""
NOTES = "x.....x...x....."  # a tear on each
SETTINGS = {
    "share": 0.05,  # of the cubes that show static at once
    "tear": 0.5,  # how far the picture slips, in metres
    "cold": (0.05, 0.25, 0.75),
    "warm": (0.65, 0.05, 0.22),
}


def pose(now):
    p = CENTRES.copy()
    r = np.random.default_rng(now.notes + 900)
    band = np.abs(UP - r.random()) < 0.09
    p[band, 0] += 0.12 * r.choice([-1, 1]) * np.exp(-now.note_ago * 9) * (now.note_ago < 1)
    p[BOOTH] = CENTRES[BOOTH]
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
