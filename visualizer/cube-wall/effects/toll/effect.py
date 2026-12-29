import numpy as np

from library import BOOTH, CENTRES, HEIGHT, N, SIDE, quaternion

ABOUT = "A slow bell. Each kick sets the columns swinging from the top like something hung, and a heavy glow hums down the wall and dies away"
LEVEL = 0.6
LASERS = "rim"
LASER_COLOURS = ((0.9, 0.9, 0.85), (0.45, 0.4, 0.65))
KICKS, SNARES = "x...............", ""
SETTINGS = {
    "swing": 0.10,  # how far they swing, in radians
    "bars_each": 1.0,  # for one swing over and back
    "last": 3.2,  # seconds until the hum has mostly gone
    "light": (1.45, 1.42, 1.35),
    "low_light": (0.42, 0.30, 0.66),
}


def pose(now):
    p = CENTRES.copy()
    a = 2 * np.pi * now.bar / now.bars_each
    # The columns follow one another a little late, and a kick gives them a push.
    turn = now.swing * (np.sin(a - 2.2 * SIDE) * 0.65 + 0.7 * np.exp(-now.kick_ago * 0.8) * np.sin(now.kick_ago * 3.4 - 1.3 * SIDE))
    turn = turn * (np.arange(N) != BOOTH)
    hang = HEIGHT + 0.6 - CENTRES[:, 2]
    p[:, 0] += np.sin(turn) * hang * 0.55
    p[:, 1] -= 0.55 * np.abs(turn) * hang + 0.02
    p[BOOTH] = CENTRES[BOOTH]
    return p, quaternion(np.tile([0, 1.0, 0], (N, 1)), -turn * 1.5), np.ones(N)
