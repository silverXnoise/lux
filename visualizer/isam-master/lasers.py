"""What the four lasers draw: outlines of the cubes, real and imagined.

Every shape starts as lines in 3D, is thrown onto the set from the projector's
position, so it sits on the projected picture, and is then cut wherever the
laser itself can't see that spot. The same paths go to Beam and to Blender.
"""

import math

import numpy as np

import motion
import stage
from motion import BAR
from stage import BOOTH, CELL, CENTRES, CUBES, HALVES, HEIGHT, LASERS, PROJECTOR, WIDTH

BEAT = BAR / 4
RATE, FRAMES = 30000, 50  # points a second, and full redraws a second
BUDGET = RATE // FRAMES
INSET = 0.014  # lines land this far inside an edge, not on the gap beside it

LOOKS = ["Auto", "Fly", "Turn", "Contour", "Slice", "Trace", "Blink", "Web"]
AUTO = {1: "Fly", 2: "Turn", 3: "Contour", 4: "Slice", 5: "Trace", 6: "Blink", 7: "Slice", 8: "Web"}
WHITE, ICE, CYAN = (1, 1, 1), (0.55, 0.8, 1), (0.1, 0.8, 1)
AMBER, RED, GREEN = (1, 0.45, 0.05), (1, 0.12, 0.05), (0.1, 1, 0.25)
COLOURS = {1: (WHITE, ICE), 2: (WHITE, CYAN), 3: (WHITE, CYAN), 4: (AMBER, RED),
           5: (ICE, WHITE), 6: (WHITE, AMBER), 7: (WHITE, GREEN), 8: (ICE, WHITE)}

SIGNS = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
EDGES = [(i, i ^ bit) for i in range(8) for bit in (1, 2, 4) if i < i ^ bit]
FRONT = [0, 4, 5, 1, 0]  # corners of the face toward the audience
FACES = [(axis, side, [i for i in range(8) if SIGNS[i][axis] == side]) for axis in range(3) for side in (-1, 1)]

# Each laser looks after the cubes in its own quarter.
OWNER = np.clip(((CENTRES[:, 0] + WIDTH / 2) / WIDTH * 4).astype(int), 0, 3)
OWNER[BOOTH] = 2


def _hash(*n):
    return (math.sin(sum((i + 1) * 78.233 * v for i, v in enumerate(n)) + 1.7) * 43758.5453) % 1


def _turn(q, v):
    u, w = q[:3], q[3]
    return v + 2 * np.cross(u, np.cross(u, v) + w * v)


def frame(laser):
    """The laser's right, up and forward directions."""
    f = stage.LASER_AIM[laser] - LASERS[laser]
    f = f / np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1])
    r /= np.linalg.norm(r)
    return r, np.cross(r, f), f


def scan(laser, points):
    """Points in space as this laser's scan position, -1 to 1 both ways."""
    r, u, f = frame(laser)
    d = np.asarray(points) - LASERS[laser]
    half = math.radians(stage.LASER_FIELD / 2)
    along = d @ f
    return np.column_stack([np.arctan(d @ r / along), np.arctan(d @ u / along)]) / half


# --- Shapes, as lists of (corner points, colour) ------------------------------
def _box(centre, half, q, colour):
    """The edges of a cube that face the projector."""
    corners = centre + np.array([_turn(q, s * (half - INSET)) for s in SIGNS])
    seen = set()
    for axis, side, members in FACES:
        n = _turn(q, np.eye(3)[axis] * side)
        if (PROJECTOR - corners[members].mean(0)) @ n > 0.3:
            seen |= {frozenset(e) for e in EDGES if e[0] in members and e[1] in members}
    # Walk the edges in as few strokes as possible.
    strokes, left = [], [tuple(e) for e in seen]
    while left:
        path = list(left.pop(0))
        grew = True
        while grew:
            grew = False
            for e in left:
                if path[-1] in e:
                    path.append(e[0] if e[1] == path[-1] else e[1])
                    left.remove(e)
                    grew = True
                    break
        strokes.append((corners[path], colour))
    return strokes


def _front(i, colour, part=1.0, inset=INSET):
    """The front of a real cube, drawn as far as `part` of the way round."""
    c = CENTRES[i] + SIGNS[FRONT] * (HALVES[i] - [inset, 0, inset])
    if part >= 1:
        return [(c, colour)]
    at = part * 4
    n = int(at)
    return [(np.vstack([c[: n + 1], c[n] + (c[n + 1] - c[n]) * (at - n)]), colour)]


def _dim(colour, k):
    return tuple(v * max(0.0, min(1.0, k)) for v in colour)


def fly(laser, scene, t, a, b):
    """Follow loose cubes through the air, then flash each one as it locks."""
    p, q, solid = motion.pose(scene, t)
    away = np.linalg.norm(p - CENTRES, axis=1)
    loose = [i for i in np.argsort(p[:, 1]) if solid[i] > 0.5 and away[i] > 0.05 and i % 3 == 0]
    slot = np.clip(((p[:, 0] + WIDTH / 2) / WIDTH * 4).astype(int), 0, 3)
    out = []
    for i in [i for i in loose if slot[i] == laser][:7]:
        out += _box(p[i], HALVES[i], q[i], a)
    if laser == OWNER[BOOTH] and solid[BOOTH] > 0.3:
        out += _front(BOOTH, _dim(b, solid[BOOTH]))
    # Cubes that landed within the last moment.
    before = motion.pose(scene, max(0.0, t - 0.35))[0]
    fresh = (away < 0.05) & (np.linalg.norm(before - CENTRES, axis=1) > 0.05) & (solid > 0.5)
    for i in np.flatnonzero(fresh & (OWNER == laser))[:14]:
        out += _front(i, b)
    if not loose:
        out += contour(laser, scene, t, _dim(a, 0.8), b)
    return out


def turn(laser, scene, t, a, b):
    """On every other beat a few cubes swing right round and drop back in."""
    step, x = divmod(t / (2 * BEAT), 1)
    mine = np.flatnonzero((OWNER == laser) & (np.arange(motion.N) != BOOTH))
    chosen = sorted(mine, key=lambda i: _hash(i, step))[:7]
    out = []
    for k, i in enumerate(chosen):
        s = float(motion.smooth(x, 0.04 * k, 0.55 + 0.04 * k))
        axis = np.eye(3)[2 if _hash(i, step, 3) > 0.5 else 0]
        q = motion.quaternion(axis[None], np.array([math.pi / 2 * s]))[0]
        lift = math.sin(math.pi * s)
        out += _box(CENTRES[i] + [0, -0.45 * lift, 0], HALVES[i], q, a if s in (0.0, 1.0) else b)
    if laser == OWNER[BOOTH]:
        out += _front(BOOTH, a)
    return out


def _outline():
    """Edges where the set drops away behind a cube, joined into long strokes."""
    front = np.full((stage.ROWS, stage.COLS), 9.0)
    for i, c in enumerate(CUBES):
        front[c.row:c.row + c.size, c.col:c.col + c.size] = c.lo[1]
    out = {n: [] for n in range(4)}
    for i, c in enumerate(CUBES):
        r0, c0, s = c.row, c.col, c.size
        at = lambda r, k: front[r, k] if 0 <= r < stage.ROWS and 0 <= k < stage.COLS else 9.0  # noqa: E731
        corner = CENTRES[i] + SIGNS[FRONT] * (HALVES[i] - [INSET, 0, INSET])
        sides = [at(r0 + s, c0), at(r0, c0 + s), at(r0 - 1, c0), at(r0, c0 - 1)]  # bottom, right, top, left
        for k, behind in enumerate(sides):
            if behind - c.lo[1] > 0.3 and not (k == 0 and r0 + s >= stage.ROWS):
                out[OWNER[i]].append([corner[k], corner[k + 1]])
    for n, parts in out.items():
        joined = []
        while parts:
            path, grew = parts.pop(0), True
            while grew:
                grew = False
                for e in parts:
                    for u, v in (e, e[::-1]):
                        if np.linalg.norm(path[-1] - u) < 0.05:
                            path = path + [v]
                            parts = [p for p in parts if p is not e]
                            grew = True
                            break
                    if grew:
                        break
            joined.append(np.array(path))
        out[n] = joined
    return out


_CONTOUR = _outline()


def contour(laser, scene, t, a, b):
    """The skyline of the set, with a wave of light running through it."""
    out = []
    for path in _CONTOUR[laser]:
        wave = 0.5 + 0.5 * math.cos(path[:, 0].mean() * 1.4 + path[:, 2].mean() - t * 2 * math.pi / BAR)
        out.append((path, tuple(u * (0.25 + 0.75 * wave) + v * 0.35 * (1 - wave) for u, v in zip(a, b))))
    return out


def slice_(laser, scene, t, a, b):
    """Sheets of light that cut the set and wrap over every cube they cross."""
    p = t / motion.length(scene)
    lo, hi = -WIDTH / 2 + laser * WIDTH / 4, -WIDTH / 2 + (laser + 1) * WIDTH / 4
    level = 0.5 - 0.48 * math.cos(2 * math.pi * p * 2)  # the same line as in the Circuit picture
    out = [("level", lo, hi, level * HEIGHT, a)]
    if scene != 7:
        out.append(("level", lo, hi, (1 - level) * HEIGHT, b))
    across = lo + (hi - lo) * (0.5 - 0.5 * math.cos(math.pi * t / BAR + laser * 0.8))
    out.append(("upright", 0.0, HEIGHT, across, b))
    return out


def trace(laser, scene, t, a, b):
    """Cubes draw themselves, one stroke at a time, like a plotter."""
    step, x = divmod(t / BAR, 1)
    mine = [i for i in np.flatnonzero(OWNER == laser)]
    chosen = sorted(mine, key=lambda i: _hash(i, step, 5))[:12]
    chosen.sort(key=lambda i: CENTRES[i][2] + 0.3 * CENTRES[i][0])
    out = []
    for k, i in enumerate(chosen):
        part = float(np.clip((x - 0.045 * k) / 0.16, 0, 1))
        if part > 0.02 and x < 0.97:
            out += _front(i, a if part < 1 else b, part)
    return out


def blink(laser, scene, t, a, b):
    """New cubes light up on each beat; the big one breathes."""
    step, x = divmod(t / BEAT, 1)
    mine = [i for i in np.flatnonzero(OWNER == laser) if i != BOOTH]
    out = []
    for back, level in ((0, 1.0), (1, 0.35 * (1 - x))):
        for i in sorted(mine, key=lambda i: _hash(i, step - back, 9))[:6]:
            out += _front(i, _dim(a if back == 0 else b, level))
    if laser == OWNER[BOOTH]:
        out += _front(BOOTH, _dim(b, 0.6 + 0.4 * math.sin(2 * math.pi * t / BAR)))
    return out


def web(laser, scene, t, a, b):
    """Threads from cube to cube that grow, hold and let go."""
    step, x = divmod(t / BAR, 1)
    mine = [i for i in np.flatnonzero(OWNER == laser) if i != BOOTH]
    order = sorted(mine, key=lambda i: _hash(i, step, 11))[:10]
    path = [order.pop(0)]
    while order:
        order.sort(key=lambda i: np.linalg.norm(CENTRES[i] - CENTRES[path[-1]]))
        path.append(order.pop(0))
    pts = CENTRES[path] + [0, -CELL / 2, 0]
    grown = min(1.0, x / 0.6) * (len(pts) - 1)
    n = min(int(grown), len(pts) - 2)
    line = np.vstack([pts[: n + 1], pts[n] + (pts[n + 1] - pts[n]) * (grown - n)])
    k = 1 - float(motion.smooth(x, 0.85, 1.0))
    out = [(line, _dim(a, k))]
    for i in path[: n + 1]:
        out += _front(i, _dim(b, k * 0.8), inset=CELL * 0.36)
    return out


SHAPES = {"Fly": fly, "Turn": turn, "Contour": contour, "Slice": slice_, "Trace": trace, "Blink": blink, "Web": web}


def _drape(points):
    """Throw points from the projector onto the set. Misses come back as nan."""
    ray = points - PROJECTOR
    ray /= np.linalg.norm(ray, axis=1)[:, None]
    far, _ = stage.first_hit(PROJECTOR, ray)
    return np.where(np.isfinite(far)[:, None], PROJECTOR + ray * np.where(np.isfinite(far), far, 0)[:, None], np.nan)


def _level(kind, lo, hi, at, step):
    """The front of the set along one height or one column, seen from ahead."""
    s = np.arange(lo, hi, step)
    fixed = np.full_like(s, at)
    x, z = (s, fixed) if kind == "level" else (fixed, s)
    start = np.column_stack([x, np.full_like(s, -30.0), z])
    far, _ = stage.first_hit_each(start, np.array([0.0, 1.0, 0.0]))
    return np.where(np.isfinite(far)[:, None], start + np.where(np.isfinite(far), far, 0)[:, None] * [0, 1, 0], np.nan)


def paths(laser, scene, t, look=0, budget=BUDGET):
    """[(points on the set, rgb 0..1)] that this laser draws at time t."""
    name = LOOKS[look] if 0 < look < len(LOOKS) else AUTO.get(scene, "Contour")
    a, b = COLOURS.get(scene, (WHITE, CYAN))
    shapes = [s for s in SHAPES[name](laser, scene, t, a, b) if max(s[-1]) > 0.02]
    drawn = [s for s in shapes if len(s) == 2]
    total = sum(np.linalg.norm(np.diff(p, axis=0), axis=1).sum() for p, _ in drawn) + 8 * (len(shapes) - len(drawn))
    if not shapes or total <= 0:
        return []
    # Leave room for the dark jumps between strokes.
    step = max(0.012, total / max(80, budget - 12 * len(shapes)))
    pieces, colours = [], []
    for s in shapes:
        if len(s) == 2:
            p = s[0]
            dense = [p[:1]]
            for u, v in zip(p, p[1:]):
                n = max(1, math.ceil(np.linalg.norm(v - u) / step))
                dense.append(u + (v - u) * (np.arange(1, n + 1) / n)[:, None])
            pieces.append(np.vstack(dense))
        else:
            pieces.append(_level(*s[:4], step))
        colours.append(s[-1])
    sizes = [len(p) for p in pieces]
    every = np.vstack(pieces)
    flat = np.repeat([len(s) == 2 for s in shapes], sizes)
    if flat.any():
        every[flat] = _drape(every[flat])
    good = ~np.isnan(every[:, 0])
    good[good] = stage.visible(LASERS[laser], every[good])
    out, start = [], 0
    for size, colour in zip(sizes, colours):
        p, ok = every[start:start + size], good[start:start + size]
        start += size
        cuts = np.flatnonzero(~ok | np.r_[False, np.linalg.norm(np.diff(p, axis=0), axis=1) > 0.75])
        at = 0
        for c in [*cuts, len(p)]:
            piece = p[at:c][ok[at:c]]
            if len(piece) > 1:
                out.append((piece, colour))
            at = c
    return out


if __name__ == "__main__":
    import time
    for s in range(1, 9):
        a = time.perf_counter()
        counts = [[sum(len(p) for p, _ in paths(k, s, t)) for k in range(4)] for t in np.arange(0.5, motion.LENGTH[s - 1], 1.7)]
        ms = (time.perf_counter() - a) / len(counts) * 1000
        print(s, AUTO[s], "points", np.min(counts), int(np.mean(counts)), np.max(counts), f"{ms:.0f} ms for all four")
