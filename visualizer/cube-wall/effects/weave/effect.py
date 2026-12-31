import numpy as np

from library import BOOTH, CELL, CENTRES, HEIGHT, N, SWARM_AXIS, WIDTH, quaternion

ABOUT = "A carpet grows on the wall. A shuttle of light runs across and leaves a row of knots behind it, the same on the left as on the right, and the finished rows move down"
LEVEL = 0.68
LASERS = "weave"
LASER_COLOURS = ((1, 0.70, 0.30), (0.25, 0.65, 1))
SETTINGS = {
    "rows_a_bar": 2.0,
    "first": 3,  # rows that are there already
    "relief": 0.30,  # metres the lit knots stand out
    "red": (0.95, 0.09, 0.08),
    "blue": (0.06, 0.24, 0.62),
    "gold": (1.75, 0.92, 0.34),
}
COLS, ROWS = 19, 11
COL = np.clip(((CENTRES[:, 0] + WIDTH / 2) / CELL).astype(int), 0, COLS - 1)
ROW = np.clip((CENTRES[:, 2] / CELL).astype(int), 0, ROWS - 1)
LOOM = 9  # the row that is being made, once the carpet is that tall


def rows_done(now):
    return now.first + now.bar * now.rows_a_bar


def knot(col, row, seed):
    """0 none, 1 red, 2 blue, 3 gold: a pattern of diamonds and hooks that is the same on both sides."""
    x, y = np.abs(np.asarray(col) - COLS // 2), np.asarray(row) + seed * 3
    d = np.abs((x + y) % 8 - 4) + np.abs((x - y) % 8 - 4)
    out = np.where(d == 4, 3, np.where((x + y) % 4 == 0, 1, np.where((x - y) % 4 == 2, 2, 0)))
    return np.where((y % 8 == 0) & (x % 2 == 0), 3, out)


def scene(now):
    """(which carpet row is on the bottom of the wall and how far it has moved, the row being made, how far across)."""
    n = rows_done(now)
    k = np.floor(n)
    across = n - k
    base = max(0.0, k - LOOM)
    slide = 1 - (1 - min(1.0, across / 0.3)) ** 3 if k > LOOM else 1.0
    return base, slide, k, across


def uniforms(now):
    base, slide, k, across = scene(now)
    return {"base": base, "slide": slide, "made": k, "across": across, "way": 1.0 if int(k) % 2 else -1.0, "seed": now.clip.first % 5}


def shuttle(now):
    """x of the shuttle, and the height of its row."""
    base, slide, k, across = scene(now)
    way = 1 if int(k) % 2 else -1
    return way * (across - 0.5) * WIDTH, (min(k, LOOM) + 0.5) * CELL


def pose(now):
    base, slide, k, across = scene(now)
    p = CENTRES.copy()
    row = ROW + base
    kind = knot(COL, row, now.clip.first % 5)
    x, z = shuttle(now)
    way = 1 if int(k) % 2 else -1
    there = (row < k) | ((row == k) & ((CENTRES[:, 0] - x) * way < 0))
    out = now.relief * (kind == 3) * there * (0.7 + 0.5 * np.exp(-now.kick_ago * 5))
    near = np.exp(-((CENTRES[:, 0] - x) / 0.35) ** 2) * (np.abs(CENTRES[:, 2] - z) < CELL / 2)
    p[:, 1] -= np.maximum(out, 0.5 * near)
    p[:, 1] += 0.10 * (1 - slide) * (k > LOOM)
    p[BOOTH] = CENTRES[BOOTH]
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
