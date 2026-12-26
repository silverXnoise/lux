"""Build the authoring stage for Blender: dist/isam-stage.blend.

    blender -b --factory-startup --python build_blender.py

Two scenes share one file. "Author" holds the set as loose, animatable cubes
seen by the projector: whatever it renders is what the projector should play.
"Preview" shows that picture, and the lasers, on the real set.
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import stage  # noqa: E402

FPS, FRAMES = 30, 240  # the starter animation: four bars at 120 BPM
OUT = stage.DIST / "isam-stage.blend"


def nodes(material):
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()
    return tree


def add(tree, kind, x=0, y=0, **values):
    n = tree.nodes.new(kind)
    n.location = (x, y)
    for k, v in values.items():
        setattr(n, k, v)
    return n


def maths(tree, op, a, b=None, vector=False):
    n = add(tree, "ShaderNodeVectorMath" if vector else "ShaderNodeMath", operation=op)
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, bpy.types.NodeSocket):
            tree.links.new(v, n.inputs[i])
        else:
            n.inputs[i].default_value = v
    return n.outputs["Value"] if vector and op in ("DOT_PRODUCT", "LENGTH") else n.outputs[0]


def cube_material():
    """Pale faces with a white line along every cube edge."""
    m = bpy.data.materials.new("Cube with edges")
    t = nodes(m)
    out = add(t, "ShaderNodeOutputMaterial", 900)
    face = add(t, "ShaderNodeBsdfDiffuse", 500, 100)
    face.inputs["Color"].default_value = (0.42, 0.5, 0.6, 1)
    glow = add(t, "ShaderNodeEmission", 500, -100)
    glow.inputs["Color"].default_value = (0.8, 0.92, 1, 1)
    glow.inputs["Strength"].default_value = 1.4
    mix = add(t, "ShaderNodeMixShader", 700)
    edge = add(t, "ShaderNodeAttribute", -400, attribute_name="edge", attribute_type="GEOMETRY")
    uv = add(t, "ShaderNodeSeparateXYZ", -200)
    t.links.new(edge.outputs["Vector"], uv.inputs[0])
    # `edge` holds each face's own metres, so lines stay the same width.
    gaps = []
    size = add(t, "ShaderNodeAttribute", -400, -300, attribute_name="cells", attribute_type="GEOMETRY")
    for i in range(2):
        f = maths(t, "PINGPONG", uv.outputs[i], maths(t, "MULTIPLY", size.outputs["Fac"], 0.5))
        gaps.append(f)
    near = maths(t, "MINIMUM", *gaps)
    t.links.new(maths(t, "LESS_THAN", near, 0.012), mix.inputs[0])
    t.links.new(face.outputs[0], mix.inputs[1])
    t.links.new(glow.outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], out.inputs[0])
    return m


def box_mesh(name, lo, hi, size):
    """A box with, on every face, metres from one corner, for the edge lines."""
    v = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    faces = [(0, 4, 5, 1), (4, 6, 7, 5), (6, 2, 3, 7), (2, 0, 1, 3), (1, 5, 7, 3), (0, 2, 6, 4)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(v, [], faces)
    edge = mesh.attributes.new("edge", "FLOAT_VECTOR", "CORNER")
    cells = mesh.attributes.new("cells", "FLOAT", "FACE")
    for p in mesh.polygons:
        flat = [i for i in range(3) if abs(p.normal[i]) < 0.5]
        cells.data[p.index].value = size * stage.CELL
        for c in p.loop_indices:
            at = mesh.vertices[mesh.loops[c].vertex_index].co
            edge.data[c].vector = (at[flat[0]] - lo[flat[0]], at[flat[1]] - lo[flat[1]], 0)
    return mesh


def projector_camera():
    data = bpy.data.cameras.new("Projector")
    data.sensor_width = 36
    data.lens = 36 * abs(stage.IMAGE_Y - stage.PROJECTOR[1]) / stage.IMAGE_W
    data.shift_y = (stage.IMAGE_Z - stage.PROJECTOR[2]) / stage.IMAGE_W
    data.clip_end = 100
    cam = bpy.data.objects.new("Projector", data)
    cam.location, cam.rotation_euler = stage.PROJECTOR, (math.pi / 2, 0, 0)
    return cam


def look_at(name, position, target, lens):
    data = bpy.data.cameras.new(name)
    data.lens, data.clip_end = lens, 200
    cam = bpy.data.objects.new(name, data)
    cam.location = position
    cam.rotation_euler = (Vector(target) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
    return cam


def rays():
    """Distance from the lens to the set at every pixel, top row last."""
    w, h = 1920, 1080
    x = (np.arange(w) + 0.5) / w - 0.5
    z = (np.arange(h) + 0.5) / h - 0.5
    X, Z = np.meshgrid(x * stage.IMAGE_W, z * stage.IMAGE_H + stage.IMAGE_Z)
    d = np.stack([X, np.full_like(X, stage.IMAGE_Y), Z], -1).reshape(-1, 3) - stage.PROJECTOR
    d /= np.linalg.norm(d, axis=1)[:, None]
    far = np.concatenate([stage.first_hit(stage.PROJECTOR, d[i:i + 60000])[0] for i in range(0, len(d), 60000)])
    return np.where(np.isfinite(far), far, 0).reshape(h, w)


def image(name, values, colour="Non-Color"):
    im = bpy.data.images.new(name, values.shape[1], values.shape[0], float_buffer=True, is_data=True)
    im.colorspace_settings.name = colour
    rgba = np.ones((*values.shape, 4), np.float32)
    rgba[..., :3] = values[..., None]
    im.pixels.foreach_set(rgba.ravel())
    im.pack()
    return im


def projected_material(depth):
    """White paint, lit only by the projector's picture and with its shadows."""
    m = bpy.data.materials.new("Set under projection")
    t = nodes(m)
    out = add(t, "ShaderNodeOutputMaterial", 1400)
    geo = add(t, "ShaderNodeNewGeometry", -1200)
    ray = maths(t, "SUBTRACT", geo.outputs["Position"], tuple(stage.PROJECTOR), True)
    part = add(t, "ShaderNodeSeparateXYZ", -800)
    t.links.new(ray, part.inputs[0])
    throw = abs(stage.IMAGE_Y - stage.PROJECTOR[1])
    scale = maths(t, "DIVIDE", throw, part.outputs[1])
    u = maths(t, "ADD", maths(t, "DIVIDE", maths(t, "MULTIPLY", part.outputs[0], scale), stage.IMAGE_W), 0.5)
    v = maths(t, "ADD", maths(t, "DIVIDE", maths(t, "MULTIPLY", part.outputs[2], scale), stage.IMAGE_H),
              0.5 + float(stage.PROJECTOR[2] - stage.IMAGE_Z) / stage.IMAGE_H)
    at = add(t, "ShaderNodeCombineXYZ", 100)
    t.links.new(u, at.inputs[0])
    t.links.new(v, at.inputs[1])
    video = add(t, "ShaderNodeTexImage", 300, 200, name="Video", extension="CLIP")
    near = add(t, "ShaderNodeTexImage", 300, -200, image=depth, interpolation="Closest", extension="CLIP")
    for n in (video, near):
        t.links.new(at.outputs[0], n.inputs[0])
    seen = maths(t, "LESS_THAN", maths(t, "LENGTH", ray, None, True), maths(t, "ADD", near.outputs[0], 0.04))
    to_lens = maths(t, "NORMALIZE", ray, None, True)
    lit = maths(t, "MAXIMUM", maths(t, "MULTIPLY", maths(t, "DOT_PRODUCT", geo.outputs["Normal"], to_lens, True), -1.0), 0.0)
    glow = add(t, "ShaderNodeEmission", 1100, name="Projector level")
    t.links.new(video.outputs[0], glow.inputs[0])
    t.links.new(maths(t, "MULTIPLY", maths(t, "MULTIPLY", seen, lit), 1.3), glow.inputs[1])
    t.links.new(glow.outputs[0], out.inputs[0])
    return m


def light_material(name, strength):
    """Laser light, coloured per vertex and added to what is behind it."""
    m = bpy.data.materials.new(name)
    t = nodes(m)
    m.surface_render_method = "BLENDED"
    colour = add(t, "ShaderNodeAttribute", -300, attribute_name="light", attribute_type="GEOMETRY")
    glow = add(t, "ShaderNodeEmission")
    glow.inputs[1].default_value = strength
    clear, both, out = add(t, "ShaderNodeBsdfTransparent", 0, -150), add(t, "ShaderNodeAddShader", 200), add(t, "ShaderNodeOutputMaterial", 400)
    t.links.new(colour.outputs["Color"], glow.inputs[0])
    t.links.new(glow.outputs[0], both.inputs[0])
    t.links.new(clear.outputs[0], both.inputs[1])
    t.links.new(both.outputs[0], out.inputs[0])
    return m


def compositor(scene, mask=None):
    tree = bpy.data.node_groups.new(f"{scene.name} finish", "CompositorNodeTree")
    scene.compositing_node_group = tree
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    layers = add(tree, "CompositorNodeRLayers", -400, scene=scene)
    glare = add(tree, "CompositorNodeGlare", -100)
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Threshold"].default_value = 0.6
    glare.inputs["Strength"].default_value = 0.3
    glare.inputs["Size"].default_value = 0.35
    out = add(tree, "NodeGroupOutput", 500)
    tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
    last = glare.outputs["Image"]
    if mask:  # nothing outside the cubes can catch light, so keep it dark
        picture = add(tree, "CompositorNodeImage", -100, -350, image=mask)
        mix = add(tree, "ShaderNodeMix", 250, data_type="RGBA", blend_type="MULTIPLY")
        mix.inputs[0].default_value = 1
        tree.links.new(last, mix.inputs[6])
        tree.links.new(picture.outputs["Image"], mix.inputs[7])
        last = mix.outputs[2]
    tree.links.new(last, out.inputs[0])


def settings(scene, look="None"):
    r = scene.render
    r.engine, r.fps = "BLENDER_EEVEE", FPS
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 100
    scene.frame_start, scene.frame_end = 1, FRAMES
    scene.eevee.taa_render_samples = 16
    scene.eevee.taa_samples = 4
    scene.view_settings.view_transform = "Standard"
    r.image_settings.media_type = "VIDEO"
    r.image_settings.file_format = "FFMPEG"
    r.ffmpeg.format, r.ffmpeg.codec = "MPEG4", "H264"
    r.ffmpeg.constant_rate_factor, r.ffmpeg.gopsize = "HIGH", 30
    r.ffmpeg.audio_codec = "NONE"
    world = bpy.data.worlds.new(f"{scene.name} dark")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
    scene.world = world


def author(scene, mask):
    settings(scene)
    scene.render.filepath = "//../custom/my-scene.mp4"
    cubes = bpy.data.collections.new("Cubes")
    scene.collection.children.link(cubes)
    material = cube_material()
    middle = stage.CENTRES[stage.BOOTH]
    for i, c in enumerate(stage.CUBES):
        name = "Big cube" if c.size > 1 else f"Cube {c.col + 1:02}-{stage.ROWS - c.row:02}"
        lo, hi = np.subtract(c.lo, c.centre), np.subtract(c.hi, c.centre)
        obj = bpy.data.objects.new(name, box_mesh(name, lo, hi, c.size))
        obj.data.materials.append(material)
        obj.location = c.centre
        cubes.objects.link(obj)
        if c.size > 1:
            continue
        # Starter animation: a wave pushes the cubes out from the big one.
        far = math.dist((c.centre[0], c.centre[2]), (middle[0], middle[2]))
        for beat in range(0, 8, 2):
            at = 1 + beat * FRAMES / 8 + far * 5
            for shift, push in ((0, 0), (6, -0.35), (24, 0)):
                obj.location.y = c.centre[1] + push
                obj.keyframe_insert("location", index=1, frame=(at + shift - 1) % FRAMES + 1)
        obj.location.y = c.centre[1]
    sun = bpy.data.objects.new("Moving light", bpy.data.lights.new("Moving light", "SUN"))
    sun.data.energy, sun.data.angle = 5, 0.01
    sun.location = (0, -6, 6)
    for f, turn in ((1, -1.1), (1 + FRAMES // 2, 1.1), (1 + FRAMES, -1.1)):
        sun.rotation_euler = (1.0, 0, turn)
        sun.keyframe_insert("rotation_euler", frame=f)
    fill = bpy.data.objects.new("Fill light", bpy.data.lights.new("Fill light", "SUN"))
    fill.data.energy, fill.data.color, fill.data.use_shadow = 0.12, (0.4, 0.6, 1), False
    fill.rotation_euler = (1.3, 0, 0)
    camera = projector_camera()
    for o in (sun, fill, camera):
        scene.collection.objects.link(o)
    scene.camera = camera
    compositor(scene, mask)


def preview(scene, depth):
    settings(scene)
    scene.render.filepath = "//preview.mp4"
    mesh = bpy.data.meshes.new("Set")
    points, faces = [], []
    for lo, hi in zip(stage.LO, stage.HI):
        b = len(points)
        lo, hi = lo + [0.002, 0, 0.002], hi - [0.002, 0, 0.002]
        points += [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
        faces += [[b + i for i in f] for f in ((0, 4, 5, 1), (4, 6, 7, 5), (6, 2, 3, 7), (2, 0, 1, 3), (1, 5, 7, 3), (0, 2, 6, 4))]
    mesh.from_pydata(points, [], faces)
    mesh.materials.append(projected_material(depth))
    objects = [bpy.data.objects.new("Set", mesh)]
    dark = bpy.data.materials.new("Deck")
    nodes(dark)
    shade = add(dark.node_tree, "ShaderNodeBsdfDiffuse")
    shade.inputs[0].default_value = (0.01, 0.01, 0.01, 1)
    dark.node_tree.links.new(shade.outputs[0], add(dark.node_tree, "ShaderNodeOutputMaterial", 300).inputs[0])
    deck = bpy.data.objects.new("Deck", box_mesh("Deck", (-8, -4.5, -0.9), (8, 3, -0.004), 1))
    deck.data.materials.append(dark)
    objects.append(deck)
    for name, strength in (("Laser lines", 3.0), ("Laser beams", 0.004)):
        o = bpy.data.objects.new(name, bpy.data.meshes.new(name))
        o.data.materials.append(light_material(name, strength))
        o.visible_shadow = False
        objects.append(o)
    front = look_at("Front", (0, -11.5, 2.0), (0, 0, 2.3), 36)
    objects += [front, look_at("Audience", (-5.5, -8.5, 1.2), (0.1, 0, 2.2), 32), look_at("Close", (-3.2, -5, 1.2), (0.6, 0, 2.2), 28)]
    for o in objects:
        scene.collection.objects.link(o)
    scene.camera = front
    compositor(scene)


def main():
    for block in (bpy.data.objects, bpy.data.meshes, bpy.data.cameras, bpy.data.lights, bpy.data.materials):
        for x in list(block):
            block.remove(x)
    first = bpy.context.scene
    first.name = "Author"
    second = bpy.data.scenes.new("Preview")
    far = rays()
    author(first, image("Set mask", (far > 0).astype(float)))
    preview(second, image("Set depth", far))
    text = bpy.data.texts.new("lux_panel.py")
    text.from_string((HERE / "blender_panel.py").read_text(encoding="utf-8"))
    text.use_module = True  # runs when the file opens
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
                area.spaces.active.shading.type = "RENDERED"
    (HERE / "custom").mkdir(exist_ok=True)
    stage.DIST.mkdir(exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT), compress=True)
    print(f"LUX: {len(stage.CUBES)} cubes -> {OUT}")


main()
