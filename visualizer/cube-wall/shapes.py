"""Simple solid shapes for the DJ and the equipment, as triangles with smooth or hard edges."""

import numpy as np


def _around(way):
    """Two directions at right angles to `way`."""
    way = np.asarray(way, float) / np.linalg.norm(way)
    side = np.cross(way, (0, 1, 0) if abs(way[1]) < 0.9 else (1, 0, 0))
    side /= np.linalg.norm(side)
    return side, np.cross(way, side)


class Solid:
    """Triangles by colour name: {colour: [points, normals, faces]}."""

    def __init__(self):
        self.parts = {}

    def add(self, points, normals, faces, colour):
        p, n, f = self.parts.setdefault(colour, [[], [], []])
        f += [tuple(i + len(p) for i in face) for face in faces]
        p += [tuple(map(float, x)) for x in points]
        n += [tuple(map(float, x)) for x in normals]

    def box(self, lo, hi, colour):
        c = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
        for ids, way in (((0, 4, 5, 1), (0, -1, 0)), ((4, 6, 7, 5), (1, 0, 0)), ((6, 2, 3, 7), (0, 1, 0)),
                         ((2, 0, 1, 3), (-1, 0, 0)), ((1, 5, 7, 3), (0, 0, 1)), ((0, 2, 6, 4), (0, 0, -1))):
            self.add([c[i] for i in ids], [way] * 4, [(0, 1, 2), (0, 2, 3)], colour)

    def _rings(self, rings, colour, sides):
        """Skin over rings of (middle, across, up, normal's slope along, way)."""
        a = np.arange(sides) * 2 * np.pi / sides
        points, normals, faces = [], [], []
        for middle, across, up, slope, way in rings:
            r = np.cos(a)[:, None] * across + np.sin(a)[:, None] * up
            n = np.cos(a)[:, None] * across / max(across @ across, 1e-9) + np.sin(a)[:, None] * up / max(up @ up, 1e-9)
            n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None] + slope * np.asarray(way)
            points += list(middle + r)
            normals += list(n / np.linalg.norm(n, axis=1)[:, None])
        for k in range(len(rings) - 1):
            for i in range(sides):
                j = (i + 1) % sides
                p, q, r, s = k * sides + i, k * sides + j, (k + 1) * sides + j, (k + 1) * sides + i
                faces += [(p, q, r), (p, r, s)]
        self.add(points, normals, faces, colour)

    def tube(self, a, b, ra, rb, colour, sides=12):
        """A round bar with flat ends."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        way = (b - a) / np.linalg.norm(b - a)
        u, v = _around(way)
        self._rings([(a, u * ra, v * ra, 0, way), (b, u * rb, v * rb, 0, way)], colour, sides)
        turn = np.arange(sides) * 2 * np.pi / sides
        for at, r, n, flip in ((a, ra, -way, True), (b, rb, way, False)):
            ring = at + r * (np.cos(turn)[:, None] * u + np.sin(turn)[:, None] * v)
            fan = [(0, i, i + 1) for i in range(1, sides - 1)]
            self.add(ring, [n] * sides, [f[::-1] for f in fan] if flip else fan, colour)

    def limb(self, a, b, ra, rb, colour, sides=14, squash=(1.0, 1.0)):
        """A round bar with round ends. `squash` makes it wider or thinner across and up."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        way = (b - a) / np.linalg.norm(b - a)
        u, v = _around(way)
        u, v = u * squash[0], v * squash[1]
        rings = []
        for at, r, turns in ((a, ra, np.linspace(-90, 0, 5)), (b, rb, np.linspace(0, 90, 5))):
            for t in np.radians(turns):
                k = max(np.cos(t), 0.02) * r
                rings.append((at + way * np.sin(t) * r, u * k, v * k, np.tan(np.clip(t, -1.5, 1.5)), way))
        self._rings(rings, colour, sides)

    def ball(self, middle, size, colour, sides=18):
        """An egg shape. `size` is its half width across x, y and z."""
        rings = []
        for t in np.radians(np.linspace(-90, 90, 11)):
            k = max(np.cos(t), 0.02)
            rings.append((np.asarray(middle, float) + (0, 0, np.sin(t) * size[2]), np.array([size[0] * k, 0, 0]), np.array([0, size[1] * k, 0]),
                          np.tan(np.clip(t, -1.5, 1.5)) * (size[0] + size[1]) / 2 / size[2], np.array([0, 0, 1.0])))
        self._rings(rings, colour, sides)

    def arrays(self, colours):
        """(points, normals, colour of each point, triangles)."""
        points, normals, tint, faces = [], [], [], []
        for name, (p, n, f) in self.parts.items():
            faces += [tuple(i + len(points) for i in x) for x in f]
            points += p
            normals += n
            tint += [colours[name]] * len(p)
        return np.array(points, np.float32), np.array(normals, np.float32), np.array(tint, np.float32), np.array(faces, np.int32)
