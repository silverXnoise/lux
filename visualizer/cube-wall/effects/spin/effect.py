import numpy as np

from library import RANDOM, pick, quarter, smooth, turned

ABOUT = "Each drum hit swings some cubes round a quarter turn. Only those are lit, on black"
LASERS = "spin"
LASER_COLOURS = ((1, 1, 1), (0.1, 0.8, 1))
FLASH = 1.6
SETTINGS = {
    "share": 0.22, "share_end": 0.40,  # how many cubes turn on each hit, first and last
    "seconds": 1.0,  # how long a turn takes
    "whole": 1,  # 1: the first hit shows the whole wall for a moment
    "edges": (0.75, 0.9, 1.0),  # colour of the edges
}


def pose(now):
    late = now.hit_ago - 0.10 * RANDOM[:, 3]
    s = quarter(late, now.seconds)
    axis = np.where(RANDOM[:, 1:2] > 0.5, [[1.0, 0, 0]], [[0, 0, 1.0]])
    p, q = turned(np.where(s < 1, s, 0), axis, 0.45)  # once round, a cube is the same as at rest
    share = now.share + (now.share_end - now.share) * smooth(now.bar, 0, now.bars * 11 / 12)
    lit = pick(now.hits, share) * smooth(late, -0.01, 0.02) * (1 - smooth(late, now.seconds - 0.05, now.seconds + 0.2))
    whole = now.whole * (1 - smooth(now.bar, 0.08, 0.22))  # the first hit shows the whole wall, locked, for a moment
    return p, q, np.maximum(lit, whole)
