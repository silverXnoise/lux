import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, SWARM_AXIS, quaternion

ABOUT = "The wall is squeezed from both sides. Each kick is another turn of the screw: it gets narrower, the cubes are forced out of it, and the sides that touch begin to glow. It can let go as the clip ends"
LEVEL = 0.66
LASERS = "rim"
LASER_COLOURS = ((1, 0.55, 0.1), (0.2, 0.9, 0.85))
SETTINGS = {
    "squeeze": 0.24,  # how much narrower it gets by the end, 0 to 0.5
    "start": 0.0,  # how much of that there is as it starts, 0 to 1
    "burst": 1.1,  # metres the cubes are forced out
    "shake": 0.5,  # how much it trembles near the end
    "release": 0.0,  # seconds before the end when it lets go
    "light": (0.40, 1.00, 1.04),
    "heat": (2.2, 0.75, 0.08),
}


def tight(now):
    """0 to 1: a ratchet. It moves on every hit and creeps between them."""
    all_ = now.show.beats["hits"]
    mine = all_[(all_ >= now.clip.start - 1e-6) & (all_ < now.clip.start + now.span)]
    n = max(1, len(mine))
    k = np.searchsorted(mine, now.seconds_in + 1e-6, "right")
    s = 1 - np.exp(-now.hit_ago * 11) if k else 0
    step = (max(0, k - 1) + s) / n if k else 0
    x = now.start + (1 - now.start) * (0.75 * step + 0.25 * now.done)
    if now.release:
        x *= 1 - min(1.0, max(0.0, (now.t - now.span + now.release) / now.release)) ** 0.4
    return x


def data(now):
    k = tight(now)
    hot = np.clip(k * (0.35 + 1.3 * RANDOM[:, 3]) - 0.22, 0, 1.2) * (0.8 + 0.6 * np.exp(-now.hit_ago * 5))
    return np.column_stack([hot, np.zeros((N, 3))])


def pose(now):
    k = tight(now)
    free = np.arange(N) != BOOTH
    middle = np.exp(-((CENTRES[:, 0] - 0.2) / 2.1) ** 2)
    out = np.where(RANDOM[:, 0] > 0.45, (RANDOM[:, 0] - 0.45) / 0.55, 0) * (0.35 + 0.65 * middle)
    shake = now.shake * k ** 3 * 0.035
    p = CENTRES.copy()
    p[:, 0] = 0.2 + (p[:, 0] - 0.2) * (1 - now.squeeze * k * free) + shake * np.sin(now.t * 77 + RANDOM[:, 1] * 40)
    p[:, 1] -= now.burst * k * out * free
    p[:, 2] += (0.10 * k * (RANDOM[:, 2] - 0.3) + shake * np.sin(now.t * 91 + RANDOM[:, 4] * 40)) * free
    return p, quaternion(SWARM_AXIS, 0.7 * k ** 1.5 * out * (RANDOM[:, 5] - 0.5) * free), np.ones(N)
