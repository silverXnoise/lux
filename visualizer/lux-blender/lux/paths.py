"""Turns curves and mesh edges into laser light."""

import numpy as np

import build
import lasers
from stage import WIDTH

SLICE = np.array([-WIDTH / 2 + WIDTH / 4 * k for k in range(5)])
SLICE[0], SLICE[4] = -99, 99


class _Drawn:
    """Stands in for a laser look, so a path is laid on the set the same way."""

    def __init__(self):
        self.strokes = []

    def draw(self, laser, now, a, b):
        return self.strokes


_drawn = _Drawn()


def chains(points, edges):
    """Edges joined into lines, each as long as it can be."""
    near = {}
    for a, b in edges:
        near.setdefault(int(a), []).append(int(b))
        near.setdefault(int(b), []).append(int(a))
    left = {frozenset((int(a), int(b))) for a, b in edges if a != b}
    out = []

    def walk(start):
        line = [start]
        while True:
            after = next((n for n in near[line[-1]] if frozenset((line[-1], n)) in left), None)
            if after is None:
                return line
            left.discard(frozenset((line[-1], after)))
            line.append(after)

    for start in sorted(near, key=lambda n: len(near[n]) % 2 == 0):  # loose ends first
        while any(frozenset((start, n)) in left for n in near[start]):
            out.append(np.asarray(points)[walk(start)])
    return out


def lines(obj, depsgraph):
    """The object's lines in the scene, with its modifiers and animation."""
    ev = obj.evaluated_get(depsgraph)
    mesh = ev.to_mesh()
    if mesh is None:
        return []
    try:
        p, e = np.empty(len(mesh.vertices) * 3, np.float32), np.empty(len(mesh.edges) * 2, np.int32)
        mesh.vertices.foreach_get("co", p)
        mesh.edges.foreach_get("vertices", e)
    finally:
        ev.to_mesh_clear()
    p, m = p.reshape(-1, 3), np.array(ev.matrix_world)
    return chains(p @ m[:3, :3].T + m[:3, 3], e.reshape(-1, 2)) if len(e) else []


def part(line, a, b):
    """The stretch of a line from `a` to `b`, both in metres along it."""
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    a, b = max(0.0, a), min(d[-1], b)
    if b - a < 1e-4:
        return None
    at = np.concatenate([[a], d[(d > a) & (d < b)], [b]])
    return np.column_stack([np.interp(at, d, line[:, k]) for k in range(3)])


def shown(p, now, total):
    """([(from, to) in metres], level): what is lit right now."""
    a, b, level = p.start * total, p.end * total, 1.0
    if a > b:
        a, b = b, a
    x = max(0.0, now.bar) / max(p.bars, 1e-3)
    if p.motion == "draw":
        return [(a, a + (b - a) * min(1.0, x))], level
    if p.motion == "chase":
        at, size = a + (b - a) * (x % 1), (b - a) * p.length
        over = at + size - b
        return ([(at, b), (a, a + over)] if over > 0 else [(at, at + size)]), level
    if p.motion == "hits":
        level = float(np.exp(-now.hit_ago * 6))
    elif p.motion == "notes":
        level = float(np.exp(-now.note_ago * 4))
    return [(a, b)], level


def cut(line, lo, hi):
    """The pieces of a line between two heights of x."""
    fine = [line[:1]]
    for u, v in zip(line, line[1:]):
        n = max(1, int(np.ceil(np.linalg.norm(v - u) / 0.04)))
        fine.append(u + (v - u) * (np.arange(1, n + 1) / n)[:, None])
    fine = np.vstack(fine)
    inside = (fine[:, 0] >= lo) & (fine[:, 0] < hi)
    ends = np.flatnonzero(np.diff(np.r_[False, inside, False].astype(int)))
    return [fine[a:min(b + 1, len(fine))] for a, b in ends.reshape(-1, 2) if min(b + 1, len(fine)) - a > 1]


def light(obj, depsgraph, now, level, share=1):
    """[[(points, rgb)] for each laser] for one path."""
    p, out = obj.lux_path, [[] for _ in lasers.LASERS]
    every = lines(obj, depsgraph)
    if not every:
        return out
    sizes = [np.linalg.norm(np.diff(x, axis=0), axis=1).sum() for x in every]
    windows, k = shown(p, now, sum(sizes))
    level *= k * p.level
    if level < 0.02:
        return out
    pieces, start = [], 0.0
    for line, size in zip(every, sizes):
        pieces += [x for a, b in windows if (x := part(line, a - start, b - start)) is not None]
        start += size
    rgb = tuple(float(v) * level for v in p.colour)
    for n in range(len(out)):
        if p.laser == "auto":
            mine = [q for x in pieces for q in cut(x, SLICE[n], SLICE[n + 1])]
        else:
            mine = pieces if int(p.laser) == n + 1 else []
        if not mine:
            continue
        if p.air:
            r, u, f = lasers.frame(n)
            for x in mine:
                ahead = (x - lasers.LASERS[n]) @ f > 0.1
                if ahead.all() and np.abs(lasers.scan(n, x)).max() <= 1:
                    out[n].append((x, rgb))
            continue
        _drawn.strokes = [(x, rgb) for x in mine]
        build._current.update(look=_drawn, now=now)
        out[n] = lasers.paths(n, 0, now.t, build.TEMPLATE, max(120, lasers.BUDGET // max(1, share)))
    return out
