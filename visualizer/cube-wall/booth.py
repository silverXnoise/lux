"""The hollow big cube: its walls, the see-through front, the DJ's equipment and four small spotlights.

The master set is drawn in units where a small cube is 0.4064 wide. The real one is
18 inches, so one unit is SCALE metres, and the DJ has 2.27 m under the big cube's top.
Because the projectors move back by as much, every picture still fits. Names ending
in _M, and everything about the DJ, are in metres. The rest is in the set's units.
"""

import numpy as np

import master  # noqa: F401  (so that stage is found)
import stage
from shapes import Solid

SCALE = 1.125
BOOTH, LO, HI = stage.BOOTH, stage.LO, stage.HI
_big = stage.CUBES[BOOTH]
BELOW = [i for i, c in enumerate(stage.CUBES) if c.row >= _big.row + _big.size and _big.col <= c.col < _big.col + _big.size]
SKIN = 0.018  # how thick the big cube's walls are
INNER = float(LO[BELOW, 1].max()) + 0.04  # the cubes below it end here, so the DJ has the floor behind

# --- What the audience sees: solid boxes, as (cube, low corner, high corner) ----
(X0, FRONT, Z0), (X1, REAR, Z1) = LO[BOOTH], HI[BOOTH]


def boxes():
    out = [(i, LO[i], HI[i]) for i in range(len(LO)) if i != BOOTH and i not in BELOW]
    out += [(i, LO[i], np.array([HI[i, 0], INNER, HI[i, 2]])) for i in BELOW]
    return out + [(BOOTH, np.array(a), np.array(b)) for a, b in (
        ((X0, FRONT, Z1 - SKIN), (X1, REAR, Z1)), ((X0, FRONT, Z0), (X0 + SKIN, REAR, Z1)),
        ((X1 - SKIN, FRONT, Z0), (X1, REAR, Z1)), ((X0, FRONT, Z0), (X1, INNER, Z0 + SKIN)))]


# The front is one thin white sheet, edge to edge like any cube's face: solid while light
# only falls on it, see-through when the inside is lit. The walls behind it have no front of their own.
GAP = 0.002  # what every cube is short of its cell on each side
GAUZE = np.array([(X0 + GAP, FRONT, Z0 + GAP), (X1 - GAP, FRONT, Z0 + GAP), (X1 - GAP, FRONT, Z1 - GAP), (X0 + GAP, FRONT, Z1 - GAP)])
OPEN = 0.5  # how much of what is behind it shows

# --- Inside, in metres ----------------------------------------------------------
_t = 0.006
LEFT_M, RIGHT_M = (X0 + SKIN) * SCALE, (X1 - SKIN) * SCALE
FRONT_M, INNER_M, REAR_M = FRONT * SCALE, INNER * SCALE, REAR * SCALE
CEILING_M, SILL_M = (Z1 - SKIN) * SCALE - _t, Z0 * SCALE
MIDDLE_M = (LEFT_M + RIGHT_M) / 2
STAND = np.array([MIDDLE_M, -0.40, 0.0])  # where the DJ stands
DESK_Y, DESK_Z = (INNER_M + 0.05, INNER_M + 0.05 + 0.52), 0.96

COLOURS = {
    "black": (0.012, 0.012, 0.013), "desk": (0.030, 0.030, 0.034), "metal": (0.16, 0.16, 0.175), "gear": (0.055, 0.055, 0.062),
    "platter": (0.30, 0.30, 0.32), "knob": (0.55, 0.55, 0.57), "screen": (0.10, 0.16, 0.20), "cone": (0.22, 0.20, 0.18),
}


def lining():
    """Black drapes, so that nothing but the DJ catches the light."""
    s = Solid()
    a, b, y0, y1, top = LEFT_M, RIGHT_M, FRONT_M + 0.01, REAR_M - 0.01, CEILING_M
    s.box((a, y0, SILL_M + 0.03), (a + _t, INNER_M, top), "black")
    s.box((b - _t, y0, SILL_M + 0.03), (b, INNER_M, top), "black")
    s.box((a, INNER_M + 0.004, 0), (a + _t, y1, top), "black")
    s.box((b - _t, INNER_M + 0.004, 0), (b, y1, top), "black")
    s.box((a, y1 - _t, 0), (b, y1, top), "black")
    s.box((a, y0, top), (b, y1, top + _t), "black")
    s.box((a, INNER_M + 0.002, 0), (b, INNER_M + 0.008, SILL_M + 0.03), "black")
    return s


def equipment():
    """A desk with a mixer, two players and a pair of monitor speakers."""
    s, x, (y0, y1), z = Solid(), MIDDLE_M, DESK_Y, DESK_Z
    s.box((x - 0.74, y0, z - 0.04), (x + 0.74, y1, z), "desk")
    s.box((x - 0.72, y0 + 0.01, 0), (x + 0.72, y0 + 0.03, z - 0.04), "desk")
    for side in (-0.70, 0.70):
        s.box((x + side - 0.02, y0 + 0.03, 0), (x + side + 0.02, y1 - 0.03, z - 0.04), "metal")
    s.box((x - 0.16, y0 + 0.10, z), (x + 0.16, y1 - 0.05, z + 0.09), "gear")
    for i in range(4):
        for k in range(4):
            at = (x - 0.105 + 0.07 * i, y0 + 0.20 + 0.055 * k, z + 0.09)
            s.tube(at, np.add(at, (0, 0, 0.018)), 0.011, 0.010, "knob", 8)
        s.box((x - 0.112 + 0.07 * i, y1 - 0.11, z + 0.09), (x - 0.098 + 0.07 * i, y1 - 0.085, z + 0.105), "knob")
    for side in (-0.36, 0.36):
        cx, cy = x + side, (y0 + y1) / 2 + 0.03
        s.box((cx - 0.165, y0 + 0.07, z), (cx + 0.165, y1 - 0.03, z + 0.085), "gear")
        s.tube((cx, cy + 0.03, z + 0.085), (cx, cy + 0.03, z + 0.103), 0.105, 0.100, "platter", 28)
        s.tube((cx, cy + 0.03, z + 0.103), (cx, cy + 0.03, z + 0.106), 0.036, 0.036, "gear", 16)
        s.box((cx - 0.09, y0 + 0.085, z + 0.085), (cx + 0.09, y0 + 0.16, z + 0.105), "screen")
        for k in (-1, 1):
            s.tube((cx - 0.13, y1 - 0.075 + 0.02 * k, z + 0.085), (cx - 0.13, y1 - 0.075 + 0.02 * k, z + 0.094), 0.014, 0.014, "knob", 10)
    for side in (-0.72, 0.72):  # the speakers stand behind, one each side, and face the DJ
        cx, cy = x + side, 0.18
        s.tube((cx, cy, 0), (cx, cy, 0.95), 0.022, 0.022, "metal", 10)
        s.box((cx - 0.13, cy - 0.13, 0), (cx + 0.13, cy + 0.13, 0.015), "metal")
        s.box((cx - 0.115, cy - 0.12, 0.95), (cx + 0.115, cy + 0.12, 1.32), "gear")
        s.tube((cx, cy - 0.12, 1.07), (cx, cy - 0.128, 1.07), 0.085, 0.080, "cone", 20)
        s.tube((cx, cy - 0.12, 1.24), (cx, cy - 0.128, 1.24), 0.036, 0.034, "cone", 14)
    return s


# --- The spotlights ----------------------------------------------------------------
class Spot:
    """A small lamp. `level` is its share of the reveal, `white` how white it stays when a show picks a colour."""

    def __init__(self, name, at, aim, angle, level, white):
        self.name, self.at, self.aim, self.angle, self.level, self.white = name, np.array(at, float), np.array(aim, float), angle, level, white
        self.way = (self.aim - self.at) / np.linalg.norm(self.aim - self.at)


_x, _y, _z = STAND
SPOTS = [
    Spot("DJ key left", (LEFT_M + 0.12, FRONT_M + 0.16, CEILING_M - 0.12), (_x, _y, 1.62), 76, 1.0, 1.0),
    Spot("DJ key right", (RIGHT_M - 0.12, FRONT_M + 0.16, CEILING_M - 0.12), (_x, _y, 1.62), 76, 0.8, 1.0),
    Spot("DJ back left", (LEFT_M + 0.14, REAR_M - 0.18, CEILING_M - 0.10), (_x + 0.05, _y, 1.60), 64, 1.0, 0.0),
    Spot("DJ back right", (RIGHT_M - 0.14, REAR_M - 0.18, CEILING_M - 0.10), (_x - 0.05, _y, 1.60), 64, 1.0, 0.0),
]


def lamps():
    """The bodies of the spotlights, for Blender. Beam draws its own."""
    s = Solid()
    for p in SPOTS:
        s.tube(p.at - p.way * 0.11, p.at - p.way * 0.004, 0.032, 0.038, "gear", 12)
    return s


def levels(flash):
    """(red, green, blue) from 0 to 1 for every spotlight. `flash` is what Show.flash returned."""
    if not flash.level:
        return np.zeros((len(SPOTS), 3))
    colour = np.clip(flash.colour, 0, None)
    colour = colour / max(1e-6, colour.max())
    return np.array([flash.level * p.level * (p.white + (1 - p.white) * colour) for p in SPOTS])


if __name__ == "__main__":
    print(f"One small cube is {stage.CELL * SCALE:.3f} m, the wall {stage.WIDTH * SCALE:.2f} x {stage.HEIGHT * SCALE:.2f} m")
    print(f"Inside the big cube: {RIGHT_M - LEFT_M:.2f} m wide, {REAR_M - INNER_M:.2f} m deep, {CEILING_M:.2f} m from the floor to the top")
