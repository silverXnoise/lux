"""The stage for Beam: the master's, at its real size, hollow, with the DJ and four small spotlights.

Beam keeps an object as one stiff piece, so every part of the DJ is an object of its
own. play.py and the live link from Blender move them while the spotlights are on.
The front of their cube is a grainy cloth full of small holes. The projectors light its
threads, and the DJ shows through the holes when the spotlights come on.
"""

import copy
import io
import json
import math
import struct
import threading
import time
from pathlib import Path

import numpy as np

import booth
import lasers
import master
import performer
from booth import SCALE

SPOTS_FROM = 6  # the first DMX channel of the spotlights, counting from 0: after the three projectors
SHOW = "document.querySelector('#app').__vue_app__.config.globalProperties.$show"
PARTS = {n: "DJ " + n.replace("_", " ").replace(".L", " left").replace(".R", " right") for n in performer.PARTS}
FRONT = "Front of the big cube"
THREAD, DOTS = 0.004, 512  # a thread of the cloth in metres, and how many before it repeats
WHITE = 0.5  # how light the cubes are

_seen = []


def maker():
    """The master's own maker of Beam files, with every place scaled."""
    if not _seen:
        m = master.load("build_beam")
        seat = m.seat
        m.seat = lambda position, matrix, depth: seat(np.asarray(position, float) * SCALE, matrix, depth)
        _seen.append(m)
    return _seen[0]


# --- Models ---------------------------------------------------------------------
def _cloth():
    """A fine random weave: white threads, and holes to see through."""
    from PIL import Image
    a = np.full((DOTS, DOTS, 4), 255, np.uint8)
    a[..., 3] = np.where(np.random.default_rng(5).random((DOTS, DOTS)) < booth.OPEN, 0, 255)
    out = io.BytesIO()
    Image.fromarray(a).save(out, "PNG")
    return out.getvalue()


def _holes(glb):
    """Say in a model that its picture's clear dots are holes. The mesh maker has no word for that."""
    size, = struct.unpack_from("<I", glb, 12)
    doc, rest = json.loads(glb[20:20 + size]), glb[20 + size:]
    for m in doc["materials"]:
        m.update(alphaMode="MASK", alphaCutoff=0.5)
    doc["samplers"] = [{"magFilter": 9728, "minFilter": 9728}]  # hard dots at any distance
    for t in doc["textures"]:
        t["sampler"] = 0
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    return struct.pack("<4sII", b"glTF", 2, 20 + len(text) + len(rest)) + struct.pack("<I4s", len(text), b"JSON") + text + rest


def _solid(mesh, solid, prefix, about=(0, 0, 0)):
    for colour, (points, normals, faces) in solid.parts.items():
        pos, nrm, uv, idx = mesh._group(f"{prefix}_{colour}")
        first = len(pos)
        pos += [np.subtract(p, about) for p in points]
        nrm += [np.asarray(n, float) for n in normals]
        uv += [(0, 0)] * len(points)
        idx += [first + i for f in faces for i in f]
    return mesh


def models():
    m = maker()
    out = m.models()
    thread = min(1.0, WHITE / (1 - booth.OPEN))  # lighter than the cubes, to make up for the holes
    looks = {**m.MATERIALS, "cloth": {"color": (thread,) * 3, "png": _cloth()}, **{f"booth_{k}": {"color": v} for k, v in booth.COLOURS.items()}, **{f"dj_{k}": {"color": v} for k, v in performer.COLOURS.items()}}
    walls = [m.Mesh() for _ in range(4)]
    for i, lo, hi in booth.boxes():
        walls[lasers.OWNER[i]].box(lo + [0.002, 0, 0.002], hi - [0.002, 0, 0.002], "set_white")
    out.update({f"cubes_{n + 1}": w.glb(looks, f"cubes_{n + 1}") for n, w in enumerate(walls)})
    front = m.Mesh()
    wide = float(booth.GAUZE[1][0] - booth.GAUZE[0][0]) * SCALE / (DOTS * THREAD)
    high = float(booth.GAUZE[2][2] - booth.GAUZE[1][2]) * SCALE / (DOTS * THREAD)
    front.quad(booth.GAUZE, "cloth", ((0, high), (wide, high), (wide, 0), (0, 0)))
    out["front"] = _holes(front.glb(looks, "front"))
    inside = m.Mesh()
    _solid(inside, booth.lining(), "booth")
    _solid(inside, booth.equipment(), "booth")
    out["dj_equipment"] = inside.glb(looks, "dj_equipment")
    for n, solid in performer.bodies().items():
        name = "dj_" + n.replace(".", "_").lower()
        out[name] = _solid(m.Mesh(), solid, "dj", performer.REST[n]).glb(looks, name)
    return out


# --- The show file ----------------------------------------------------------------
def _spot(angle):
    colours = ("Red", "Green", "Blue")
    return {
        "name": f"DJ spotlight {angle:g}", "categories": ["Moving Head"],  # one that never moves: Beam lights no other kind from a definition like this
        "physical": {"dimensions": [76, 76, 110], "weight": 0.6, "power": 60, "DMXconnector": "3-pin",
                     "bulb": {"type": "LED", "colorTemperature": 6000, "lumens": 1300}, "lens": {"name": "Lens", "degreesMinMax": [angle, angle]}},
        "availableChannels": {"Dimmer": {"capability": {"type": "Intensity"}}, **{c: {"capability": {"type": "ColorIntensity", "color": c}} for c in colours}},
        "modes": [{"name": "Default", "channels": ["Dimmer", *colours]}],
    }


def _aim(way):
    """A rotation that turns a hanging lamp, which shines straight down, to `way`."""
    down = -np.asarray(way, float)  # its own up
    side = np.cross([0.0, 1.0, 0.0], down)
    side /= np.linalg.norm(side)
    return np.column_stack([side, np.cross(down, side), down])


def _far(p, k=SCALE):
    return {a: round(v * k, 4) for a, v in p.items()}


def show(videos):
    """show.json, for these three videos."""
    m = maker()
    m.videos = lambda: videos
    data = m.show()
    data["definitions"] = copy.deepcopy(data["definitions"])
    data["definitions"]["This show/projector"]["beam"]["projector"]["lumens"] *= SCALE ** 2  # as bright on the bigger wall
    for o in data["objects"]:
        o["position"], o["scale"] = _far(o["position"]), _far(o["scale"])
    for c in data["cameras"]:
        c["position"], c["target"] = _far(c["position"]), _far(c["target"])
    zero, one = m.xyz((0, 0, 0)), m.xyz((1, 1, 1))

    def thing(model, name, position, scale):
        data["objects"].append({"id": len(data["objects"]) + 1, "model": f"Lux/{model}", "name": name, "position": position, "rotation": zero, "scale": scale})
    thing("front", FRONT, zero, _far(one))
    thing("dj_equipment", "DJ equipment", zero, one)
    for n, title in PARTS.items():
        thing("dj_" + n.replace(".", "_").lower(), title, m.xyz(booth.STAND + performer.REST[n]), one)
    first = len(data["fixtures"]) + 1
    for k, s in enumerate(booth.SPOTS):
        kind = f"dj-spotlight-{s.angle:g}"
        data["definitions"][f"This show/{kind}"] = _spot(s.angle)
        turn = _aim(s.way) @ np.diag([1.0, -1.0, -1.0])  # a lamp hangs here, and stands in Beam
        data["fixtures"].append({"id": first + k, "name": s.name, "manufacturer": "This show", "model": kind, "mode": "Default",
                                 "address": SPOTS_FROM + 4 * k, "position": m.xyz(s.at - s.way * 0.055), "rotation": m.degrees(turn)})
    data["groups"].append({"id": 2, "name": "DJ spotlights", "members": [first + k for k in range(len(booth.SPOTS))], "position": zero, "rotation": zero})
    return data


# --- While it plays ------------------------------------------------------------------
def dmx(data, light):
    """Put the spotlights' (red, green, blue), 0 to 1, into a DMX universe."""
    for k, rgb in enumerate(np.asarray(light, float)):
        most = float(max(rgb))
        at = SPOTS_FROM + 4 * k
        data[at] = round(255 * min(1.0, most))
        data[at + 1:at + 4] = [round(255 * float(v) / most) if most > 0 else 0 for v in rgb]


def places(rows):
    """What Beam needs to place every part: x, y, z in metres and its turn about x, y and z in radians."""
    out = []
    for x, y, z, a, b, c, w in np.asarray(rows, float):
        r02, r12, r22 = 2 * (a * c + b * w), 2 * (b * c - a * w), 1 - 2 * (a * a + b * b)
        r01, r00 = 2 * (a * b - c * w), 1 - 2 * (b * b + c * c)
        out.append([round(float(v), 4) for v in (x, y, z, math.atan2(-r12, r22), math.asin(max(-1, min(1, r02))), math.atan2(-r01, r00))])
    return out


def _plugin():
    """The part of the Blender plugin that talks to Beam's window. It needs no Blender."""
    import importlib.util
    path = Path(__file__).resolve().parent.parent / "lux-blender" / "lux" / "beam.py"
    spec = importlib.util.spec_from_file_location("lux_beam", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def script(rows):
    """JavaScript that stands the DJ like this. It only moves what Beam draws:
    the show file in Beam stays as it was."""
    return (f"(() => {{ const s = {{}}; {SHOW}.objects.forEach((o) => {{ s[o.name] = o; }}); const n = {json.dumps(list(PARTS.values()))};"
            f" {json.dumps(places(rows))}.forEach(([x, y, z, a, b, c], i) => {{ const o = s[n[i]];"
            f" if (o) o.previewTransform({{ position: {{ x, y, z }}, rotation: {{ x: a, y: b, z: c }} }}); }}); }})()")


class Dancer:
    """Keeps the DJ in Beam moving while they can be seen, from a thread of its own so that nothing waits for Beam.

    It goes through Beam's developer port, on this PC only. Without it they stand still.
    """

    def __init__(self, beam=None, say=print):
        self.beam, self.say = beam or _plugin(), say
        self.next, self.shown, self.on, self.told = None, None, True, False
        self.news = threading.Event()
        self.thread = threading.Thread(target=self._work, daemon=True)
        self.thread.start()

    def show(self, rows, shown):
        """Stand like this now. When nobody can see the DJ, only the change is sent."""
        if shown or self.shown is not False:
            self.next, self.shown = (rows, shown), bool(shown)
            self.news.set()

    def close(self):
        if self.shown:
            self.show(self.next[0], False)
        self.on = False
        self.news.set()
        self.thread.join(2)

    def _work(self):
        line = done = None
        while self.on or self.next is not done:
            self.news.wait(1)
            self.news.clear()
            want = self.next
            if want is None or want is done:
                continue
            try:
                line = line or self.beam.Line(5)
                self.beam.run(script(want[0]), line=line)
                done, self.told = want, False
            except (self.beam.BeamError, OSError, ValueError) as e:
                if line:
                    line.close()
                line = None
                if not self.told:
                    self.say(f"The DJ can't move in Beam: {e}")
                    self.told = True
                if not self.on:
                    break
                time.sleep(1)
                self.news.set()  # try the newest again
        if line:
            line.close()
