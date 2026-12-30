"""Show files: the same TOML that visualizer/cube-wall uses, in and out."""

import json
import tomllib
from pathlib import Path

import bpy
import numpy as np

import library

from . import nodes


def word(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(round(float(v), 9)) if v != int(v) else str(int(v))
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{k} = {word(x)}" for k, x in v.items()) + " }"
    return "[" + ", ".join(word(x) for x in v) + "]"


def toml(data):
    out = [f"{k} = {word(v)}" for k, v in data.items() if k not in ("clips", "drums", "footage")]
    for name in ("drums", "footage", "clips"):
        for item in data.get(name, []):
            out += ["", f"[[{name}]]", *(f"{k} = {word(v)}" for k, v in item.items())]
    return "\n".join(out) + "\n"


def read(path):
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    if "track" in data:
        data["track"] = str((Path(path).parent / data["track"]).resolve())
    return data


def exact(group, name):
    """A time in full. A beat that is a millionth of a second off can land in the clip next door."""
    v = getattr(group, name)
    full = json.loads(group.exact or "{}").get(name)
    return full if full is not None and np.float32(full) == np.float32(v) else float(str(np.float32(v)))


def hits(text):
    """A drum pattern, or a list of times in the track."""
    return json.loads(text) if text.strip().startswith("[") else text


def header(scene):
    x = scene.lux
    out = {"name": x.name, "bpm": exact(x, "bpm"), "start": exact(x, "start")}
    track = bpy.path.abspath(x.track) if x.track else ""
    if track and Path(track).exists():
        out.update(track=track, loudness=[x.quiet, x.loud])
    if x.end > 0:
        out["end"] = exact(x, "end")
    if x.drums:
        out["drums"] = json.loads(x.drums)
    if x.footage:
        out["footage"] = json.loads(x.footage)
    return out


def clip_plan(obj):
    """Only what decides the timing. Everything else is read live."""
    from . import studio
    c, main = obj.lux_clip, studio.main_effect(obj)
    out = {"effect": main.effect if main else studio.STEADY}
    out.update({"at": exact(c, "at")} if c.pinned else {})
    out["bars"] = exact(c, "bars")
    for k in ("kicks", "snares", "notes", "ripple_hits", "glitch_hits"):
        if getattr(c, k) != "auto":
            out[k] = hits(getattr(c, k))
    if c.breath_track:
        out["breath"] = "track"
    if c.transition != "none":
        out.update(transition=c.transition, transition_seconds=c.transition_seconds)
    if c.reveal.strip():
        out.update(reveal=c.reveal, reveal_style=c.reveal_style, reveal_colour=list(c.reveal_colour))
    if c.dj.strip() not in ("", library.performer.USUAL):
        out["dj"] = c.dj
    return out


def plan(scene):
    from . import api
    return {**header(scene), "clips": [clip_plan(o) for o in api.clips(scene)]}


def full(scene, note=True):
    """The whole show, as far as a show file can hold it. Nodes, videos and keyframes stay in the .blend."""
    from . import api
    clips = []
    for o in api.clips(scene):
        clips.append(clip_data(o))
    return {**header(scene), "noir": scene.lux.noir, "clips": clips}


def clip_data(o):
    from . import studio
    c, main = o.lux_clip, studio.main_effect(o)
    d = clip_plan(o)
    if main:
        base = library.effect(main.effect).SETTINGS
        got = {k: list(o[nodes.key(main, k)]) if hasattr(v, "__len__") else o[nodes.key(main, k)] for k, v in base.items() if nodes.key(main, k) in o}
        d["settings"] = {k: v for k, v in got.items() if not same(v, base[k])}
        if not d["settings"]:
            del d["settings"]
    look = next((n for n in (c.graph.nodes if c.graph else ()) if n.bl_idname == "LuxLook"), None)
    if not look:
        d["lasers"] = "none"
    elif look.look != "auto":
        names = [x.strip() for x in look.look.split(",")]
        d["lasers"] = names if len(names) > 1 else names[0]
    d.update(laser_level=[c.laser_from, c.laser_to], laser_colours=[list(c.laser_one), list(c.laser_two)], flash=c.flash)
    if not c.follow:
        d["level"] = c.level
    if any(v != 1 for v in c.tint):
        d["tint"] = list(c.tint)
    d.update({k: getattr(c, k) for k in ("hue", "fade_in", "fade_out", "dark_end") if getattr(c, k)})
    if c.age_from or c.age_to:
        d["age"] = [c.age_from, c.age_to]
    d.update({k: getattr(c, k) for k in ("ripple", "glitch") if getattr(c, k)})
    if c.loop:
        d["loop"] = True
    if c.own_transition_colour and c.transition != "none":
        d["transition_colour"] = list(c.transition_colour)
    return d


def same(a, b):
    return all(abs(x - y) < 1e-5 for x, y in zip(a, b)) if hasattr(b, "__len__") else abs(a - b) < 1e-5


# --- What only Blender knows, for presets --------------------------------------------
FIELDS = ("effect", "path", "way", "mode", "pick", "look", "shape", "op", "tint", "loop", "crop", "middle", "extent")
PATH = ("colour", "level", "start", "end", "motion", "bars", "length", "laser", "air")
PLAIN = [("LuxEffect", "LuxProjectors"), ("LuxLook", "LuxLasers")]


def flat(v):
    return [round(float(x), 5) for x in v] if hasattr(v, "__len__") and not isinstance(v, str) else v


def extras(o):
    """A clip's nodes, laser paths and keyframes, when it has more than the usual ones."""
    from . import api, paths
    tree, out = o.lux_clip.graph, {}
    links = [(k.from_node, k.from_socket.name, k.to_node, k.to_socket.name) for k in tree.links]
    if len(tree.nodes) != 4 or sorted((a.bl_idname, b.bl_idname) for a, _, b, _ in links) != sorted(PLAIN):
        graph = bpy.context.evaluated_depsgraph_get()
        out["nodes"], out["paths"] = [], []
        for n in tree.nodes:
            d = {"type": n.bl_idname, "name": n.name, "uid": getattr(n, "uid", ""), "at": [round(n.location.x), round(n.location.y)]}
            for k in FIELDS:
                if hasattr(n, k):
                    v = getattr(n, k)
                    if isinstance(v, bpy.types.Object):
                        lines = [flat_line(x) for x in paths.lines(v, graph)]
                        out["paths"].append({"name": v.name, "lines": lines, **{p: flat(getattr(v.lux_path, p)) for p in PATH}})
                        v = v.name
                    if v is not None:
                        d[k] = flat(v)
            values = {k.split(".", 1)[1]: flat(v) for k, v in o.items() if d["uid"] and k.startswith(d["uid"] + ".")}
            out["nodes"].append({**d, "values": values})
        out["links"] = [[a.name, x, b.name, y] for a, x, b, y in links]
    keys = {f"{f.data_path}|{f.array_index}": [[round(p.co.x - api.span(o.users_scene[0], o)[0], 2), round(p.co.y, 5), p.interpolation] for p in f.keyframe_points]
            for bag in nodes._bags(o) for f in bag.fcurves}
    if keys:
        out["keys"] = [{"what": k, "points": v} for k, v in keys.items()]
    return out


def flat_line(points):
    return [[round(float(x), 3) for x in p] for p in points]


def dress(scene, o, data):
    """Put back what `extras` kept."""
    from . import api
    tree = o.lux_clip.graph
    if "nodes" in data:
        paths = {}
        for p in data.get("paths", []):
            curve = api.new_curve(scene, p["name"], p["lines"])
            curve.lux_path.is_path = True
            for k in PATH:
                setattr(curve.lux_path, k, p[k])
            paths[p["name"]] = curve
        tree.nodes.clear()
        for k in list(o.keys()):
            if "." in k:
                del o[k]
        made = {}
        for d in data["nodes"]:
            n = made[d["name"]] = tree.nodes.new(d["type"])
            n.name, n.location = d["name"], d["at"]
            old = getattr(n, "uid", "")
            if d["uid"] and d["uid"] != old:
                nodes.drop(o, old + ".")
                n.uid = d["uid"]
            for k in FIELDS:
                if k in d and k != "path":
                    setattr(n, k, d[k])
            if "path" in d:
                n.path = paths.get(d["path"]) if d["type"] == "LuxPathNode" else d["path"]
            for k, v in d["values"].items():
                nodes.put(o, f"{d['uid']}.{k}", v)
        for a, x, b, y in data["links"]:
            tree.links.new(made[a].outputs[x], made[b].inputs[y])


def animate(o, data, first):
    for item in data.get("keys", []):
        path, index = item["what"].rsplit("|", 1)
        value = o.path_resolve(path)
        many = hasattr(value, "__len__")
        for t, v, kind in item["points"]:
            if many:
                now = list(o.path_resolve(path))
                now[int(index)] = v
            v = float(v)
            put_at(o, path, now if many else v)
            o.keyframe_insert(path, index=int(index) if many else -1, frame=first + t)
        for bag in nodes._bags(o):
            for f in bag.fcurves:
                if f.data_path == path and f.array_index == int(index):
                    for p, (_, _, kind) in zip(f.keyframe_points, item["points"]):
                        p.interpolation = kind


def put_at(o, path, v):
    if path.startswith("["):
        o[path[2:-2]] = v
    else:
        setattr(o.lux_clip, path.split(".")[1], v)
