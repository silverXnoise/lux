import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, SWARM_AXIS, quaternion

ABOUT = "What is left when the weight is gone: every cube a little out of true, under a low light. On each note a few find their way back, and glow as they do. For an ending"
LEVEL = 0.52
LASERS = "marks"
LASER_COLOURS = ((1, 0.6, 0.15), (0.2, 0.8, 0.8))
KICKS = SNARES = ""
NOTES = "x...x...x...x..."
SETTINGS = {
    "bent": 1.0,  # how far out of true
    "first": 0.0,  # the share that is back in place as it starts
    "last": 0.85,  # and as it ends
    "seconds": 1.4,  # for a cube to go home
    "light": (0.32, 0.78, 0.82),
    "glow": (1.9, 0.95, 0.25),
}
ORDER = np.random.default_rng(12).permutation(N) / N


def home(now):
    """Seconds since each cube set off for home. Below 0: not yet."""
    all_ = now.show.beats["notes"]
    mine = all_[(all_ >= now.clip.start - 1e-6) & (all_ < now.clip.start + now.span)]
    ago = np.full(N, -1.0)
    ago[ORDER < now.first] = 99
    for k, at in enumerate(mine):
        lo, hi = (now.first + (now.last - now.first) * (k + q) / len(mine) for q in (0, 1))
        ago[(ORDER >= lo) & (ORDER < hi)] = now.seconds_in - at
    ago[BOOTH] = 99
    return ago


def glows(now):
    a = home(now)
    return np.where(a >= 0, np.clip(a / 0.06, 0, 1) * np.exp(-np.maximum(a, 0) * 1.5), 0)


def data(now):
    return np.column_stack([glows(now), np.zeros((N, 3))])


def marks(now):
    g = glows(now)
    return [(i, g[i]) for i in np.argsort(-g)[:12] if g[i] > 0.08]


def pose(now):
    a = np.clip(home(now) / now.seconds, 0, 1)
    off = now.bent * (1 - a * a * (3 - 2 * a)) * (np.arange(N) != BOOTH)
    p = CENTRES + (RANDOM[:, :3] - [0.5, 0.75, 0.55]) * [0.26, 0.75, 0.24] * off[:, None]
    return p, quaternion(SWARM_AXIS, 0.75 * off * (RANDOM[:, 4] - 0.5)), np.ones(N)
