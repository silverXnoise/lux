import numpy as np

from library import BOOTH, CELL, CENTRES, HALVES, HEIGHT, N, SWARM_AXIS, quaternion, smooth

ABOUT = "Someone cuts a doorway into the mountain. On every hit a few more stones are driven back, course inside course, until there is a tall pointed arch with a light at the bottom of it"
LEVEL = 0.68
LASERS = "marks"
LASER_COLOURS = ((1, 0.72, 0.34), (0.3, 0.75, 1))
SETTINGS = {
    "first": 0.0,  # how much is cut as the clip starts, 0 to 1
    "last": 1.0,  # and as it ends
    "deep": 0.42,  # metres for each course
    "seconds": 0.16,  # for a blow
    "jump": 0.07,  # metres everything else jumps
    "glow": (1.95, 0.98, 0.36),
    "rock": (0.18, 0.25, 0.42),
}
MID = CENTRES[BOOTH, 0]
COURSES = ((2.55, 2.35), (1.95, 2.05), (1.35, 1.75))  # half width and where the point begins, from the outside in


def _inside(x, z, half, spring):
    x = np.abs(x - MID)
    return np.where(z < spring, x < half, np.hypot(x + 0.75 * half, z - spring) < 1.75 * half)


COURSE = sum(_inside(CENTRES[:, 0], CENTRES[:, 2], *c).astype(int) for c in COURSES)
COURSE[BOOTH] = 0
_r = np.random.default_rng(5).random(N)
_far = np.hypot(CENTRES[:, 0] - MID, CENTRES[:, 2] - 1.2)
TURN = np.full((N, 3), 9.0)  # when each stone is driven back to each depth: from the middle out, a course at a time
_all = sorted((k * 0.8 + _far[i] * 0.22 + 0.45 * _r[i], i, k) for i in range(N) for k in range(COURSE[i]))
for _n, (_, _i, _k) in enumerate(_all):
    TURN[_i, _k] = _n / len(_all)


def cut(now, hits):
    """How much is cut after this many of the clip's hits."""
    all_ = now.show.beats["hits"]
    lo, hi = np.searchsorted(all_, now.clip.start - 1e-6), np.searchsorted(all_, now.clip.start + now.span - 1e-6)
    return now.first + (now.last - now.first) * min(1.0, max(0, hits - lo) / max(1, hi - lo))


def depth(now):
    """(how deep every stone is, in courses, and how fresh its last cut is)."""
    a, b = cut(now, now.hits - 1), cut(now, now.hits)
    s = 1 - (1 - min(1.0, now.hit_ago / now.seconds)) ** 3
    was, is_ = (TURN < a - 1e-9).sum(1), (TURN < b - 1e-9).sum(1)
    return was + (is_ - was) * s, (is_ > was) * np.exp(-now.hit_ago * 3.2)


def pose(now):
    d, fresh = depth(now)
    p = CENTRES.copy()
    p[:, 1] = CENTRES[:, 1] + now.deep * d - 0.35 * (d < 0.01) * (COURSE == 0)
    k = now.jump * np.exp(-now.hit_ago * 9) * np.sin(min(now.hit_ago, 1) * 40)
    p[:, 1] += k * np.exp(-_far * 0.5)
    p[BOOTH] = CENTRES[BOOTH] + [0, now.deep * 2.2 * float(smooth(cut(now, now.hits), 0.1, 1)), 0]
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)


def marks(now):
    _, fresh = depth(now)
    return [(int(i), float(fresh[i])) for i in np.argsort(-fresh)[:14]]


def data(now):
    d, fresh = depth(now)
    return np.column_stack([d, fresh, COURSE, np.full(N, cut(now, now.hits))])
