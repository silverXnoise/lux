import numpy as np

from library import BOOTH, CELL, CENTRES, N, SWARM_AXIS, quaternion

ABOUT = "Rows of cubes jump sideways on each note and split into two colours. For choppy sounds without a beat"
LEVEL = 0.5  # brightness when there is no track to follow
LASERS = "slice"
LASER_COLOURS = ((1, 0.1, 0.6), (0.1, 0.8, 1))
LASER_LEVEL = 0.5
KICKS = ""
SNARES = ""
NOTES = "x..x..x...x.x..."
SETTINGS = {
    "share": 0.45,  # how many rows jump on each note
    "seconds": 0.07,  # how long a jump takes
    "one": (1.7, 0.03, 0.55), "two": (0.02, 0.55, 1.7),  # the two colours
}
ROW = np.round(CENTRES[:, 2] / CELL).astype(int)


def shift(turn, share):
    """How far each row stands from home after this many notes."""
    r = np.random.default_rng(int(turn) + 300)
    out = (r.integers(1, 4, 40) * r.choice([-1, 1], 40) * (r.random(40) < share))[ROW] * CELL
    out[BOOTH] = 0
    return out


def pose(now):
    x = np.clip(now.note_ago / now.seconds, 0, 1)
    a, b = shift(now.notes - 1, now.share), shift(now.notes, now.share)
    home = np.exp(-max(0.0, now.note_ago - 0.25) * 5)  # they creep back if nothing happens
    s = (a + (b - a) * x) * home
    p = CENTRES + np.column_stack([s, -0.25 * (np.abs(s) > 0.02), np.zeros(N)])
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
