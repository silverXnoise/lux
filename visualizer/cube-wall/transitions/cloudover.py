import numpy as np

from library import N, RANDOM, SIDE, SWARM_AXIS, UP

ABOUT = "A bank of dark cloud drifts across and leaves the new picture behind it. The stones swell out slowly as it passes"
SECONDS = 2.6
COLOUR = (0.05, 0.06, 0.10)


def move(x, now):
    side = SIDE if now.b.clip.first % 2 else 1 - SIDE
    edge = 0.72 * side + 0.14 * np.sin(UP * 7 + side * 3) + 0.14 * RANDOM[:, 1]
    w = np.clip((x * 1.42 - np.clip(edge, 0, 1)) / 0.42, 0, 1)
    out = np.sin(np.pi * w)
    return w, np.outer(out, [0, -0.42, 0]) * (0.6 + 0.6 * RANDOM[:, :1]), SWARM_AXIS, 0.10 * out * (RANDOM[:, 2] - 0.5)
