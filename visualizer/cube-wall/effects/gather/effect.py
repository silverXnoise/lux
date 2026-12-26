import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, SWARM_AXIS, WAY, quaternion, smooth

ABOUT = "Soft lumps hang loose in the fog, then slam home as the clip ends. Put it before the drums"
LEVEL = 0.27  # brightness when there is no track to follow
LASERS = None
KICKS = ""
SNARES = ""
SETTINGS = {"breath_bars": 2, "spread": 1.0}  # spread: how far the cubes drift


def pose(now):
    t, r = now.t + 21.8, RANDOM
    loose = 1 - smooth(now.bar, now.bars - 0.035, now.bars)
    size = (0.75 + 0.45 * now.breath) * (1 - 0.35 * smooth(now.done, 0, 1)) * loose * now.spread
    sway = 0.12 * np.sin(t * (0.6 + 0.5 * r[:, 3:6]) + 6.28 * r[:, :3])
    p = CENTRES + (WAY * [0.85, 0.3, 0.7] - [0, 0.55, 0] + sway) * size
    turn = (0.6 + 2.2 * r[:, 0] + 0.35 * t * (r[:, 1] - 0.5)) * loose
    p[BOOTH], turn[BOOTH] = CENTRES[BOOTH], 0
    return p, quaternion(SWARM_AXIS, turn), smooth(now.bar - 1.2 * r[:, 2], 0, 1.6)
