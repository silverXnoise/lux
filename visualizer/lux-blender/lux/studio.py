"""Works out one moment of the show, and keeps the preview in the 3D view up to date."""

import json
import math
import traceback
from pathlib import Path

import bpy
import numpy as np

import build
import lasers
import library
import stage

from . import film, mapping, nodes, paths, render, rig

FPS = library.FPS
STEADY = "smoke"  # stands in for clips that use no effect: its cubes keep still


# --- The show, without reading the track again and again ------------------------
_sounds = {}


class LiveShow(library.Show):
    def _sound(self, low, high, rate=22050):
        k = "sound", str(self.track), low, high, rate
        if k not in _sounds:
            _sounds[k] = super()._sound(low, high, rate)
        return _sounds[k]

    def sound(self, seconds):
        if self._bands is None:
            k = "bands", str(self.track), int(self.length * FPS)
            if k not in _sounds:
                super().sound(0)
                _sounds[k] = self._bands, self._wave
            self._bands, self._wave = _sounds[k]
        return super().sound(seconds)

    def loudness(self):
        if not hasattr(self, "_loud"):
            self._loud = super().loudness()
        return self._loud


# --- One moment -----------------------------------------------------------------
class Side:
    """A clip at one moment, with its settings and nodes worked out."""

    def __init__(self, moment, clip_object, clip, t):
        self.moment, self.object, self.clip, self.t = moment, clip_object, clip, t
        self.show, self.tree = moment.show, clip_object.lux_clip.graph
        c, owner = clip_object.lux_clip, clip_object
        clip.hue, clip.tint, clip.flash = c.hue, list(c.tint), c.flash
        clip.fade_in, clip.fade_out, clip.dark_end, clip.loop = c.fade_in, c.fade_out, c.dark_end, c.loop
        clip.age, clip.ripple, clip.glitch = (c.age_from, c.age_to), c.ripple, c.glitch
        clip.laser_level, clip.laser_colours = (c.laser_from, c.laser_to), (tuple(c.laser_one), tuple(c.laser_two))
        clip.transition_colour = tuple(c.transition_colour) if c.own_transition_colour else None
        self.numbers = {}
        self.main = main_effect(clip_object)
        beams = output(self.tree, "LuxLasers")  # transitions blend the clips' ready-made looks
        look = next((n for k in beams.inputs[0].links if (n := through(k)[0]) and n.bl_idname == "LuxLook" and not n.mute), None) if beams else None
        clip.looks = looks(look.look, clip.effect if self.main else None) if look else [None]
        self.now = library.Now(self.show, t, clip)
        if self.main:
            clip.settings = self.settings(self.main)
            self.now = library.Now(self.show, t, clip)
        i = max(0, min(len(moment.loud) - 1, round(max(t, clip.start) * FPS)))
        self.loud = float(moment.loud[i]) if c.follow else c.level
        self.owner = owner

    def number(self, socket):
        """What a grey socket says now: its connection, or the value on the clip."""
        link = next((k for k in socket.links if k.is_valid), None) if socket.is_linked else None
        if not link:
            return float(self.object.get(nodes.key(socket.node, socket.setting), 0.0))
        node, name = through(link)
        k = node.name, name
        if k not in self.numbers:
            self.numbers[k] = 0.0  # a loop of nodes ends here
            self.numbers[k] = float(self._number(node, name))
        return self.numbers[k]

    def _number(self, node, name):
        if node.bl_idname == "LuxBeat":
            return node.READ[name](self.now)
        v = {s.setting: self.number(s) for s in node.inputs if s.bl_idname == "LuxNumberSocket"}
        if node.bl_idname == "LuxMaths":
            return node.DO[node.op](v["first"], v["second"])
        if node.bl_idname == "LuxWave":
            x = self.now.bar / max(v["bars"], 1e-3) + v["shift"]
            f = x % 1
            k = {"sine": 0.5 - 0.5 * math.cos(2 * math.pi * f), "triangle": 1 - abs(2 * f - 1), "ramp": f, "step": float(f < 0.5),
                 "random": (math.sin(math.floor(x) * 127.1 + 3.7) * 43758.5453) % 1}[node.shape]
            return v["low"] + (v["high"] - v["low"]) * k
        return 0.0

    def values(self, node):
        return {s.setting: self.number(s) for s in node.inputs if s.bl_idname == "LuxNumberSocket"}

    def settings(self, node):
        out = dict(library.effect(node.effect).SETTINGS)
        out.update({k: tuple(self.object[nodes.key(node, k)]) for k, v in out.items() if hasattr(v, "__len__") and nodes.key(node, k) in self.object})
        out.update({k: v for k, v in self.values(node).items() if k in out})
        return out

    def moment_of(self, node):
        """This clip as if `node` were its effect."""
        if self.main and node.name == self.main.name:
            return self.now
        k = "now", node.name
        if k not in self.numbers:
            c = self.clip
            other = library.Clip({"effect": node.effect, "kicks": "", "snares": "", "notes": ""}, c.first, c.bars, c.start, c.BAR)
            for name in ("hue", "tint", "flash", "fade_in", "fade_out", "dark_end", "loop", "follow", "age", "ripple", "glitch", "ripple_hits", "glitch_hits", "laser_colours"):
                setattr(other, name, getattr(c, name))
            other.settings = self.settings(node)
            self.numbers[k] = library.Now(self.show, self.t, other)
        return self.numbers[k]

    # --- Pictures ---
    def picture(self, view, pose=None):
        out = output(self.tree, "LuxProjectors")
        if not out:
            return view.black()
        drawn = self._from(out.inputs[0], view, pose, set())
        level = self.number(next(s for s in out.inputs if getattr(s, "setting", "") == view.name))
        if drawn is None:
            return view.black()
        return drawn if level >= 0.999 else view.mix(10, drawn, None, 1, view.shapes(pose, "live"), brightness=level, contrast=1, hue_=0, saturation=1, tint_=(1, 1, 1))

    def _from(self, socket, view, pose, seen):
        link = next((k for k in socket.links if k.is_valid), None)
        if not link:
            return None
        node, _ = through(link)
        if not node or node.name in seen or node.mute:
            return self._from(node.inputs[0], view, pose, seen | {node.name}) if node and node.mute and node.inputs and node.inputs[0].bl_idname == "LuxPictureSocket" else None
        seen = seen | {node.name}
        kind = node.bl_idname
        if kind == "LuxEffect":
            now = self.moment_of(node)
            own = pose if pose is not None else now.pose() if now.moves else None
            return view.picture(f"effect:{node.effect}", view.shapes(own, node.name), build.values(now, self.loud),
                                *build.data(now), extra=footage_texture(now))
        v = self.values(node)
        shapes = view.shapes(pose, "live")
        if kind in ("LuxFilm", "LuxLayer"):
            return self._film(node, v, view, shapes)
        if kind == "LuxMix":
            a, b = (self._from(node.inputs[i], view, pose, seen) or view.black() for i in (0, 1))
            return view.mix(int(node.mode), a, b, v["amount"], shapes)
        if kind == "LuxColour":
            a = self._from(node.inputs[0], view, pose, seen)
            return a and view.mix(10, a, None, 1, shapes, brightness=v["brightness"], contrast=max(0.05, v["contrast"]), hue_=v["hue"],
                                  saturation=v["saturation"], tint_=tuple(node.tint))
        if kind == "LuxCubes":
            a, b = (self._from(node.inputs[i], view, pose, seen) or view.black() for i in (0, 1))
            return view.mix(11, a, b, v["rest"], shapes, share=v["share"], seed=math.floor(v["seed"]), pick_=float(node.pick))
        return None

    def _film(self, node, v, view, shapes):
        if node.bl_idname == "LuxLayer":
            path = Path(node.folder) / f"{view.name}.mp4" if node.folder else None
            if not path or not path.exists():
                return None
            v.update(mapping.place("projector", (0, 0, 1, 1), 16 / 9), way=0, scale=1, across=0, up=0, turn=0, vary=0, skip=0, speed=1)
        else:
            path = bpy.path.abspath(node.path)
            if not path or not Path(path).exists():
                return None
            v.update(crop=tuple(node.crop), middle=tuple(node.middle), extent=tuple(node.extent), way=mapping.CODES[node.way])
        reel = film.get(path, 1920 if view.size[0] > 1000 else 960)
        frame = reel.frame(int((max(0.0, self.now.t) * v["speed"] + v["skip"]) * FPS + 1e-4), node.loop)
        if frame is None:
            return None
        base = build.values(self.now, 0.68)
        size, middle = max(v["scale"], 0.01), np.add(v["middle"], (v["across"], v["up"]))
        return view.picture("film", shapes, {**base, "way": v["way"], "crop": v["crop"], "middle": tuple(middle), "extent": tuple(np.multiply(v["extent"], size)),
                                             "turn_": v["turn"], "vary": v["vary"], "rest_": 0.0, "gain": self.now.lit, "tint": tuple(np.multiply(self.clip.tint, v["brightness"]))},
                            extra={"film_": film_texture(reel, frame)})

    # --- Lasers ---
    def light(self, depsgraph, t=None):
        """[[(points on the set, rgb)] for each laser]."""
        out = output(self.tree, "LuxLasers")
        drawn = [[] for _ in lasers.LASERS]
        if not out:
            return drawn
        sources = [through(k)[0] for k in out.inputs[0].links if k.is_valid]
        sources = [n for n in sources if n and not n.mute]
        now = self.now if t is None else library.Now(self.show, t, self.clip)
        for node in sources:
            if node.bl_idname == "LuxLook":
                self.clip.looks = looks(node.look, self.clip.effect if self.main else None)
                for n in range(len(drawn)):
                    drawn[n] += build.draw(n, now)
            elif node.bl_idname == "LuxPathNode" and node.path:
                for n, strokes in enumerate(paths.light(node.path, depsgraph, now, self.number(node.inputs[0]) * now.lit, len(sources))):
                    drawn[n] += strokes
        return drawn


def through(link):
    """(node, output name) at the start of a link, past any reroute."""
    socket = link.from_socket
    for _ in range(20):
        if socket.node.bl_idname != "NodeReroute":
            return socket.node, socket.name
        if not socket.node.inputs[0].is_linked:
            break
        socket = socket.node.inputs[0].links[0].from_socket
    return None, ""


def looks(text, effect):
    names = [n.strip() for n in text.split(",")]
    if names == ["auto"]:
        own = effect.LASERS if effect else None
        names = own if isinstance(own, list) else [own]
    have = library.look_names()
    return [n if n in have else None for n in names]


def output(tree, kind):
    every = [n for n in tree.nodes if n.bl_idname == kind] if tree else []
    return next((n for n in every if n.select), every[0]) if every else None


def main_effect(clip_object):
    """The effect that moves the cubes and sets the drums: the first one that reaches the projectors."""
    tree = clip_object.lux_clip.graph
    out = output(tree, "LuxProjectors")
    todo, seen = [out] if out else [], set()
    while todo:
        n = todo.pop(0)
        if not n or n.name in seen:
            continue
        seen.add(n.name)
        if n.bl_idname == "LuxEffect" and not n.mute:
            return n
        todo += [through(k)[0] for s in n.inputs if s.bl_idname == "LuxPictureSocket" for k in s.links]
    return None


_films = {}


def film_texture(reel, frame):
    k = id(reel)
    if _films.get(k, (None,))[0] is not frame:
        _films[k] = frame, render.texture(frame.astype(np.float32) / 255, smooth=True, format="RGBA8")
    return _films[k][1]


_footage = {}


def footage_texture(now):
    """The old film that is on at this moment, for the picture."""
    f = now.show.footage
    k = (str(f.file), f.picture(now.seconds_in)) if f and f.cut(now.seconds_in) else None
    if not k:
        return {}
    if k not in _footage:
        _footage.clear()
        grey = np.repeat(f.frame(k[1])[..., None], 4, 2).astype(np.float32) / 255
        _footage[k] = render.texture(grey, smooth=True, format="RGBA8")
    return {"footage": _footage[k]}


class Moment:
    """Everything at the scene's current frame."""

    def __init__(self, scene, show):
        self.scene, self.show, self.t = scene, show, scene.frame_current / FPS
        self.loud = show.loudness()
        show.noir = scene.lux.noir
        from . import api
        objects = api.clips(scene)
        i = show.clips.index(show.clip(self.t))
        self.on = show.start <= self.t < show.length
        self.flash = show.flash(self.t) if self.on else library.Flash()
        self.after = self.change = None
        self.a = Side(self, objects[i], show.clips[i], self.t)
        if self.a.now.changing and i + 1 < len(objects):
            self.after = Side(self, objects[i + 1], show.clips[i + 1], self.t)
            self.change = library.Change(self.a.now)

    def picture(self, view):
        if not self.on:
            return view.finish(view.black())
        if not self.change:
            return view.finish(self.a.picture(view))
        c = self.change
        a, b = self.a.picture(view, c.pose), self.after.picture(view, c.pose)
        values = build.values(self.a.now, self.a.loud)
        return view.finish(view.change(a, b, view.shapes(c.pose, "live"), c.w, c.colour, values))

    def light(self, depsgraph):
        if not self.on:
            return [[] for _ in lasers.LASERS]
        if self.change:
            return [build.crossing(n, self.change) for n in range(len(lasers.LASERS))]
        return self.a.light(depsgraph)


# --- The preview ------------------------------------------------------------------
class Studio:
    def __init__(self):
        self.stale, self.drawn_at, self.show, self.plan = True, None, None, None
        self.views, self.model, self.pictures, self.light = {}, None, {}, [[] for _ in lasers.LASERS]
        self.booth, self.parts, self.flash = None, None, library.Flash()
        self.drawing = False

    def current_show(self, scene):
        """The show as the library knows it, made again only when its timing changes."""
        from . import api, showfile
        plan = json.dumps(showfile.plan(scene), sort_keys=True)
        if plan != self.plan:
            path = Path(bpy.app.tempdir) / "lux-live.toml"
            path.write_text(showfile.toml(json.loads(plan)), encoding="utf-8")
            try:
                self.show = LiveShow(path)
            except SystemExit as e:
                raise ValueError(str(e)) from None
            self.plan = plan
            later(lambda: rig.sync(scene, self.show))  # Blender allows no changes while it draws
        return self.show

    def view(self, name, scale, ss):
        k = name, scale, ss
        if k not in self.views:
            for old in [o for o in self.views if o[0] == name and o[2] == ss]:
                del self.views[old]
            self.views[k] = render.View(name, scale, ss)
        return self.views[k]

    def moment(self, scene):
        return Moment(scene, self.current_show(scene))

    def update(self, scene, depsgraph, force=False):
        """Draw the three pictures and the lasers for the current frame, if anything changed."""
        if self.drawing or not (force or self.stale or self.drawn_at != scene.frame_current):
            return False
        from . import api
        self.drawing = True
        try:
            self.stale, self.drawn_at = False, scene.frame_current
            if not api.clips(scene):
                self.pictures = {}
                return True
            now = self.moment(scene)
            scale = float(scene.lux.quality)
            self.pictures = {v: now.picture(self.view(v, scale, 1)) for v in render.VIEWS}
            self.light = now.light(depsgraph) if scene.lux.lasers else [[] for _ in lasers.LASERS]
            self.flash, self.parts = now.flash, rig.solved(scene, depsgraph, now.show, now.t)
            self.booth = self.booth or render.BoothModel(rig.furniture())
            self.booth.move(rig.body(self.parts), rig.lamps(self.flash, scene.lux.dj_light))
            report(scene, "")
        except Exception as e:  # keep Blender usable, and say what is wrong
            traceback.print_exc()
            report(scene, f"{type(e).__name__}: {e}"[:300])
        finally:
            self.drawing = False
        return True

    def paint(self, scene, matrix, eye, linear=False):
        """The set, lit, into whatever is being drawn."""
        self.model = self.model or render.SetModel()
        if len(self.pictures) < 3:
            self.dark = getattr(self, "dark", None) or render.texture(np.zeros((1, 1, 4)))
        lux = scene.lux
        pictures = self.pictures if len(self.pictures) == 3 else dict.fromkeys(render.VIEWS, self.dark)
        self.model.draw(matrix, eye, pictures, (lux.projector_level,) * 3, lux.room, linear)
        if self.booth:
            self.booth.draw(matrix, eye, 0.05 if lux.dj_light else 0.0, linear)
        if not (self.booth and lux.dj_light):
            self.model.draw(matrix, eye, pictures, (lux.projector_level,) * 3, lux.room, linear, True)
        if lux.lasers and lux.laser_level > 0:
            k = lux.laser_level
            render.draw_lasers(matrix, eye, [[(p, np.multiply(c, k)) for p, c in one] for one in self.light])


_problem = [""]


def report(scene, text):
    if _problem[0] != text:
        _problem[0] = text

        later(lambda: setattr(scene.lux, "problem", text))


def later(do):
    """Do something as soon as Blender allows it."""
    def once():
        try:
            do()
        except ReferenceError:  # the scene is gone
            pass
    bpy.app.timers.register(once, first_interval=0.01)


studio = Studio()


def dirty():
    studio.stale = True
    for window in getattr(bpy.context.window_manager, "windows", ()):
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


def draw_view():
    c = bpy.context
    if not c.scene.lux.active or not c.scene.lux.preview:
        return
    studio.update(c.scene, c.evaluated_depsgraph_get())
    r = c.region_data
    studio.paint(c.scene, r.perspective_matrix, r.view_matrix.inverted().translation, True)


def ready(scene):
    """Put the DJ's moves in place now, when a picture can't wait for them."""
    from . import api
    if api.clips(scene):
        rig.sync(scene, studio.current_show(scene))


def still(scene, matrix, eye, size):
    """The set from any side, as (height, width, 4) bytes, top row first."""
    import gpu
    from gpu.types import GPUFrameBuffer, GPUTexture
    ready(scene)
    studio.update(scene, bpy.context.evaluated_depsgraph_get(), True)
    light, depth = GPUTexture(size, format="RGBA8"), GPUTexture(size, format="DEPTH_COMPONENT32F")
    target = GPUFrameBuffer(depth_slot=depth, color_slots=[light])
    with target.bind():
        target.viewport_set(0, 0, *size)
        target.clear(color=(0.003, 0.003, 0.004, 1), depth=1.0)
        studio.paint(scene, matrix, eye)
        raw = target.read_color(0, 0, *size, 4, 0, "UBYTE")
    raw.dimensions = size[0] * size[1] * 4
    return np.frombuffer(raw, np.uint8).reshape(size[1], size[0], 4)[::-1].copy()


@bpy.app.handlers.persistent
def on_change(scene, depsgraph=None):
    if scene.lux.active and not studio.drawing:
        studio.stale = True


@bpy.app.handlers.persistent
def on_load(*_):
    global _films
    studio.__init__()
    _films = {}
    film.close()
    for scene in bpy.data.scenes:  # shows from before the DJ was there
        if scene.lux.active and not rig.root(scene) and rig._find(scene, "Lux cubes") and scene == bpy.context.scene:
            rig.add(scene)


_handle = []


def register():
    bpy.app.handlers.depsgraph_update_post.append(on_change)
    bpy.app.handlers.load_post.append(on_load)
    _handle.append(bpy.types.SpaceView3D.draw_handler_add(draw_view, (), "WINDOW", "POST_VIEW"))


def unregister():
    for calls, ours in ((bpy.app.handlers.depsgraph_update_post, on_change), (bpy.app.handlers.load_post, on_load)):
        if ours in calls:  # they can be gone already when Blender closes
            calls.remove(ours)
    bpy.types.SpaceView3D.draw_handler_remove(_handle.pop(), "WINDOW")
    film.close()
