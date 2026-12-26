"""Build the stage for Beam: python build_beam.py writes dist/isam.beam.

Run content.py first, for the videos.
"""

import json
import sys
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "beam"), str(HERE.parent / "grandma3")]

import content  # noqa: E402
import lasers  # noqa: E402
import motion  # noqa: E402
import stage  # noqa: E402
from build_stage import FACE, degrees, generic, seat, xyz  # noqa: E402
from luxstage import scenery  # noqa: E402
from luxstage.mesh import Mesh  # noqa: E402

MATERIALS = {
    "set_white": {"color": (0.5, 0.5, 0.5)},
    "black": {"color": (0.012, 0.012, 0.012)},
    "steel": {"color": (0.05, 0.05, 0.055)},
}
THROW = abs(stage.PROJECTOR[1] - stage.IMAGE_Y) / stage.IMAGE_W
DEFINITIONS = {
    "This show/projector": generic("projector", "Mapping projector", {
        "pixelsWide": 1920, "pixelsHigh": 1080, "throwMin": 0.6, "throwMax": 2.32,
        "lumens": 13000, "contrast": 10000, "shiftLimitH": 120, "shiftLimitV": 60,
        "width": 0.6, "height": 0.25, "depth": 0.7, "bodyColor": "#202224",
        "lensX": 0, "lensY": 0, "lensDiameter": 0.12, "lensProtrusion": 0.06,
    }, ["Dimmer", "Source"]),
    "This show/laser": generic("laser", "RGB galvo laser", {
        "power": 3, "scanAngleH": stage.LASER_FIELD, "scanAngleV": stage.LASER_FIELD,
        "beamDiameter": 4, "divergence": 1, "maxPointRate": 40000,
        "width": 0.3, "height": 0.2, "depth": 0.34, "bodyColor": "#202224",
        "apertureX": 0, "apertureY": 0, "apertureDiameter": 0.03,
        "aperture": None, "lines": None, "controls": {},
    }),
}


def videos():
    """1-8 front, 9-16 left, 17-24 right, then your own from custom/ by name."""
    built = [content.CONTENT / content.filename(s, view) for view in ("front", "left", "right")
             for s in range(1, len(motion.SCENES) + 1)]
    return built + sorted((HERE / "custom").glob("*.mp4"))


def models():
    """The scenery. The cubes are in four parts to keep each model small."""
    parts = {}
    for n in range(4):
        m = Mesh()
        for i in np.flatnonzero(lasers.OWNER == n):
            lo, hi = np.array(stage.LO[i]), np.array(stage.HI[i])
            m.box(lo + [0.002, 0, 0.002], hi - [0.002, 0, 0.002], "set_white", skip=("back",))
        parts[f"cubes_{n + 1}"] = m
    deck = Mesh()
    deck.box((-8, -4.5, -0.9), (8, 3, -0.004), "black")
    truss = scenery.truss(12.0)
    parts.update(deck=deck, laser_truss=truss)
    return {k: m.glb(MATERIALS, k) for k, m in parts.items()}


def show():
    fixtures = []

    def add(name, model, position, matrix, depth, address, device):
        fixtures.append({"id": len(fixtures) + 1, "name": name, "manufacturer": "This show", "model": model,
                         "mode": "Default", "address": address, "position": seat(position, matrix, depth),
                         "rotation": degrees(matrix @ FACE), "device": device})

    ahead = np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]])  # right, up, back
    shift = (stage.IMAGE_Z - stage.PROJECTOR[2]) / stage.IMAGE_H * 100
    add("Projector", "projector", stage.PROJECTOR, ahead, 0.41, 0,
        {"shutter": True, "zoom": round(THROW, 4), "shiftV": round(shift, 4)})
    for n, (side, position) in enumerate(stage.SIDE_PROJECTORS.items(), 1):
        # Aimed straight ahead and shifted, so all three share one picture plane.
        add(f"Projector {side}", "projector", position, ahead, 0.41, 2 * n,
            {"shutter": True, "zoom": round(abs(position[1] - stage.IMAGE_Y) / stage.IMAGE_W, 4),
             "shiftH": round(-position[0] / stage.IMAGE_W * 100, 4), "shiftV": round(shift, 4)})
    for n, position in enumerate(stage.LASERS):
        r, u, f = lasers.frame(n)
        add(f"Laser {n + 1}", "laser", position, np.column_stack([r, u, -f]), 0.17, 512 * (20 + n),
            {"dimmer": 100, "shutter": True, "protocol": "ponk", "source": f"ponk:{901 + n}"})
    objects = {"laser_truss": (0, -11.0, 5.55)}
    names = [*(f"cubes_{n + 1}" for n in range(4)), "deck", "laser_truss"]
    zero = xyz((0, 0, 0))
    return {
        "version": 3, "fixtures": fixtures, "definitions": DEFINITIONS, "structures": [],
        "groups": [{"id": 1, "name": "Lasers", "members": [4, 5, 6, 7], "position": zero, "rotation": zero}],
        "objects": [{"id": i + 1, "model": f"Lux/{n}", "name": n.replace("_", " ").capitalize(),
                     "position": xyz(objects.get(n, (0, 0, 0))), "rotation": zero, "scale": xyz((1, 1, 1))}
                    for i, n in enumerate(names)],
        # The projector's Source channel counts these from 1, so the order is the scene number.
        "videoInputs": [{"id": s, "uid": f"isam-{s}", "name": f"{s} {p.stem}", "kind": "file", "file": p.name}
                        for s, p in enumerate(videos(), 1)],
        "cameras": [
            {"name": "Editor", "fov": 45, "position": xyz((-6, -11, 3)), "target": xyz((0.3, 0, 2.2)), "editor": True},
            {"name": "Front", "fov": 38, "position": xyz((0, -11.5, 2.0)), "target": xyz((0, 0, 2.3)), "locked": True},
            {"name": "Audience", "fov": 40, "position": xyz((-5.5, -8.5, 1.2)), "target": xyz((0.1, 0, 2.2)), "locked": True},
            {"name": "Close", "fov": 45, "position": xyz((-3.2, -5, 1.2)), "target": xyz((0.6, 0, 2.2)), "locked": True},
        ],
    }


def main():
    missing = [p.name for p in videos() if not p.exists()]
    if missing:
        sys.exit(f"Run content.py first. Missing: {', '.join(missing)}")
    out = stage.DIST / "isam.beam"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as beam:
        beam.writestr("manifest.json", json.dumps({"format": 1, "app": "lux"}))
        beam.writestr("show.json", json.dumps(show(), indent=1))
        for name, glb in models().items():
            beam.writestr(f"Library/Objects/Lux/{name}.glb", glb)
        for p in videos():
            beam.write(p, "Library/Media/" + p.name, zipfile.ZIP_STORED)
    print(f"{out} ({out.stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
