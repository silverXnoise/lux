"""Build the Lux test stage as a Beam project.

    python build_stage.py            # writes dist/lux-stage.beam

Needs the grandMA3 library built first (python ../grandma3/build.py). The
fixtures, patch, scenery and video are the grandMA3 stage's own.
"""

import json
import math
import struct
import sys
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STAGE = HERE.parent / "grandma3"
sys.path.insert(0, str(STAGE))

from luxstage import gdtf, layout  # noqa: E402

LIBRARY = STAGE / "dist" / "gma3_library"
MVR = LIBRARY / "mvr" / "lux-stage.mvr"
PROJECTION, WALL = "lux-projection-loop.webm", "lux-ledwall-loop.webm"

# Stage scenery that Beam draws from its model. The LED wall is a display.
SCENERY = ("deck", "set_left_wing", "set_left", "set_right", "set_right_wing",
           "booth_desk", "performer", "truss_upstage", "truss_front")

# A fixture hangs in GDTF and stands in Beam.
STAND = np.diag([1.0, -1.0, -1.0])
# Lasers, projectors and displays face -Y in Beam, with Z up.
FACE = np.array([[-1.0, 0, 0], [0, 0, 1], [0, 1, 0]])

LUX_LASER = 799
LASER_FIELD = 60.0  # full scan angle in degrees; the console streams for this


def degrees(m):
    """Rotation matrix to the XYZ angles that Beam stores."""
    y = math.asin(max(-1.0, min(1.0, m[0][2])))
    if abs(m[0][2]) < 0.999999:
        x, z = math.atan2(-m[1][2], m[2][2]), math.atan2(-m[0][1], m[0][0])
    else:
        x, z = math.atan2(m[2][1], m[1][1]), 0.0
    return {k: round(math.degrees(v), 4) + 0.0 for k, v in zip("xyz", (x, y, z))}


def seat(position, matrix, depth):
    """Where the body goes so that its lens, on the front, is at `position`."""
    return xyz(np.asarray(position, float) + matrix @ [0, 0, depth])


def xyz(p):
    return dict(zip("xyz", (round(float(v), 4) for v in p)))


def generic(kind, name, params, channels=()):
    """One of Beam's own fixture kinds, as its create dialog makes it."""
    return {
        "name": name,
        "categories": ["Other"],
        "meta": {"generated": True},
        "physical": {},
        "availableChannels": {c: {"capability": {"type": "Intensity"}} for c in channels},
        "modes": [{"name": "Default", "channels": list(channels)}],
        "beam": {kind: {**params, "channels": [c.lower() for c in channels]}},
    }


PROJECTOR_THROW = abs(layout.PROJECTOR[1] - layout.IMAGE_PLANE_Y) / layout.IMAGE_W
DEFINITIONS = {
    "This show/projector": generic("projector", "Mapping projector", {
        "pixelsWide": 1920, "pixelsHigh": 1080, "throwMin": 1.2, "throwMax": 2.32,
        "lumens": 7000, "contrast": 5000, "shiftLimitH": 47, "shiftLimitV": 60,
        "width": 0.49, "height": 0.2, "depth": 0.55, "bodyColor": "#303336",
        "lensX": 0, "lensY": 0, "lensDiameter": 0.12, "lensProtrusion": 0.06,
    }, ["Dimmer"]),
    "This show/laser": generic("laser", "RGB galvo laser", {
        "power": 10, "scanAngleH": LASER_FIELD, "scanAngleV": LASER_FIELD,
        "beamDiameter": 4, "divergence": 1, "maxPointRate": 40000,
        "width": 0.3, "height": 0.2, "depth": 0.34, "bodyColor": "#303336",
        "apertureX": 0, "apertureY": 0, "apertureDiameter": 0.03,
        "aperture": None, "lines": None, "controls": {},
    }),
    "This show/led-wall": generic("display", "Upstage LED wall", {
        "width": layout.WALL_W, "height": layout.WALL_H, "pixelsWide": 1920, "pixelsHigh": 1040,
        "bezel": 0.02, "depth": 0.08, "bodyColor": "#101114", "nits": 90,
        "emitterFill": 0.45, "curveAngle": 0, "seeThrough": False, "transparency": None,
    }),
}


def panel(pixels):
    """An LED panel in Beam's own kind, which draws every pixel in one pass."""
    params = {"length": 1.0, "width": 1.0, "height": 0.06, "marginEnds": 0, "marginSides": 0,
              "columns": pixels, "rows": pixels, "emitterSize": 0.09, "beamAngle": 120, "order": "RGB",
              "bodyColor": "#101114", "universeAligned": False, "startCorner": "top-left", "scanAxis": "row",
              "serpentine": False, "shape": "panel", "lumens": 250}
    return {"name": "LED panel 1 m", "categories": ["Matrix"], "meta": {"generated": True},
            "physical": {"bulb": {"type": "LED"}}, "beam": {"bar": params, "components": ["R", "G", "B"]}}


DEFINITIONS["This show/led-panel"] = panel(8)
DEFINITIONS["This show/strobe"] = generic("strobe", "Strobe", {
    "source": "led", "colour": "white", "power": 1500, "colorTemperature": 6500,
    "floodAngleH": 110, "floodAngleV": 110, "rateMin": 1, "rateMax": 25, "durationMin": 1, "durationMax": 500,
    "width": 0.45, "height": 0.24, "depth": 0.16, "bodyColor": "#1c1e20",
    "faceWidth": 0.40, "faceHeight": 0.18, "controls": {"dimmer": {"mode": "dmx", "channel": 1, "bits": 8}},
}, ["Dimmer"])


def plain(glb):
    """The model without its printed test chart, so projected light falls on white."""
    size, = struct.unpack_from("<I", glb, 12)
    doc = json.loads(glb[20:20 + size])
    for material in doc.get("materials", []):
        pbr = material.get("pbrMetallicRoughness", {})
        if pbr.pop("baseColorTexture", None):
            pbr["baseColorFactor"] = [0.35, 0.35, 0.35, 1]
    text = json.dumps(doc).encode()
    text += b" " * (-len(text) % 4)
    rest = glb[20 + size:]
    return struct.pack("<4sIIII", b"glTF", 2, 20 + len(text) + len(rest), len(text), 0x4E4F534A) + text + rest


def show():
    types, fixtures = gdtf.all_types(), layout.fixtures()
    layout.patch(fixtures, {(k, m[0]): t.footprint(m[0]) for k, t in types.items() for m in t.modes})
    out, groups = [], {}
    # The cube edges are drawn the way the real set would be: by one more laser.
    fixtures = [f for f in fixtures if f.type != "edge"]
    fixtures.append(layout.Fixture(800, "Laser FOH Cube edges", "laser", "Standard", "Lasers",
                                   layout.OUTLINE_LASER_POS, 90, address=1))
    # Beam answers as an Ether Dream for this one, so Lux's laser output plays straight into it.
    fixtures.append(layout.Fixture(LUX_LASER, "Laser FOH Lux direct", "laser", "Standard", "Lasers",
                                   (0.0, -14.0, 3.55), 90, address=1))
    for f in fixtures:
        common = {"id": len(out) + 1, "name": f.name, "address": f.address - 1, "position": xyz(f.pos)}
        if f.type in ("laser", "fan"):
            # Real point streams, one per laser, instead of DMX patterns.
            feed = {"protocol": "etherdream"} if f.fid == LUX_LASER else {"protocol": "ponk", "source": f"ponk:{f.fid}"}
            item = {**common, "manufacturer": "This show", "model": "laser", "address": 512 * 20,
                    "mode": "Default", "rotation": degrees(f.matrix @ FACE), "position": seat(f.pos, f.matrix, 0.17),
                    "device": {"dimmer": 100, "shutter": True, **feed}}
        elif f.type == "projector":
            if f.fid != 601:
                continue  # one projector carries the picture
            shift = (layout.IMAGE_CENTRE_Z - layout.PROJECTOR[2]) / layout.IMAGE_H * 100
            item = {**common, "manufacturer": "This show", "model": "projector", "mode": "Default",
                    "position": seat(layout.PROJECTOR, f.matrix, 0.335), "rotation": degrees(f.matrix @ FACE),
                    "device": {"shutter": True, "source": 1, "zoom": round(PROJECTOR_THROW, 4), "shiftV": shift}}
        elif f.mode == "8x8 RGB":
            item = {**common, "manufacturer": "This show", "model": "led-panel", "mode": "Default",
                    "universeAligned": False, "rotation": degrees(f.matrix @ STAND)}
        elif f.type == "strobe":
            item = {**common, "manufacturer": "This show", "model": "strobe", "mode": "Default",
                    "rotation": degrees(f.matrix @ FACE), "device": {"mode": "strobe", "rate": 10, "duration": 20}}
        else:
            item = {**common, "manufacturer": "Lux", "model": types[f.type].name.replace(" ", "_"),
                    "mode": f.mode, "rotation": degrees(f.matrix @ STAND)}
        groups.setdefault(f.layer, []).append(item["id"])
        out.append(item)
    out.append({"id": len(out) + 1, "name": "LED wall", "manufacturer": "This show", "model": "led-wall",
                "mode": "Default", "address": 512 * 21,
                "position": xyz((0, layout.WALL_Y, layout.WALL_Z0 + layout.WALL_H / 2)),
                "rotation": xyz((0, 0, 0)), "device": {"dimmer": 100, "shutter": True, "source": 2}})
    return {
        "version": VERSION,
        "fixtures": out,
        "definitions": DEFINITIONS,
        "groups": [{"id": i + 1, "name": n, "members": m, "position": xyz((0, 0, 0)), "rotation": xyz((0, 0, 0))}
                   for i, (n, m) in enumerate(groups.items())],
        "structures": [],
        "objects": [{"id": i + 1, "model": f"Lux/{n}", "name": n.replace("_", " ").capitalize(),
                     "position": xyz((0, 0, 0)), "rotation": xyz((0, 0, 0)), "scale": xyz((1, 1, 1))}
                    for i, n in enumerate(SCENERY)],
        "videoInputs": [
            {"id": 1, "uid": "lux-projection", "name": "Projection", "kind": "file", "file": PROJECTION},
            {"id": 2, "uid": "lux-ledwall", "name": "LED wall", "kind": "file", "file": WALL},
        ],
        "cameras": [
            {"name": "Editor", "fov": 45, "position": xyz((-7, -13, 2.6)), "target": xyz((0.6, 0, 3)), "editor": True},
            {"name": "Front", "fov": 50, "position": xyz((0, -13, 2.4)), "target": xyz((0, 0, 3)), "locked": True},
            {"name": "Audience", "fov": 50, "position": xyz((-7, -13, 1.8)), "target": xyz((0.6, 0, 3.2)), "locked": True},
            {"name": "Close", "fov": 45, "position": xyz((-3, -6, 1.6)), "target": xyz((0.3, 0, 2.4)), "locked": True},
        ],
    }


VERSION = 3


def main():
    if not MVR.exists():
        sys.exit("Build the grandMA3 stage first: python ../grandma3/build.py")
    out = HERE / "dist" / "lux-stage.beam"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(MVR) as stage, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as beam:
        beam.writestr("manifest.json", json.dumps({"format": 1, "app": "lux"}))
        beam.writestr("show.json", json.dumps(show(), indent=1))
        for name in stage.namelist():
            if name.endswith(".gdtf"):
                beam.writestr("Library/Profiles/Lux/" + name.split("@", 1)[1], stage.read(name))
            elif name.endswith(".glb") and name[:-4] in SCENERY:
                beam.writestr("Library/Objects/Lux/" + name, plain(stage.read(name)))
        for video in (PROJECTION, WALL):
            beam.write(LIBRARY / "media" / "videos" / video, "Library/Media/" + video, zipfile.ZIP_STORED)
    print(f"{out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
