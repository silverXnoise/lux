"""Builds the standard stage: the cube wall, three projectors and four lasers."""

import math

import bpy
import numpy as np
from mathutils import Vector

import booth
import lasers
import stage

from . import api, rig

SIDES = ((0, 4, 5, 1), (4, 6, 7, 5), (6, 2, 3, 7), (2, 0, 1, 3), (1, 5, 7, 3), (0, 2, 6, 4))


def material(name, colour):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = (*colour, 1)
    m.use_nodes = True
    shade = m.node_tree.nodes.get("Principled BSDF")
    if shade:
        shade.inputs["Base Color"].default_value = (*colour, 1)
        shade.inputs["Roughness"].default_value = 0.9
    return m


def boxes(name, pairs, colour):
    points, faces = [], []
    for lo, hi in pairs:
        b = len(points)
        points += [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
        faces += [[b + i for i in f] for f in SIDES]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(map(float, p)) for p in points], [], faces)
    mesh.materials.append(material(name, colour))
    return bpy.data.objects.new(name, mesh)


def wall():
    """The cubes, with room for the DJ inside the big one."""
    return boxes("Lux cubes", [(np.add(a, (0.002, 0, 0.002)), np.subtract(b, (0.002, 0, 0.002))) for _, a, b in booth.boxes()], (0.012, 0.012, 0.014))


def camera(name, position, target=None, lens=36.0):
    data = bpy.data.cameras.new(name)
    data.lens, data.clip_end, data.display_size = lens, 200, 0.5
    cam = bpy.data.objects.new(name, data)
    cam.location = position
    if target is None:
        cam.rotation_euler = (math.pi / 2, 0, 0)
    else:
        cam.rotation_euler = (Vector(target) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
    return cam


def projector(name, position):
    """A camera that sees exactly what this projector lights."""
    cam = camera(name, position)
    cam.data.sensor_width = 36
    cam.data.lens = 36 * abs(stage.IMAGE_Y - position[1]) / stage.IMAGE_W
    cam.data.shift_x = -float(position[0]) / stage.IMAGE_W
    cam.data.shift_y = float(stage.IMAGE_Z - position[2]) / stage.IMAGE_W
    return cam


def build(name="Lux show"):
    """A new scene with the standard stage, ready for clips."""
    scene = bpy.data.scenes.new(name)
    bpy.context.window.scene = scene
    scene.lux.active = True
    r = scene.render
    r.fps, r.fps_base, r.resolution_x, r.resolution_y = api.FPS, 1.0, 1920, 1080
    world = bpy.data.worlds.new("Lux dark")
    world.color = (0, 0, 0)
    world.use_nodes = True
    if "Background" in world.node_tree.nodes:
        world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
    scene.world = world
    where = api.collection(scene, "Lux stage")
    cubes = wall()
    cubes.lock_location = cubes.lock_rotation = cubes.lock_scale = (True,) * 3
    deck = boxes("Lux deck", [((-8, -4.5, -0.9), (8, 3, -0.004))], (0.008, 0.008, 0.008))
    deck.hide_select = True
    where.objects.link(cubes)
    where.objects.link(deck)
    for n, at in {"Projector front": stage.PROJECTOR, "Projector left": stage.SIDE_PROJECTORS["left"], "Projector right": stage.SIDE_PROJECTORS["right"]}.items():
        where.objects.link(projector(n, at))
    for n, at in enumerate(lasers.LASERS):
        o = bpy.data.objects.new(f"Laser {n + 1}", None)
        o.empty_display_type, o.empty_display_size = "CONE", 0.25
        o.location = at
        o.rotation_euler = (Vector(stage.LASER_AIM[n]) - Vector(at)).to_track_quat("Y", "Z").to_euler()
        where.objects.link(o)
    front = camera("Front", (0, -11.5, 2.0), (0, 0, 2.3), 36)
    for cam in (front, camera("Audience", (-5.5, -8.5, 1.2), (0.1, 0, 2.2), 32), camera("Close", (-3.2, -5, 1.2), (0.6, 0, 2.2), 28)):
        where.objects.link(cam)
    scene.camera = front
    for n in ("Lux clips", "Lux laser paths"):
        api.collection(scene, n)
    rig.add(scene)
    tidy(scene)
    return scene


def tidy(scene):
    """Set the 3D views up for a dark stage, and open the Lux tab."""
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.shading.type, space.shading.light, space.shading.color_type = "SOLID", "FLAT", "MATERIAL"
                space.shading.background_type, space.shading.background_color = "VIEWPORT", (0.004, 0.004, 0.005)
                space.overlay.show_floor = space.overlay.show_axis_x = space.overlay.show_axis_y = space.overlay.show_cursor = False
                space.overlay.show_relationship_lines = False
                space.region_3d.view_perspective = "CAMERA"
                space.show_region_ui = True


def open_nodes(context):
    """Turn the biggest area that isn't the 3D view into the Lux node editor, or split the view for it."""
    from . import nodes
    areas = context.window.screen.areas
    area = next((a for a in areas if a.type == "NODE_EDITOR"), None)
    if not area:
        view = max((a for a in areas if a.type == "VIEW_3D"), key=lambda a: a.width * a.height, default=None)
        if not view:
            return False
        before = set(areas)
        with context.temp_override(area=view, region=next(r for r in view.regions if r.type == "WINDOW")):
            bpy.ops.screen.area_split(direction="HORIZONTAL", factor=0.42)
        area = next(a for a in areas if a not in before)
        area.type = "NODE_EDITOR"
    area.ui_type = nodes.TREE
    return True
