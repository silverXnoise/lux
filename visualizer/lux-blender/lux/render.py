"""Draws what the projectors play, on the graphics card, inside Blender.

The same shaders as cube-wall/engine and isam-master/shaders, so an effect looks
the same here, in the videos and in Beam. Everything here takes plain values: what
to draw is decided in studio.py.
"""

import re

import gpu
import numpy as np
from gpu.types import Buffer, GPUBatch, GPUFrameBuffer, GPUIndexBuf, GPUShaderCreateInfo, GPUStageInterfaceInfo
from gpu.types import GPUTexture, GPUVertBuf, GPUVertFormat

from . import core

SIZES = {"front": (1920, 1080), "left": (1280, 720), "right": (1280, 720)}
VIEWS = tuple(SIZES)
UNIFORM = re.compile(r"^\s*uniform\s+(\w+)\s+([^;]+);.*$", re.M)
WIDE = {"float": 1, "vec2": 2, "vec3": 3, "vec4": 4}


# --- Shaders ------------------------------------------------------------------
class Program:
    """One of the WebGL shaders, made to fit Blender.

    Plain uniforms arrive through a small texture, because Blender allows very few.
    """

    def __init__(self, name, source, outputs=("colour",)):
        self.samplers, self.values = [], []

        source = re.sub(r"\bthread\b", "thread_", source)  # NVIDIA keeps this word for itself

        def take(match):
            kind, names = match[1], [n.strip() for n in match[2].split(",")]
            if kind == "sampler2D":
                self.samplers += [n for n in names if n not in self.samplers]
                return ""
            self.values += [(kind, n) for n in names]
            return "".join(f"{kind} {n};" for n in names)

        source = UNIFORM.sub(take, source)
        source = re.sub(r"^\s*(layout\(location = \d\)\s*)?(in|out)\s+vec\d\s+\w+;.*$", "", source, flags=re.M)
        source = re.sub(r"\bvoid\s+main\s*\(\s*\)", "void lux_main()", source)
        load = "".join(f"  {n} = texelFetch(lux_values, ivec2({i}, 0), 0).{'xyzw'[:WIDE[k]]};\n" for i, (k, n) in enumerate(self.values))
        info = GPUShaderCreateInfo()
        for i, n in enumerate([*self.samplers, "lux_values"]):
            info.sampler(i, "FLOAT_2D", n)
        info.push_constant("VEC4", "lux_spare")  # see `attach`
        info.vertex_in(0, "VEC2", "p")
        self._between = GPUStageInterfaceInfo("lux_" + re.sub(r"\W", "_", name))
        self._between.smooth("VEC2", "uv")
        info.vertex_out(self._between)
        for i, n in enumerate(outputs):
            info.fragment_out(i, "VEC4", n)
        info.vertex_source("void main() { uv = p * .5 + .5; gl_Position = vec4(p, 0, 1) + lux_spare; }")
        info.fragment_source(source + "\nvoid main() {\n" + load + "  lux_main();\n}\n")
        self.shader = gpu.shader.create_from_info(info)
        self.name = name

    def draw(self, target, size, textures, values):
        rows = np.zeros((max(1, len(self.values)), 4), np.float32)
        for i, (kind, name) in enumerate(self.values):
            v = values.get(name, values.get(name.rstrip("_"), 0.0))
            rows[i, :WIDE[kind]] = v if WIDE[kind] > 1 else float(v)
        table = texture(rows[None])
        with target.bind():
            target.viewport_set(0, 0, *size)
            gpu.state.blend_set("NONE")
            gpu.state.depth_test_set("NONE")
            gpu.state.depth_mask_set(False)
            self.shader.bind()
            attach(self.shader, {**{n: textures[n] for n in self.samplers if n in textures}, "lux_values": table})
            self.shader.uniform_float("lux_spare", (0, 0, 0, 0))
            triangle().draw(self.shader)


def attach(shader, textures):
    """Give a shader its textures.

    Blender 5.3 also writes to the shader's first uniform each time. So every shader
    here has a plain uniform to take that, set after this, and the first texture goes last.
    """
    for name, t in reversed(textures.items()):
        shader.uniform_sampler(name, t)


_shared = {}


def triangle():
    if "triangle" not in _shared:
        form = GPUVertFormat()
        form.attr_add(id="p", comp_type="F32", len=2, fetch_mode="FLOAT")
        points = GPUVertBuf(form, 3)
        points.attr_fill("p", [(-1, -1), (3, -1), (-1, 3)])
        _shared["triangle"] = GPUBatch(type="TRIS", buf=points)
    return _shared["triangle"]


def texture(values, smooth=False, format="RGBA32F"):
    """A texture from an array of (rows, columns, 4)."""
    a = np.ascontiguousarray(values, np.float32)
    t = GPUTexture((a.shape[1], a.shape[0]), format=format, data=Buffer("FLOAT", a.size, a.ravel()))
    t.filter_mode(smooth)
    return t


def common():
    from stage import CENTRES
    rests = ",".join(f"vec3({x:.5f},{y:.5f},{z:.5f})" for x, y, z in CENTRES)
    shaders = core.MASTER / "shaders"
    return f"#define N {len(CENTRES)}\nconst vec3 RESTS[N] = vec3[N]({rests});\n" + (shaders / "common.glsl").read_text()


def program(name):
    """`trace`, `finish`, `over`, `mix`, `shrink` or `effect:<name>`."""
    if name in _shared:
        return _shared[name]
    engine, shaders, own = core.CUBE_WALL / "engine", core.MASTER / "shaders", core.HERE / "shaders"
    if name.startswith("effect:") or name == "film":
        path = own / "film.glsl" if name == "film" else core.CUBE_WALL / "effects" / name[7:] / "picture.glsl"
        source = common() + (engine / "shared.glsl").read_text() + path.read_text(encoding="utf-8") + (engine / "main.glsl").read_text()
        made = Program(name, source)
    elif name == "trace":
        made = Program(name, common() + (shaders / "trace.glsl").read_text(), ("home", "facing", "place"))
    elif name == "over":
        made = Program(name, common() + (engine / "shared.glsl").read_text() + (engine / "over.glsl").read_text())
    elif name == "finish":
        # Blender can't make a texture's smaller copies for us, so finish reads them one by one.
        source = (shaders / "finish.glsl").read_text()
        source = re.sub(r"textureLod\(light, uv, base( \+ (\d)\.)?\)", lambda m: f"texture(light{m[2] or 0}, uv)", source)
        source = source.replace("uniform sampler2D light, real;", "uniform sampler2D light0, light2, light3, light4, real;")
        made = Program(name, common() + source)
    else:
        made = Program(name, common() + (own / f"{name}.glsl").read_text())
    _shared[name] = made
    return made


def forget(name=None):
    """Compile again next time: one effect, or everything."""
    if name:
        _shared.pop(name, None)
    else:
        _shared.clear()


# --- Pictures -----------------------------------------------------------------
class Target:
    def __init__(self, size, count=1, format="RGBA32F", smooth=False):
        self.size = size
        self.textures = [GPUTexture(size, format=format) for _ in range(count)]
        for t in self.textures:
            t.filter_mode(smooth)
            t.extend_mode("EXTEND")

    @property
    def buffer(self):
        """Made for each use: the 3D view and timers draw in different contexts, which share textures but not these."""
        return GPUFrameBuffer(color_slots=self.textures)

    @property
    def texture(self):
        return self.textures[0]


def pose_table(pose, rest=False):
    """The cubes, as the shaders read them."""
    import build
    t = build._content.table(pose, True) if rest else build.table(pose)
    return np.asarray(t, np.float32).reshape(3, -1, 4)


class View:
    """One projector's picture, at `scale` of its full size and `ss` samples a pixel each way."""

    def __init__(self, name, scale=1.0, ss=1):
        import motion
        import stage
        self.name, self.side, self.ss = name, name != "front", ss
        w, h = SIZES[name]
        self.size = max(16, round(w * scale / 2) * 2), max(16, round(h * scale / 2) * 2)
        self.big = self.size[0] * ss, self.size[1] * ss
        eye = stage.SIDE_PROJECTORS[name] if self.side else stage.PROJECTOR
        self.fixed = {"eye": tuple(eye), "image": (stage.IMAGE_W, stage.IMAGE_H, stage.IMAGE_Y, stage.IMAGE_Z), "cell": stage.CELL,
                      "backY": stage.BACK, "setHeight": stage.HEIGHT, "booth": float(stage.BOOTH), "side": float(self.side)}
        n = len(stage.CENTRES)
        self.still = texture(pose_table((stage.CENTRES, motion.quaternion(motion._axis, np.zeros(n)), np.ones(n)), True))
        self.rest = Target(self.big, 3)
        program("trace").draw(self.rest.buffer, self.big, {"boxes": self.still}, self.fixed)
        self.live = {}
        self.spare, self.shrunk = [], []
        size = self.big
        for _ in range(4 + (ss > 1)):
            size = max(1, size[0] // 2), max(1, size[1] // 2)
            self.shrunk.append(Target(size, format="RGBA16F", smooth=True))
        self.out = Target(self.size, format="RGBA8")
        self.nothing = texture(np.zeros((1, 256, 4)))

    def layer(self):
        """Somewhere to draw light. Goes back with `free` when the picture is done."""
        return self.spare.pop() if self.spare else Target(self.big, format="RGBA16F", smooth=True)

    def free(self, *layers):
        self.spare += layers

    def shapes(self, pose, key):
        """(cubes, what the projector sees of them) for a pose. None is the set at rest."""
        if pose is None:
            return self.still, self.rest
        table = texture(pose_table(pose))
        if self.side:
            return table, self.rest
        seen = self.live.setdefault(key, None) or Target(self.big, 3)
        self.live[key] = seen
        program("trace").draw(seen.buffer, self.big, {"boxes": table}, self.fixed)
        return table, seen

    def picture(self, name, shapes, values, rows=None, extra=None):
        """Light from one effect, or from a video."""
        table, seen = shapes
        out = self.layer()
        data = self.nothing
        if rows is not None:
            full = np.zeros((1, 256, 4), np.float32)
            got = np.asarray(rows, np.float32).reshape(-1, 4)[:256]
            full[0, :len(got)] = got
            data, values = texture(full), {**values, "rows": len(got)}
        program(name).draw(out.buffer, self.big, {
            "boxes": table, "home": seen.textures[0], "facing": seen.textures[1], "place": seen.textures[2],
            "real": self.rest.texture, "extra": data, **(extra or {})}, {**values, **self.fixed})
        return out

    def change(self, a, b, shapes, w, colour, values):
        """A transition: cubes go from picture `a` to `b` one by one."""
        table, seen = shapes
        out = self.layer()
        gone = np.zeros((1, len(w), 4), np.float32)
        gone[0, :, 0] = w
        program("over").draw(out.buffer, self.big, {
            "boxes": table, "home": seen.textures[0], "facing": seen.textures[1], "place": seen.textures[2],
            "from": a.texture, "to": b.texture, "gone": texture(gone)}, {**values, "colour_": tuple(colour), **self.fixed})
        self.free(a, b)
        return out

    def mix(self, mode, a, b, factor, shapes, **values):
        """Joins two pictures, or changes one (`b` is None)."""
        out = self.layer()
        program("mix").draw(out.buffer, self.big, {"one": a.texture, "two": (b or a).texture, "home": shapes[1].textures[0]},
                            {"mode": float(mode), "factor": factor, **values, **self.fixed})
        self.free(*{id(x): x for x in (a, b) if x}.values())
        return out

    def black(self):
        out = self.layer()
        buffer = out.buffer
        with buffer.bind():
            buffer.clear(color=(0, 0, 0, 1))
        return out

    def finish(self, light):
        """Adds the glow, keeps light on the cubes, and encodes it as a projector's picture."""
        last = light
        for small in self.shrunk:
            program("shrink").draw(small.buffer, small.size, {"light": last.texture}, self.fixed)
            last = small
        levels = [light, *self.shrunk][1 if self.ss > 1 else 0:]
        program("finish").draw(self.out.buffer, self.size, {
            **{f"light{i}": levels[i].texture for i in (0, 2, 3, 4)}, "real": self.rest.texture}, {"ss": float(self.ss), **self.fixed})
        self.free(light)
        return self.out.texture

    def read(self):
        """The finished picture as (height, width, 4) bytes, top row first."""
        w, h = self.size
        buffer = self.out.buffer
        with buffer.bind():
            raw = buffer.read_color(0, 0, w, h, 4, 0, "UBYTE")
        raw.dimensions = w * h * 4
        return np.frombuffer(raw, np.uint8).reshape(h, w, 4)[::-1]


# --- The set, as the audience sees it ------------------------------------------
def distances(name, eye, rays):
    """How far each ray goes. It takes seconds to work out, so it is kept until the set changes."""
    import hashlib
    import stage
    mark = hashlib.md5(np.concatenate([np.ravel(stage.LO), np.ravel(stage.HI), eye, [len(rays)]]).tobytes()).hexdigest()[:10]
    file = core.VISUALIZER / "lux-blender" / "dist" / f"far-{name}-{mark}.npy"
    if not file.exists():
        hit = np.concatenate([stage.first_hit(eye, rays[i:i + 40000])[0] for i in range(0, len(rays), 40000)])
        file.parent.mkdir(parents=True, exist_ok=True)
        np.save(file, np.where(np.isfinite(hit), hit, 0).astype(np.float32))
    return np.load(file)


def _mesh(points, normals, faces, tint=None):
    form = GPUVertFormat()
    columns = {"pos": points, "nor": normals, **({} if tint is None else {"tint_in": tint})}
    for n in columns:
        form.attr_add(id=n, comp_type="F32", len=3, fetch_mode="FLOAT")
    buffer = GPUVertBuf(form, len(points))
    for n, v in columns.items():
        buffer.attr_fill(n, np.ascontiguousarray(v, np.float32))
    return GPUBatch(type="TRIS", buf=buffer, elem=GPUIndexBuf(type="TRIS", seq=np.ascontiguousarray(faces, np.int32)))


LINEAR = """
void main() {
  lux_main();
  if (eye.w > 0.5) colour.rgb = mix(colour.rgb / 12.92, pow((colour.rgb + 0.055) / 1.055, vec3(2.4)), step(0.04045, colour.rgb));
%s}
"""


class BoothModel:
    """The DJ and everything round them, with the spotlights' light on it."""

    def __init__(self, still):
        self.still, self.body = _mesh(still[0], still[1], still[3], still[2]), None
        info = GPUShaderCreateInfo()
        info.push_constant("MAT4", "matrix")
        info.push_constant("VEC4", "level")  # room light
        info.push_constant("VEC4", "eye")
        info.sampler(0, "FLOAT_2D", "spots")
        for i, n in enumerate(("pos", "nor", "tint_in")):
            info.vertex_in(i, "VEC3", n)
        self._between = GPUStageInterfaceInfo("lux_booth")
        for n in ("at", "face", "tint"):
            self._between.smooth("VEC3", n)
        info.vertex_out(self._between)
        info.fragment_out(0, "VEC4", "colour")
        info.vertex_source("void main() { at = pos; face = nor; tint = tint_in; gl_Position = matrix * vec4(mix(pos, eye.xyz, 0.0012), 1.0); }")
        info.fragment_source((core.HERE / "shaders" / "booth.glsl").read_text().replace("void main()", "void lux_main()") + LINEAR % "")
        self.shader = gpu.shader.create_from_info(info)

    def move(self, body, lamps):
        self.body, self.lamps = _mesh(body[0], body[1], body[3], body[2]), texture(lamps)

    def draw(self, matrix, eye, room=0.0, linear=False):
        self.shader.bind()
        attach(self.shader, {"spots": self.lamps})
        self.shader.uniform_float("matrix", matrix)
        self.shader.uniform_float("level", (room, 0, 0, 0))
        self.shader.uniform_float("eye", (*eye, float(linear)))
        gpu.state.blend_set("NONE")
        gpu.state.depth_test_set("LESS_EQUAL")
        gpu.state.depth_mask_set(True)
        gpu.state.face_culling_set("NONE")
        self.still.draw(self.shader)
        self.body.draw(self.shader)


class SetModel:
    """The real cubes, for drawing with the projectors' light on them."""

    def __init__(self):
        import booth
        import stage
        points, normals, faces = [], [], []
        sides = ((0, 4, 5, 1), (4, 6, 7, 5), (6, 2, 3, 7), (2, 0, 1, 3), (1, 5, 7, 3), (0, 2, 6, 4))
        facing = ((0, -1, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1))
        for i, lo, hi in booth.boxes():
            lo, hi = np.add(lo, (booth.GAP, 0, booth.GAP)), np.subtract(hi, (booth.GAP, 0, booth.GAP))
            c = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
            for f, n in zip(sides, facing):
                if i == booth.BOOTH and n == (0, -1, 0):
                    continue  # the gauze is its front
                b = len(points)
                points += [c[k] for k in f]
                normals += [n] * 4
                faces += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
        self.batch = _mesh(points, normals, faces)
        self.gauze, self.see = _mesh(booth.GAUZE, [(0, -1, 0)] * 4, [(0, 1, 2), (0, 2, 3)]), 1 - booth.OPEN
        info = GPUShaderCreateInfo()
        info.push_constant("MAT4", "matrix")
        info.push_constant("VEC4", "level")  # front, left, right, room light
        info.push_constant("VEC4", "eye")  # where it is seen from, and 1 if the target takes linear light
        info.push_constant("VEC4", "solid")  # how much of what is behind it hides
        for i, n in enumerate((*VIEWS, "eyes")):
            info.sampler(i, "FLOAT_2D", n)
        for i, n in enumerate(f"far_{v}" for v in VIEWS):
            info.sampler(4 + i, "FLOAT_2D", n)
        info.vertex_in(0, "VEC3", "pos")
        info.vertex_in(1, "VEC3", "nor")
        self._between = GPUStageInterfaceInfo("lux_set")
        self._between.smooth("VEC3", "at")
        self._between.smooth("VEC3", "face")
        info.vertex_out(self._between)
        info.fragment_out(0, "VEC4", "colour")
        info.vertex_source("void main() { at = pos; face = nor; gl_Position = matrix * vec4(mix(pos, eye.xyz, 0.0012), 1.0); }")
        info.fragment_source((core.HERE / "shaders" / "set.glsl").read_text().replace("void main()", "void lux_main()") + LINEAR % "  colour.a = solid.x;\n")
        self.shader = gpu.shader.create_from_info(info)
        # How far each projector sees, for its shadows.
        self.far, eyes = {}, []
        for name in VIEWS:
            eye = np.array(stage.SIDE_PROJECTORS.get(name, stage.PROJECTOR), float)
            w, h = 960, 540
            x, z = np.meshgrid((np.arange(w) + 0.5) / w - 0.5, (np.arange(h) + 0.5) / h - 0.5)
            d = np.stack([x * stage.IMAGE_W, np.full_like(x, stage.IMAGE_Y), z * stage.IMAGE_H + stage.IMAGE_Z], -1).reshape(-1, 3) - eye
            d /= np.linalg.norm(d, axis=1)[:, None]
            far = np.zeros((h, w, 4), np.float32)
            far[..., 0] = distances(name, eye, d).reshape(h, w)
            self.far[name] = texture(far)
            eyes.append((*eye, 0))
        eyes.append((stage.IMAGE_W, stage.IMAGE_H, stage.IMAGE_Y, stage.IMAGE_Z))
        self.eyes = texture(np.array([eyes]))

    def draw(self, matrix, eye, pictures, levels, room=0.02, linear=False, gauze=False):
        """The cubes, or the gauze in front of the DJ, which goes over what is behind it."""
        self.shader.bind()
        attach(self.shader, {**{v: pictures[v] for v in VIEWS}, "eyes": self.eyes, **{f"far_{v}": self.far[v] for v in VIEWS}})
        self.shader.uniform_float("matrix", matrix)
        self.shader.uniform_float("level", (*levels, room))
        self.shader.uniform_float("eye", (*eye, float(linear)))
        self.shader.uniform_float("solid", (self.see if gauze else 1.0, 0, 0, 0))
        gpu.state.blend_set("ALPHA_PREMULT" if gauze else "NONE")
        gpu.state.depth_test_set("LESS_EQUAL")
        gpu.state.depth_mask_set(True)
        gpu.state.face_culling_set("NONE")
        (self.gauze if gauze else self.batch).draw(self.shader)
        gpu.state.blend_set("NONE")


def draw_lasers(matrix, eye, drawn, width=0.016, beams=0.035):
    """Every laser's lines, and its beams through the haze. `drawn` is [[(points, rgb), ...] for each laser]."""
    import stage
    points, colours = [], []
    for n, strokes in enumerate(drawn):
        origin = np.asarray(stage.LASERS[n], float)
        for p, rgb in strokes:
            p = np.asarray(p, float)
            if len(p) < 2:
                continue
            off = p + (np.asarray(eye) - p) * 0.003
            side = np.cross(np.gradient(off, axis=0), np.asarray(eye) - off)
            side *= width / 2 / (np.linalg.norm(side, axis=1)[:, None] + 1e-9)
            a, b = off - side, off + side
            quads = np.stack([a[:-1], b[:-1], b[1:], a[:-1], b[1:], a[1:]], 1).reshape(-1, 3)
            points.append(quads)
            colours.append(np.tile([*rgb, 1.0], (len(quads), 1)))
            if beams:
                few = off[::4] if len(off) > 8 else off
                fan = np.stack([np.tile(origin, (len(few) - 1, 1)), few[:-1], few[1:]], 1).reshape(-1, 3)
                points.append(fan)
                colours.append(np.tile([*(np.asarray(rgb) * beams), 1.0], (len(fan), 1)))
    if not points:
        return
    points, colours = np.concatenate(points).astype(np.float32), np.concatenate(colours).astype(np.float32)
    shader = gpu.shader.from_builtin("SMOOTH_COLOR")
    form = GPUVertFormat()
    form.attr_add(id="pos", comp_type="F32", len=3, fetch_mode="FLOAT")
    form.attr_add(id="color", comp_type="F32", len=4, fetch_mode="FLOAT")
    buffer = GPUVertBuf(form, len(points))
    buffer.attr_fill("pos", points)
    buffer.attr_fill("color", colours)
    gpu.state.blend_set("ADDITIVE")
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.depth_mask_set(False)
    with gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
        gpu.matrix.load_identity()
        gpu.matrix.load_projection_matrix(matrix)
        GPUBatch(type="TRIS", buf=buffer).draw(shader)
    gpu.state.blend_set("NONE")
