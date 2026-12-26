"""Build the Lux demo for Phosphor: dist/lux-stage.phosphor.

Phosphor is a VJ and mapping app, not a stage visualizer, so this gives it the
jobs it can do on the same stage as grandma3/: the picture projected on the
cube set, the LED wall, the pixels of the LED panels (as sACN), and laser
drawings (to a laser controller). A "Stage preview" output draws the set, the
wall and the panels in 3D. It has no lights, beams or haze.

    python build_show.py
    python build_show.py --laser "etherdream:02:be:a1:00:1b:01"
"""

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "grandma3"))

from luxstage import gobos, layout as L, scenery  # noqa: E402

DIST = HERE / "dist"
VIDEOS = HERE.parent / "grandma3/dist/gma3_library/media/videos"

# Every model shares one bounding box, because Phosphor scales each model to
# fit a unit cube: this keeps them the right size and place beside each other.
# Its centre is level with the projector, so that camera looks straight ahead.
HALF = np.array([10.0, 6.0, 5.0])
CENTRE = np.array([0.0, 0.0, L.PROJECTOR[2]])
SIZE = 2 * HALF.max()

WALL, PROJECTION, PANELS, WHITE = 1, 2, 3, 4                       # layers
P_SET, P_WALL, P_PANELS, P_DECK, P_PEOPLE = 21, 22, 23, 24, 25     # slices of the preview
M_SET, M_WALL = 31, 32                                             # slices of the real outputs
OUT_PREVIEW, OUT_PROJECTOR, OUT_WALL = 11, 12, 13
LOOK_OUTLINE, LOOK_SHAPES, LASER = 41, 42, 51
FIRST_FIXTURE, FIRST_SHAPE = 501, 600
PANEL_UNIVERSE = 2
LASER_LENS, LASER_FIELD = (0.0, -14.0, 3.55), 60.0                 # as "Laser FOH Lux direct" in beam/


def obj(name, groups):
    """Write quads as an .obj. Phosphor's axes: X right, Y up, Z to the audience."""
    lines, count = [], 0

    def add(points, uvs):
        nonlocal count
        for (x, y, z), (u, v) in zip(points, uvs):
            lines.append(f"v {x:.5f} {z:.5f} {-y:.5f}\nvt {u:.5f} {1 - v:.5f}")
        lines.append("f " + " ".join(f"{count + i + 1}/{count + i + 1}" for i in range(len(points))))
        count += len(points)

    for corner in (CENTRE - HALF, CENTRE + HALF):
        add([corner, corner, corner], [(0, 0)] * 3)
    for pos, uvs, idx in groups:
        for i in range(0, len(idx), 3):
            add([pos[j] for j in idx[i:i + 3]], [uvs[j] for j in idx[i:i + 3]])
    path = DIST / f"{name}.obj"
    path.write_text("\n".join(lines) + "\n")
    return path.as_posix()


def groups(mesh, only=None):
    return [(g[0], g[2], g[3]) for name, g in mesh.groups.items() if only is None or name in only]


def panel_quads():
    """The two LED banks. Left bank takes the left half of the picture."""
    out, fixtures = [], [f for f in L.fixtures() if f.mode == "8x8 RGB"]
    for i, f in enumerate(fixtures):
        x, z = f.matrix @ [1, 0, 0], np.array([0, 0, 1.0])
        x = np.array([abs(x[0]), x[1] * np.sign(x[0]), 0])
        c = np.array(f.pos, float)
        corners = [c - x / 2 - z / 2, c + x / 2 - z / 2, c + x / 2 + z / 2, c - x / 2 + z / 2]
        u0, v0, u1, v1 = panel_area(i)
        out.append((corners, [(u0, v1), (u1, v1), (u1, v0), (u0, v0)], [0, 1, 2, 0, 2, 3]))
    return out, fixtures


def panel_area(i):
    """Where panel i sits in the panels' picture: two banks, each 2 across and 4 down."""
    bank, row, col = i // 8, i % 8 // 2, i % 2
    return (bank * 2 + col) / 4, row / 4, (bank * 2 + col + 1) / 4, (row + 1) / 4


def camera(path, fov, yaw=0.0, pitch=0.0, distance=None, centre=(0.5, 0.5), **extra):
    return {"path": path, "yaw": yaw, "pitch": pitch, "distance": distance, "fov": fov, "center": list(centre),
            "uv_mode": "Model", **extra}


def surface(sid, name, layer, model=None, **extra):
    full = [[0, 0], [1, 0], [1, 1], [0, 1]]
    return {"id": sid, "name": name, "enabled": True, "corners": full, "layer": layer, "input": [0, 0, 1, 1],
            "opacity": 1.0, **({"model": model} if model else {}), **extra}


def output(oid, name, width, height, surfaces, place):
    return {"id": oid, "name": name, "enabled": True, "width": width, "height": height, "stage": place,
            "mapping": {"enabled": True, "surfaces": surfaces}}


def lasers(device):
    half = math.radians(LASER_FIELD / 2)
    flat = math.tan(half)
    shapes = []
    for i, path in enumerate(gobos.outline_paths(LASER_LENS, LASER_FIELD)):
        # A galvo turns by an angle, so a flat position becomes its scan angle.
        points = [[math.atan(x * flat) / half, math.atan(y * flat) / half] for x, y in path[:-1]]
        shapes.append({"id": FIRST_SHAPE + i, "kind": "Drawing", "size": 1.0, "color": [0.2, 0.7, 1.0],
                       "points": points, "closed": True})
    more = [{"id": 700, "kind": "Star", "size": 0.35, "color": [1, 0, 0.3], "spin": 0.1},
            {"id": 701, "kind": "Lissajous", "size": 0.55, "color": [0, 1, 0.3], "spin": 0.03},
            {"id": 702, "kind": "Text", "size": 0.4, "y": 0.55, "color": [0, 0.5, 1], "text": "LUX"}]
    return {"master": 1.0,
            "looks": [{"id": LOOK_OUTLINE, "name": "Cube outlines", "shapes": shapes},
                      {"id": LOOK_SHAPES, "name": "Shapes", "shapes": more}],
            "projectors": [{"id": LASER, "name": "Laser FOH", "device": device, "enabled": True, "look": LOOK_OUTLINE,
                            "pps": 30000, "brightness": 0.0}]}


def show(device, dmx_target):
    cubes = scenery.cube_set()
    set_obj = obj("set", [g for m in cubes.values() for g in groups(m)])
    wall_obj = obj("wall", groups(scenery.led_wall(), {"lux_ledwall"}))
    quads, panels = panel_quads()
    panels_obj = obj("panels", quads)
    deck_obj = obj("deck", groups(scenery.deck()))
    people_obj = obj("people", groups(scenery.booth()) + groups(scenery.performer()))

    view = dict(fov=36.0, yaw=0.07, pitch=0.02, distance=1.15, centre=(0.5, 0.56), cull=True)
    lit = dict(shade=0.6, light=[0.1, 0.18])
    preview = [
        surface(P_DECK, "Deck", WHITE, camera(deck_obj, **view, **lit), color={"gains": [0.12, 0.12, 0.13]}),
        surface(P_WALL, "LED wall", WALL, camera(wall_obj, **view), opacity=0.0),
        surface(P_PEOPLE, "Booth", WHITE, camera(people_obj, **view, **lit), color={"gains": [0.15, 0.15, 0.16]}),
        surface(P_SET, "Cube set", PROJECTION, camera(set_obj, **view, edges=2.0, edge_glow=1.2, **lit)),
        surface(P_PANELS, "LED panels", PANELS, camera(panels_obj, **{**view, "cull": False})),
    ]

    # The real projector: same lens place, and a frame that matches the picture grandMA3 projects.
    throw = L.IMAGE_PLANE_Y - L.PROJECTOR[1]
    lens = camera(set_obj, fov=math.degrees(2 * math.atan(L.IMAGE_H / 2 / throw)),
                  distance=(CENTRE[1] - L.PROJECTOR[1]) / SIZE,
                  centre=(0.5, 0.5 + (L.IMAGE_CENTRE_Z - L.PROJECTOR[2]) / L.IMAGE_H), edges=3.0, edge_glow=1.5)

    fixtures = []
    for i, f in enumerate(panels):
        u0, v0, u1, v1 = panel_area(i)
        fixtures.append({"id": FIRST_FIXTURE + i, "name": f.name, "shape": "Grid", "cols": 8, "rows": 8,
                         "points": [[u0, v0], [u1, v0], [u1, v1], [u0, v1]], "zigzag": False, "order": "Rgb",
                         "universe": PANEL_UNIVERSE + i // 2, "channel": 1 + 192 * (i % 2)})

    def movie(name):
        return {"Movie": {"name": name, "path": (VIDEOS / name).as_posix()}}

    return {
        "width": 1920, "height": 1080, "next_id": 1000, "bpm": 110.0,
        "layers": [
            # Only the panels are in the mix: the DMX pixels are read from it.
            {"id": WALL, "name": "LED wall", "source": movie("lux-ledwall-loop.webm"), "in_mix": False},
            {"id": PROJECTION, "name": "Projection", "source": movie("lux-projection-loop.webm"), "in_mix": False},
            {"id": PANELS, "name": "LED panels", "source": {"Generator": "plasma"}, "generator_values": [1.0, 5.0, 0.6]},
            {"id": WHITE, "name": "White", "source": {"Generator": "solid"}, "generator_values": [1.0, 1.0, 1.0], "in_mix": False},
        ],
        "outputs": [
            output(OUT_PREVIEW, "Stage preview", 1920, 1080, preview, {"x": 0, "y": 0, "w": 6}),
            output(OUT_PROJECTOR, "Projector", 1920, 1080, [surface(M_SET, "Cube set, mapped", PROJECTION, lens)],
                   {"x": 6.3, "y": 0, "w": 3}),
            output(OUT_WALL, "LED wall", 1920, 1040, [surface(M_WALL, "Whole wall", WALL)],
                   {"x": 6.3, "y": 1.8, "w": 3}),
        ],
        "dmx": {"enabled": True, "protocol": "Sacn", "target": dmx_target, "fps": 40.0, "fixtures": fixtures},
        "lasers": lasers(device),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--laser", default="", help="laser controller id (default: none, pick it in the Lasers panel)")
    parser.add_argument("--dmx", default="127.0.0.1", help="address that gets the panels' sACN; empty for multicast")
    args = parser.parse_args()
    DIST.mkdir(exist_ok=True)
    path = DIST / "lux-stage.phosphor"
    path.write_text(json.dumps(show(args.laser, args.dmx), indent=1))
    print(path)


if __name__ == "__main__":
    main()
