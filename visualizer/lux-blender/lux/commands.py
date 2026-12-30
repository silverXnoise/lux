"""What the MCP server can ask of Blender. Each function takes and returns plain values."""

import base64
import json
import math
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

import library
import stage

from . import api, author, core, export, film, link, mapping, nodes, paths, props, render, setup, showfile, studio

ALL, CHANGES = {}, set()


def command(changes=False):
    def add(f):
        ALL[f.__name__] = f
        if changes:
            CHANGES.add(f.__name__)
        return f
    return add


def scene():
    s = api.lux_scene()
    if not s:
        raise ValueError("There is no Lux show in Blender yet. Use new_show first.")
    if bpy.context.window and bpy.context.window.scene != s:
        bpy.context.window.scene = s
    return s


def plain(v):
    return [round(float(x), 4) for x in v] if hasattr(v, "__len__") and not isinstance(v, str) else round(v, 4) if isinstance(v, float) else v


# --- Reading ---------------------------------------------------------------------
def about_clip(s, obj, full=False):
    c, main, every = obj.lux_clip, studio.main_effect(obj), api.clips(s)
    a, b = api.span(s, obj)
    out = {"clip": every.index(obj) + 1, "name": c.label, "effect": main.effect if main else None, "starts": round(a / api.FPS, 2), "seconds": round((b - a) / api.FPS, 2), "bars": plain(c.bars)}
    if not full:
        return out
    out["settings"] = {k: plain(obj[nodes.key(main, k)]) for k in library.effect(main.effect).SETTINGS if nodes.key(main, k) in obj} if main else {}
    out["look"] = {k: plain(getattr(c, k)) for k in LOOK}
    out["timing"] = {k: plain(getattr(c, k)) for k in TIMING}
    out["nodes"] = [node(n, obj) for n in c.graph.nodes]
    out["links"] = [[k.from_node.name, k.from_socket.name, k.to_node.name, k.to_socket.name] for k in c.graph.links]
    out["keyframes"] = {f.data_path: [[round(p.co.x / api.FPS, 3), plain(float(p.co.y))] for p in f.keyframe_points] for bag in nodes._bags(obj) for f in bag.fcurves}
    return out


LOOK = ("hue", "tint", "flash", "follow", "level", "laser_from", "laser_to", "laser_one", "laser_two", "fade_in", "fade_out", "dark_end", "loop", "age_from", "age_to", "ripple", "glitch")
TIMING = ("bars", "pinned", "at", "transition", "transition_seconds", "kicks", "snares", "notes", "ripple_hits", "glitch_hits", "breath_track", "reveal", "reveal_style", "reveal_colour", "dj")


def node(n, obj):
    out = {"name": n.name, "kind": n.bl_label, "values": {k.split(".", 1)[1]: plain(v) for k, v in obj.items() if k.startswith(n.uid + ".")}}
    for k in ("effect", "path", "way", "why", "mode", "pick", "look", "shape", "op", "progress"):
        if hasattr(n, k):
            v = getattr(n, k)
            out[k] = v.name if isinstance(v, bpy.types.Object) else v
    return out


@command()
def state():
    s = api.lux_scene()
    if not s:
        return {"show": None, "shows": list(api.shows()), "presets": list(api.presets())}
    x = s.lux
    every = api.clips(s)
    here = api.current(s)
    return {"show": x.name, "file": bpy.data.filepath, "bpm": plain(x.bpm), "first_beat": plain(x.start), "track": x.track, "seconds": round(s.frame_end / api.FPS, 2),
            "time": round(s.frame_current / api.FPS, 2), "playing": bool(bpy.context.screen and bpy.context.screen.is_animation_playing), "chosen_clip": every.index(here) + 1 if here else None,
            "clips": [about_clip(s, o) for o in every], "live_in_beam": export.live.on, "building": export.maker.message if export.maker.busy else None, "built": export.maker.result,
            "problem": x.problem or None, "noir": plain(x.noir), "shows": list(api.shows()), "presets": list(api.presets()), "mode": bpy.context.mode}


@command()
def clip(clip=None):
    s = scene()
    return about_clip(s, api.clip_at(s, clip), True)


@command()
def effects(name=None):
    if name:
        e = library.effect(name)
        folder = core.CUBE_WALL / "effects" / name
        return {"name": name, "about": e.ABOUT, "settings": {k: {"value": plain(v), "about": nodes.about(name, k)} for k, v in e.SETTINGS.items()},
                "lasers": e.LASERS, "moves_cubes": bool(e.pose), "code": {f: (folder / f).read_text(encoding="utf-8") for f in ("effect.py", "picture.glsl")}}
    return {"dj_reveals": library.REVEAL_STYLES, "dj_moves": library.performer.ABOUT, "effects": {n: library.effect(n).ABOUT for n in library.effect_names()}, "laser_looks": {n: getattr(library.look(n), "ABOUT", "") for n in library.look_names()},
            "transitions": {n: getattr(library.transition(n), "ABOUT", "") for n in library.transition_names()}}


# --- Shows --------------------------------------------------------------------------
@command(True)
def new_show(name="My show", bpm=120, first_beat=0, track=None):
    s = setup.build(name)
    with api.quiet():
        s.lux.name, s.lux.bpm, s.lux.start = name, bpm, first_beat
    if track:
        api.set_track(s, track)
    return state()


@command(True)
def load(name, add=False):
    s = api.lux_scene()
    if not s:
        if add:
            raise ValueError("There is no show to add it to.")
        s = setup.build()
    s = scene()
    every = {**api.shows(), **api.presets()}
    if name not in every:
        raise ValueError(f"There is nothing called {name}. Choose from: {', '.join(every)}")
    api.load(s, every[name], replace=not add)
    return state()


@command(True)
def show_settings(**values):
    s = scene()
    names = {"name": "name", "bpm": "bpm", "first_beat": "start", "end": "end", "noir": "noir", "quiet": "quiet", "loud": "loud", "dj_light": "dj_light"}
    if "track" in values:
        api.set_track(s, values.pop("track"))
    for k, v in values.items():
        setattr(s.lux, names[k], v)
    api.retime(s)
    return state()


@command(True)
def save_preset(name, clip=None, count=1, about=""):
    s = scene()
    i = api.clips(s).index(api.clip_at(s, clip))
    return str(api.save_preset(s, api.clips(s)[i:i + count], name, about))


@command()
def save_file(path=None):
    if not path and not bpy.data.filepath:
        raise ValueError("This .blend has no name yet. Give a path, or ask the user to save it.")
    if path and Path(path).exists() and Path(path) != Path(bpy.data.filepath or "."):
        raise ValueError(f"{path} is already there. Choose another name.")
    bpy.ops.wm.save_as_mainfile(filepath=path or bpy.data.filepath)
    return bpy.data.filepath


# --- Clips -------------------------------------------------------------------------------
@command(True)
def add_clip(effect=None, bars=4, before=None, settings=None, name="", **more):
    s = scene()
    data = {"bars": bars, "name": name, **more, **({"effect": effect} if effect else {}), **({"settings": settings} if settings else {})}
    at = None if before is None else max(0, int(before) - 1)
    obj = api.add_clip(s, data, at)
    api.retime(s)
    s.lux.clip = api.clips(s).index(obj)
    return about_clip(s, obj, True)


@command(True)
def arrange(clip, do, to=None):
    s = scene()
    obj = api.clip_at(s, clip)
    if do == "remove":
        api.remove_clip(s, obj)
    elif do == "copy":
        api.copy_clip(s, obj)
    elif do == "move":
        api.move_clip(s, obj, int(to) - int(clip))
    else:
        raise ValueError("Use remove, copy or move.")
    return [about_clip(s, o) for o in api.clips(s)]


@command(True)
def change_clip(clip=None, effect=None, settings=None, node=None, **values):
    s = scene()
    obj = api.clip_at(s, clip)
    if effect:
        api.set_effect(obj, effect)
    main = obj.lux_clip.graph.nodes[node] if node else studio.main_effect(obj)
    for k, v in (settings or {}).items():
        name = nodes.key(main, k) if main else k
        if name not in obj:
            have = [n.split(".", 1)[1] for n in obj.keys() if main and n.startswith(main.uid + ".")]
            raise ValueError(f"There is no setting called {k}. It has: {', '.join(have) or 'none'}")
        obj[name] = tuple(map(float, v)) if hasattr(v, "__len__") else float(v)
    with api.quiet():
        for k, v in values.items():
            if k not in LOOK + TIMING + ("name", "own_transition_colour", "transition_colour"):
                raise ValueError(f"A clip has no {k}.")
            setattr(obj.lux_clip, "label" if k == "name" else k, v)
    obj.update_tag()
    api.retime(s)
    return about_clip(s, obj, True)


@command(True)
def keyframes(setting, keys, clip=None, node=None, smooth=True, replace=True):
    """keys: [[seconds from the clip's start, value], ...]"""
    s = scene()
    obj = api.clip_at(s, clip)
    a, _ = api.span(s, obj)
    main = obj.lux_clip.graph.nodes[node] if node else studio.main_effect(obj)
    if main and nodes.key(main, setting) in obj:
        path = f'["{nodes.key(main, setting)}"]'
    elif setting in LOOK:
        path = f"lux_clip.{setting}"
    else:
        raise ValueError(f"There is no setting called {setting} to keyframe.")
    if replace:
        for bag in nodes._bags(obj):
            for f in [f for f in bag.fcurves if f.data_path == path]:
                bag.fcurves.remove(f)
    for t, v in keys:
        if path[0] == "[":
            obj[path[2:-2]] = tuple(map(float, v)) if hasattr(v, "__len__") else float(v)
        else:
            setattr(obj.lux_clip, setting, v)
        obj.keyframe_insert(path, frame=a + t * api.FPS)
    for bag in nodes._bags(obj):
        for f in bag.fcurves:
            if f.data_path == path:
                for p in f.keyframe_points:
                    p.interpolation = "BEZIER" if smooth else "LINEAR"
    studio.dirty()
    return about_clip(s, obj, True)["keyframes"]


# --- Nodes -----------------------------------------------------------------------------------
KINDS = {n.bl_label: n.bl_idname for group in nodes.NODES.values() for n in group}


@command(True)
def edit_nodes(clip=None, add=(), connect=(), disconnect=(), remove=()):
    """add: [{kind, name, ...fields, values}], connect: [[from node, output, to node, input], ...]"""
    s = scene()
    obj = api.clip_at(s, clip)
    tree = obj.lux_clip.graph
    for name in remove:
        tree.nodes.remove(tree.nodes[name])
    for i, item in enumerate(add):
        item = dict(item)
        kind = item.pop("kind")
        if kind not in KINDS:
            raise ValueError(f"There is no node called {kind}. Choose from: {', '.join(KINDS)}")
        n = tree.nodes.new(KINDS[kind])
        n.location = (-240 - 30 * i, 260 - 190 * i)
        values = item.pop("values", {})
        if "name" in item:
            n.name = item.pop("name")
        for k, v in item.items():
            if k not in ("effect", "path", "way", "mode", "pick", "look", "shape", "op", "tint", "loop"):
                raise ValueError(f"A node has no {k}.")
            setattr(n, k, bpy.data.objects[v] if k == "path" and kind == "Laser path" else v)
        for k, v in values.items():
            if nodes.key(n, k) not in obj:
                raise ValueError(f"{kind} has no value called {k}.")
            obj[nodes.key(n, k)] = tuple(map(float, v)) if hasattr(v, "__len__") else float(v)
    for a, out, b, into in connect:
        tree.links.new(find(tree.nodes[a].outputs, out), find(tree.nodes[b].inputs, into))
    for a, out, b, into in disconnect:
        for k in [k for k in tree.links if (k.from_node.name, k.from_socket.name, k.to_node.name, k.to_socket.name) == (a, out, b, into)]:
            tree.links.remove(k)
    api.retime(s)
    return about_clip(s, obj, True)


def find(sockets, name):
    got = next((x for x in sockets if x.name.lower() == str(name).lower() or getattr(x, "setting", None) == name), None)
    if not got:
        raise ValueError(f"There is no socket called {name}. Choose from: {', '.join(x.name for x in sockets)}")
    return got


# --- Videos, paths, code ---------------------------------------------------------------------------
@command(True)
def add_video(path, clip=None, mapping=None):
    s = scene()
    obj = api.clip_at(s, clip)
    n = api.add_film(obj, path, mapping)
    return {"node": n.name, "mapping": n.way, "why": n.why, "others": [k for k in globals()["mapping"].WAYS if k != n.way]}


@command(True)
def laser_path(points=None, object=None, clip=None, name="Laser path", on_wall=True, smooth=False, closed=False, colour=None, **values):
    """points: [[x, z], ...] on the wall, or [[x, y, z], ...] in the air, in metres; or the name of an object already in the scene."""
    s = scene()
    obj = api.clip_at(s, clip)
    if object:
        if object not in bpy.data.objects:
            raise ValueError(f"There is no object called {object}.")
        path = bpy.data.objects[object]
        if path.type not in {"CURVE", "MESH", "FONT", "SURFACE"}:
            raise ValueError(f"{object} has no lines to follow. Use a curve or a mesh.")
    else:
        if not points or len(points) < 2:
            raise ValueError("Give at least two points.")
        lines = api.on_the_wall(points) if len(points[0]) == 2 else np.array(points, float)
        path = api.new_curve(s, name, [lines], smooth, closed)
    api.add_path(obj, path, colour)
    for k, v in values.items():
        if k not in ("level", "start", "end", "motion", "bars", "length", "laser", "air"):
            raise ValueError(f"A path has no {k}.")
        setattr(path.lux_path, k, v)
    studio.dirty()
    return {"path": path.name, "clip": about_clip(s, obj)["clip"]}


def big_cube():
    i = int(np.argmax(np.asarray(stage.HI)[:, 2] - np.asarray(stage.LO)[:, 2]))
    return {"x": plain([stage.LO[i][0], stage.HI[i][0]]), "z": plain([stage.LO[i][2], stage.HI[i][2]]), "front_y": plain(float(stage.LO[i][1]))}


@command(True)
def scene_layer(do, clip=None, node=None):
    """A layer built in Blender: new makes its scene and connects it, render draws it, open goes to it."""
    s = scene()
    obj = api.clip_at(s, clip)
    tree = obj.lux_clip.graph
    n = tree.nodes[node] if node else next((n for n in tree.nodes if n.bl_idname == "LuxLayer"), None)
    if do == "new":
        if not n:
            n = tree.nodes.new("LuxLayer")
            n.location = (60, 480)
            out = studio.output(tree, "LuxProjectors")
            if not out.inputs[0].is_linked:
                tree.links.new(n.outputs[0], out.inputs[0])
        author.new(obj, n)
    elif not n or not n.scene:
        raise ValueError("This clip has no Blender scene yet.")
    elif do == "render":
        author.start(obj, n)
    elif do == "open":
        bpy.context.window.scene = n.scene
    return {"node": n.name, "scene": n.scene.name, "progress": n.progress, "frames": [n.scene.frame_start, n.scene.frame_end], "connected": n.outputs[0].is_linked}


@command()
def geometry():
    """What could be a laser path."""
    s = scene()
    graph = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in s.objects:
        if o.type in {"CURVE", "MESH", "FONT", "SURFACE"} and not o.name.startswith(("Lux cubes", "Lux deck", "DJ")):
            found = paths.lines(o, graph)
            out.append({"name": o.name, "type": o.type, "lines": len(found), "metres": round(sum(float(np.linalg.norm(np.diff(x, axis=0), axis=1).sum()) for x in found), 2), "in_use": o.lux_path.is_path})
    return {"objects": out, "wall": {"x": [-round(stage.WIDTH / 2, 2), round(stage.WIDTH / 2, 2)], "z": [0, round(stage.HEIGHT, 2)]}, "cube": stage.CELL, "big_cube": big_cube()}


@command(True)
def effect_code(name, picture=None, settings=None, copy_of=None):
    files = {k: v for k, v in {"picture.glsl": picture, "effect.py": settings}.items() if v}
    if copy_of:
        return api.new_effect(copy_of, name, files)
    api.write_effect(name, files)
    return name


# --- Looking ---------------------------------------------------------------------------------------
@command()
def go(time=None, clip=None):
    s = scene()
    if clip is not None:
        s.lux.clip = api.clips(s).index(api.clip_at(s, clip))
        if time is None:
            s.frame_set(api.span(s, api.current(s))[0])
    if time is not None:
        s.frame_set(round(float(time) * api.FPS))
    return round(s.frame_current / api.FPS, 2)


@command()
def play(on=True):
    playing = bpy.context.screen.is_animation_playing
    if bool(on) != playing:
        bpy.ops.screen.animation_play()
    return bool(on)


@command()
def look(times=None, view="Front", size=(960, 540)):
    """Stills, as PNG files. view: Front, Audience, Close, or front, left, right for a projector's own picture."""
    s = scene()
    was, out = s.frame_current, []
    studio.ready(s)
    try:
        for t in times or [s.frame_current / api.FPS]:
            s.frame_set(round(float(t) * api.FPS))
            graph = bpy.context.evaluated_depsgraph_get()
            if view in render.VIEWS:
                studio.studio.update(s, graph, True)
                picture = studio.studio.view(view, float(s.lux.quality), 1).read()
            else:
                cam = s.objects.get(view) or next((o for o in s.objects if o.type == "CAMERA" and o.name.startswith(view)), None)
                if not cam:
                    raise ValueError(f"There is no camera called {view}. Use Front, Audience or Close.")
                w, h = size
                matrix = cam.calc_matrix_camera(graph, x=w, y=h) @ cam.matrix_world.inverted()
                picture = studio.still(s, matrix, cam.matrix_world.translation, (w, h))
            out.append(png(picture))
    finally:
        s.frame_set(was)
    if studio._problem[0]:
        raise ValueError(studio._problem[0])
    return out


def png(a):
    """A PNG as base64."""
    import struct
    import zlib
    h, w = a.shape[:2]
    rows = np.zeros((h, w * 3 + 1), np.uint8)
    rows[:, 1:] = a[..., :3].reshape(h, -1)
    part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return base64.b64encode(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows.tobytes(), 4)) + part(b"IEND", b"")).decode()


# --- Beam --------------------------------------------------------------------------------------------
@command()
def live(on=True):
    """Only the sending. The MCP server opens Beam itself, so Blender doesn't wait for it."""
    path = export.live_file()
    export.live.start() if on else export.live.stop()
    return {"on": export.live.on, "file": str(path)}


@command()
def build():
    return str(export.maker.start(scene()))


@command()
def building():
    m = export.maker
    return {"busy": m.busy, "message": m.message, "done": round(m.done, 3), "error": m.error or None, "result": m.result}


@command()
def stop_building():
    if export.maker.busy:
        export.maker.stop()
    return building()


# --- Working together ----------------------------------------------------------------------------------
@command()
def guide(title="", text="", choices=(), steps=()):
    """Shows a step in the Lux tab, with buttons to answer."""
    s = scene()
    x = s.lux
    link._answers.clear()
    x.guide_title, x.guide_text, x.guide_choices, x.guide_note = title, text, json.dumps(list(choices)), ""
    x.guide_steps.clear()
    for item in steps:
        row = x.guide_steps.add()
        row.text, row.state = item["text"], item.get("state", "todo")
    export.redraw()
    return True


@command()
def answer():
    return link.take_answer()


_before = [None]


def picture_of_it():
    s = api.lux_scene()
    if not s:
        return {}
    out = {"show": {k: plain(getattr(s.lux, k)) for k in ("name", "bpm", "start", "end", "track", "noir", "quiet", "loud")}}
    for o in api.clips(s):
        d = about_clip(s, o, True)
        d["values"] = {k: plain(v) for k, v in o.items()}
        for k in ("settings", "clip", "starts", "seconds"):
            d.pop(k)
        for n in d["nodes"]:
            n.pop("values")
            n.pop("progress", None)
        d["paths"] = {n.path.name: {k: plain(getattr(n.path.lux_path, k)) for k in ("colour", "level", "start", "end", "motion", "bars", "length", "laser", "air")}
                      for n in o.lux_clip.graph.nodes if n.bl_idname == "LuxPathNode" and n.path}
        out[f"clip {d.pop('name')} ({o.name.split()[1]})"] = d
    return out


def remember():
    _before[0] = picture_of_it()


@command()
def user_changes():
    """What is different since Claude last changed or asked about it."""
    now, old = picture_of_it(), _before[0]
    _before[0] = now
    if old is None:
        return {"first_look": True}
    out = []

    def compare(where, a, b):
        if isinstance(a, dict) and isinstance(b, dict):
            for k in [*a, *(k for k in b if k not in a)]:
                compare([*where, k], a.get(k), b.get(k))
        elif a != b:
            out.append({"where": " > ".join(where), "was": a, "now": b})
    compare([], old, now)
    s = api.lux_scene()
    return {"changes": out[:60], "more": max(0, len(out) - 60), "time": round(s.frame_current / api.FPS, 2) if s else None,
            "chosen_clip": s.lux.clip + 1 if s else None, "selected": [o.name for o in bpy.context.selected_objects]}
