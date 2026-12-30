import functools

import numpy as np

from library import BOOTH, CELL, CENTRES, HALVES, N, SWARM_AXIS, quaternion, smooth

ABOUT = "A small light comes in from the edge and steps from cube to cube toward the big one, a step on each note. On the snare it is turned away: it goes out, and the cubes it touched pull back. Then it tries another way"
LEVEL = 0.6
LASERS = "marks"
LASER_COLOURS = ((1, 1, 1), (0.25, 0.4, 1))
KICKS = ""
SNARES = "............x..."
NOTES = "x.x.x.x.x.x....."
SETTINGS = {
    "at_once": 1,  # lights that ask together, up to 4
    "lean": 0.45,  # metres the cube with the light comes out
    "reach": 0.6,  # metres it carries
    "trail": 0.35,  # how much light stays behind it
    "one": (1.75, 1.8, 1.9),
    "no": (0.16, 0.28, 1.35),  # the answer
}


@functools.cache
def _near():
    f = CENTRES[:, [0, 2]]
    near = [[j for j in range(N) if j not in (i, BOOTH) and np.abs(f[i] - f[j]).max() < 1.1 * CELL and np.abs(f[i] - f[j]).min() < 0.1] for i in range(N)]
    gap = np.maximum(np.abs(f[:, 0] - f[BOOTH, 0]), np.abs(f[:, 1] - f[BOOTH, 1]))
    far = np.full(N, 99)
    ring = [i for i in range(N) if i != BOOTH and gap[i] < HALVES[BOOTH, 0] + 0.6 * CELL and np.abs(f[i] - f[BOOTH]).min() < HALVES[BOOTH, 0]]
    far[ring] = 0
    while ring:
        ring = [j for j in {j for i in ring for j in near[i]} if far[j] == 99 and not far.__setitem__(j, far[[k for k in near[j]]].min() + 1)]
    return near, far


@functools.cache
def path(n):
    """The cubes on the way in, for the nth try."""
    near, far = _near()
    r = np.random.default_rng([n, 17])
    ends = [i for i in range(N) if far[i] < 99 and far[i] >= 6 and (CENTRES[i, 0] > 0.2) == bool(n % 2)]
    way = [ends[r.integers(len(ends))]]
    while far[way[-1]] > 0:
        way.append(r.choice([j for j in near[way[-1]] if far[j] < far[way[-1]]]))
    return tuple(map(int, way))


def tries(now):
    """[(path, steps taken, seconds since the last step, seconds since the answer or -1)], the newest first."""
    show, c = now.show, now.clip
    pick = lambda k: [t for t in show.beats[k] if c.start - 1e-6 <= t <= now.seconds_in + 1e-6]
    events = sorted([(t, 0) for t in pick("notes")] + [(t, 1) for t in pick("snares")])
    n, step, at, old = c.first * 5, -1, 0.0, None
    for t, answer in events:
        if answer:
            if step >= 0:
                old = (n, step, at, t)
                n, step = n + 1, -1
        else:
            step, at = step + 1, t
            if step > len(path(n * 4)) + 3:  # nobody answers: it gives up by itself
                old = (n, step, at, t)
                n, step = n + 1, 0
    out = []
    for m, k, a, no in filter(None, [(n, step, at, None) if step >= 0 else None, old]):
        for q in range(int(now.at_once)):
            way = path(m * 4 + q)
            out.append((way, min(k, len(way) - 1), now.seconds_in - a, -1.0 if no is None else now.seconds_in - no))
    return out


def lights(now):
    """[(cube, how bright, place)] for the head of each try, and what every cube keeps of it."""
    heads, keep = [], np.zeros(N)
    for way, k, ago, no in tries(now):
        on = 1.0 if no < 0 else float(np.exp(-no * 9))
        if on < 0.01:
            continue
        s = float(smooth(ago, 0, 0.09))
        i, j = way[max(0, k - 1)], way[k]
        place = CENTRES[i] + (CENTRES[j] - CENTRES[i]) * s
        heads.append((j, on * (0.7 + 0.3 * np.exp(-ago * 5)), place))
        for b in range(k + 1):
            keep[way[b]] = max(keep[way[b]], on * (now.trail * 0.72 ** (k - b) if b < k else s))
    return heads[:4], keep


def refused(now):
    """How hard the last answer still pushes each cube on the way in."""
    k = np.zeros(N)
    for way, step, _, no in tries(now):
        if no >= 0:
            for b in range(step + 1):
                late = no - 0.035 * (step - b)
                k[way[b]] = max(k[way[b]], float(np.exp(-late * 4) * (1 - np.exp(-late * 40))) if late > 0 else 0)
    return k


def marks(now):
    keep = lights(now)[1]
    return [(i, keep[i]) for i in np.argsort(-keep)[:10] if keep[i] > 0.12]


def pose(now):
    keep = lights(now)[1]
    p = CENTRES.copy()
    p[:, 1] += -now.lean * keep + 0.7 * refused(now)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)


def data(now):
    heads, keep = lights(now)
    rows = np.zeros((4 + N, 4))
    for k, (_, on, place) in enumerate(heads):
        rows[k] = [*(place - [0, 0.2 + now.lean + 0.3, 0]), on]
    rows[4:, 0], rows[4:, 1] = keep, refused(now)
    return rows


def uniforms(now):
    return {"answer": float(np.exp(-now.snare_ago * 3.5)) if now.snares and now.snare_ago < now.t + 0.01 else 0.0}
