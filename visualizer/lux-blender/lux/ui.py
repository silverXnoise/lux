"""The Lux tab in the 3D view's sidebar, and the clip panel in the node editor."""

import json

import bpy

import library

from . import api, export, link, nodes, studio


class LUX_UL_clips(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active, prop, index):
        row = layout.row()
        row.label(text=f"{index + 1}  {item.name.replace('_', ' ')}")
        right = row.row()
        right.alignment, right.active = "RIGHT", False
        right.label(text=item.text)

    def filter_items(self, context, data, prop):
        rows = getattr(data, prop)
        text = self.filter_name.lower().replace(" ", "_")
        return ([self.bitflag_filter_item if text in r.name.lower() else 0 for r in rows] if text else []), []


class Panel:
    bl_space_type, bl_region_type, bl_category = "VIEW_3D", "UI", "Lux"

    @classmethod
    def poll(cls, context):
        return context.scene.lux.active


class LUX_PT_start(Panel, bpy.types.Panel):
    bl_idname, bl_label = "LUX_PT_start", "Lux"

    @classmethod
    def poll(cls, context):
        return not context.scene.lux.active

    def draw(self, context):
        if api.lux_scene():
            self.layout.operator("lux.back", icon="LOOP_BACK")
            return
        self.layout.operator("lux.new", icon="LIGHT_SPOT")
        self.layout.operator_menu_enum("lux.load", "show", text="Start from a show", icon="FILE_FOLDER")


class LUX_PT_guide(Panel, bpy.types.Panel):
    bl_idname, bl_label = "LUX_PT_guide", "Working with Claude"

    @classmethod
    def poll(cls, context):
        return context.scene.lux.active and context.scene.lux.guide_title

    def draw(self, context):
        x, layout = context.scene.lux, self.layout
        for s in x.guide_steps:
            row = layout.row()
            row.active = s.state != "todo"
            row.label(text=s.text, icon={"done": "CHECKMARK", "now": "RIGHTARROW", "todo": "DOT"}[s.state])
        box = layout.box()
        box.label(text=x.guide_title)
        wide = max(20, int(context.region.width / 7.5 / context.preferences.system.ui_scale))
        for line in nodes.wrap(x.guide_text, wide) if x.guide_text else ():
            box.label(text=line)
        choices = json.loads(x.guide_choices or "[]")
        if choices:
            layout.prop(x, "guide_note", text="", placeholder="Add a note")
            for c in choices:
                layout.operator("lux.answer", text=c).choice = c


class LUX_PT_show(Panel, bpy.types.Panel):
    bl_idname, bl_label = "LUX_PT_show", "Show"

    def draw(self, context):
        x, layout = context.scene.lux, self.layout
        if x.problem:
            layout.label(text=x.problem, icon="ERROR")
        layout.prop(x, "name", text="")
        row = layout.row(align=True)
        row.operator_menu_enum("lux.load", "show", text="Load show")
        row.operator("lux.open_file", text="", icon="FILE_FOLDER")
        row.operator("lux.save_file", text="", icon="FILE_TICK")
        row = layout.row(align=True)
        row.operator("lux.track", text=bpy.path.basename(x.track) or "Choose track", icon="SOUND")
        col = layout.column(align=True)
        col.prop(x, "bpm")
        col.prop(x, "start")


class LUX_PT_clips(Panel, bpy.types.Panel):
    bl_idname, bl_label = "LUX_PT_clips", "Clips"

    def draw(self, context):
        x, layout = context.scene.lux, self.layout
        row = layout.row()
        row.template_list("LUX_UL_clips", "", x, "clips", x, "clip", rows=6)
        col = row.column(align=True)
        col.operator("lux.clip_add", text="", icon="ADD")
        for what, icon in (("remove", "REMOVE"), ("copy", "DUPLICATE"), ("up", "TRIA_UP"), ("down", "TRIA_DOWN")):
            col.operator("lux.clip_do", text="", icon=icon).what = what
        row = layout.row(align=True)
        row.operator("lux.here", icon="PLAY_SOUND", text="At playhead")
        row.operator_menu_enum("lux.preset", "preset", text="Add preset")


class ClipPanel(Panel):
    @classmethod
    def poll(cls, context):
        return context.scene.lux.active and api.current(context.scene) is not None


class LUX_PT_effect(ClipPanel, bpy.types.Panel):
    bl_idname, bl_label = "LUX_PT_effect", "Effect"

    def draw(self, context):
        layout, clip = self.layout, api.current(context.scene)
        c, main = clip.lux_clip, studio.main_effect(clip)
        row = layout.row(align=True)
        row.operator("lux.clip_effect", text=main.effect.replace("_", " ").capitalize() if main else "Choose an effect", icon="DOWNARROW_HLT")
        if main:
            row.operator("lux.effect_code", text="", icon="TEXT").effect = main.effect
        row.operator("lux.nodes", text="", icon="NODETREE")
        layout.use_property_split = True
        col = layout.column()
        if main:
            driven = {s.setting for s in main.inputs if s.is_linked}
            for k, v in library.effect(main.effect).SETTINGS.items():
                if k in driven:
                    col.label(text=f"{nodes.label(k)}: from a node", icon="NODETREE")
                elif nodes.key(main, k) in clip:
                    col.prop(clip, f'["{nodes.key(main, k)}"]', text=nodes.label(k))
        col.separator()
        col.prop(c, "hue")
        col.prop(c, "tint")
        col.prop(c, "flash")
        col.prop(c, "follow")
        if not c.follow:
            col.prop(c, "level")
        row = layout.row(align=True)
        row.operator("lux.key", icon="KEYFRAME")
        row.operator("lux.preset_save", icon="PRESET", text="Save as preset")


class LUX_PT_timing(ClipPanel, bpy.types.Panel):
    bl_idname, bl_label, bl_options = "LUX_PT_timing", "Timing", {"DEFAULT_CLOSED"}

    def draw(self, context):
        c, layout = api.current(context.scene).lux_clip, self.layout
        layout.use_property_split = True
        layout.prop(c, "bars")
        layout.prop(c, "pinned")
        if c.pinned:
            layout.prop(c, "at")
        layout.prop(c, "transition")
        if c.transition != "none":
            layout.prop(c, "transition_seconds", text="Length")
            layout.prop(c, "own_transition_colour")
            if c.own_transition_colour:
                layout.prop(c, "transition_colour", text="Colour")
        col = layout.column(align=True)
        for k in ("fade_in", "fade_out", "dark_end"):
            col.prop(c, k)
        col = layout.column(align=True)
        for k in ("age_from", "age_to"):
            col.prop(c, k)
        col = layout.column(align=True)
        for k in ("ripple", "ripple_hits", "glitch", "glitch_hits"):
            col.prop(c, k)
        col = layout.column(align=True)
        for k in ("kicks", "snares", "notes"):
            col.prop(c, k)
        layout.prop(c, "breath_track")
        layout.prop(c, "loop")


class LUX_PT_video(ClipPanel, bpy.types.Panel):
    bl_idname, bl_label = "LUX_PT_video", "Video"

    def draw(self, context):
        layout, clip = self.layout, api.current(context.scene)
        for n in clip.lux_clip.graph.nodes:
            if n.bl_idname == "LuxFilm":
                box = layout.box()
                n.draw_buttons(context, box)
                col = box.column(align=True)
                for s in n.inputs:
                    s.draw(context, col, n, s.name)
        layout.operator("lux.film_add", icon="FILE_MOVIE")


class LUX_PT_lasers(ClipPanel, bpy.types.Panel):
    bl_idname, bl_label = "LUX_PT_lasers", "Lasers"

    def draw(self, context):
        layout, clip = self.layout, api.current(context.scene)
        c = clip.lux_clip
        for n in c.graph.nodes:
            if n.bl_idname == "LuxLook":
                layout.prop(n, "look")
        row = layout.row(align=True)
        row.prop(c, "laser_from", text="From")
        row.prop(c, "laser_to", text="To")
        row = layout.row(align=True)
        row.prop(c, "laser_one", text="")
        row.prop(c, "laser_two", text="")
        layout.separator()
        if context.mode == "EDIT_CURVE":
            layout.label(text="Draw on the cubes")
            layout.operator("lux.path_finish", icon="CHECKMARK")
        else:
            row = layout.row(align=True)
            row.operator("lux.path_draw", icon="GREASEPENCIL")
            row.operator("lux.path_use", icon="CURVE_DATA")
        for n in c.graph.nodes:
            if n.bl_idname == "LuxPathNode" and n.path:
                box = layout.box()
                row = box.row()
                row.prop(n.path, "name", text="")
                row.operator("lux.path_remove", text="", icon="X").node = n.name
                nodes.draw_path(n.path, box)


class LUX_PT_dj(ClipPanel, bpy.types.Panel):
    bl_idname, bl_label = "LUX_PT_dj", "DJ"

    def draw(self, context):
        layout, x = self.layout, context.scene.lux
        c = api.current(context.scene).lux_clip
        row = layout.row(align=True)
        row.prop(x, "dj_light", toggle=True, icon="LIGHT_SPOT")
        row.operator("lux.dj_pose", text="", icon="ARMATURE_DATA")
        layout.operator("lux.dj_reveal", icon="HIDE_OFF")
        layout.use_property_split = True
        layout.prop(c, "reveal")
        if c.reveal.strip():
            layout.prop(c, "reveal_style")
            layout.prop(c, "reveal_colour")
        layout.prop(c, "dj")


class LUX_PT_preview(Panel, bpy.types.Panel):
    bl_idname, bl_label = "LUX_PT_preview", "Preview and Beam"

    def draw(self, context):
        x, layout = context.scene.lux, self.layout
        row = layout.row(align=True)
        row.prop(x, "preview", toggle=True)
        row.prop(x, "quality", text="")
        col = layout.column(align=True)
        col.prop(x, "projector_level")
        row = col.row(align=True)
        row.prop(x, "lasers", text="", icon="CHECKBOX_HLT" if x.lasers else "CHECKBOX_DEHLT")
        row.prop(x, "laser_level")
        col.prop(x, "room")
        col.prop(x, "noir")
        layout.operator("lux.live", text="Stop live preview" if export.live.on else "Preview in Beam", icon="PLAY", depress=export.live.on)
        layout.operator("lux.build", text="Stop building" if export.maker.busy else "Build show for Beam", icon="RENDER_ANIMATION")
        if export.maker.busy:
            layout.progress(factor=export.maker.done, text=export.maker.message)
        elif export.maker.message:
            layout.label(text=export.maker.message)
        if export.maker.result:
            layout.operator("lux.play_built", icon="PLAY")
        layout.label(text="Claude can connect" if link.server.on else "Claude can't connect", icon="LINKED" if link.server.on else "UNLINKED")


class LUX_PT_code(bpy.types.Panel):
    bl_idname, bl_label = "LUX_PT_code", "Lux effect"
    bl_space_type, bl_region_type, bl_category = "TEXT_EDITOR", "UI", "Lux"

    def draw(self, context):
        self.layout.operator("lux.effect_apply", icon="FILE_REFRESH")
        self.layout.operator("lux.effect_new", icon="DUPLICATE")


def code_header(self, context):
    from . import ops
    text = context.space_data.text
    if text and any(text in f.values() for f in ops.edited().values()):
        self.layout.separator()
        self.layout.operator("lux.effect_apply", icon="FILE_REFRESH")
        self.layout.operator("lux.effect_new", icon="DUPLICATE")


def add_menu(self, context):
    self.layout.operator("lux.new", text="Lux show", icon="LIGHT_SPOT")


CLASSES = (LUX_UL_clips, LUX_PT_start, LUX_PT_guide, LUX_PT_show, LUX_PT_clips, LUX_PT_effect, LUX_PT_timing, LUX_PT_video, LUX_PT_lasers, LUX_PT_dj, LUX_PT_preview, LUX_PT_code)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.VIEW3D_MT_add.append(add_menu)
    bpy.types.TEXT_HT_header.append(code_header)


def unregister():
    bpy.types.TEXT_HT_header.remove(code_header)
    bpy.types.VIEW3D_MT_add.remove(add_menu)
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
