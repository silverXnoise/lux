import numpy as np

from library import BOOTH, CENTRES, FAR, HALVES, N, SWARM_AXIS, quaternion, smooth

ABOUT = "One cube in the dark leans out and burns, and is the only light there is: its neighbours show by it, and throw shadows. Each note, another one calls. Others can begin to answer"
LEVEL = 0.6
LASERS = "marks"
LASER_COLOURS = ((1, 0.55, 0.1), (0.2, 0.9, 0.85))
KICKS = SNARES = ""
NOTES = "x.......x......."
SETTINGS = {
    "seconds": 0.9,  # how long a call takes to die away
    "answers": 0.0,  # cubes that answer each call as the clip starts
    "answers_end": 0.0,  # and as it ends, up to 6
    "after": 0.35,  # seconds from a call to its first answer
    "lean": 0.55,  # metres the calling cube comes out
    "reach": 0.85,  # metres its light carries
    "together": 0,  # 1: always the same cube
    "one": (2.1, 1.0, 0.22),
    "two": (0.16, 1.05, 1.05),
}
_can = [i for i in range(N) if i != BOOTH and abs(CENTRES[i, 0]) < 3.4 and CENTRES[i, 2] > 0.5 and FAR[i] > 1.2]


def caller(n, now):
    if now.together:  # one that can be seen from everywhere
        some = [i for i in _can if abs(CENTRES[i, 0]) < 2.6 and CENTRES[i, 2] > 1.6]
        return some[np.random.default_rng([now.clip.first, 8]).integers(len(some))]
    r = np.random.default_rng([int(n), 8])
    side = [i for i in _can if (CENTRES[i, 0] > 0.2) == bool(n % 2)]  # they call across the wall
    return side[r.integers(len(side))]


def _glow(ago, now):
    return float(smooth(ago, -0.02, 0.05) * np.exp(-max(0, ago - 0.08) / now.seconds * 2.2)) if ago > -0.02 else 0.0


def marks(now):
    """[(cube, how bright, 0 for a call or 1 for an answer)], calls first."""
    out, back = [], []
    all_ = now.show.beats["notes"]
    lo = np.searchsorted(all_, now.clip.start - 1e-6)
    many = now.answers + (now.answers_end - now.answers) * now.done
    for n in range(max(lo, now.notes - 6), now.notes):
        ago = now.seconds_in - all_[n]
        if n >= now.notes - 2:
            out.insert(0, (caller(n, now), _glow(ago, now), 0))
        r = np.random.default_rng([int(n), 9])
        for k, i in enumerate(r.permutation(_can)[:int(many + r.random())]):
            back.append((i, 0.6 * _glow(ago - now.after - 0.17 * k, now), 1))
    out += [(-1, 0, 0)] * (2 - len(out))
    return out + sorted(back, key=lambda x: -x[1])[:8]


def pose(now):
    p = CENTRES.copy()
    for i, k, _ in marks(now):
        if i >= 0:
            p[i, 1] = min(p[i, 1], CENTRES[i, 1] - now.lean * k)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)


def data(now):
    p = now.pose()[0]
    out = []
    for i, k, which in marks(now):
        out += [(i, k, which, 0), (p[i, 0], p[i, 1] - HALVES[i, 1] - 0.32, p[i, 2] - 0.05, 0)]
    return out
