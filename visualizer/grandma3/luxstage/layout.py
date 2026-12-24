"""The stage itself: cube set, surfaces, fixture positions and DMX patch.

Stage coordinates: metres, origin at the centre of the set's base on the deck.
X is stage right-to-left as the audience sees it (left is negative), Y runs
upstage (the audience is at negative Y) and Z is up.
"""

import math
import random
from dataclasses import dataclass, field

import numpy as np

# --- Cube set -------------------------------------------------------------
# About 25 x 14 x 8 ft, on a 16 inch grid, after the published dimensions of
# the ISAM touring set. The silhouette is an approximation, not a survey.
CELL = 0.4064
SET_BACK = 0.45
GAP = 0.004  # each cube stops this far short of its grid lines
SILHOUETTE = [  # '#' = cube, 'B' = performer's booth, '.' = open; top row first
    "..###.........#....",
    ".#######.####.##...",
    ".#######.#..#####..",
    ".#...###.#..######.",
    ".#...#######.#####.",
    "###..###BBBB######.",
    "########BBBB#######",
    "########BBBB#######",
    "########BBBB#######",
    "###################",
]
COLS, ROWS = len(SILHOUETTE[0]), len(SILHOUETTE)

# Centre of the 4 x 4 cell booth opening
BOOTH_X = (10 - COLS / 2) * CELL
BOOTH_Z = 3 * CELL

# --- Projector: one lens front of house, one 16:9 image across the whole set
PROJECTOR = np.array([0.0, -14.0, 2.2])
IMAGE_PLANE_Y = -1.2
IMAGE_W, IMAGE_H = 8.8, 8.8 * 9 / 16
IMAGE_CENTRE_Z = 2.2

# --- Upstage LED wall (video surface), 24 x 13 half-metre panels
WALL_W, WALL_H, WALL_Y, WALL_Z0 = 12.0, 6.5, 2.6, 0.3


@dataclass
class Block:
    lo: tuple
    hi: tuple
    col: int
    row: int
    size: int


def cell_x(col):
    return (col - COLS / 2) * CELL


def cell_z(row):
    """Bottom edge of a row (row 0 is the top)."""
    return (ROWS - 1 - row) * CELL


def blocks():
    """Merge the silhouette into 16, 32 and 48 inch cubes at varied depths."""
    rng = random.Random(1912)
    free = {(r, c) for r in range(ROWS) for c in range(COLS) if SILHOUETTE[r][c] == "#"}
    out = []
    for size, chance in ((3, 0.35), (2, 0.5), (1, 1.0)):
        for r in range(ROWS):
            for c in range(COLS):
                cells = {(r + i, c + j) for i in range(size) for j in range(size)}
                if cells <= free and rng.random() < chance:
                    free -= cells
                    # Lower and outer cubes step toward the audience.
                    reach = 0.35 + 0.95 * (r / ROWS) + 0.45 * abs(c + size / 2 - COLS / 2) / COLS * 2
                    front = -(reach + rng.choice((0, 0.2, 0.4)) - 0.15 * (size == 1))
                    x, z = cell_x(c), cell_z(r + size - 1)
                    out.append(
                        Block(
                            (x + GAP, front, z + GAP),
                            (x + size * CELL - GAP, SET_BACK, z + size * CELL - GAP),
                            c,
                            r,
                            size,
                        )
                    )
    return out


def cube_side(cells):
    """Width and height of a cube that covers this many grid cells."""
    return cells * CELL - 2 * GAP


def project(p):
    """Stage point -> (u, v) in the projector image, v measured from the top."""
    d = (IMAGE_PLANE_Y - PROJECTOR[1]) / (p[1] - PROJECTOR[1])
    x = PROJECTOR[0] + (p[0] - PROJECTOR[0]) * d
    z = PROJECTOR[2] + (p[2] - PROJECTOR[2]) * d
    return 0.5 + x / IMAGE_W, 0.5 - (z - IMAGE_CENTRE_Z) / IMAGE_H


def faces_lens(corners, lens=PROJECTOR):
    c = [np.asarray(p, float) for p in corners]
    n = np.cross(c[1] - c[0], c[3] - c[0])
    return float(np.dot(n, np.asarray(lens) - c[0])) > 0


# --- Fixtures ---------------------------------------------------------------
def rotation(pitch, yaw=0.0):
    """Rz(yaw) * Rx(pitch), degrees. Fixtures emit along local -Z.

    pitch 0 hangs (beam down), 90 points upstage, 180 stands on the floor;
    yaw 180 turns an upstage-facing fixture toward the audience.
    """
    a, b = math.radians(pitch), math.radians(yaw)
    rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    rz = np.array([[math.cos(b), -math.sin(b), 0], [math.sin(b), math.cos(b), 0], [0, 0, 1]])
    return rz @ rx


@dataclass
class Fixture:
    fid: int
    name: str
    type: str
    mode: str
    layer: str
    pos: tuple
    pitch: float = 0.0
    yaw: float = 0.0
    address: int = 0  # absolute, 1-based; filled in by patch()
    extra: dict = field(default_factory=dict)

    @property
    def matrix(self):
        return rotation(self.pitch, self.yaw)


OUTLINE_LASER_FID = 401
OUTLINE_LASER_POS = (0.0, -14.0, 2.75)
PANEL_COLS, PANEL_ROWS = 2, 4
EDGE_MODES = {1: "16 inch", 2: "32 inch", 3: "48 inch"}
EDGE_INSET = 0.06  # the edge fixture's body hides this far inside its cube


def fixtures():
    f = []
    for i in range(8):
        f.append(Fixture(101 + i, f"Spot Up {i + 1}", "spot", "Standard", "Spots", (-5.25 + 1.5 * i, 1.4, 6.9)))
    for i, (x, y) in enumerate(((-7.4, 0.0), (-4.5, -2.4), (4.5, -2.4), (7.4, 0.0))):
        f.append(Fixture(109 + i, f"Spot Floor {i + 1}", "spot", "Standard", "Spots", (x, y, 0.0), 180))
    for i in range(8):
        f.append(Fixture(201 + i, f"Wash Front {i + 1}", "wash", "Standard", "Washes", (-5.25 + 1.5 * i, -4.0, 6.9)))
    f.append(Fixture(301, "Strobe Booth", "strobe", "Standard", "Strobes", (BOOTH_X, 0.2, 0.6), 90, 180))
    for i, x in enumerate((-3.0, 0.0, 3.0)):
        f.append(Fixture(302 + i, f"Strobe Down {i + 1}", "strobe", "Standard", "Strobes", (x, -3.6, 0.15), 105))
    f.append(Fixture(401, "Laser FOH Outline", "laser", "Standard", "Lasers", OUTLINE_LASER_POS, 90))
    f.append(Fixture(402, "Laser FOH Shapes", "laser", "Standard", "Lasers", (0.0, -14.0, 3.15), 90))
    # Aimed up: a level or falling fan is edge-on to someone in front of the stage.
    for i, x in enumerate((-4.5, -1.5, 1.5, 4.5)):
        f.append(Fixture(403 + i, f"Laser Air {i + 1}", "fan", "8 rays", "Lasers", (x, 1.4, 6.3), 110, 180))
    for i, x in enumerate((-7.6, 7.6)):
        f.append(Fixture(407 + i, f"Laser Side {i + 1}", "fan", "8 rays", "Lasers", (x, -1.4, 0.35), 125, 180))
    fid = 501
    for side in (-1, 1):
        yaw = 180 - side * 20
        across = rotation(90, yaw)[:, 0]  # local +X is the audience's left
        for r in range(PANEL_ROWS):
            for c in range(PANEL_COLS):
                offset = 0.5 - c
                x, y = side * 5.6 + across[0] * offset, -0.6 + across[1] * offset
                z = 0.5 + (PANEL_ROWS - 1 - r) + 0.5
                side_name = "L" if side < 0 else "R"
                f.append(
                    Fixture(
                        fid,
                        f"LED {side_name} {r + 1}-{c + 1}",
                        "panel",
                        "8x8 RGB",
                        "LED panels",
                        (x, y, z),
                        90,
                        yaw,
                        extra={"side": side_name, "row": r, "col": c},
                    )
                )
                fid += 1
    for i, x in enumerate((-0.45, 0.45)):
        f.append(Fixture(601 + i, f"Projector {i + 1}", "projector", "Standard", "Projectors", (x, -14.0, 2.2), 90))
    f.append(Fixture(701, "Booth Backlight", "panel", "Whole panel", "LED panels", (BOOTH_X, 0.4, BOOTH_Z), 90, 180))
    # Numbered left to right, then upwards, so fades run across the set.
    for i, b in enumerate(sorted(blocks(), key=lambda b: (b.lo[0] + b.hi[0], b.lo[2]))):
        x, z = (b.lo[0] + b.hi[0]) / 2, (b.lo[2] + b.hi[2]) / 2
        f.append(
            Fixture(
                801 + i, f"Cube Edge {i + 1}", "edge", EDGE_MODES[b.size], "Cube edges",
                (x, b.lo[1] + EDGE_INSET, z), 90, 180,
            )
        )
    return f


def patch(fx, footprints):
    """Address fixtures without crossing a universe boundary.

    Everything but the LED pixels and cube edges comes first. Each of those
    starts on a fresh universe, so it can be streamed on its own.
    """
    universe, channel = 1, 1
    pixels = [f for f in fx if f.mode == "8x8 RGB"]
    edges = [f for f in fx if f.type == "edge"]
    others = [f for f in fx if f not in pixels and f not in edges]
    for group in (others, pixels, edges):
        for f in group:
            size = footprints[f.type, f.mode]
            if channel + size - 1 > 512:
                universe, channel = universe + 1, 1
            f.address = (universe - 1) * 512 + channel
            channel += size
        universe, channel = universe + 1, 1
    return fx
