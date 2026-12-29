import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, SWARM_AXIS, quaternion

ABOUT = "Rain on a stone wall. Light falls down the wall stone by stone, runs over the wet faces and breaks on the ledges. Give the clip an age, and the wall gives way in it"
LEVEL = 0.55
LASERS = "drizzle"
LASER_COLOURS = ((0.62, 0.78, 1), (0.9, 0.93, 1))
SETTINGS = {
    "heavy": 0.5,  # 0 to 1: how much it rains
    "speed": 1.0,
    "wet": 0.7,  # 0 to 1: how much water runs over the faces
    "slant": 0.10,  # how far the rain leans
    "knock": 0.05,  # metres the stones are knocked on a snare
    "light": (0.85, 1.12, 1.45),
    "glint": (1.35, 1.45, 1.6),
}


def pose(now):
    p = CENTRES.copy()
    p[:, 1] -= now.knock * np.exp(-now.snare_ago * 5) * RANDOM[:, 0] * 2 * (np.arange(N) != BOOTH)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
