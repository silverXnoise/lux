"""Scenery meshes: cube set, LED wall, deck, truss, booth and performer.

Each mesh stays under 1,200 vertices, because grandMA3's Standard body quality
swaps anything larger for a default shape.
"""

import math

import numpy as np

from . import gobos
from . import layout as L
from .mesh import Mesh, box_faces

VERTEX_LIMIT = 1200
CHART_W, CHART_H = 1280, 720
# Lights and lasers multiply with this texture, so a black chart would swallow
# them. Mid grey reflects enough for a laser line to read.
PAINT = 120


def materials():
    projection = gobos.png(gobos.chart(CHART_W, CHART_H, 16, 9, "LUX PROJECTION", (150, 190, 235), PAINT))
    wall = gobos.png(gobos.chart(1248, 676, 24, 13, "LUX LED WALL", (255, 120, 60)))
    return {
        "lux_projection": {"color": (1, 1, 1), "png": projection},
        "lux_ledwall": {"color": (1, 1, 1), "png": wall},
        "set_white": {"color": (0.55, 0.55, 0.55)},
        "black": {"color": (0.02, 0.02, 0.02)},
        "steel": {"color": (0.25, 0.25, 0.27)},
        "figure": {"color": (0.12, 0.11, 0.12)},
    }


# Plain faces point at one corner of the picture, so an appearance laid over the
# whole object leaves them dark instead of repeating the video on them.
CORNER = [(0.01, 0.01)] * 4


def _lerp(a, b, t):
    return tuple(np.asarray(a) + (np.asarray(b) - np.asarray(a)) * t)


def add_projected_box(m, lo, hi):
    """Texture whatever the projector can hit; leave the rest plain.

    Faces running away from the lens are split along their depth, because the
    projector's perspective isn't linear across them.
    """
    for name, c in box_faces(lo, hi).items():
        if name == "back":
            continue
        if not L.faces_lens(c):
            m.quad(c, "set_white", CORNER)
            continue
        steps = 1 if name == "front" else 3
        # Corner order puts depth along edge 0-1 (left/right) or 0-3 (top/bottom).
        along = name in ("left", "right")
        for i in range(steps):
            t0, t1 = i / steps, (i + 1) / steps
            if along:
                q = [_lerp(c[0], c[1], t0), _lerp(c[0], c[1], t1), _lerp(c[3], c[2], t1), _lerp(c[3], c[2], t0)]
            else:
                q = [_lerp(c[0], c[3], t0), _lerp(c[1], c[2], t0), _lerp(c[1], c[2], t1), _lerp(c[0], c[3], t1)]
            m.quad(q, "lux_projection", [L.project(p) for p in q])


def cube_set():
    """The cube wall in four sections that share one projected image."""
    names = ("Set Left Wing", "Set Left", "Set Right", "Set Right Wing")
    meshes = {n: Mesh() for n in names}
    for b in L.blocks():
        section = names[min(3, int((b.col + b.size / 2) / L.COLS * 4))]
        add_projected_box(meshes[section], b.lo, b.hi)
    return meshes


def led_wall():
    m = Mesh()
    x, y, z0, z1 = L.WALL_W / 2, L.WALL_Y, L.WALL_Z0, L.WALL_Z0 + L.WALL_H
    m.quad([(-x, y, z0), (x, y, z0), (x, y, z1), (-x, y, z1)], "lux_ledwall")
    m.box((-x, y + 0.01, z0), (x, y + 0.12, z1), "black", uvs=CORNER)
    m.box((-x, y + 0.02, 0), (x, y + 0.12, z0), "black", uvs=CORNER)
    return m


def deck():
    m = Mesh()
    m.box((-9, -5, -0.9), (9, 4, -0.005), "black")
    return m


def truss(width=12.0, size=0.3, bays=12):
    """Box truss centred on its hanging point, chords at +/- size/2."""
    m, h, t, w = Mesh(), size / 2, 0.02, width / 2
    for y in (-h, h):
        for z in (-h, h):
            m.box((-w, y - t, z - t), (w, y + t, z + t), "steel")
    step = width / bays
    for i in range(bays):
        for y in (-h, h):
            x0, x1 = -w + i * step, -w + (i + 1) * step
            up = 1 if i % 2 else -1
            a, b = np.array([x0, y, -h * up]), np.array([x1, y, h * up])
            side = np.array([a[2] - b[2], 0, b[0] - a[0]])
            side = side / np.linalg.norm(side) * 0.012
            m.quad([a - side, b - side, b + side, a + side], "steel")
    return m


def booth():
    m = Mesh()
    x, front = L.BOOTH_X, -0.35
    m.box((x - 0.6, front, 0.95), (x + 0.6, front + 0.45, 1.0), "black")
    for dx in (-0.55, 0.5):
        m.box((x + dx, front + 0.05, 0.41), (x + dx + 0.05, front + 0.4, 0.95), "steel")
    m.box((x - 0.4, front + 0.1, 1.0), (x + 0.4, front + 0.35, 1.06), "steel")
    return m


def _barrel(m, centre, radius, z0, z1, sides=10, taper=1.0):
    cx, cy = centre
    ring = [(math.cos(2 * math.pi * i / sides), math.sin(2 * math.pi * i / sides)) for i in range(sides)]
    for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
        r1 = radius * taper
        m.quad(
            [(cx + ax * radius, cy + ay * radius, z0), (cx + bx * radius, cy + by * radius, z0),
             (cx + bx * r1, cy + by * r1, z1), (cx + ax * r1, cy + ay * r1, z1)],
            "figure",
        )


def performer():
    """Plain figure for scale, standing in the booth."""
    m, x, y, floor = Mesh(), L.BOOTH_X, 0.12, 0.41
    _barrel(m, (x - 0.09, y), 0.07, floor, floor + 0.7)
    _barrel(m, (x + 0.09, y), 0.07, floor, floor + 0.7)
    _barrel(m, (x, y), 0.15, floor + 0.68, floor + 1.2, taper=1.25)
    _barrel(m, (x, y), 0.19, floor + 1.2, floor + 1.28, taper=0.35)
    _barrel(m, (x, y), 0.08, floor + 1.28, floor + 1.42, taper=1.2)
    _barrel(m, (x, y), 0.096, floor + 1.42, floor + 1.53, taper=0.35)
    return m


def objects():
    """(name, layer, mesh, position in metres) for every scene object."""
    out = [("Deck", "Scenery", deck(), (0, 0, 0))]
    out += [(n, "Cube set", m, (0, 0, 0)) for n, m in cube_set().items()]
    out.append(("LED Wall", "Video surfaces", led_wall(), (0, 0, 0)))
    out.append(("Booth Desk", "Scenery", booth(), (0, 0, 0)))
    out.append(("Performer", "Scenery", performer(), (0, 0, 0)))
    out.append(("Truss Upstage", "Rigging", truss(), (0, 1.4, 7.1)))
    out.append(("Truss Front", "Rigging", truss(), (0, -4.0, 7.1)))
    for name, _, m, _ in out:
        if m.vertex_count > VERTEX_LIMIT:
            raise ValueError(f"{name} has {m.vertex_count} vertices, over {VERTEX_LIMIT}")
    return out
