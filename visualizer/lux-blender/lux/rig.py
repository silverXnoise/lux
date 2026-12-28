"""The DJ in Blender: a rig to animate, its moves, and the light on it.

The body follows an armature called "DJ". Move its round controls (hips, chest, head,
hands, elbows, feet) and the arms and legs bend to fit. The moves from
cube-wall/performer.py are actions, and each clip's "DJ" setting lays them out as strips
in the armature's NLA tracks. Keyframes of your own go on top of those.
"""

import json
import math

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

import booth
import build
import performer
import stage

FPS, BEAT = 30, 30  # an action has 30 frames to a beat, and its strip is stretched to the show's tempo
ROOT, TRACK = "DJ booth", "Lux moves"
SIDES = ("L", "R")


def _find(scene, name):
    return next((o for o in scene.objects if o.name.split(".")[0] == name), None)


def root(scene):
    return _find(scene, ROOT)


def dj(scene):
    return next((o for o in scene.objects if o.type == "ARMATURE" and o.name.split(".")[0] == "DJ"), None)


# --- Building it -------------------------------------------------------------------
def _mesh(name, solid, colours, prefix):
    from . import setup
    points, _, _, faces = solid.arrays(colours)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points.tolist(), [], faces.tolist())
    k = 0
    for colour, (_, _, f) in solid.parts.items():
        mesh.materials.append(setup.material(f"Lux {prefix} {colour}", colours[colour]))
        mesh.polygons.foreach_set("material_index", [p.material_index for p in mesh.polygons[:k]] + [len(mesh.materials) - 1] * len(f) + [0] * (len(mesh.polygons) - k - len(f)))
        k += len(f)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    return mesh


def _angle(base, end):
    """What Blender calls the pole angle, so that the elbow or knee points at its goal.
    It is measured to where the joint is at rest, or the difference would stay in every pose."""
    line = end - base.head_local
    side = line.cross(base.tail_local - base.head_local).cross(base.tail_local - base.head_local)
    along = base.tail_local - base.head_local
    a = base.x_axis.angle(side)
    return -a if base.x_axis.cross(side).angle(along) < 1 else a


def _armature():
    data = bpy.data.armatures.new("DJ")
    data.display_type = "STICK"
    arm = bpy.data.objects.new("DJ", data)
    bpy.context.scene.collection.objects.link(arm)
    layer = bpy.context.view_layer
    before = layer.objects.active
    layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    bones, rest = data.edit_bones, performer.REST
    tails = {"hips": performer.CHEST, "chest": performer.NECK, "head": performer.NECK + (0, 0, 0.26)}
    for s in SIDES:
        way = rest[f"hand.{s}"] - rest[f"forearm.{s}"]
        tails.update({f"upper_arm.{s}": rest[f"forearm.{s}"], f"forearm.{s}": rest[f"hand.{s}"], f"hand.{s}": rest[f"hand.{s}"] + way / np.linalg.norm(way) * 0.11,
                      f"thigh.{s}": rest[f"shin.{s}"], f"shin.{s}": rest[f"foot.{s}"], f"foot.{s}": rest[f"foot.{s}"] + (0, -0.14, 0)})
    for n in performer.PARTS:
        b = bones.new(n)
        b.head, b.tail = Vector(rest[n]), Vector(tails[n])
        up = performer.PARENT[n]
        if up:
            b.parent = bones[up]
    controls = {}
    for s, k in zip(SIDES, (1, -1)):
        side = np.array([k, 1, 1])
        foot = rest[f"foot.{s}"]
        for n, at, tail in ((f"hand_goal.{s}", rest[f"hand.{s}"], (0, -0.12, 0)), (f"elbow_goal.{s}", performer.HOME["elbow.L"] * side, (0, 0.08, 0)),
                            (f"foot_goal.{s}", foot, (0, -0.14, 0)), (f"knee_goal.{s}", foot + (k * 0.10, -1.0, 0.4), (0, 0.08, 0))):
            b = bones.new(n)
            b.head, b.tail, b.use_deform = Vector(at), Vector(np.add(at, tail)), False
            controls[n] = b
        controls[f"knee_goal.{s}"].parent = controls[f"foot_goal.{s}"]
    bpy.ops.object.mode_set(mode="POSE")
    pose = arm.pose.bones
    for s in SIDES:
        for one, goal, pole in ((f"forearm.{s}", f"hand_goal.{s}", f"elbow_goal.{s}"), (f"shin.{s}", f"foot_goal.{s}", f"knee_goal.{s}")):
            c = pose[one].constraints.new("IK")
            c.target, c.subtarget, c.pole_target, c.pole_subtarget, c.chain_count = arm, goal, arm, pole, 2
            c.pole_angle = _angle(data.bones[one].parent, data.bones[one].tail_local)
            c.use_stretch = False
        c = pose[f"foot.{s}"].constraints.new("COPY_ROTATION")
        c.target, c.subtarget = arm, f"foot_goal.{s}"
    ring = bpy.data.objects.get("Lux DJ control") or bpy.data.objects.new("Lux DJ control", _ring())
    for b in pose:
        b.rotation_mode = "QUATERNION"
        if b.name in ("hips", "chest", "head") or "_goal" in b.name:
            b.custom_shape, b.use_custom_shape_bone_size = ring, False
            size = {"hips": 0.19, "chest": 0.24, "head": 0.17}.get(b.name, 0.045 if "elbow" in b.name or "knee" in b.name else 0.08)
            b.custom_shape_scale_xyz = (size,) * 3
            data.bones[b.name].color.palette = "THEME09" if b.name in ("hips", "chest", "head") else "THEME01" if b.name.endswith("L") else "THEME04"
    for b in data.bones:
        b.hide_select = b.name not in ("hips", "chest", "head") and "_goal" not in b.name
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.scene.collection.objects.unlink(arm)
    if before and before.name in layer.objects:
        layer.objects.active = before
    return arm


def _ring():
    mesh = bpy.data.meshes.new("Lux DJ control")
    a = np.arange(24) * 2 * np.pi / 24
    mesh.from_pydata([(math.cos(x), 0, math.sin(x)) for x in a], [(i, (i + 1) % 24) for i in range(24)], [])
    return mesh


def add(scene):
    """The booth, the DJ and the spotlights, in metres under one empty that fits them to the set."""
    from . import api, setup
    where = api.collection(scene, "Lux stage")
    top = bpy.data.objects.new(ROOT, None)
    top.empty_display_size, top.scale, top.hide_select = 0.1, (1 / booth.SCALE,) * 3, True
    where.objects.link(top)

    def put(o, locked=True):
        where.objects.link(o)
        o.parent = top
        if locked:
            o.hide_select = True
            o.lock_location = o.lock_rotation = o.lock_scale = (True,) * 3
        return o
    for name, solid in (("DJ drapes", booth.lining()), ("DJ equipment", booth.equipment()), ("DJ lamps", booth.lamps())):
        put(bpy.data.objects.new(name, _mesh(name, solid, booth.COLOURS, "booth")))
    arm = put(_armature(), False)
    arm.location = booth.STAND
    # One body, in stiff parts: every point follows one bone.
    from shapes import Solid
    whole, owner = Solid(), {}
    for name, solid in performer.bodies().items():
        for colour, (p, n, f) in solid.parts.items():
            owner.setdefault(colour, []).append((name, len(p)))
            whole.add(p, n, f, colour)
    body = put(bpy.data.objects.new("DJ body", _mesh("DJ body", whole, performer.COLOURS, "DJ")))
    body.location = booth.STAND
    first = 0
    for colour in whole.parts:
        for name, count in owner[colour]:
            group = body.vertex_groups.get(name) or body.vertex_groups.new(name=name)
            group.add(range(first, first + count), 1.0, "REPLACE")
            first += count
    body.modifiers.new("DJ", "ARMATURE").object = arm
    for p in booth.SPOTS:
        data = bpy.data.lights.new(p.name, "SPOT")
        data.energy, data.spot_size, data.spot_blend, data.shadow_soft_size = 0, math.radians(p.angle), 0.25, 0.03
        lamp = put(bpy.data.objects.new(p.name, data))
        lamp.location = p.at
        lamp.rotation_euler = Vector(p.way).to_track_quat("-Z", "Y").to_euler()
    wall = _find(scene, "Lux cubes")
    if wall:  # hollow now
        old, new = wall.data, setup.wall()
        wall.data = new.data
        bpy.data.objects.remove(new)
        if not old.users:
            bpy.data.meshes.remove(old)
    scene.unit_settings.system, scene.unit_settings.scale_length = "METRIC", booth.SCALE
    moves()
    return arm


# --- Moves -----------------------------------------------------------------------------
def _key(arm, pose, frame):
    """Set the controls to one of performer's poses and key them."""
    bones, rest = arm.pose.bones, performer.REST
    flat = lambda n: np.array(arm.data.bones[n].matrix_local.to_3x3())
    for n in ("hips", "chest", "head"):
        b = flat(n)
        turn = performer.turned(pose["lean" if n == "hips" else n])
        bones[n].rotation_quaternion = Matrix((b.T @ turn @ b).tolist()).to_quaternion()
        bones[n].keyframe_insert("rotation_quaternion", frame=frame)
    bones["hips"].location = Vector(flat("hips").T @ pose["hips"])
    bones["hips"].keyframe_insert("location", frame=frame)
    for s in SIDES:
        for goal, at in ((f"hand_goal.{s}", pose[f"hand.{s}"]), (f"elbow_goal.{s}", pose[f"elbow.{s}"]), (f"foot_goal.{s}", pose[f"foot.{s}"])):
            home = np.array(arm.data.bones[goal].head_local)
            bones[goal].location = Vector(flat(goal).T @ (at - home))
            bones[goal].keyframe_insert("location", frame=frame)


def moves():
    """Every move as an action, made once for each file: {name: action}."""
    from . import nodes
    names = {n: f"DJ {n.replace('_', ' ')}" for n in performer.MOVES}
    if all(n in bpy.data.actions for n in names.values()):
        return {k: bpy.data.actions[n] for k, n in names.items()}
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE" and o.name.split(".")[0] == "DJ")
    data = arm.animation_data_create()
    kept = data.action
    for name, title in names.items():
        if title in bpy.data.actions:
            continue
        length, keys = performer.MOVES[name]
        action = bpy.data.actions.new(title)
        action.use_fake_user = True
        data.action = action
        for beat, pose in keys + ([] if name in performer.ONCE else [(length, keys[0][1])]):
            _key(arm, pose, beat * BEAT)
        for bag in nodes._bags(arm):
            for f in bag.fcurves:
                for p in f.keyframe_points:
                    p.interpolation, p.easing = "SINE", "EASE_IN_OUT"
    data.action = kept
    for b in arm.pose.bones:
        b.matrix_basis = Matrix()
    return {k: bpy.data.actions[n] for k, n in names.items()}


def sync(scene, show):
    """Lay out the moves and the spotlights' flashes as the clips say. Does nothing when they already are."""
    arm = dj(scene)
    if not arm or not show:
        return
    plan = json.dumps([show.bpm, show.length, show.dance, [[*r[:2], r[2].reveal_colour] for r in show.reveals]])
    if arm.get("lux_plan") == plan:
        return
    data, actions = arm.animation_data_create(), moves()
    for t in [t for t in data.nla_tracks if t.name.startswith(TRACK)]:
        data.nla_tracks.remove(t)
    tracks = [data.nla_tracks.new(prev=None), data.nla_tracks.new(prev=None)] if not data.nla_tracks else None
    if tracks is None:  # under the user's own tracks
        below = data.nla_tracks.new(next=data.nla_tracks[0]) if "next" in bpy.types.NlaTracks.bl_rna.functions["new"].parameters else data.nla_tracks.new()
        tracks = [below, data.nla_tracks.new(prev=below)]
    for t, name in zip(tracks, (f"{TRACK} 1", f"{TRACK} 2")):
        t.name = name
    fpb, soft = show.BEAT * FPS, performer.SOFT * show.BEAT * FPS
    dance = show.dance
    for i, (start, _, name) in enumerate(dance):
        end = dance[i + 1][0] if i + 1 < len(dance) else show.length
        end = end * FPS + soft
        if i + 2 < len(dance):
            end = min(end, dance[i + 2][0] * FPS)
        first, long = start * FPS, performer.MOVES[name][0]
        strip = tracks[i % 2].strips.new(name, round(first), actions[name])
        strip.use_auto_blend, strip.extrapolation, strip.scale = False, "NOTHING", fpb / BEAT
        strip.action_frame_start, strip.action_frame_end = 0, (end - first) / strip.scale if name in performer.ONCE else long * BEAT
        strip.repeat = 1 if name in performer.ONCE else max(0.1, (end - first) / (long * fpb))
        if i % 2:
            strip.blend_in, strip.blend_out = min(soft, (end - first) / 2), min(soft, (end - first) / 2) if i + 1 < len(dance) else 0
    _light(scene, show)
    arm["lux_plan"] = plan


def _light(scene, show):
    """Blender's own spotlights flash too, for renders with Blender's own engines."""
    from . import nodes
    for n, p in enumerate(booth.SPOTS):
        lamp = _find(scene, p.name)
        if not lamp:
            continue
        data = lamp.data
        data.animation_data_clear()
        data.energy = 0
        data.keyframe_insert("energy", frame=0)
        for start, seconds, _ in show.reveals:
            a, b = math.ceil(start * FPS - 1e-6), math.ceil((start + seconds) * FPS - 1e-6)
            for frame in (a, max(a + 1, b)):
                rgb = booth.levels(show.flash(frame / FPS))[n] if frame == a else np.zeros(3)
                if frame == a:
                    data.color = tuple(rgb / max(1e-6, rgb.max()))
                    data.keyframe_insert("color", frame=frame)
                data.energy = 120 * float(rgb.max())
                data.keyframe_insert("energy", frame=frame)
        for bag in nodes._bags(data):
            for f in bag.fcurves:
                for k in f.keyframe_points:
                    k.interpolation = "CONSTANT"


# --- Reading it ------------------------------------------------------------------------------
def solved(scene, graph, show, t):
    """{part: 4x4}: how every part has moved from its rest, from metres at the DJ's feet to metres on the stage."""
    arm = dj(scene)
    if not arm:
        got = performer.solve(performer.now(show, t))
        out = {}
        for n, (r, at) in got.items():
            m = np.eye(4)
            m[:3, :3], m[:3, 3] = r, booth.STAND + at - r @ performer.REST[n]
            out[n] = m
        return out
    now = arm.evaluated_get(graph)
    world = np.array(now.matrix_world)
    world[:3] *= booth.SCALE  # from the set's units to metres
    return {n: world @ np.array(now.pose.bones[n].matrix @ now.data.bones[n].matrix_local.inverted()) for n in performer.PARTS}


def rows(parts):
    """The same as performer.rows(), for Beam."""
    out = []
    for n in performer.PARTS:
        m = Matrix(parts[n].tolist())
        q = m.to_quaternion()
        out.append([*(m @ Vector(performer.REST[n])), q.x, q.y, q.z, q.w])
    return np.array(out, np.float32)


_bodies = []


def body(parts):
    """(points, normals, colours, triangles) of the DJ as it stands now, in the set's units."""
    if not _bodies:
        first = 0
        for n, solid in performer.bodies().items():
            p, normal, tint, faces = solid.arrays(performer.COLOURS)
            _bodies.append((n, p, normal, tint, faces + first))
            first += len(p)
    points = np.concatenate([p @ parts[n][:3, :3].T + parts[n][:3, 3] for n, p, *_ in _bodies]) / booth.SCALE
    normals = np.concatenate([p @ parts[n][:3, :3].T for n, _, p, *_ in _bodies])
    return points.astype(np.float32), normals.astype(np.float32), np.concatenate([b[3] for b in _bodies]), np.concatenate([b[4] for b in _bodies])


def furniture():
    """The same for everything that stands still."""
    out, first = [], 0
    for solid in (booth.lining(), booth.equipment(), booth.lamps()):
        p, n, c, f = solid.arrays(booth.COLOURS)
        out.append((p / booth.SCALE, n, c, f + first))
        first += len(p)
    return tuple(np.concatenate(x) for x in zip(*out))


def lamps(flash, work=False):
    """The spotlights as the shader reads them: where they are, where they point and how bright."""
    light = np.full((len(booth.SPOTS), 3), 0.7) if work else booth.levels(flash)
    table = np.zeros((3, len(booth.SPOTS), 4), np.float32)
    for i, p in enumerate(booth.SPOTS):
        table[0, i, :3], table[1, i, :3], table[2, i, :3] = p.at / booth.SCALE, p.way, light[i]
        table[1, i, 3] = math.cos(math.radians(p.angle / 2))
    return table
