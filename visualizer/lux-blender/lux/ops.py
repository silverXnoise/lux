"""Every button."""

import json
import re
import shutil
from pathlib import Path

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, StringProperty

import library

from . import api, author, core, export, mapping, nodes, props, render, rig, setup, showfile, studio

_kept = {}


def kept(kind, items):
    _kept[kind] = items or [("none", "Nothing yet", "")]
    return _kept[kind]


class Lux:
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.scene and context.scene.lux.active

    def execute(self, context):
        try:
            return self.do(context) or {"FINISHED"}
        except (ValueError, OSError, SystemExit, export.beam.BeamError) as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}


class NeedsClip(Lux):
    @classmethod
    def poll(cls, context):
        return context.scene and context.scene.lux.active and api.current(context.scene) is not None


# --- Shows and presets ----------------------------------------------------------
class LUX_OT_new(Lux, bpy.types.Operator):
    """Make a new scene with the cube wall, three projectors and four lasers"""
    bl_idname, bl_label = "lux.new", "New Lux show"

    @classmethod
    def poll(cls, context):
        return True

    def do(self, context):
        setup.build()


class LUX_OT_load(Lux, bpy.types.Operator):
    """Open one of the finished shows, to change it or learn from it. It takes the place of the clips you have"""
    bl_idname, bl_label = "lux.load", "Load show"
    show: EnumProperty(name="Show", items=lambda s, c: kept("shows", [(k, k.replace("_", " ").capitalize(), str(p)) for k, p in api.shows().items()]))

    @classmethod
    def poll(cls, context):
        return True

    def do(self, context):
        if not context.scene.lux.active:
            setup.build()
        n = api.load(bpy.context.scene, api.shows()[self.show])
        self.report({"INFO"}, f"Loaded {n} clips")


class LUX_OT_import(Lux, bpy.types.Operator):
    """Open a show file (.toml) from anywhere"""
    bl_idname, bl_label = "lux.open_file", "Open show file"
    filepath: StringProperty(subtype="FILE_PATH")
    filter_glob: StringProperty(default="*.toml", options={"HIDDEN"})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def do(self, context):
        api.load(context.scene, self.filepath)


class LUX_OT_export(Lux, bpy.types.Operator):
    """Save the clips as a show file. Nodes, videos, drawn paths and keyframes stay in the .blend"""
    bl_idname, bl_label = "lux.save_file", "Save show file"
    filepath: StringProperty(subtype="FILE_PATH")
    filter_glob: StringProperty(default="*.toml", options={"HIDDEN"})

    def invoke(self, context, event):
        self.filepath = bpy.path.clean_name(context.scene.lux.name).lower() + ".toml"
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def do(self, context):
        Path(self.filepath).with_suffix(".toml").write_text(showfile.toml(showfile.full(context.scene)), encoding="utf-8", newline="\n")


class LUX_OT_track(Lux, bpy.types.Operator):
    """Choose the music. Lux finds how loud it is, and where it starts"""
    bl_idname, bl_label = "lux.track", "Choose track"
    filepath: StringProperty(subtype="FILE_PATH")
    filter_glob: StringProperty(default="*.mp3;*.wav;*.flac;*.m4a;*.ogg;*.aiff", options={"HIDDEN"})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def do(self, context):
        api.set_track(context.scene, self.filepath)


class LUX_OT_preset(Lux, bpy.types.Operator):
    """Add a ready-made part to the end of the show"""
    bl_idname, bl_label = "lux.preset", "Add preset"
    preset: EnumProperty(name="Preset", items=lambda s, c: kept("presets", [(k, k.replace("_", " ").capitalize(), showfile.read(p).get("about", "")) for k, p in api.presets().items()]))

    def do(self, context):
        api.load(context.scene, api.presets()[self.preset], replace=False)


class LUX_OT_preset_save(NeedsClip, bpy.types.Operator):
    """Keep this clip, to use in other shows"""
    bl_idname, bl_label = "lux.preset_save", "Save clip as preset"
    name: StringProperty(name="Name")
    about: StringProperty(name="About")
    count: IntProperty(name="Clips", default=1, min=1, description="How many clips to keep, starting with this one")

    def invoke(self, context, event):
        self.name = api.current(context.scene).lux_clip.label
        return context.window_manager.invoke_props_dialog(self)

    def do(self, context):
        i = context.scene.lux.clip
        path = api.save_preset(context.scene, api.clips(context.scene)[i:i + self.count], self.name, self.about)
        self.report({"INFO"}, f"Saved {path.stem}")


# --- Clips ------------------------------------------------------------------------
class LUX_OT_clip_add(Lux, bpy.types.Operator):
    """Add a clip after this one"""
    bl_idname, bl_label = "lux.clip_add", "Add clip"
    bl_property = "effect"
    effect: EnumProperty(name="Effect", items=props.effect_items)

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {"RUNNING_MODAL"}

    def do(self, context):
        scene = context.scene
        at = scene.lux.clip + 1 if api.clips(scene) else 0
        api.add_clip(scene, {"effect": self.effect, "bars": 4}, at)
        api.retime(scene)
        scene.lux.clip = at


class LUX_OT_clip_effect(NeedsClip, bpy.types.Operator):
    """Give this clip another effect"""
    bl_idname, bl_label = "lux.clip_effect", "Change effect"
    bl_property = "effect"
    effect: EnumProperty(name="Effect", items=props.effect_items)

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {"RUNNING_MODAL"}

    def do(self, context):
        api.set_effect(api.current(context.scene), self.effect)
        api.retime(context.scene)


class LUX_OT_clip_do(NeedsClip, bpy.types.Operator):
    """Change the list of clips"""
    bl_idname, bl_label = "lux.clip_do", "Clip"
    what: EnumProperty(items=[(k, k.capitalize(), "") for k in ("remove", "copy", "up", "down", "go")])

    def do(self, context):
        s = context.scene
        clip = api.current(s)
        if self.what == "remove":
            api.remove_clip(s, clip)
        elif self.what == "copy":
            api.copy_clip(s, clip)
            s.lux.clip += 1
        elif self.what == "go":
            s.frame_set(api.span(s, clip)[0])
        else:
            api.move_clip(s, clip, -1 if self.what == "up" else 1)


class LUX_OT_here(Lux, bpy.types.Operator):
    """Choose the clip under the playhead"""
    bl_idname, bl_label = "lux.here", "Clip at the playhead"

    def do(self, context):
        s = context.scene
        show = studio.studio.current_show(s)
        s.lux.clip = show.clips.index(show.clip(s.frame_current / api.FPS))


class LUX_OT_key(NeedsClip, bpy.types.Operator):
    """Keyframe every setting of this clip's effects at the playhead. For just one, put the pointer on it and press I"""
    bl_idname, bl_label = "lux.key", "Key all settings"

    def do(self, context):
        clip = api.current(context.scene)
        uids = {n.uid for n in clip.lux_clip.graph.nodes if n.bl_idname == "LuxEffect"}
        for k in list(clip.keys()):
            if k.split(".")[0] in uids:
                clip.keyframe_insert(f'["{k}"]')


# --- Effects' code -------------------------------------------------------------------
class LUX_OT_effect_code(Lux, bpy.types.Operator):
    """Open the effect's shader and settings in Blender's text editor"""
    bl_idname, bl_label = "lux.effect_code", "Edit effect code"
    effect: StringProperty()

    def do(self, context):
        folder = core.CUBE_WALL / "effects" / self.effect
        for name in ("effect.py", "picture.glsl"):
            path = folder / name
            text = next((t for t in bpy.data.texts if t.filepath and Path(bpy.path.abspath(t.filepath)) == path), None) or bpy.data.texts.load(str(path))
        bpy.ops.wm.window_new()
        area = context.window_manager.windows[-1].screen.areas[0]
        area.type = "TEXT_EDITOR"
        area.spaces.active.text = text
        area.spaces.active.show_region_ui = False


def edited():
    """{effect: {file: text}} for the open files of effects."""
    out, home = {}, core.CUBE_WALL / "effects"
    for t in bpy.data.texts:
        path = Path(bpy.path.abspath(t.filepath)) if t.filepath else None
        if path and path.parent.parent == home:
            out.setdefault(path.parent.name, {})[path.name] = t
    return out


def reload_effect(name):
    library._effects.pop(name, None)
    nodes._about.pop(name, None)
    render.forget(f"effect:{name}")
    library.effect(name)
    render.program(f"effect:{name}")
    props.forget_items()
    for tree in bpy.data.node_groups:
        for n in (tree.nodes if tree.bl_idname == nodes.TREE else ()):
            if n.bl_idname == "LuxEffect" and n.effect == name:
                n.settle()
    studio.studio.plan = None
    studio.dirty()


class LUX_OT_effect_new(Lux, bpy.types.Operator):
    """Save the code in the text editor as an effect of your own, and leave the original alone"""
    bl_idname, bl_label = "lux.effect_new", "Save as new effect"
    name: StringProperty(name="Name")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def do(self, context):
        text = context.space_data.text
        old = Path(bpy.path.abspath(text.filepath)).parent.name
        name = api.new_effect(old, self.name, {k: t.as_string() for k, t in edited().get(old, {}).items()})
        for t in edited().get(old, {}).values():
            t.filepath = str(core.CUBE_WALL / "effects" / name / Path(t.filepath).name)
            t.name = f"{name} {Path(t.filepath).name}"
        clip = api.current(context.scene)
        main = clip and studio.main_effect(clip)
        if main and main.effect == old:
            api.swap_keeping(main, name)
        self.report({"INFO"}, f"Saved as {name}")


class LUX_OT_effect_apply(Lux, bpy.types.Operator):
    """Save this effect's code and use it now. It changes every clip and show that uses the effect"""
    bl_idname, bl_label = "lux.effect_apply", "Save and use"

    def do(self, context):
        text = context.space_data.text
        name = Path(bpy.path.abspath(text.filepath)).parent.name
        try:
            api.write_effect(name, {k: t.as_string() for k, t in edited()[name].items()})
        except Exception as e:
            raise ValueError(str(e)[:400]) from None


# --- Videos --------------------------------------------------------------------------
class LUX_OT_film_add(NeedsClip, bpy.types.Operator):
    """Put a video on the projectors. Lux works out how it should land on the set"""
    bl_idname, bl_label = "lux.film_add", "Load video"
    filepath: StringProperty(subtype="FILE_PATH")
    filter_glob: StringProperty(default="*.mp4;*.mov;*.mkv;*.webm;*.avi;*.gif;*.m4v", options={"HIDDEN"})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def do(self, context):
        node = api.add_film(api.current(context.scene), self.filepath)
        self.report({"INFO"}, f"{nodes.label(node.way)}: {node.why}")


class LUX_OT_film_auto(NeedsClip, bpy.types.Operator):
    """Look at the video again and choose the mapping"""
    bl_idname, bl_label = "lux.film_auto", "Choose mapping for me"
    node: StringProperty()

    def do(self, context):
        api.current(context.scene).lux_clip.graph.nodes[self.node].map_it()


# --- Laser paths -----------------------------------------------------------------------
class LUX_OT_path_draw(NeedsClip, bpy.types.Operator):
    """Draw on the cubes with the mouse or a pen. Press Finish when you are done"""
    bl_idname, bl_label = "lux.path_draw", "Draw a path"

    def do(self, context):
        s = context.scene
        if context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        clip = api.current(s)
        obj = api.new_curve(s, "Laser path", [])
        obj.show_in_front = True
        api.add_path(clip, obj)
        for o in context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        area = next((a for a in context.window.screen.areas if a.type == "VIEW_3D"), None)
        if not area:
            raise ValueError("Open a 3D view to draw in.")
        with context.temp_override(area=area, region=next(r for r in area.regions if r.type == "WINDOW")):
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.wm.tool_set_by_id(name="builtin.draw", space_type="VIEW_3D")
        paint = s.tool_settings.curve_paint_settings
        paint.curve_type, paint.depth_mode, paint.surface_offset = "BEZIER", "SURFACE", 0.01
        paint.use_stroke_endpoints, paint.use_corners_detect = False, True


class LUX_OT_path_finish(Lux, bpy.types.Operator):
    """Finish drawing"""
    bl_idname, bl_label = "lux.path_finish", "Finish"

    def do(self, context):
        bpy.ops.object.mode_set(mode="OBJECT")
        studio.dirty()


class LUX_OT_path_use(NeedsClip, bpy.types.Operator):
    """Send the selected curves or meshes to the lasers. With a mesh in edit mode, use its selected edges"""
    bl_idname, bl_label = "lux.path_use", "Use selection"

    def do(self, context):
        clip = api.current(context.scene)
        if context.mode == "EDIT_MESH":
            obj = context.edit_object
            obj.update_from_editmode()
            edges = [e.vertices[:] for e in obj.data.edges if e.select]
            if not edges:
                raise ValueError("Select some edges first.")
            path = api.path_from_edges(context.scene, obj, edges)
            bpy.ops.object.mode_set(mode="OBJECT")
            api.add_path(clip, path)
            return
        good = [o for o in context.selected_objects if o.type in {"CURVE", "MESH", "FONT", "SURFACE"}]
        if not good:
            raise ValueError("Select a curve or a mesh first.")
        for o in good:
            api.add_path(clip, o)


class LUX_OT_path_remove(NeedsClip, bpy.types.Operator):
    """Take this path off the lasers. The curve stays in the scene"""
    bl_idname, bl_label = "lux.path_remove", "Remove path"
    node: StringProperty()

    def do(self, context):
        tree = api.current(context.scene).lux_clip.graph
        tree.nodes.remove(tree.nodes[self.node])
        studio.dirty()


# --- Blender scenes as layers --------------------------------------------------------------
class Layer(NeedsClip):
    node: StringProperty()

    def get(self, context):
        clip = api.current(context.scene)
        return clip, clip.lux_clip.graph.nodes[self.node]


class LUX_OT_layer_new(Layer, bpy.types.Operator):
    """Make a scene of loose cubes seen by the projectors, to animate any way Blender can"""
    bl_idname, bl_label = "lux.layer_new", "New scene for this"

    def do(self, context):
        author.new(*self.get(context))


class LUX_OT_layer_open(Layer, bpy.types.Operator):
    """Go to that scene. Come back with the scene list at the top right"""
    bl_idname, bl_label = "lux.layer_open", "Open scene"

    def do(self, context):
        context.window.scene = self.get(context)[1].scene


class LUX_OT_layer_render(Layer, bpy.types.Operator):
    """Render that scene in the background, from all three projectors"""
    bl_idname, bl_label = "lux.layer_render", "Render layer"

    def do(self, context):
        author.start(*self.get(context))


class LUX_OT_back(Lux, bpy.types.Operator):
    """Return to the show"""
    bl_idname, bl_label = "lux.back", "Back to the show"

    @classmethod
    def poll(cls, context):
        return api.lux_scene() is not None

    def do(self, context):
        context.window.scene = next(s for s in bpy.data.scenes if s.lux.active)


class LUX_OT_nodes(NeedsClip, bpy.types.Operator):
    """Open this clip's nodes under the 3D view"""
    bl_idname, bl_label = "lux.nodes", "Edit nodes"

    def do(self, context):
        setup.open_nodes(context)


# --- Beam --------------------------------------------------------------------------------------
class LUX_OT_live(Lux, bpy.types.Operator):
    """Open this stage in Beam, and have it follow Blender as you work and play"""
    bl_idname, bl_label = "lux.live", "Preview in Beam"
    bl_options = {"REGISTER"}

    def do(self, context):
        if export.live.on:
            export.live.stop()
        else:
            export.open_live()


class LUX_OT_build(Lux, bpy.types.Operator):
    """Draw the whole show at full size and pack it for Beam"""
    bl_idname, bl_label = "lux.build", "Build show for Beam"
    bl_options = {"REGISTER"}

    def do(self, context):
        if export.maker.busy:
            export.maker.stop()
        else:
            export.maker.start(context.scene)


class LUX_OT_play_built(Lux, bpy.types.Operator):
    """Open the finished show in Beam and play it with its music"""
    bl_idname, bl_label = "lux.play_built", "Play in Beam"
    bl_options = {"REGISTER"}

    def do(self, context):
        made = export.maker.result
        if not made:
            raise ValueError("Build the show first.")
        export.live.stop()
        export.beam.start(core.BEAM, made["beam"])
        export.beam.house(False)
        export.play(made["show"])


# --- The guide ------------------------------------------------------------------------------------
class LUX_OT_answer(Lux, bpy.types.Operator):
    """Send this answer to Claude"""
    bl_idname, bl_label = "lux.answer", "Answer"
    bl_options = {"REGISTER"}
    choice: StringProperty()

    def do(self, context):
        from . import link
        link.answer(context.scene, self.choice)


# --- The DJ -----------------------------------------------------------------------
class LUX_OT_dj_reveal(NeedsClip, bpy.types.Operator):
    """Flash the spotlights at the playhead, to show the DJ for a moment"""
    bl_idname, bl_label = "lux.dj_reveal", "Show the DJ here"
    beats: FloatProperty(name="Beats", default=1, min=0.125, max=8)

    def do(self, context):
        scene = context.scene
        show = studio.studio.current_show(scene)
        t = scene.frame_current / api.FPS
        i = show.clips.index(show.clip(t))
        clip, c = show.clips[i], api.clips(scene)[i].lux_clip
        steps = round((t - clip.start) / clip.BAR * 16)  # on the nearest sixteenth
        if not 0 <= steps < clip.bars * 16:
            raise ValueError("Move the playhead into a clip first.")
        c.reveal = ", ".join(filter(None, (c.reveal.strip().strip(","), f"{steps / 16:g} {self.beats:g}")))
        scene.lux.clip = i


class LUX_OT_dj_pose(Lux, bpy.types.Operator):
    """Pose the DJ by hand: turns on the work light and opens the rig. Your keyframes go on top of the clip's moves"""
    bl_idname, bl_label = "lux.dj_pose", "Pose the DJ"

    def do(self, context):
        arm = rig.dj(context.scene)
        if not arm:
            raise ValueError("This scene has no DJ.")
        if context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        for o in context.selected_objects:
            o.select_set(False)
        arm.select_set(True)
        context.view_layer.objects.active = arm
        arm.show_in_front = context.scene.lux.dj_light = True
        bpy.ops.object.mode_set(mode="POSE")


CLASSES = [c for c in list(globals().values()) if isinstance(c, type) and issubclass(c, bpy.types.Operator) and c is not bpy.types.Operator]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
