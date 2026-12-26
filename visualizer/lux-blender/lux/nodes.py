"""The node editor: what a clip shows, and where it goes.

Pictures (yellow) end in Projectors, laser light (green) ends in Lasers, and
numbers (grey) can drive any setting. The numbers themselves live on the clip's
empty, so keyframes show up in Blender's own timeline and graph editor.
"""

import math

import bpy
import numpy as np
from bpy.props import EnumProperty, FloatProperty, FloatVectorProperty, PointerProperty, StringProperty, BoolProperty

import library

from . import film, mapping, props
from .props import changed

TREE = "LuxTree"


# --- Settings, kept on the clip -------------------------------------------------
def key(node, setting):
    return f"{node.uid}.{setting}"


def put(owner, name, value, about="", soft=None):
    owner[name] = tuple(map(float, value)) if hasattr(value, "__len__") else float(value)
    ui = owner.id_properties_ui(name)
    if hasattr(value, "__len__"):
        ui.update(subtype="COLOR", min=0.0, max=20.0, soft_min=0.0, soft_max=2.0, default=tuple(map(float, value)), description=about)
    else:
        lo, hi = soft or (min(0.0, value * 2), max(1.0, abs(value) * 2.5))
        ui.update(soft_min=lo, soft_max=hi, default=float(value), description=about)


def drop(owner, prefix):
    for k in [k for k in owner.keys() if k.startswith(prefix)]:
        del owner[k]
    for bag in _bags(owner):
        for c in [c for c in bag.fcurves if c.data_path.startswith(f'["{prefix}')]:
            bag.fcurves.remove(c)


def _bags(owner):
    from bpy_extras import anim_utils
    data = owner.animation_data
    bag = anim_utils.action_get_channelbag_for_slot(data.action, data.action_slot) if data and data.action else None
    return [bag] if bag else []


class LuxTree(bpy.types.NodeTree):
    """What one Lux clip shows"""
    bl_idname, bl_label, bl_icon = TREE, "Lux", "LIGHT_SPOT"
    owner: PointerProperty(type=bpy.types.Object)

    @classmethod
    def get_from_context(cls, context):
        from . import api
        clip = api.current(context.scene)
        return (clip.lux_clip.graph, clip.lux_clip.graph, clip) if clip and clip.lux_clip.graph else (None, None, None)

    def update(self):
        for link in list(self.links):
            if link.is_valid and link.from_socket.bl_idname != link.to_socket.bl_idname:
                self.links.remove(link)
        changed()


class Socket:
    def draw_color(self, context, node):
        return self.tone

    @classmethod
    def draw_color_simple(cls):
        return cls.tone


class LuxPictureSocket(Socket, bpy.types.NodeSocket):
    bl_idname, bl_label, tone = "LuxPictureSocket", "Picture", (0.9, 0.75, 0.2, 1)

    def draw(self, context, layout, node, text):
        layout.label(text=text)


class LuxLightSocket(Socket, bpy.types.NodeSocket):
    bl_idname, bl_label, tone = "LuxLightSocket", "Laser light", (0.2, 0.9, 0.45, 1)

    def draw(self, context, layout, node, text):
        layout.label(text=text)


class LuxNumberSocket(Socket, bpy.types.NodeSocket):
    bl_idname, bl_label, tone = "LuxNumberSocket", "Number", (0.63, 0.63, 0.63, 1)
    setting: StringProperty()

    def draw(self, context, layout, node, text):
        owner = self.id_data.owner
        name = key(node, self.setting)
        if self.is_output or self.is_linked or not owner or name not in owner:
            layout.label(text=text)
        else:
            layout.prop(owner, f'["{name}"]', text=text)


def label(name):
    return name.replace("_", " ").capitalize()


class Node:
    uid: StringProperty()
    NUMBERS = {}  # setting: (value, (soft lowest, soft highest), about)

    @classmethod
    def poll(cls, tree):
        return tree.bl_idname == TREE

    def init(self, context):
        self.name_it(self.bl_label)
        self.make()

    def name_it(self, base):
        owner = self.id_data.owner
        used = {n.uid for n in self.id_data.nodes if n != self}
        n, uid = 1, base
        while uid in used or owner and any(k.startswith(uid + ".") for k in owner.keys()):
            n += 1
            uid = f"{base} {n}"
        self.uid = uid

    def make(self):
        self.numbers()

    def numbers(self):
        owner = self.id_data.owner
        for name, (value, soft, about) in self.NUMBERS.items():
            s = self.inputs.new("LuxNumberSocket", label(name))
            s.setting = name
            if owner:
                put(owner, key(self, name), value, about, soft)

    def copy(self, node):
        owner, old = self.id_data.owner, node.uid
        self.name_it(old.rstrip(" 0123456789") or old)
        if owner:
            for k in [k for k in owner.keys() if k.startswith(old + ".")]:
                put(owner, f"{self.uid}.{k[len(old) + 1:]}", owner[k])

    def free(self):
        if self.id_data.owner:
            drop(self.id_data.owner, self.uid + ".")

    def draw_label(self):
        return self.uid or self.bl_label


def swap_effect(self, context):
    self.rebuild()
    changed()


class LuxEffect(Node, bpy.types.Node):
    """A template from the cube wall, with its settings"""
    bl_idname, bl_label, bl_width_default = "LuxEffect", "Effect", 200
    effect: EnumProperty(name="Effect", items=props.effect_items, update=swap_effect)

    def make(self):
        self.outputs.new("LuxPictureSocket", "Picture")
        self.rebuild()

    def rebuild(self):
        owner, settings = self.id_data.owner, library.effect(self.effect).SETTINGS
        kept = {s.setting: s for s in self.inputs}
        for name, s in kept.items():
            if name not in settings:
                self.inputs.remove(s)
        if owner:
            old = {k[len(self.uid) + 1:] for k in owner.keys() if k.startswith(self.uid + ".")}
            for name in old - set(settings):
                drop(owner, key(self, name))
        for name, value in settings.items():
            if not hasattr(value, "__len__") and name not in kept:
                self.inputs.new("LuxNumberSocket", label(name)).setting = name
            if owner:
                put(owner, key(self, name), value, about(self.effect, name))

    def settle(self):
        """After its code changed: new settings appear, and the others keep their values."""
        owner = self.id_data.owner
        kept = {k: tuple(owner[k]) if hasattr(owner[k], "__len__") else owner[k] for k in owner.keys() if k.startswith(self.uid + ".")} if owner else {}
        self.rebuild()
        for k, v in kept.items():
            if k in owner:
                owner[k] = v

    def draw_buttons(self, context, layout):
        row = layout.row(align=True)
        row.prop(self, "effect", text="")
        row.operator("lux.effect_code", text="", icon="TEXT").effect = self.effect
        owner = self.id_data.owner
        if owner:
            for name, value in library.effect(self.effect).SETTINGS.items():
                if hasattr(value, "__len__") and key(self, name) in owner:
                    layout.row().prop(owner, f'["{key(self, name)}"]', text=label(name))


_about = {}


def about(effect, setting):
    """The note beside a setting in effect.py."""
    if effect not in _about:
        from . import core
        import re
        text = (core.CUBE_WALL / "effects" / effect / "effect.py").read_text(encoding="utf-8")
        _about[effect] = {}
        for line in text.splitlines():
            if "#" in line and (names := re.findall(r'"(\w+)":', line.split("#")[0])):
                for n in names:
                    _about[effect][n] = line.split("#", 1)[1].strip().capitalize()
    return _about[effect].get(setting, "")


def new_film(self, context):
    if self.path:
        self.map_it()
    changed()


class LuxFilm(Node, bpy.types.Node):
    """Your own video. Lux looks at it and works out how it should land on the set"""
    bl_idname, bl_label, bl_width_default = "LuxFilm", "Video", 240
    path: StringProperty(name="File", subtype="FILE_PATH", update=new_film)
    way: EnumProperty(name="Mapping", update=lambda s, c: s.map_it(s.way) if not s.get("_busy") else None,
                      items=[(k, label(k), v) for k, v in mapping.WAYS.items()])
    why: StringProperty()
    crop: FloatVectorProperty(name="Part used", size=4, default=(0, 0, 1, 1), min=0, max=1, update=changed, description="Left, bottom, width and height, 0 to 1")
    middle: FloatVectorProperty(size=2)
    extent: FloatVectorProperty(size=2, default=(7.72, 4.47))
    loop: BoolProperty(name="Loop", default=True, update=changed)
    NUMBERS = {"scale": (1.0, (0.1, 3), "Size"), "across": (0.0, (-4, 4), "Move sideways"), "up": (0.0, (-3, 3), "Move up"),
               "turn": (0.0, (-180, 180), "Degrees"), "brightness": (1.0, (0, 2), "Brightness"),
               "skip": (0.0, (0, 30), "Seconds of the video to leave out at the start"), "speed": (1.0, (0.1, 4), "Playing speed"),
               "vary": (0.0, (0, 1), "How many cubes show it mirrored, when it plays on every cube")}

    def make(self):
        self.outputs.new("LuxPictureSocket", "Picture")
        self.numbers()

    def map_it(self, way=None):
        try:
            got = mapping.choose(bpy.path.abspath(self.path), way)
        except (ValueError, OSError) as e:
            self.why = str(e)
            return None
        self["_busy"] = True
        self.way = got["way"]
        del self["_busy"]
        self.why = got["why"]
        self.crop, self.middle, self.extent = got["crop"], got["middle"], got["extent"]
        changed()
        return got

    def draw_buttons(self, context, layout):
        layout.prop(self, "path", text="")
        layout.prop(self, "way", text="")
        if self.why:
            for line in wrap(self.why, 38):
                layout.label(text=line)
        layout.operator("lux.film_auto", icon="SHADERFX").node = self.name
        layout.prop(self, "loop")

    def draw_buttons_ext(self, context, layout):
        self.draw_buttons(context, layout)
        layout.prop(self, "crop")


def wrap(text, wide):
    import textwrap
    return textwrap.wrap(text[:1].upper() + text[1:], wide)


class LuxLayer(Node, bpy.types.Node):
    """Anything you build in Blender, seen by the projectors"""
    bl_idname, bl_label, bl_width_default = "LuxLayer", "Blender scene", 220
    scene: PointerProperty(type=bpy.types.Scene, update=changed)
    folder: StringProperty(update=changed)
    progress: StringProperty()
    loop: BoolProperty(name="Loop", default=True, update=changed)
    NUMBERS = {"brightness": (1.0, (0, 2), "Brightness")}

    def make(self):
        self.outputs.new("LuxPictureSocket", "Picture")
        self.numbers()

    def draw_buttons(self, context, layout):
        if self.scene:
            layout.prop(self, "scene", text="")
            layout.operator("lux.layer_open", icon="SCENE_DATA").node = self.name
            layout.operator("lux.layer_render", icon="RENDER_ANIMATION").node = self.name
        else:
            layout.operator("lux.layer_new", icon="ADD").node = self.name
        if self.progress:
            layout.label(text=self.progress)
        layout.prop(self, "loop")


class LuxMix(Node, bpy.types.Node):
    """Join two pictures"""
    bl_idname, bl_label = "LuxMix", "Mix pictures"
    MODES = ["Mix", "Add", "Screen", "Multiply", "Difference", "Cube by cube"]
    mode: EnumProperty(name="How", items=[(str(i), n, "") for i, n in enumerate(MODES)], update=changed)
    NUMBERS = {"amount": (0.5, (0, 1), "How much of the second picture")}

    def make(self):
        self.outputs.new("LuxPictureSocket", "Picture")
        self.inputs.new("LuxPictureSocket", "First")
        self.inputs.new("LuxPictureSocket", "Second")
        self.numbers()

    def draw_buttons(self, context, layout):
        layout.prop(self, "mode", text="")


class LuxColour(Node, bpy.types.Node):
    """Change a picture's colours"""
    bl_idname, bl_label = "LuxColour", "Colour"
    tint: FloatVectorProperty(name="Tint", subtype="COLOR", default=(1, 1, 1), min=0, soft_max=2, update=changed)
    NUMBERS = {"brightness": (1.0, (0, 3), ""), "contrast": (1.0, (0.3, 3), ""), "hue": (0.0, (-180, 180), "Degrees"), "saturation": (1.0, (0, 2), "")}

    def make(self):
        self.outputs.new("LuxPictureSocket", "Picture")
        self.inputs.new("LuxPictureSocket", "Picture")
        self.numbers()

    def draw_buttons(self, context, layout):
        layout.prop(self, "tint", text="")


class LuxCubes(Node, bpy.types.Node):
    """Show a picture on some of the cubes only"""
    bl_idname, bl_label = "LuxCubes", "Choose cubes"
    PICKS = ["Random", "Rows", "Columns", "Chequer", "Big cube", "Rings"]
    pick: EnumProperty(name="Which", items=[(str(i), n, "") for i, n in enumerate(PICKS)], update=changed)
    NUMBERS = {"share": (0.5, (0, 1), "How many cubes"), "seed": (0.0, (0, 50), "Another choice for every number. Connect Beat: Hits to change on each hit"),
               "rest": (1.0, (0, 1), "Light from the other picture")}

    def make(self):
        self.outputs.new("LuxPictureSocket", "Picture")
        self.inputs.new("LuxPictureSocket", "Chosen")
        self.inputs.new("LuxPictureSocket", "Others")
        self.numbers()

    def draw_buttons(self, context, layout):
        layout.prop(self, "pick", text="")


class LuxProjectors(Node, bpy.types.Node):
    """The three projectors"""
    bl_idname, bl_label = "LuxProjectors", "Projectors"
    NUMBERS = {v: (1.0, (0, 1), f"The {v} projector's level") for v in ("front", "left", "right")}

    def make(self):
        self.inputs.new("LuxPictureSocket", "Picture")
        self.numbers()


class LuxLook(Node, bpy.types.Node):
    """A ready-made laser drawing"""
    bl_idname, bl_label = "LuxLook", "Laser look"
    look: StringProperty(name="Look", default="auto", search=props.looks_like, search_options={"SUGGESTION"}, update=changed,
                         description="auto uses the effect's own look. Separate several with commas to play them in turn")

    def make(self):
        self.outputs.new("LuxLightSocket", "Light")

    def draw_buttons(self, context, layout):
        layout.prop(self, "look", text="")


class LuxPathNode(Node, bpy.types.Node):
    """A line you drew, or one from the scene's geometry"""
    bl_idname, bl_label, bl_width_default = "LuxPathNode", "Laser path", 200
    path: PointerProperty(type=bpy.types.Object, poll=lambda s, o: o.type in {"CURVE", "MESH", "FONT", "SURFACE"}, update=changed)
    NUMBERS = {"level": (1.0, (0, 1), "Brightness")}

    def make(self):
        self.outputs.new("LuxLightSocket", "Light")
        self.numbers()

    def draw_buttons(self, context, layout):
        layout.prop(self, "path", text="")
        if self.path:
            draw_path(self.path, layout)


def draw_path(obj, layout):
    p = obj.lux_path
    layout.prop(p, "colour")
    layout.prop(p, "level")
    row = layout.row(align=True)
    row.prop(p, "start")
    row.prop(p, "end")
    layout.prop(p, "motion")
    if p.motion in ("draw", "chase"):
        layout.prop(p, "bars")
    if p.motion == "chase":
        layout.prop(p, "length")
    layout.prop(p, "laser")
    layout.prop(p, "air")


class LuxLasers(Node, bpy.types.Node):
    """The four lasers"""
    bl_idname, bl_label = "LuxLasers", "Lasers"

    def make(self):
        self.inputs.new("LuxLightSocket", "Light", use_multi_input=True)


class LuxBeat(Node, bpy.types.Node):
    """The music, as numbers"""
    bl_idname, bl_label = "LuxBeat", "Beat"
    READ = {"Kick": lambda n: math.exp(-n.kick_ago * 4.5), "Snare": lambda n: math.exp(-n.snare_ago * 4.5), "Any hit": lambda n: math.exp(-n.hit_ago * 4.5),
            "Note": lambda n: math.exp(-n.note_ago * 3), "Breath": lambda n: n.breath, "Bass": lambda n: n.low, "Voice": lambda n: n.voice,
            "Hits": lambda n: n.hits, "Through clip": lambda n: n.done, "Bar": lambda n: n.bar}

    def make(self):
        for name in self.READ:
            self.outputs.new("LuxNumberSocket", name)


class LuxWave(Node, bpy.types.Node):
    """A number that swings in time with the bars"""
    bl_idname, bl_label = "LuxWave", "Wave"
    shape: EnumProperty(name="Shape", update=changed, items=[("sine", "Sine", ""), ("triangle", "Triangle", ""), ("ramp", "Ramp", ""), ("step", "On and off", ""), ("random", "Random steps", "")])
    NUMBERS = {"bars": (2.0, (0.0625, 16), "Length of one swing"), "low": (0.0, (0, 1), ""), "high": (1.0, (0, 1), ""), "shift": (0.0, (0, 1), "Part of a swing")}

    def make(self):
        self.outputs.new("LuxNumberSocket", "Number")
        self.numbers()

    def draw_buttons(self, context, layout):
        layout.prop(self, "shape", text="")


class LuxMaths(Node, bpy.types.Node):
    """Work with two numbers"""
    bl_idname, bl_label = "LuxMaths", "Maths"
    DO = {"add": lambda a, b: a + b, "subtract": lambda a, b: a - b, "multiply": lambda a, b: a * b, "divide": lambda a, b: a / b if b else 0.0,
          "power": lambda a, b: max(a, 0) ** b, "smallest": min, "largest": max, "above": lambda a, b: float(a > b)}
    op: EnumProperty(name="Do", items=[(k, k.capitalize(), "") for k in DO], default="multiply", update=changed)
    NUMBERS = {"first": (1.0, (-10, 10), ""), "second": (1.0, (-10, 10), "")}

    def make(self):
        self.outputs.new("LuxNumberSocket", "Number")
        self.numbers()

    def draw_buttons(self, context, layout):
        layout.prop(self, "op", text="")


NODES = {"Pictures": (LuxEffect, LuxFilm, LuxLayer), "Change pictures": (LuxMix, LuxColour, LuxCubes), "Lasers": (LuxLook, LuxPathNode),
         "Numbers": (LuxBeat, LuxWave, LuxMaths), "Outputs": (LuxProjectors, LuxLasers)}


class LUX_MT_nodes(bpy.types.Menu):
    bl_idname, bl_label = "LUX_MT_nodes", "Lux"

    def draw(self, context):
        for title, nodes in NODES.items():
            self.layout.label(text=title)
            for n in nodes:
                op = self.layout.operator("node.add_node", text=n.bl_label)
                op.type, op.use_transform = n.bl_idname, True
            self.layout.separator()


def add_menu(self, context):
    if context.space_data.tree_type == TREE:
        self.layout.menu("LUX_MT_nodes")


CLASSES = (LuxTree, LuxPictureSocket, LuxLightSocket, LuxNumberSocket, *(n for group in NODES.values() for n in group), LUX_MT_nodes)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.NODE_MT_add.append(add_menu)


def unregister():
    bpy.types.NODE_MT_add.remove(add_menu)
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
