import numpy as np

from library import BOOTH, CENTRES, FAR, N, RANDOM, SWARM_AXIS, quaternion, smooth

ABOUT = "The wall goes. From the outside in, cube after cube draws back into the dark, each on a note, and leaves its outline behind for a moment. The big one stays to the last. For an ending"
LEVEL = 0.55
LASERS = "marks"
LASER_COLOURS = ((0.8, 0.85, 1), (0.25, 0.4, 1))
KICKS = SNARES = ""
NOTES = "x...x...x...x..."
SETTINGS = {
    "first": 0.0,  # the share that is gone as it starts
    "last": 0.9,  # and as it ends
    "seconds": 2.2,  # for a cube to go
    "breathing": 0.5,
    "light": (0.50, 0.62, 1.05),
    "line_": (1.3, 1.45, 1.9),
}
_o = FAR / FAR.max() + 0.35 * RANDOM[:, 5]
_o[BOOTH] = -9
ORDER = np.empty(N)
ORDER[np.argsort(-_o)] = np.arange(N) / N


def left(now):
    """Seconds since each cube began to go. Below 0: still there."""
    all_ = now.show.beats["notes"]
    mine = all_[(all_ >= now.clip.start - 1e-6) & (all_ < now.clip.start + now.span)]
    ago = np.where(ORDER < now.first, 99.0, -1.0)
    for k, at in enumerate(mine):
        lo, hi = (now.first + (now.last - now.first) * (k + q) / len(mine) for q in (0, 1))
        some = (ORDER >= lo) & (ORDER < hi)
        ago[some] = now.seconds_in - at - 0.25 * RANDOM[some, 0]
    return ago


def data(now):
    a = left(now)
    return np.column_stack([smooth(a, 0, now.seconds), np.where(a > 0, np.exp(-np.maximum(a, 0) * 1.6), 0), np.zeros((N, 2))])


def marks(now):
    a = left(now)
    g = np.where(a > 0, np.exp(-np.maximum(a, 0) * 1.8), 0)
    return [(i, g[i]) for i in np.argsort(-g)[:12] if g[i] > 0.08]


def pose(now):
    s = smooth(left(now), 0, now.seconds)
    p = CENTRES.copy()
    p[:, 1] += 1.6 * s * s
    p[BOOTH, 1] = CENTRES[BOOTH, 1]
    return p, quaternion(SWARM_AXIS, 0.5 * s * (RANDOM[:, 3] - 0.5)), np.ones(N)
