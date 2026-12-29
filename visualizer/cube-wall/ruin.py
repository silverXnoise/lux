"""How the wall gets old. A clip's `age` runs from 0, new and straight, to 1, dust.

Any effect can play on an old wall: this moves whatever cubes the effect made. The wall
only gives way on a hit. Every stone has its own weak spot, so the same age always gives
the same ruin, and a show can come back to it again and again.
"""

import numpy as np

from library import BOOTH, CENTRES, HALVES, N, SIDE, UP, quaternion, smooth, times
from stage import CUBES

_rng = np.random.default_rng(1911)
A, B, C, D = _rng.random((4, N))
FREE = np.arange(N) != BOOTH
SETTLE = 0.55  # seconds a stone takes to slip
PULL = 3.4  # metres a second, every second: heavy, but slow enough to follow


def _falls():
    """The age at which each stone lets go. The top goes first, and nothing is left hanging over a gap for long."""
    ragged = 0.5 + 0.5 * np.sin(SIDE * 9.0 + 1.0) * np.cos(SIDE * 4.1)  # some parts of the wall are weaker
    order = 0.62 * (1 - UP) + 0.24 * ragged + 0.30 * A
    out = np.empty(N)
    out[np.argsort(order)] = np.linspace(0, 1, N) ** 0.62
    out = 0.27 + 0.80 * out
    for i in np.flatnonzero((B < 0.10) & (UP > 0.45)):  # a few high up come loose long before the ones around them
        out[i] = 0.30 + 0.35 * C[i]
    col = np.array([c.col for c in CUBES])
    row = np.array([c.row for c in CUBES])
    at = {(c.col, c.row): i for i, c in enumerate(CUBES)}
    booth = {(c, r) for c in range(8, 12) for r in range(6, 10)}
    for (c, r), i in at.items():  # what bridges a gap is held up by its neighbours
        if r < 10 and (c, r + 1) not in at and (c, r + 1) not in booth:
            sides = [out[at[c + d, r]] for d in (-3, -2, -1, 1, 2, 3) if (c + d, r) in at and ((c + d, r + 1) in at)]
            out[i] = min([out[i], *sides])
    for k in set(col):  # what stands on a stone goes with it
        mine = sorted((i for i in np.flatnonzero(col == k) if i != BOOTH), key=lambda i: -row[i])
        for low, high in zip(mine, mine[1:]):
            out[high] = min(out[high], out[low])
    out[BOOTH] = 9.0  # the last thing standing
    return out


FALLS = _falls()
DUST = 0.91 + 0.055 * (0.45 * UP + 0.55 * D)  # the age at which each stone that is left starts to go to dust
DUST[BOOTH] = 0.955
STAYS = C < 0.42  # after a fall: these lie there as rubble, the others break up


def _step(now):
    """How far through its ageing a clip is, 0 to 1, how many blows that took, and how many there are."""
    c = now.clip
    hits = [x for x in sorted(c.beats["kicks"] + c.beats["snares"]) if x > c.start + 0.05]
    return hits, np.searchsorted(hits, now.seconds_in + 1e-6, "right")


def age(now):
    """The wall's age this moment. It moves on with each hit, or evenly when there are none."""
    a, b = now.clip.age
    if a == b:
        return a
    hits, n = _step(now)
    if len(hits) < 3:
        return a + (b - a) * now.done
    if not n:
        return a
    return a + (b - a) * (n - 1 + float(smooth(now.seconds_in - hits[n - 1], 0, SETTLE))) / len(hits)


def fallen(now):
    """Seconds since each stone let go. Below 0 while it still stands."""
    a, b = now.clip.age
    out = np.full(N, -1.0)
    out[FALLS <= a] = 99.0
    going = (FALLS > a) & (FALLS <= b) if b > a else np.zeros(N, bool)
    if going.any():
        part = (FALLS[going] - a) / (b - a)
        hits, _ = _step(now)
        when = now.clip.start + part * now.span if len(hits) < 3 else np.array(hits)[np.minimum((part * len(hits)).astype(int), len(hits) - 1)]
        out[going] = now.seconds_in - when - 0.45 * D[going]  # not all at the same instant
    return out


def worn(now, pose):
    """The effect's own cubes, on a wall this old."""
    p, q, solid = (np.array(x, float) for x in pose)
    old = age(now)
    # Still standing: they slip, lean and sag, each in a few jerks of its own, and the wall bows as one.
    slip = np.zeros(N)
    for k in range(4):
        at = 0.08 + 0.20 * k + 0.17 * ((A * 7.3 + k * 0.37) % 1)
        slip += smooth(old, at, at + 0.05) * (0.5 + 0.25 * k)
    slip *= FREE / 2.6
    bow = old ** 1.3 * UP * np.sin(SIDE * 5.0 + 0.6)
    lean = 0.20 * bow + 0.62 * slip * (B - 0.5)
    p[:, 0] += FREE * (0.26 * bow + 0.15 * slip * (C - 0.5) * 2)
    p[:, 1] -= FREE * (0.34 * slip * D + 0.22 * np.abs(bow))
    p[:, 2] -= FREE * 0.15 * slip * A
    turn = times(quaternion(np.tile([0, 1.0, 0], (N, 1)), FREE * lean), quaternion(np.tile([1.0, 0, 0], (N, 1)), 0.42 * slip * (D - 0.5)))
    turn = times(turn, quaternion(np.tile([0, 0, 1.0], (N, 1)), 0.5 * slip * (A - 0.5)))
    q = times(turn, q)
    # Gone: over the edge, down, and either rubble or dust.
    s = fallen(now)
    down = s >= 0
    if down.any():
        t = np.maximum(s, 0)
        rest = HALVES[:, 2] * (0.75 + 0.9 * B * (A > 0.55))
        land = np.sqrt(np.maximum(0.0, 2 * (p[:, 2] - rest) / PULL))
        air = np.minimum(t, land)
        z = np.maximum(p[:, 2] - 0.5 * PULL * air ** 2, rest)
        after = np.maximum(0, t - land)
        z += 0.07 * np.abs(np.sin(9 * after)) * np.exp(-6 * after)
        out = 1 - np.exp(-1.5 * air)
        p[:, 0] = np.where(down, p[:, 0] + 0.7 * (C - 0.5) * out, p[:, 0])
        p[:, 1] = np.where(down, p[:, 1] * (1 - out) + (-1.25 - 0.55 * A) * out, p[:, 1])
        p[:, 2] = np.where(down, z, p[:, 2])
        axis = np.column_stack([np.ones(N), 0.6 * (B - 0.5), 0.9 * (C - 0.5)])
        roll = times(quaternion(axis / np.linalg.norm(axis, axis=1)[:, None], (0.5 + 1.7 * D) * air), q)
        q = np.where(down[:, None], roll, q)
        crumbs = 1 - smooth(after, 0.0, 1.5)
        solid = np.where(down, solid * np.where(STAYS, 0.62 + 0.38 * crumbs, crumbs), solid)
    solid = solid * (1 - smooth(old, DUST, DUST + 0.03))
    solid[solid < 0.08] = 0  # nothing left to see: what is behind shows
    return p, q, solid


def falling(now):
    """The stones in the air right now, for the lasers."""
    s = fallen(now)
    return np.flatnonzero((s > 0) & (s < 1.5))


if __name__ == "__main__":
    for a in np.arange(0, 1.01, 0.1):
        print(f"age {a:.1f}: {(FALLS <= a).sum():3} of {N} stones have fallen")
