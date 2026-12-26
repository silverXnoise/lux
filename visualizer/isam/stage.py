"""The ISAM-style cube set, its projector and its lasers.

Metres. X runs left to right as the audience sees it, Y runs upstage (the
audience is at negative Y), Z is up. The outline of the set was traced from
front-on video of the show; how far each cube stands out is a guess.
"""

import json
import random
from dataclasses import dataclass
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DIST = HERE / "dist"

CELL = 0.4064  # 16 inch cubes
BACK = 0.45
SILHOUETTE = [  # '#' = cube, 'B' = the performer's big cube, '.' = open
    "..###..........#...",
    ".######...####.#...",
    "######...###.####..",
    "#######.####.#####.",
    "##....#.####.#####.",
    "##...##.###########",
    "########BBBB#######",
    "########BBBB#######",
    "########BBBB#######",
    "########BBBB#######",
    "###################",
]
ROWS, COLS = len(SILHOUETTE), len(SILHOUETTE[0])
WIDTH, HEIGHT = COLS * CELL, ROWS * CELL

# One projector at the front of house. Its picture is 16:9 and a little wider
# than the set, measured on a plane just in front of it.
PROJECTOR = np.array([0.0, -14.0, 2.6])
IMAGE_Y = -1.2
IMAGE_W, IMAGE_Z = 8.9, HEIGHT / 2
IMAGE_H = IMAGE_W * 9 / 16

# Two more light the flanks of the cubes, which the front one can't reach.
SIDE_PROJECTORS = {"left": np.array([-7.5, -12.0, 2.6]), "right": np.array([7.5, -12.0, 2.6])}

# Four galvo lasers in a row over the audience. Each takes a slice of the set,
# because one can't trace every cube fast enough to look steady.
LASERS = np.array([[-4.2, -11.0, 5.2], [-1.4, -11.0, 5.2], [1.4, -11.0, 5.2], [4.2, -11.0, 5.2]])
LASER_AIM = np.array([[x, -0.8, HEIGHT / 2] for x in (-2.9, -1.0, 1.0, 2.9)])
LASER_FIELD = 50.0  # full scan angle, degrees


@dataclass(frozen=True)
class Cube:
    centre: tuple  # of the front cube; the body runs back from it
    half: tuple
    size: int  # cells across
    col: int
    row: int

    @property
    def lo(self):
        return tuple(c - h for c, h in zip(self.centre, self.half))

    @property
    def hi(self):
        x, y, z = (c + h for c, h in zip(self.centre, self.half))
        return x, max(y, BACK), z


def cubes():
    """Every cube, front first. Neighbours stand out by different amounts."""
    rng = random.Random(2011)
    out, reach = [], {}
    for col in range(COLS):
        row = 0
        while row < ROWS:
            run = rng.choice((1, 1, 2, 2, 3, 4))
            step = rng.choice((0, 1, 1, 2, 3))
            for r in range(row, min(ROWS, row + run)):
                reach[r, col] = step + (r * 3) // ROWS + (2 if r >= ROWS - 2 else 0)
            row += run
    for row in range(ROWS):
        for col in range(COLS):
            kind = SILHOUETTE[row][col]
            if kind == ".":
                continue
            size = 1
            if kind == "B":
                if SILHOUETTE[row - 1][col] == "B" or SILHOUETTE[row][col - 1] == "B":
                    continue
                size = 4
            h = size * CELL / 2
            front = -(0.25 + CELL / 2 * reach[row, col]) if size == 1 else -1.35
            x, z = (col - COLS / 2) * CELL + h, (ROWS - row) * CELL - h
            out.append(Cube((x, front + h, z), (h, h, h), size, col, row))
    return out


CUBES = cubes()
CENTRES = np.array([c.centre for c in CUBES])
HALVES = np.array([c.half for c in CUBES])
LO = np.array([c.lo for c in CUBES])
HI = np.array([c.hi for c in CUBES])
BOOTH = next(i for i, c in enumerate(CUBES) if c.size > 1)


def first_hit(origin, directions, lo=LO, hi=HI):
    """Distance along each ray to the first cube, and which. inf when it misses."""
    d = np.where(np.abs(directions) < 1e-9, 1e-9, directions)[:, None, :]
    a, b = (lo - origin) / d, (hi - origin) / d
    near, far = np.minimum(a, b).max(2), np.maximum(a, b).min(2)
    near[(near > far) | (far < 0)] = np.inf
    which = near.argmin(1)
    return near[np.arange(len(near)), which], which


def first_hit_each(origins, direction, lo=LO, hi=HI):
    """The same for parallel rays that start in different places."""
    d = np.where(np.abs(direction) < 1e-9, 1e-9, direction)
    a, b = (lo - origins[:, None, :]) / d, (hi - origins[:, None, :]) / d
    near, far = np.minimum(a, b).max(2), np.maximum(a, b).min(2)
    near[(near > far) | (far < 0)] = np.inf
    which = near.argmin(1)
    return near[np.arange(len(near)), which], which


def visible(origin, points, slack=0.02):
    """Which points can be reached from `origin` without a cube in the way."""
    ray = points - origin
    length = np.linalg.norm(ray, axis=1)
    hit, _ = first_hit(origin, ray / length[:, None])
    return hit > length - slack


def export(path=DIST / "stage.json"):
    """What the content renderer needs."""
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({
        "cell": CELL, "back": BACK, "height": HEIGHT, "booth": BOOTH,
        "projector": PROJECTOR.tolist(), "imageY": IMAGE_Y, "imageW": IMAGE_W, "imageH": IMAGE_H, "imageZ": IMAGE_Z,
        "centres": CENTRES.tolist(), "halves": HALVES.tolist(),
    }))


if __name__ == "__main__":
    export()
    print(f"{len(CUBES)} cubes, {WIDTH:.2f} x {HEIGHT:.2f} m")
