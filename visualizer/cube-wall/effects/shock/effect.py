import numpy as np

from library import CENTRES, RANDOM, quaternion, rings

ABOUT = "Every kick sends a shockwave through the wall: cubes leap out as it passes, and burn. The snare lights cubes at random"
LEVEL = 0.95  # brightness when there is no track to follow
LASERS = "ripple"
LASER_COLOURS = ((1, 1, 1), (0.1, 0.55, 1))
FLASH = 0.5
KICKS = "x.....x....x...."
SNARES = "....x.......x..."
SETTINGS = {
    "speed": 6.0,  # metres a second
    "cold": (0.01, 0.10, 0.75), "hot": (0.35, 1.25, 1.9),  # colours of the wall and of the wave
}


def pose(now):
    push = rings(now, now.speed, 0.55, 0.5)
    p = CENTRES - np.array([0, 1.0, 0]) * (0.95 * push * (0.6 + 0.6 * RANDOM[:, 0]))[:, None]
    axis = np.column_stack([np.ones(len(p)), 0 * push, 0.7 * np.sign(CENTRES[:, 0] + 0.01)])
    return p, quaternion(axis / np.linalg.norm(axis, axis=1)[:, None], 0.55 * push * (RANDOM[:, 1] + 0.3)), np.ones(len(p))
