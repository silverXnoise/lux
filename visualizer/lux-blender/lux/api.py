"""Everything that can be done to a show. The panels, the nodes and the MCP all use these."""

import json
import math
from pathlib import Path

import bpy
import numpy as np

import library
import stage

from . import core, nodes, showfile, studio

FPS = library.FPS
_busy = [0]


class quiet:
    """Hold back retiming while many things change at once."""

    def __enter__(self):
        _busy[0] += 1

    def __exit__(self, *_):
        _busy[0] -= 1


def busy():
    return _busy[0] > 0


# --- Finding things -----------------------------------------------------------
def lux_scene():
    s = bpy.context.scene
    if s and s.lux.active:
        return s
    return next((s for s in bpy.data.scenes if s.lux.active), None)


def collection(scene, name):
    got = next((c for c in scene.collection.children if c.name.split(".")[0] == name), None)
    if not got:
        got = bpy.data.collections.new(name)
        scene.collection.children.link(got)
    return got


def clips(scene):
    where = next((c for c in scene.collection.children if c.name.split(".")[0] == "Lux clips"), None)
    return sorted((o for o in where.objects if o.lux_clip.is_clip), key=lambda o: (o.lux_clip.order, o.name)) if where else []


def current(scene):
    every = clips(scene)
    return every[max(0, min(scene.lux.clip, len(every) - 1))] if every else None


def clip_at(scene, which):
    """A clip by number, counting from 1, or the one that is chosen."""
    every = clips(scene)
    if which is None:
        got = current(scene)
        if not got:
            raise ValueError("The show has no clips yet.")
        return got
    if not 1 <= int(which) <= len(every):
        raise ValueError(f"There is no clip {which}. The show has {len(every)}.")
    return every[int(which) - 1]


# --- Clips --------------------------------------------------------------------
def fill(obj, data):
    """Give a clip an effect, its nodes, and any of the settings a show file can hold."""
    c = obj.lux_clip
    old, name = c.graph, data.get("effect")
    tree = bpy.data.node_groups.new(f"Lux {name or 'clip'}", nodes.TREE)
    tree.use_fake_user = False
    tree.owner = obj
    c.graph = tree
    if old:
        bpy.data.node_groups.remove(old)
    out, beams = tree.nodes.new("LuxProjectors"), tree.nodes.new("LuxLasers")
    out.location, beams.location = (420, 120), (420, -120)
    e = library.effect(name) if name else None
    if e:
        node = tree.nodes.new("LuxEffect")
        node.location = (60, 200)
        node.effect = name
        node.rebuild()
        tree.links.new(node.outputs[0], out.inputs[0])
        for k, v in data.get("settings", {}).items():
            if k not in e.SETTINGS:
                raise ValueError(f"{name} has no setting called {k}. It has: {', '.join(e.SETTINGS) or 'none'}")
            obj[nodes.key(node, k)] = tuple(map(float, v)) if hasattr(v, "__len__") else float(v)
    look = tree.nodes.new("LuxLook")
    look.location = (60, -160)
    looks = data.get("lasers", "auto" if e else "none")
    look.look = ", ".join(x or "none" for x in looks) if isinstance(looks, list) else looks or "none"
    tree.links.new(look.outputs[0], beams.inputs[0])
    if e:
        level = data.get("laser_level", e.LASER_LEVEL)
        c.laser_from, c.laser_to = level if isinstance(level, (list, tuple)) else (level, level)
        c.laser_one, c.laser_two = data.get("laser_colours", e.LASER_COLOURS)
        c.flash = data.get("flash", e.FLASH)
        if not c.label:
            c.label = name


def timing(obj, data):
    c = obj.lux_clip
    c.exact = json.dumps({k: data[k] for k in ("at", "bars") if k in data})
    c.bars = data.get("bars", 8)
    c.pinned, c.at = "at" in data, data.get("at", 0)
    c.ripple, c.glitch = data.get("ripple", 0), data.get("glitch", 0)
    for k in ("kicks", "snares", "notes", "ripple_hits", "glitch_hits"):
        v = data.get(k, "auto")
        setattr(c, k, json.dumps(v) if isinstance(v, list) else v)
    c.breath_track, c.loop = data.get("breath") == "track", data.get("loop", False)
    c.follow, c.level = data.get("level") is None, data.get("level", 0.68)
    c.hue, c.tint = data.get("hue", 0), data.get("tint", (1, 1, 1))
    c.fade_in, c.fade_out, c.dark_end = (data.get(k, 0) for k in ("fade_in", "fade_out", "dark_end"))
    age = data.get("age", 0)
    c.age_from, c.age_to = age if isinstance(age, (list, tuple)) else (age, age)
    c.reveal, c.reveal_style, c.reveal_colour, c.dj = (data.get(k, v) for k, v in (("reveal", ""), ("reveal_style", "frame"), ("reveal_colour", (1, 1, 1)), ("dj", library.performer.USUAL)))
    c.transition = data.get("transition", "none")
    if c.transition != "none":
        kind = library.transition(c.transition)
        c.transition_seconds = data.get("transition_seconds", kind.SECONDS)
        c.own_transition_colour = "transition_colour" in data
        c.transition_colour = data.get("transition_colour", kind.COLOUR)


def add_clip(scene, data, at=None):
    """A new clip, at the end or before clip number `at` (from 0)."""
    every = clips(scene)
    if data.get("effect") and data["effect"] not in library.effect_names():
        raise ValueError(f"There is no effect called {data['effect']}. Choose from: {', '.join(library.effect_names())}")
    with quiet():
        obj = bpy.data.objects.new(data.get("effect") or "clip", None)
        obj.empty_display_size = 0.15
        obj.lock_location = (True,) * 3
        collection(scene, "Lux clips").objects.link(obj)
        obj.lux_clip.is_clip = True
        obj.lux_clip.label = data.get("name", "")
        fill(obj, data)
        timing(obj, data)
        every.insert(len(every) if at is None else at, obj)
        renumber(every)
    return obj


def renumber(every):
    for i, o in enumerate(every):
        o.lux_clip.order = i
        o.name = f"Clip {i + 1:03} {o.lux_clip.label}"
        o.location = (-3.9 + 0.2 * (i % 40), 2.2 + 0.25 * (i // 40), -0.6)


def remove_clip(scene, obj):
    tree, was = obj.lux_clip.graph, obj.animation_data and obj.animation_data.action
    bpy.data.objects.remove(obj)
    if tree and tree.owner is None:
        bpy.data.node_groups.remove(tree)
    if was and not was.users:
        bpy.data.actions.remove(was)
    renumber(clips(scene))
    scene.lux.clip = max(0, min(scene.lux.clip, len(clips(scene)) - 1))
    retime(scene)


def copy_clip(scene, obj):
    new = obj.copy()
    if obj.animation_data and obj.animation_data.action:
        new.animation_data.action = obj.animation_data.action.copy()
    tree = obj.lux_clip.graph.copy()
    new.lux_clip.graph, tree.owner = tree, new
    collection(scene, "Lux clips").objects.link(new)
    every = [o for o in clips(scene) if o != new]
    every.insert(every.index(obj) + 1, new)
    with quiet():
        new.lux_clip.pinned = False
        renumber(every)
    retime(scene)
    return new


def move_clip(scene, obj, by):
    every = clips(scene)
    i = every.index(obj)
    j = max(0, min(len(every) - 1, i + by))
    every.insert(j, every.pop(i))
    renumber(every)
    with quiet():
        scene.lux.clip = j
    retime(scene)


def set_effect(obj, name):
    """Change a clip's effect, and keep its timing."""
    if name not in library.effect_names():
        raise ValueError(f"There is no effect called {name}. Choose from: {', '.join(library.effect_names())}")
    e, main, c = library.effect(name), studio.main_effect(obj), obj.lux_clip
    if main:
        main.effect = name
        main.rebuild()
    else:
        tree = c.graph
        node = tree.nodes.new("LuxEffect")
        node.location = (60, 200)
        node.effect = name
        node.rebuild()
        out = studio.output(tree, "LuxProjectors")
        tree.links.new(node.outputs[0], out.inputs[0])
    level = e.LASER_LEVEL
    c.laser_from, c.laser_to = level if isinstance(level, (list, tuple)) else (level, level)
    c.laser_one, c.laser_two = e.LASER_COLOURS
    c.flash, c.label = e.FLASH, name
    studio.dirty()


def select(scene):
    """Make the chosen clip Blender's active object, so its keyframes show, and go to it."""
    if busy():
        return
    obj = current(scene)
    if not obj or bpy.context.scene != scene:
        return
    if bpy.context.mode == "OBJECT" and obj.name in bpy.context.view_layer.objects:
        for o in bpy.context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
    a, b = span(scene, obj)
    if not a <= scene.frame_current < b:
        scene.frame_set(a)
    studio.dirty()


def span(scene, obj):
    """First frame of a clip, and the first one after it."""
    show = studio.studio.current_show(scene)
    c = show.clips[clips(scene).index(obj)]
    return math.ceil(c.start * FPS - 1e-6), math.ceil((c.start + c.bars * c.BAR) * FPS - 1e-6)


def retime(scene):
    """After a change to the timing: the list, the markers and the length of the timeline."""
    every = clips(scene)
    rows = scene.lux.clips
    while len(rows) < len(every):
        rows.add()
    while len(rows) > len(every):
        rows.remove(len(rows) - 1)
    for m in [m for m in scene.timeline_markers if m.name.startswith("♪")]:
        scene.timeline_markers.remove(m)
    if not every:
        return
    try:
        show = studio.studio.current_show(scene)
    except ValueError as e:
        scene.lux.problem = str(e)
        return
    for o, c, row in zip(every, show.clips, rows):
        first = math.ceil(c.start * FPS - 1e-6)
        if o.lux_clip.first not in (-1, first):
            shift(every, o, first - o.lux_clip.first)
        if o.lux_clip.first != first:
            o.lux_clip.first = first
        row.name, row.text = o.lux_clip.label, f"{c.start // 60:.0f}:{c.start % 60:04.1f}"
        scene.timeline_markers.new("♪ " + o.lux_clip.label, frame=math.ceil(c.start * FPS - 1e-6))
    scene.frame_start, scene.frame_end = 0, max(1, int(show.length * FPS) - 1)
    studio.dirty()


def shift(every, obj, by):
    """Keyframes go where their clip goes, and so do those of laser paths that only this clip uses."""
    mine = lambda o: {n.path for n in o.lux_clip.graph.nodes if n.bl_idname == "LuxPathNode" and n.path} if o.lux_clip.graph else set()
    for o in [obj, *(p for p in mine(obj) if not any(p in mine(x) for x in every if x != obj))]:
        for bag in nodes._bags(o):
            for f in bag.fcurves:
                for p in f.keyframe_points:
                    p.co.x += by
                    p.handle_left.x += by
                    p.handle_right.x += by


# --- Shows ----------------------------------------------------------------------
def shows():
    """Every whole show that can be loaded: {name: path}."""
    order = {"alma": 0, "nowhere": 1, "drive": 2}
    return {p.stem: p for p in sorted(core.SHOWS.glob("*.toml"), key=lambda p: (order.get(p.stem, 9), p.stem))}


def presets():
    """Ready-made parts of shows: {name: path}."""
    return {p.stem: p for p in sorted(core.PRESETS.glob("*.toml"))}


def load(scene, path, replace=True):
    """Open a show file or a preset. Returns how many clips it added."""
    data = showfile.read(path)
    x = scene.lux
    if replace:
        with quiet():
            for o in clips(scene):
                remove_clip(scene, o)
            x.name, x.bpm, x.start, x.end = data.get("name", Path(path).stem), data.get("bpm", 120), data.get("start", 0), data.get("end", 0)
            x.exact = json.dumps({k: data[k] for k in ("bpm", "start", "end") if k in data})
            x.track = data.get("track", "")
            x.quiet, x.loud = data.get("loudness", (-53, -25))
            x.noir = data.get("noir", 0)
            x.drums = json.dumps(data["drums"]) if "drums" in data else ""
            x.footage = json.dumps(data["footage"]) if "footage" in data else ""
            x.clip = 0
    first = len(clips(scene))
    with quiet():
        for c in data["clips"]:
            showfile.dress(scene, add_clip(scene, c), c)
    if replace:
        music(scene)
        scene.frame_set(0)
    with quiet():
        x.clip = 0 if replace else first
    retime(scene)
    for o, c in zip(clips(scene)[first:], data["clips"]):
        if "keys" in c:
            showfile.animate(o, c, span(scene, o)[0])
    select(scene)
    return len(data["clips"])


def save_preset(scene, objects, name, about=""):
    path = core.PRESETS / (bpy.path.clean_name(name).strip("_").lower() + ".toml")
    if path.exists():
        raise ValueError(f"There is already a preset called {path.stem}.")
    data = {"name": name, "about": about, "clips": [{"name": o.lux_clip.label, **{k: v for k, v in showfile.clip_data(o).items() if k != "at"}, **showfile.extras(o)} for o in objects]}
    path.write_text(showfile.toml(data), encoding="utf-8", newline="\n")
    return path


def music(scene):
    """The track on Blender's own timeline, so it plays and scrubs with the show."""
    edit = scene.sequence_editor or scene.sequence_editor_create()
    for s in [s for s in edit.strips if s.name == "Lux track"]:
        edit.strips.remove(s)
    track = bpy.path.abspath(scene.lux.track) if scene.lux.track else ""
    if track and Path(track).exists():
        edit.strips.new_sound("Lux track", track, 1, 0)
        scene.sync_mode = "AUDIO_SYNC"
        scene.use_audio_scrub = True
    scene.render.use_sequencer = False


# --- Videos ----------------------------------------------------------------------
def add_film(obj, path, way=None):
    """Put a video on the projectors for this clip. Lux chooses the mapping unless `way` says."""
    tree = obj.lux_clip.graph
    out = studio.output(tree, "LuxProjectors")
    if not Path(path).exists():
        raise ValueError(f"There is no file at {path}")
    node = next((n for n in tree.nodes if n.bl_idname == "LuxFilm"), None)
    if not node:
        node = tree.nodes.new("LuxFilm")
        node.location = (60, 480)
    with quiet():
        node.path = str(path)
    if way:
        node.map_it(way)
    if not node.outputs[0].is_linked:
        tree.links.new(node.outputs[0], out.inputs[0])
    studio.dirty()
    retime(obj.users_scene[0])
    return node


# --- Lasers ----------------------------------------------------------------------
def add_path(obj, path_object, colour=None):
    """Send a curve or mesh to the lasers for this clip."""
    tree = obj.lux_clip.graph
    path_object.lux_path.is_path = True
    if colour:
        path_object.lux_path.colour = colour
    got = next((n for n in tree.nodes if n.bl_idname == "LuxPathNode" and n.path == path_object), None)
    if got:
        return got
    node = tree.nodes.new("LuxPathNode")
    node.path = path_object
    node.location = (60, -260 - 330 * sum(n.bl_idname == "LuxPathNode" for n in tree.nodes))
    tree.links.new(node.outputs[0], studio.output(tree, "LuxLasers").inputs[0])
    studio.dirty()
    return node


def new_curve(scene, name, lines, smooth=False, cyclic=False):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.resolution_u = 8
    for line in lines:
        s = data.splines.new("BEZIER" if smooth else "POLY")
        if smooth:
            s.bezier_points.add(len(line) - 1)
            for p, at in zip(s.bezier_points, line):
                p.co, p.handle_left_type, p.handle_right_type = at, "AUTO", "AUTO"
        else:
            s.points.add(len(line) - 1)
            for p, at in zip(s.points, line):
                p.co = (*at, 1)
        s.use_cyclic_u = cyclic
    obj = bpy.data.objects.new(name, data)
    collection(scene, "Lux laser paths").objects.link(obj)
    return obj


def on_the_wall(points):
    """Points given as (x, z) metres, laid straight back onto the cubes."""
    out = []
    for x, z in points:
        far = float(np.ravel(stage.first_hit(np.array([x, -10.0, z]), np.array([[0.0, 1.0, 0.0]]))[0])[0])
        out.append((x, far - 10.0 if math.isfinite(far) else stage.IMAGE_Y, z))
    return np.array(out)

# --- More, for the panels and the MCP ------------------------------------------------
def set_track(scene, path):
    """New music: set how loud counts as bright from the track itself."""
    if not Path(path).exists():
        raise ValueError(f"There is no file at {path}")
    with quiet():
        scene.lux.track = str(path)
    music(scene)
    if clips(scene):
        retime(scene)


def path_from_edges(scene, obj, edges):
    from . import paths
    m = np.array(obj.matrix_world)
    points = np.array([v.co for v in obj.data.vertices]) @ m[:3, :3].T + m[:3, 3]
    return new_curve(scene, "Laser path", paths.chains(points, edges))


def swap_keeping(node, name):
    """Another effect on this node, with the settings both have kept as they are."""
    owner = node.id_data.owner
    kept = {k: owner[k] for k in owner.keys() if k.startswith(node.uid + ".")}
    kept = {k: tuple(v) if hasattr(v, "__len__") else v for k, v in kept.items()}
    node.effect = name
    for k, v in kept.items():
        if k in owner:
            owner[k] = v
    studio.dirty()


def slug(name):
    import re
    return re.sub(r"\W+", "_", name.strip().lower()).strip("_")


def new_effect(old, name, files):
    """A copy of an effect under a new name, with changed code."""
    import shutil
    name = slug(name)
    folder = core.CUBE_WALL / "effects" / name
    if not name or name[0].isdigit():
        raise ValueError("Give the effect a name that starts with a letter.")
    if folder.exists():
        raise ValueError(f"There is already an effect called {name}.")
    if old not in library.effect_names():
        raise ValueError(f"There is no effect called {old}.")
    folder.mkdir()
    try:
        for f in ("effect.py", "picture.glsl"):
            shutil.copy(core.CUBE_WALL / "effects" / old / f, folder / f)
        write_effect(name, files)
    except Exception:
        shutil.rmtree(folder)
        raise
    return name


def write_effect(name, files):
    """Change an effect's code. If the new code doesn't work, the old code goes back."""
    from . import ops
    folder = core.CUBE_WALL / "effects" / name
    if not folder.is_dir():
        raise ValueError(f"There is no effect called {name}.")
    old = {f: (folder / f).read_text(encoding="utf-8") for f in files}
    try:
        for f, text in files.items():
            (folder / f).write_text(text, encoding="utf-8", newline="\n")
        ops.reload_effect(name)
    except Exception as e:
        for f, text in old.items():
            (folder / f).write_text(text, encoding="utf-8", newline="\n")
        library._effects.pop(name, None)
        raise ValueError(f"That code doesn't work, so the effect stays as it was. {e}") from None
