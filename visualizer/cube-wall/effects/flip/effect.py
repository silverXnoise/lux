import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, SIDE, UP, quarter, quaternion, turned

ABOUT = "Every hit turns every cube over to a new colour: in rings, then in sweeps, then all at once"
LEVEL = 0.9  # brightness when there is no track to follow
LASERS = "spin"
LASER_COLOURS = ((1, 1, 1), (0.55, 0.15, 1))
FLASH = 1.6
SETTINGS = {
    "seconds": 0.8,  # how long a turn takes
    "paint_1": (0.01, 0.20, 1.7), "paint_2": (1.8, 0.27, 0.01),  # the colours, in order
    "paint_3": (0.42, 0.03, 1.7), "paint_4": (1.6, 0.02, 0.10),
}


def delay(now):
    """Seconds after the hit until each cube turns."""
    if now.done < 1 / 3:  # out from the big cube
        return 0.12 * np.hypot(CENTRES[:, 0] - CENTRES[BOOTH, 0], CENTRES[:, 2] - CENTRES[BOOTH, 2])
    if now.done < 2 / 3:  # left to right, down, right to left, up
        return 0.5 * [SIDE, 1 - UP, 1 - SIDE, UP][now.hits % 4]
    return 0.10 * RANDOM[:, 3]


def pose(now):
    s = quarter(now.hit_ago - delay(now), now.seconds)
    axis = np.tile([1.0, 0, 0] if now.hits % 2 else [0, 0, 1.0], (N, 1))
    lift = np.full(N, 0.65 if now.done >= 2 / 3 else 0.40)
    lift[BOOTH] = 0.9
    p, _ = turned(s, axis, lift)
    # A cube that is round again is the same as at rest. 0.98 marks those still to go, for the colours.
    return p, quaternion(axis, np.where(s < 1, s, 0) * np.pi / 2), np.where(s < 1, 0.98, 1.0)
