import numpy as np

from library import N, RANDOM, SIDE, SWARM_AXIS, UP

ABOUT = "A sheet of water runs down the wall and takes the old picture with it. The stones dip as it goes over them"
SECONDS = 1.8
COLOUR = (0.35, 0.48, 0.65)


def move(x, now):
    down = 1 - UP + 0.10 * np.sin(SIDE * 17) + 0.10 * (RANDOM[:, 0] - 0.5)  # some of it runs ahead
    w = np.clip((x * 1.45 - down) / 0.32, 0, 1)
    dip = np.sin(np.pi * w)
    return w, np.outer(dip, [0, -0.16, -0.07]), SWARM_AXIS, np.zeros(N)
