"""What a Lux show is made of, as Blender properties, so all of it can be keyframed.

Every clip is an empty in the "Lux clips" collection. Its effects' settings are
custom properties on that empty, named "<node>.<setting>".
"""

import bpy
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty,
                       PointerProperty, StringProperty)

import library

NONE = "none"


def changed(self=None, context=None):
    from . import studio
    studio.dirty()


def retimed(self=None, context=None):
    from . import api, studio
    studio.dirty()
    scene = context.scene if context else bpy.context.scene
    if scene and scene.lux.active and not api.busy():
        api.retime(scene)


def looks_like(self, context, text):
    return [n for n in ["auto", NONE, *library.look_names()] if text.lower() in n]


_items = {}


def named(kind, names, extra=()):
    """Enum items. Blender needs them kept alive."""
    if kind not in _items:
        _items[kind] = [*extra, *((n, n.replace("_", " ").capitalize(), getattr(get, "ABOUT", "")) for n, get in names())]
    return _items[kind]


def effect_items(self=None, context=None):
    return named("effect", lambda: ((n, library.effect(n)) for n in library.effect_names()))


def transition_items(self=None, context=None):
    return named("transition", lambda: ((n, library.transition(n)) for n in library.transition_names()), [(NONE, "Cut", "Straight to this clip, on the beat")])


def reveal_items(self=None, context=None):
    if "reveal" not in _items:
        _items["reveal"] = [(n, n.capitalize(), about) for n, about in library.REVEAL_STYLES.items()]
    return _items["reveal"]


def forget_items():
    _items.clear()


class LuxClip(bpy.types.PropertyGroup):
    """One stretch of the show."""
    is_clip: BoolProperty()
    exact: StringProperty()  # times as the show file gave them: Blender only keeps seven digits
    order: IntProperty()
    first: IntProperty(default=-1)  # the frame it started on, so its keyframes can follow it
    label: StringProperty(name="Name", update=changed)
    graph: PointerProperty(type=bpy.types.NodeTree, name="Nodes")
    bars: FloatProperty(name="Bars", default=8, min=0.0625, soft_max=32, step=100, precision=3, update=retimed, options=set(),
                        description="How long this clip lasts. Four beats make a bar")
    pinned: BoolProperty(name="Fixed start", update=retimed, options=set(), description="Start at an exact second of the track, instead of when the clip before it ends")
    at: FloatProperty(name="Starts at", unit="TIME_ABSOLUTE", min=0, precision=3, update=retimed, options=set())
    transition: EnumProperty(name="Arrives by", items=transition_items, update=retimed, options=set())
    transition_seconds: FloatProperty(name="Transition length", default=1, min=0.05, soft_max=4, update=retimed, options=set())
    transition_colour: FloatVectorProperty(name="Transition colour", subtype="COLOR", default=(1, 1, 1), min=0, soft_max=2, update=changed)
    own_transition_colour: BoolProperty(name="Own colour", update=changed, options=set())
    kicks: StringProperty(name="Kick", default="auto", update=retimed, options=set(),
                          description="16 steps to a bar, x for a hit and a dot for none. \"auto\" follows the show's drums, or the effect's own")
    snares: StringProperty(name="Snare", default="auto", update=retimed, options=set(), description="Like Kick")
    notes: StringProperty(name="Notes", default="auto", update=retimed, options=set(), description="Like Kick, for effects that follow a melody")
    breath_track: BoolProperty(name="Breathe with the track", update=retimed, options=set(), description="Fog and fire swell with the track's chords")
    loop: BoolProperty(name="Blend end into start", update=changed, options=set())
    follow: BoolProperty(name="Follow loudness", default=True, update=changed, options=set(), description="Brightness follows how loud the track sounds")
    level: FloatProperty(name="Brightness", default=0.68, min=0, max=1, subtype="FACTOR", update=changed)
    hue: FloatProperty(name="Hue shift", min=-360, max=360, soft_min=-180, soft_max=180, update=changed, description="Turns every colour round the wheel, in degrees")
    tint: FloatVectorProperty(name="Tint", subtype="COLOR", default=(1, 1, 1), min=0, soft_max=2, update=changed)
    flash: FloatProperty(name="Landing flash", min=0, soft_max=3, update=changed, description="How hard the clip lands")
    fade_in: FloatProperty(name="Fade in", min=0, soft_max=8, update=changed, options=set(), description="In bars")
    fade_out: FloatProperty(name="Fade out", min=0, soft_max=8, update=changed, options=set(), description="In bars")
    age_from: FloatProperty(name="Age of the wall", min=0, max=1, subtype="FACTOR", update=changed, description="As the clip starts: 0 is a new wall, 1 is dust")
    age_to: FloatProperty(name="Age at the end", min=0, max=1, subtype="FACTOR", update=changed)
    ripple: FloatProperty(name="Ripples", min=0, soft_max=1.5, update=changed, description="How far each low thump of the track goes through the cubes as a wave")
    glitch: FloatProperty(name="Break-ups", min=0, soft_max=1.5, update=changed, description="How far each high click of the track knocks the cubes apart for a blink")
    ripple_hits: StringProperty(name="On", default="auto", update=retimed, options=set(), description="auto: the thumps heard in the track. Or 16 steps to a bar, like the kick")
    glitch_hits: StringProperty(name="On", default="auto", update=retimed, options=set(), description="auto: the clicks heard in the track. Or 16 steps to a bar, like the kick")
    dark_end: FloatProperty(name="Dark at the end", min=0, soft_max=2, update=changed, options=set(), description="In bars")
    reveal: StringProperty(name="Show at", update=retimed, options=set(),
                           description="When the spotlights show the DJ: a bar of this clip and how many beats, like \"6 2, -0.5 1\". Below 0 counts back from the end")
    reveal_style: EnumProperty(name="Frame it with", items=reveal_items, update=retimed, options=set())
    reveal_colour: FloatVectorProperty(name="Colour", subtype="COLOR", default=(1, 1, 1), min=0, soft_max=2, update=retimed, options=set())
    dj: StringProperty(name="Moves", default=library.performer.USUAL, update=retimed, options=set(),
                       description="What the DJ does: one move, or several with the bar each starts at, like \"headphones, 4 mix, -2 point\". Moves: " + ", ".join(library.performer.MOVES))
    laser_from: FloatProperty(name="Laser level", default=1, min=0, max=1, subtype="FACTOR", update=changed, description="As the clip starts")
    laser_to: FloatProperty(name="Level at the end", default=1, min=0, max=1, subtype="FACTOR", update=changed)
    laser_one: FloatVectorProperty(name="Laser colour", subtype="COLOR", default=(1, 1, 1), min=0, max=1, update=changed)
    laser_two: FloatVectorProperty(name="Second colour", subtype="COLOR", default=(0.1, 0.8, 1), min=0, max=1, update=changed)


class LuxPath(bpy.types.PropertyGroup):
    """A line for the lasers to follow. Any curve, or the edges of any mesh."""
    is_path: BoolProperty()
    colour: FloatVectorProperty(name="Colour", subtype="COLOR", default=(1, 1, 1), min=0, max=1, update=changed)
    level: FloatProperty(name="Level", default=1, min=0, max=1, subtype="FACTOR", update=changed)
    start: FloatProperty(name="From", default=0, min=0, max=1, subtype="FACTOR", update=changed, description="Where along the path the light starts")
    end: FloatProperty(name="To", default=1, min=0, max=1, subtype="FACTOR", update=changed, description="Where it ends. Keyframe it from 0 to 1 to draw the path")
    motion: EnumProperty(name="Motion", update=changed, options=set(), items=[
        ("still", "Still", "All of the path stays lit"),
        ("draw", "Draw on", "The path draws itself over the time below, then holds"),
        ("chase", "Chase", "A piece of light runs along it, once in the time below"),
        ("hits", "Flash on hits", "It flashes on every drum hit"),
        ("notes", "Flash on notes", "It flashes on every note")])
    bars: FloatProperty(name="Bars", default=1, min=0.0625, soft_max=16, update=changed, options=set())
    length: FloatProperty(name="Length", default=0.25, min=0.01, max=1, subtype="FACTOR", update=changed, description="Of the piece of light that runs")
    laser: EnumProperty(name="Laser", update=changed, options=set(), items=[("auto", "Automatic", "Each laser draws the part in front of it"),
                                                                             *((str(n), f"Laser {n}", "") for n in range(1, 5))])
    air: BoolProperty(name="In the air", update=changed, options=set(), description="Aim straight at the path, instead of laying it on the cubes")


class LuxStep(bpy.types.PropertyGroup):
    text: StringProperty()
    state: EnumProperty(items=[("todo", "To do", ""), ("now", "Now", ""), ("done", "Done", "")])


class LuxShow(bpy.types.PropertyGroup):
    active: BoolProperty(description="This scene is a Lux show")
    exact: StringProperty()
    name: StringProperty(name="Show", default="My show")
    bpm: FloatProperty(name="BPM", default=120, min=20, max=300, precision=2, update=retimed, options=set())
    start: FloatProperty(name="First beat at", unit="TIME_ABSOLUTE", min=0, precision=3, update=retimed, options=set(), description="Seconds into the track where bar 0 begins")
    end: FloatProperty(name="End", min=0, precision=3, options=set(), description="Seconds. 0 ends with the last clip")
    track: StringProperty(name="Track", subtype="FILE_PATH", options=set())
    drums: StringProperty(options=set())  # the show's own drums, as JSON
    footage: StringProperty(options=set())  # its old film, as JSON
    quiet: FloatProperty(name="Dark at", default=-53, min=-90, max=0, update=retimed, options=set(), description="Decibels of the track that count as dark")
    loud: FloatProperty(name="Bright at", default=-25, min=-90, max=0, update=retimed, options=set(), description="Decibels that count as full brightness")
    noir: FloatProperty(name="Noir", min=0, max=1, subtype="FACTOR", update=changed, description="Pull every colour to cold white and deep red")
    clip: IntProperty(name="Clip", update=lambda s, c: __import__(__package__ + ".api", fromlist=["x"]).select(c.scene))
    clips: CollectionProperty(type=LuxStep)  # one row for each clip, for the list
    preview: BoolProperty(name="Show the light", default=True, update=changed, options=set())
    lasers: BoolProperty(name="Lasers", default=True, update=changed, options=set())
    quality: EnumProperty(name="Preview", default="0.5", update=changed, options=set(), items=[
        ("0.25", "Fast", ""), ("0.5", "Normal", ""), ("1.0", "Full size", "")])
    projector_level: FloatProperty(name="Projectors", default=1, min=0, max=1, subtype="FACTOR", update=changed)
    laser_level: FloatProperty(name="Lasers", default=1, min=0, max=1, subtype="FACTOR", update=changed)
    room: FloatProperty(name="Room light", default=0.015, min=0, max=0.5, update=changed, options=set())
    dj_light: BoolProperty(name="Work light on the DJ", update=changed, options=set(), description="Light the DJ and take the gauze away while you work. Beam never sees it")
    problem: StringProperty()
    guide_title: StringProperty()
    guide_text: StringProperty()
    guide_choices: StringProperty()  # JSON list
    guide_steps: CollectionProperty(type=LuxStep)
    guide_note: StringProperty(name="Note", description="Anything you want to tell Claude about this step")


CLASSES = (LuxClip, LuxPath, LuxStep, LuxShow)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Object.lux_clip = PointerProperty(type=LuxClip)
    bpy.types.Object.lux_path = PointerProperty(type=LuxPath)
    bpy.types.Scene.lux = PointerProperty(type=LuxShow)


def unregister():
    del bpy.types.Object.lux_clip, bpy.types.Object.lux_path, bpy.types.Scene.lux
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
