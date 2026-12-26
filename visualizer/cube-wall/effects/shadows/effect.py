import numpy as np

from library import BOOTH, CELL, CENTRES, N, SWARM_AXIS, quaternion, smooth

ABOUT = "White cubes slide out under one hard moving light, with a flame in the big cube"
LASERS = "turn"
LASER_COLOURS = ((1, 1, 1), (0.1, 0.8, 1))
SETTINGS = {"share": 0.16}  # how many cubes slide out at once


def pose(now):
    """Single cubes slide out and back, a new set every two beats."""
    beat = now.t / now.BEAT
    pair = np.floor(beat / 2)
    x = (beat / 2) % 1
    chosen = (np.modf(np.sin((np.arange(N) + 1) * 12.99 + pair * 78.2) * 43758.5)[0] % 1) < now.share
    p = CENTRES.copy()
    p[:, 1] -= chosen * CELL * 0.8 * smooth(x, 0, 0.2) * (1 - smooth(x, 0.6, 1.0)) * (np.arange(N) != BOOTH)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
