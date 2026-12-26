"""The Lux panel in Blender's sidebar (N), stored inside isam-stage.blend."""

import subprocess
import sys
from pathlib import Path

import bpy
import numpy as np
from bpy.app.handlers import persistent

ROOT = Path(bpy.path.abspath("//")).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def videos():
    """The scenes in order, as Beam and Lux number them."""
    import motion
    built = [ROOT / "dist" / "content" / f"isam-{i}-{n.lower()}.mp4" for i, (n, _) in enumerate(motion.SCENES, 1)]
    return built + sorted((ROOT / "custom").glob("*.mp4"))


def scene_items(self, context):
    scene_items.kept = [(str(i), f"{i}  {p.stem.split('-', 2)[-1].title() if i < 9 else p.stem}", "")
                        for i, p in enumerate(videos(), 1)]
    return scene_items.kept


def show_video(self, context):
    if not self.lux_scene:
        return
    path = videos()[int(self.lux_scene) - 1]
    if not path.exists():
        return
    im = bpy.data.images.load(str(path), check_existing=True)
    im.source = "MOVIE"
    im.reload()
    node = bpy.data.materials["Set under projection"].node_tree.nodes["Video"]
    node.image = im
    length = max(1, im.frame_duration)
    user = node.image_user
    user.frame_duration, user.frame_start, user.frame_offset = length, 1, 0
    user.use_cyclic, user.use_auto_refresh = True, True
    self.frame_end = length
    draw(self)


def ribbon(points, colour, eye, width, verts, faces, light):
    """A strip along the points that faces the camera."""
    along = np.gradient(points, axis=0)
    side = np.cross(along, eye - points)
    side /= np.linalg.norm(side, axis=1)[:, None] + 1e-9
    b = len(verts)
    for p, s in zip(points, side * width / 2):
        verts += [p - s, p + s]
        light += [colour, colour]
    faces += [(b + 2 * i, b + 2 * i + 1, b + 2 * i + 3, b + 2 * i + 2) for i in range(len(points) - 1)]


def fill(name, verts, faces, light):
    mesh = bpy.data.objects[name].data
    mesh.clear_geometry()
    if faces:
        mesh.from_pydata([tuple(v) for v in verts], [], faces)
        a = mesh.attributes.get("light") or mesh.attributes.new("light", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.column_stack([np.array(light, np.float32), np.ones(len(light), np.float32)]).ravel())
    mesh.update()


@persistent
def draw(scene, depsgraph=None):
    """Put the lasers' lines and beams where the show has them now."""
    if scene.name != "Preview" or "Laser lines" not in bpy.data.objects:
        return
    import lasers
    lines, beams = ([], [], []), ([], [], [])
    if scene.lux_lasers and scene.lux_scene:
        eye = np.array(scene.camera.location)
        t = (scene.frame_current - 1) / scene.render.fps
        for n, origin in enumerate(lasers.LASERS):
            for points, rgb in lasers.paths(n, int(scene.lux_scene), t, int(scene.lux_look)):
                off = points + (origin - points) * 0.0012
                ribbon(off, rgb, eye, 0.016, *lines)
                b = len(beams[0])
                beams[0].extend([origin, *off[::3]])
                beams[2].extend([rgb] * (1 + len(off[::3])))
                beams[1].extend((b, b + 1 + i, b + 2 + i) for i in range(len(off[::3]) - 1))
    fill("Laser lines", *lines)
    fill("Laser beams", *beams)


class LUX_OT_content(bpy.types.Operator):
    """Render the Author scene, from the projector, into the custom folder"""
    bl_idname, bl_label = "lux.render_content", "Render content"

    def execute(self, context):
        author = bpy.data.scenes["Author"]
        name = bpy.path.clean_name(author.lux_name) or "my-scene"
        author.render.filepath = f"//../custom/{name}.mp4"
        bpy.ops.render.render("INVOKE_DEFAULT", animation=True, scene="Author")
        return {"FINISHED"}


class LUX_OT_beam(bpy.types.Operator):
    """Rebuild isam.beam with every video, yours included. Reopen it in Beam after"""
    bl_idname, bl_label = "lux.build_beam", "Build for Beam"

    def execute(self, context):
        done = subprocess.run(["python", str(ROOT / "build_beam.py")], capture_output=True, text=True)
        self.report({"INFO"} if done.returncode == 0 else {"ERROR"}, (done.stdout or done.stderr).strip()[-300:])
        return {"FINISHED"}


class LUX_PT_panel(bpy.types.Panel):
    bl_label, bl_space_type, bl_region_type, bl_category = "Lux stage", "VIEW_3D", "UI", "Lux"

    def draw(self, context):
        box, author = self.layout.box(), bpy.data.scenes["Author"]
        box.label(text="1. Animate in the Author scene")
        box.prop(author, "lux_name")
        box.operator("lux.render_content", icon="RENDER_ANIMATION")
        box = self.layout.box()
        box.label(text="2. Check it in the Preview scene")
        shown = bpy.data.scenes["Preview"]
        box.prop(shown, "lux_scene")
        box.prop(shown, "lux_lasers")
        box.prop(shown, "lux_look")
        box = self.layout.box()
        box.label(text="3. Take it to Beam")
        box.operator("lux.build_beam", icon="EXPORT")


def register():
    S = bpy.types.Scene
    S.lux_name = bpy.props.StringProperty(name="Name", default="my-scene")
    S.lux_scene = bpy.props.EnumProperty(name="Scene", items=scene_items, update=show_video)
    S.lux_lasers = bpy.props.BoolProperty(name="Lasers", default=True, update=lambda s, c: draw(s))
    looks = ["Follow the scene", "Fly", "Turn", "Contour", "Slice", "Trace", "Blink", "Web"]
    S.lux_look = bpy.props.EnumProperty(name="Laser look", items=[(str(i), n, "") for i, n in enumerate(looks)],
                                        update=lambda s, c: draw(s))
    for c in (LUX_OT_content, LUX_OT_beam, LUX_PT_panel):
        bpy.utils.register_class(c)
    for old in [h for h in bpy.app.handlers.frame_change_post if h.__name__ == "draw"]:
        bpy.app.handlers.frame_change_post.remove(old)
    bpy.app.handlers.frame_change_post.append(draw)


register()
