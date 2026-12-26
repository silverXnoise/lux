"""Build the Lux test stage as a Blender file, using the BlenderDMX add-on.

    blender -b --python build_stage.py -- [--mvr FILE] [--out FILE] [--input sACN|ARTNET]

It imports the same MVR file grandMA3 loads, then adds what MVR can't carry:
haze, video on the cube set and LED wall, cameras and network input.
"""

import argparse
import math
import re
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
LIBRARY = HERE.parent / "grandma3" / "dist" / "gma3_library"
PROJECTOR = (1, 439)  # universe and first channel of Projector 1: dimmer, R, G, B

CAMERAS = {  # name: (position, looks at, focal length in mm)
    "Front": ((0.0, -13.0, 2.4), (0.0, 0.0, 3.2), 24),
    "Audience": ((-7.5, -11.5, 1.6), (0.3, 0.0, 3.0), 24),
    "Close": ((3.2, -6.5, 1.5), (-0.4, 0.0, 2.3), 24),
    "Above": ((9.0, -13.0, 8.5), (0.0, 0.0, 2.0), 28),
}

LIGHT = {  # output against the fixture file, by fixture name
    "Mapping Projector": 0.01,  # the picture on the cubes is its light
    "Stage Wash": 0.35, "Stage Spot": 0.5, "RGB Galvo Laser": 0.6, "RGB Laser Fan": 1.0, "Stage Strobe": 0.1,
}


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def add_haze(density):
    """The add-on's own haze box, sized to the stage and its beams."""
    dmx = bpy.context.scene.dmx
    bpy.ops.dmx.create_volume()
    dmx.volume.location = (0, -5.5, 4.0)
    dmx.volume.scale = (22, 22, 9.8)
    dmx.volume.hide_select = True
    nodes = dmx.volume.data.materials[0].node_tree.nodes
    # Even haze: the default colour ramp makes dark clumps and eats beams.
    nodes["Color Ramp"].color_ramp.elements[0].position = 0.0
    nodes["Color Ramp"].color_ramp.elements[0].color = (0.55, 0.55, 0.55, 1)
    dmx.volume_noise_scale = 1.2
    dmx.volume_density = density


def video_material(material, path, frames, level=None):
    """Make a surface show a looping video, scaled by DMX channels if given."""
    material.use_nodes = True
    tree = material.node_tree
    old = next((n for n in tree.nodes if n.type == "TEX_IMAGE"), None)
    chart = old.image if old else None
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    mix = tree.nodes.new("ShaderNodeAddShader")
    base = tree.nodes.new("ShaderNodeBsdfDiffuse")
    base.inputs["Color"].default_value = (0.42, 0.42, 0.42, 1) if level else (0.01, 0.01, 0.01, 1)
    glow = tree.nodes.new("ShaderNodeEmission")
    tint = tree.nodes.new("ShaderNodeMix")
    tint.data_type, tint.blend_type = "RGBA", "MULTIPLY"
    tint.inputs[0].default_value = 1.0
    picture = tree.nodes.new("ShaderNodeTexImage")
    picture.name = "Video"
    picture.extension = "EXTEND"
    if path and path.exists():
        picture.image = bpy.data.images.load(str(path), check_existing=True)
        picture.image.source = "MOVIE"
        user = picture.image_user
        user.frame_duration, user.use_cyclic, user.use_auto_refresh = frames, True, True
    else:
        picture.image = chart
    tint.inputs[7].default_value = (1, 1, 1, 1)
    glow.inputs["Strength"].default_value = 1.6
    links = tree.links
    links.new(picture.outputs["Color"], tint.inputs[6])
    links.new(tint.outputs[2], glow.inputs["Color"])
    links.new(base.outputs[0], mix.inputs[0])
    links.new(glow.outputs[0], mix.inputs[1])
    links.new(mix.outputs[0], out.inputs["Surface"])
    if level:
        universe, channel = level
        strength = glow.inputs["Strength"].driver_add("default_value").driver
        strength.expression = f"bdmx({universe},{channel})/255*1.6+frame*0"
        for i in range(3):
            colour = tint.inputs[7].driver_add("default_value", i).driver
            colour.expression = f"bdmx({universe},{channel + 1 + i})/255+frame*0"


def balance_lights(dmx):
    """Scale output per fixture type. Blender reads lumens as watts of light."""
    for fixture in dmx.fixtures:
        for key, scale in LIGHT.items():
            if fixture.name.startswith(key):
                for light in fixture.lights:
                    light.object.data["flux"] *= scale


def fix_laser_patterns(dmx):
    """Keep light inside the galvo lasers' patterns, with thin lines.

    The add-on never makes a pattern wider than the lens. A laser's lens is
    4 mm, so light would leak around the pattern as a bright ring.
    """
    dmx.reduced_beam_diameter_in_cycles = "CUSTOM"
    for fixture in dmx.fixtures:
        if not fixture.name.startswith("RGB Galvo Laser"):
            continue
        for obj in fixture.collection.objects:
            if "gobo" in obj.get("geometry_type", ""):
                obj["beam_radius"] = 0.05
        for light in fixture.lights:
            data = light.object.data
            data.shadow_maximum_resolution = 0.0001
            data["beam_radius"] = 0.0002  # a point source, so the lines stay sharp
            data["beam_radius_pin_sized_for_gobos"] = False
            data.use_shadow_jitter = False
            data.volume_factor = 0.3  # laser haze would bury the picture from the front


def add_beams(dmx, length=26.0, radius=0.011):
    """Solid beams for the laser fans.

    Haze is sampled too coarsely for a beam a few centimetres wide, so each ray
    gets a glowing tube that follows its fixture and its DMX colour.
    """
    material = bpy.data.materials.new("lux_beam")
    material.use_nodes = True
    material.surface_render_method = "BLENDED"
    tree = material.node_tree
    tree.nodes.clear()
    info = tree.nodes.new("ShaderNodeObjectInfo")
    glow = tree.nodes.new("ShaderNodeEmission")
    glow.inputs["Strength"].default_value = 1.6
    clear = tree.nodes.new("ShaderNodeBsdfTransparent")
    add = tree.nodes.new("ShaderNodeAddShader")
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(info.outputs["Color"], glow.inputs["Color"])
    tree.links.new(glow.outputs[0], add.inputs[0])
    tree.links.new(clear.outputs[0], add.inputs[1])
    tree.links.new(add.outputs[0], out.inputs["Surface"])

    mesh = bpy.data.meshes.new("lux_beam")
    ring = [(radius * math.cos(a * math.tau / 6), radius * math.sin(a * math.tau / 6)) for a in range(6)]
    mesh.from_pydata(
        [(x, y, -0.02) for x, y in ring] + [(x, y, -length) for x, y in ring], [],
        [(i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i) for i in range(6)],
    )
    mesh.materials.append(material)
    for fixture in dmx.fixtures:
        if not fixture.name.startswith("RGB Laser Fan"):
            continue
        patch = fixture.dmx_breaks[0]
        for light in fixture.lights:
            ray = int(re.search(r"Ray_(\d+)", light.object.data.name).group(1)) - 1
            tube = bpy.data.objects.new(f"Beam tube {fixture.fixture_id}-{ray + 1}", mesh)
            tube.parent = light.object
            light.object.data.use_shadow = False  # 48 of these would fill the shadow memory
            tube.visible_shadow = False
            tube.hide_select = True
            bpy.context.scene.collection.objects.link(tube)
            for i in range(3):
                driver = tube.driver_add("color", i).driver
                driver.expression = f"bdmx({patch.universe},{patch.address + 4 + 3 * ray + i})/255+frame*0"


def add_cameras():
    for name, (position, target, lens) in CAMERAS.items():
        data = bpy.data.cameras.new(name)
        data.lens, data.clip_end = lens, 200
        cam = bpy.data.objects.new(f"Camera {name}", data)
        cam.location = position
        cam.rotation_euler = (Vector(target) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = bpy.data.objects["Camera Front"]


def add_floor():
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -0.9))
    floor = bpy.context.object
    floor.name = "House floor"
    m = bpy.data.materials.new("house_floor")
    m.use_nodes = True
    shade = m.node_tree.nodes["Principled BSDF"]
    shade.inputs["Base Color"].default_value = (0.02, 0.02, 0.022, 1)
    shade.inputs["Roughness"].default_value = 0.35
    floor.data.materials.append(m)


def render_settings(scene):
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.fps = 30
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    e = scene.eevee
    e.taa_samples, e.taa_render_samples = 1, 32
    e.volumetric_tile_size = "4"
    e.volumetric_samples = 96
    e.volumetric_start, e.volumetric_end = 2.0, 32.0
    e.use_volumetric_shadows = False
    e.use_raytracing = False
    e.shadow_pool_size = "1024"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.frame_start, scene.frame_end = 1, 600


def add_glare(scene):
    """Bloom, so LEDs and lasers read as light sources."""
    tree = bpy.data.node_groups.new("Lux glare", "CompositorNodeTree")
    scene.compositing_node_group = tree
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    layers = tree.nodes.new("CompositorNodeRLayers")
    glare = tree.nodes.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Threshold"].default_value = 0.8
    glare.inputs["Strength"].default_value = 0.35
    glare.inputs["Size"].default_value = 0.45
    out = tree.nodes.new("NodeGroupOutput")
    tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
    tree.links.new(glare.outputs["Image"], out.inputs[0])


def viewport(scene):
    """Open on the front camera, rendered, with the clutter hidden."""
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.shading.type = "RENDERED"
            space.shading.use_compositor = "ALWAYS"
            space.overlay.show_overlays = False
            space.region_3d.view_perspective = "CAMERA"


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--mvr", type=Path, default=LIBRARY / "mvr" / "lux-stage.mvr")
    p.add_argument("--videos", type=Path, default=LIBRARY / "media" / "videos")
    p.add_argument("--out", type=Path, default=HERE / "dist" / "lux-stage.blend")
    p.add_argument("--input", default="sACN", choices=("sACN", "ARTNET"))
    p.add_argument("--haze", type=float, default=0.03)
    args = p.parse_args(argv)

    scene = bpy.context.scene
    if not hasattr(scene, "dmx"):
        sys.exit("The BlenderDMX add-on isn't enabled in this Blender profile.")
    clear_scene()
    scene.dmx.new()
    # Without focus points in the file, the add-on would aim every fixture that
    # has no pan and tilt at the middle of the stage.
    scene.dmx.addMVR(str(args.mvr), import_focus_points=False)
    balance_lights(scene.dmx)
    fix_laser_patterns(scene.dmx)
    add_beams(scene.dmx)
    for universe in scene.dmx.universes:
        universe.input = args.input

    for m in list(bpy.data.materials):
        if m.name.startswith("lux_projection"):
            video_material(m, args.videos / "lux-projection-loop.webm", 600, PROJECTOR)
        elif m.name.startswith("lux_ledwall"):
            video_material(m, args.videos / "lux-ledwall-loop.webm", 600)
    add_floor()
    add_haze(args.haze)
    add_cameras()
    render_settings(scene)
    add_glare(scene)
    viewport(scene)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.out.resolve()), compress=True)
    print(f"LUX: {len(scene.dmx.fixtures)} fixtures, {len(scene.dmx.universes)} universes -> {args.out}")


main()
