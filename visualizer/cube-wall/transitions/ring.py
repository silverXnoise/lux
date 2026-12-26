import numpy as np

from library import CENTRES, FAR, BOOTH, N, half_turn

ABOUT = "A ring runs out from the big cube, and every cube it passes flips to the new picture"
SECONDS = 0.9
COLOUR = (0.5, 0.85, 1.5)


def move(x, now):
    w = np.clip((x * 1.3 - FAR / FAR.max()) / 0.3, 0, 1)
    d = CENTRES - CENTRES[BOOTH]
    axis = np.column_stack([-d[:, 2], np.zeros(N), d[:, 0]]) + [1e-3, 0, 0]  # they tip away from the middle
    axis /= np.linalg.norm(axis, axis=1)[:, None]
    # A tipped cube only looks the same again after a quarter turn about its own axes.
    axis = np.where(np.abs(axis[:, :1]) > np.abs(axis[:, 2:]), np.sign(axis[:, :1]) * [[1.0, 0, 0]], np.sign(axis[:, 2:]) * [[0, 0, 1.0]])
    return w, np.outer(np.sin(np.pi * w), [0, -0.7, 0]), axis, half_turn(w)
