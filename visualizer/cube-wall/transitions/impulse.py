import numpy as np

from library import N, SWARM_AXIS, ORDER

ABOUT = "A spark crawls through the wall from cube to cube. Each one flickers, jolts and comes back changed"
SECONDS = 1.6
COLOUR = (0.6, 0.95, 1.7)


def move(x, now):
    s = np.clip((x * 1.12 - ORDER) / 0.12, 0, 1)
    flicker = np.where(np.sin(s * 40 + ORDER * 90) > 0, 0.35, 0.65)
    w = np.where((s > 0) & (s < 1), np.where(s < 0.35, flicker * 0.6, np.where(s < 0.75, flicker, 0.7)), s)
    return w, np.outer(np.sin(np.pi * s), [0, -0.35, 0]), SWARM_AXIS, 0.25 * np.sin(np.pi * s) * np.cos(s * 30)
