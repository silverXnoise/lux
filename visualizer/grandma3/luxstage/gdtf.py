"""Generic GDTF 1.2 fixture types for the test stage.

Physical ranges matter: grandMA3's 3D view draws from physical values, so an
open shutter must be physical 1 and a closed one 0.
"""

import io
import math
import uuid
import zipfile
from xml.etree import ElementTree as ET

from . import gobos
from .mesh import Mesh

NAMESPACE = uuid.UUID("6f6c7578-0000-4000-8000-6c7578737467")
MAKER = "Lux"
DATE = "2026-12-23T00:00:00"

FEATURES = {
    "Dimmer": ("Dimmer.Dimmer", "Dim", "None", ""),
    "Pan": ("Position.PanTilt", "P", "Angle", "PanTilt"),
    "Tilt": ("Position.PanTilt", "T", "Angle", "PanTilt"),
    "Gobo1": ("Gobo.Gobo", "G1", "None", "Gobo1"),
    "Gobo1Pos": ("Gobo.Gobo", "G1 <>", "Angle", "Gobo1Pos"),
    "Gobo1PosRotate": ("Gobo.Gobo", "G1 Rot", "AngularSpeed", "Gobo1Pos"),
    "ColorAdd_R": ("Color.RGB", "R", "ColorComponent", "ColorRGB"),
    "ColorAdd_G": ("Color.RGB", "G", "ColorComponent", "ColorRGB"),
    "ColorAdd_B": ("Color.RGB", "B", "ColorComponent", "ColorRGB"),
    "Shutter1": ("Beam.Beam", "Sh1", "None", ""),
    "Shutter1Strobe": ("Beam.Beam", "Strobe1", "Frequency", ""),
    "Zoom": ("Focus.Focus", "Zoom", "Angle", ""),
}
PRIMARIES = {
    "ColorAdd_R": "0.6400,0.3300,21.26",
    "ColorAdd_G": "0.3000,0.6000,71.52",
    "ColorAdd_B": "0.1500,0.0600,7.22",
}
SHUTTER = [
    # attribute, name, first DMX value, physical from, physical to
    ("Shutter1", "Closed", 0, 0, 0),
    ("Shutter1", "Open", 8, 1, 1),
    ("Shutter1Strobe", "Strobe", 16, 1, 25),
]


def matrix(x=0.0, y=0.0, z=0.0):
    return f"{{1,0,0,{x:.6f}}}{{0,1,0,{y:.6f}}}{{0,0,1,{z:.6f}}}{{0,0,0,1}}"


def fan_matrix(degrees):
    """Turned about Y, so a beam along -Z swings sideways."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return f"{{{c:.6f},0,{s:.6f},0}}{{0,1,0,0}}{{{-s:.6f},0,{c:.6f},0}}{{0,0,0,1}}"


def el(parent, tag, **attrs):
    return ET.SubElement(parent, tag, {k: str(v) for k, v in attrs.items()})


class Channel:
    """One DMX channel. `virtual` channels have no address."""

    def __init__(self, geometry, attribute, functions=None, size=1, default=0, highlight=None, virtual=False,
                 per_cell=True):
        self.geometry, self.attribute, self.size = geometry, attribute, size
        self.functions = functions or [(attribute, attribute, 0, 0, 1)]
        self.default, self.highlight, self.virtual = default, highlight, virtual
        self.per_cell = per_cell  # False: one channel for the fixture, ahead of its cells
        self.sets = {}  # function name -> [(name, dmx, slot)]
        self.wheel = None


def rgb(geometry):
    return [Channel(geometry, a, default=255, highlight=255) for a in PRIMARIES]


def shutter(geometry):
    return Channel(geometry, "Shutter1", SHUTTER, default=12, highlight=12)


def axis(geometry, attribute, limit, per_cell=True):
    fn = [(attribute, attribute, 0, -limit, limit)]
    return Channel(geometry, attribute, fn, size=2, default=128, per_cell=per_cell)


class FixtureType:
    def __init__(self, name, short, description):
        self.name, self.short, self.description = name, short, description
        self.models, self.files, self.modes, self.wheels = [], {}, [], {}
        self.roots = []

    @property
    def filename(self):
        return f"{MAKER}@{self.name.replace(' ', '_')}.gdtf"

    def model(self, name, size, primitive="Undefined", glb=None):
        self.models.append((name, size, primitive, glb is not None))
        if glb is not None:
            self.files[f"models/gltf/{name}.glb"] = glb

    def footprint(self, mode):
        """DMX channels in a mode. Per-cell channels count once for each cell."""
        channels, cells = next((m[2], m[3]) for m in self.modes if m[0] == mode)
        return sum(c.size * (max(1, cells) if c.per_cell else 1) for c in channels if not c.virtual)

    def xml(self):
        root = ET.Element("GDTF", DataVersion="1.2")
        ft = el(
            root, "FixtureType", Name=self.name, ShortName=self.short, LongName=f"{MAKER} {self.name}",
            Manufacturer=MAKER, Description=self.description,
            FixtureTypeID=str(uuid.uuid5(NAMESPACE, self.name)).upper(),
            Thumbnail="thumbnail", RefFT="", CanHaveChildren="No",
        )
        used = []
        for _, _, channels, _ in self.modes:
            for ch in channels:
                for fn in ch.functions:
                    if fn[0] not in used:
                        used.append(fn[0])
        defs = el(ft, "AttributeDefinitions")
        groups = el(defs, "ActivationGroups")
        for g in dict.fromkeys(FEATURES[a][3] for a in used if FEATURES[a][3]):
            el(groups, "ActivationGroup", Name=g)
        features = el(defs, "FeatureGroups")
        by_group = {}
        for a in used:
            g, f = FEATURES[a][0].split(".")
            by_group.setdefault(g, dict())[f] = None
        for g, fs in by_group.items():
            node = el(features, "FeatureGroup", Name=g, Pretty=g)
            for f in fs:
                el(node, "Feature", Name=f)
        attrs = el(defs, "Attributes")
        for a in used:
            feature, pretty, unit, group = FEATURES[a]
            node = el(attrs, "Attribute", Name=a, Pretty=pretty, Feature=feature, PhysicalUnit=unit)
            if group:
                node.set("ActivationGroup", group)
            if a == "Shutter1Strobe":
                node.set("MainAttribute", "Shutter1")
            if a in PRIMARIES:
                node.set("Color", PRIMARIES[a])
        wheels = el(ft, "Wheels")
        for name, slots in self.wheels.items():
            w = el(wheels, "Wheel", Name=name)
            for slot, media in slots:
                s = el(w, "Slot", Name=slot, Color="0.3127,0.3290,100")
                if media:
                    s.set("MediaFileName", media)
        phys = el(ft, "PhysicalDescriptions")
        el(phys, "Emitters")
        el(phys, "Filters")
        el(phys, "ColorSpace", Mode="sRGB")
        el(phys, "DMXProfiles")
        el(phys, "CRIs")
        el(phys, "Connectors")
        el(phys, "Properties")
        models = el(ft, "Models")
        for name, (x, y, z), primitive, has_file in self.models:
            el(
                models, "Model", Name=name, Length=f"{x:.6f}", Width=f"{y:.6f}", Height=f"{z:.6f}",
                PrimitiveType=primitive, File=name if has_file else "",
            )
        geometries = el(ft, "Geometries")
        for r in self.roots:
            geometries.append(r)
        modes = el(ft, "DMXModes")
        for name, geometry, channels, _ in self.modes:
            self._mode(modes, name, geometry, channels)
        revisions = el(ft, "Revisions")
        el(revisions, "Revision", Text="Generated for the Lux test stage", Date=DATE, UserID=0)
        el(ft, "FTPresets")
        el(ft, "Protocols")
        ET.indent(root)
        return b'<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n' + ET.tostring(root)

    def _mode(self, modes, name, geometry, channels):
        mode = el(modes, "DMXMode", Name=name, Geometry=geometry, Description="")
        nodes = el(mode, "DMXChannels")
        relations = el(mode, "Relations")
        offsets = {True: 1, False: 1}
        for ch in channels:
            offset = offsets[ch.per_cell]
            if ch.virtual:
                address = ""
            else:
                address = ",".join(str(offset + i) for i in range(ch.size))
                offsets[ch.per_cell] += ch.size
            first = f"{ch.geometry}_{ch.attribute}"
            node = el(nodes, "DMXChannel", DMXBreak=1, Offset=address, Geometry=ch.geometry)
            node.set("Highlight", f"{ch.highlight}/1" if ch.highlight is not None else "None")
            logical = el(
                node, "LogicalChannel", Attribute=ch.attribute, Snap="No",
                Master="Grand" if ch.attribute == "Dimmer" else "None", MibFade=0, DMXChangeTimeLimit=0,
            )
            initial = None
            for attribute, label, start, lo, hi in ch.functions:
                fn = el(
                    logical, "ChannelFunction", Name=label, Attribute=attribute, OriginalAttribute="",
                    DMXFrom=f"{start}/1", Default=f"{max(ch.default, start)}/1",
                    PhysicalFrom=f"{lo:.6f}", PhysicalTo=f"{hi:.6f}", RealFade=0, RealAcceleration=0,
                )
                if start <= ch.default:
                    initial = label
                if ch.wheel:
                    fn.set("Wheel", ch.wheel)
                    for set_name, dmx, slot in ch.sets[label]:
                        el(fn, "ChannelSet", Name=set_name, DMXFrom=f"{dmx}/1", WheelSlotIndex=slot)
                elif attribute == "Shutter1":
                    el(
                        fn, "ChannelSet", Name=label, DMXFrom=f"{start}/1",
                        PhysicalFrom=f"{lo:.6f}", PhysicalTo=f"{hi:.6f}", WheelSlotIndex=0,
                    )
            node.set("InitialFunction", f"{first}.{ch.attribute}.{initial}")
        for ch in channels:
            if ch.virtual:
                for other in channels:
                    if other.attribute in PRIMARIES and other.geometry == ch.geometry:
                        el(
                            relations, "Relation", Name=f"Dimmer x {other.attribute}",
                            Master=f"{ch.geometry}_{ch.attribute}",
                            Follower=f"{other.geometry}_{other.attribute}.{other.attribute}.{other.attribute}",
                            Type="Multiply",
                        )

    def archive(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data in {"description.xml": self.xml(), **self.files}.items():
                info = zipfile.ZipInfo(name, (2026, 12, 23, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, data)
        return buf.getvalue()


def geometry(tag, name, model, position=None, **attrs):
    return ET.Element(tag, {"Name": name, "Model": model, "Position": position or matrix(), **attrs})


def beam(name, model, position, kind, angle, radius, lumens, **extra):
    return geometry(
        "Beam", name, model, position, BeamType=kind, BeamAngle=f"{angle:.3f}", FieldAngle=f"{angle * 1.1:.3f}",
        BeamRadius=f"{radius:.4f}", LuminousFlux=str(lumens), ColorTemperature="6500", LampType="LED",
        PowerConsumption="300", ColorRenderingIndex="80", **extra,
    )


def _thumbnail(paths):
    return gobos.gobo_png(paths, 8)


def _gobo_channels(ft, geometry_name, names, rotation_speed=180):
    art = gobos.patterns()
    slots = []
    for n in names:
        media = "Lux_" + n.replace(" ", "_")
        ft.files[f"wheels/{media}.png"] = gobos.gobo_png(art[n])
        slots.append((n, media))
    if ft.short == "Spot":
        slots.insert(0, ("Open", ""))
    ft.wheels["Shapes"] = slots
    step = 256 // len(slots)
    pick = Channel(geometry_name, "Gobo1", [("Gobo1", "Shapes", 0, 0, 1)])
    pick.wheel = "Shapes"
    pick.sets["Shapes"] = [(n, i * step, i + 1) for i, (n, _) in enumerate(slots)]
    angle = Channel(geometry_name, "Gobo1Pos", [("Gobo1Pos", "Angle", 0, -180, 180)], default=128)
    spin = Channel(
        geometry_name, "Gobo1PosRotate",
        [("Gobo1PosRotate", "Spin", 0, -rotation_speed, rotation_speed)], default=128,
    )
    return [pick, angle, spin]


def _moving_head(name, short, description, kind, zoom, radius, lumens):
    ft = FixtureType(name, short, description)
    ft.model("Base", (0.36, 0.26, 0.12), "Base")
    ft.model("Yoke", (0.40, 0.16, 0.36), "Yoke")
    ft.model("Head", (0.26, 0.26, 0.40), "Head")
    ft.model("Lens", (2 * radius, 2 * radius, 0.01), "Cylinder")
    base = geometry("Geometry", "Base", "Base")
    yoke = geometry("Axis", "Yoke", "Yoke", matrix(z=-0.12))
    head = geometry("Axis", "Head", "Head", matrix(z=-0.27))
    head.append(beam("Beam", "Lens", matrix(z=-0.21), kind, sum(zoom) / 2, radius, lumens))
    yoke.append(head)
    base.append(yoke)
    ft.roots.append(base)
    channels = [
        Channel("Beam", "Dimmer", highlight=255),
        shutter("Beam"),
        axis("Yoke", "Pan", 270),
        axis("Head", "Tilt", 135),
        *rgb("Beam"),
        Channel("Beam", "Zoom", [("Zoom", "Zoom", 0, *zoom)], default=96),
    ]
    return ft, channels


SPOT_GOBOS = ["Circle", "Triangle", "Beams", "Grid", "Star", "Lissajous", "Spiral"]


def spot():
    ft, ch = _moving_head("Stage Spot", "Spot", "Generic RGB moving spot with vector gobos", "Spot", (4, 40), 0.07, 14000)
    ch += _gobo_channels(ft, "Beam", SPOT_GOBOS)
    ft.modes.append(("Standard", "Base", ch, 0))
    ft.files["thumbnail.png"] = _thumbnail(gobos.patterns()["Star"])
    return ft


def wash():
    ft, ch = _moving_head("Stage Wash", "Wash", "Generic RGB moving wash", "Wash", (8, 60), 0.11, 12000)
    ft.modes.append(("Standard", "Base", ch, 0))
    ft.files["thumbnail.png"] = _thumbnail(gobos.patterns()["Circle"])
    return ft


def strobe():
    ft = FixtureType("Stage Strobe", "Strobe", "Generic wide strobe")
    ft.model("Body", (0.45, 0.24, 0.16), "Cube")
    ft.model("Face", (0.40, 0.18, 0.01), "Cube")
    body = geometry("Geometry", "Body", "Body")
    body.append(beam("Beam", "Face", matrix(z=-0.086), "Wash", 100, 0.12, 25000))
    ft.roots.append(body)
    ft.modes.append(("Standard", "Body", [Channel("Beam", "Dimmer", highlight=255), shutter("Beam")], 0))
    ft.files["thumbnail.png"] = _thumbnail(gobos.patterns()["Beams"])
    return ft


def laser():
    """RGB galvo laser, modelled in DMX pattern mode.

    A real galvo is steered point by point (ILDA/Ether Dream), which DMX and
    grandMA3 can't carry. Pan/Tilt move the scan field, Zoom sets its size and
    each vector shape is a thin-line gobo, so shapes show up both as sheets in
    haze and as line art on whatever surface they hit.
    """
    ft = FixtureType("RGB Galvo Laser", "Laser", "RGB laser with X/Y galvos, DMX pattern mode")
    ft.model("Body", (0.30, 0.22, 0.36), "Cube")
    ft.model("Scan", (0.02, 0.02, 0.02), "Cube")
    ft.model("Aperture", (0.04, 0.04, 0.005), "Cylinder")
    body = geometry("Geometry", "Body", "Body")
    x = geometry("Axis", "Galvo X", "Scan", matrix(z=-0.19))
    y = geometry("Axis", "Galvo Y", "Scan")
    y.append(beam("Beam", "Aperture", matrix(z=-0.012), "Spot", 30, 0.004, 40000))
    x.append(y)
    body.append(x)
    ft.roots.append(body)
    channels = [
        Channel("Beam", "Dimmer", highlight=255),
        shutter("Beam"),
        *rgb("Beam"),
        axis("Galvo X", "Pan", 30),
        axis("Galvo Y", "Tilt", 30),
        Channel("Beam", "Zoom", [("Zoom", "Zoom", 0, 1, 60)], default=190),
        *_gobo_channels(ft, "Beam", list(gobos.patterns())),
    ]
    ft.modes.append(("Standard", "Body", channels, 0))
    ft.files["thumbnail.png"] = _thumbnail(gobos.patterns()["Cube"])
    return ft


RAYS = 8
FAN = 56  # degrees between the outer rays


def laser_fan():
    """Bar of solid RGB laser beams for the air.

    Thin gobo lines are almost invisible in haze from the side, so each ray is
    a narrow beam of its own, like a spot at its tightest zoom.
    """
    ft = FixtureType("RGB Laser Fan", "Laser Fan", "Eight RGB laser beams in a fan that rolls and tilts")
    ft.model("Body", (0.30, 0.22, 0.30), "Cube")
    ft.model("Scan", (0.02, 0.02, 0.02), "Cube")
    ft.model("Aperture", (0.03, 0.03, 0.005), "Cylinder")
    ft.roots.append(beam("Ray", "Aperture", None, "Spot", 0.5, 0.012, 4000))
    body = geometry("Geometry", "Fan", "Body")
    roll = geometry("Axis", "Roll", "Scan", matrix(z=-0.17))
    tilt = geometry("Axis", "Tilt", "Scan")
    for n in range(RAYS):
        ref = geometry("GeometryReference", f"Ray {n + 1}", "Aperture", fan_matrix(FAN * (n / (RAYS - 1) - 0.5)))
        ref.set("Geometry", "Ray")
        el(ref, "Break", DMXBreak=1, DMXOffset=5 + 3 * n)
        tilt.append(ref)
    roll.append(tilt)
    body.append(roll)
    ft.roots.append(body)
    channels = [
        axis("Roll", "Pan", 90, per_cell=False),
        axis("Tilt", "Tilt", 45, per_cell=False),
        *rgb("Ray"),
        Channel("Ray", "Dimmer", highlight=255, virtual=True),
    ]
    ft.modes.append(("8 rays", "Fan", channels, RAYS))
    ft.files["thumbnail.png"] = _thumbnail(gobos.patterns()["Star"])
    return ft


PIXELS = 8


def panel():
    """1 x 1 m LED panel: 8 x 8 RGB pixels, or one RGB block."""
    ft = FixtureType("LED Panel 1m", "LED Panel", "1 m LED panel, 8 x 8 RGB pixels")
    pitch = 1 / PIXELS
    ft.model("Panel", (1.0, 1.0, 0.06), "Cube")
    ft.model("Pixel", (pitch * 0.86, pitch * 0.86, 0.004), glb=_tile(pitch * 0.86, "pixel"))
    ft.model("Face", (0.98, 0.98, 0.004), glb=_tile(0.98, "face"))

    def light(name, model):
        # "Glow": the surface shines but no beam is drawn, as on an LED wall.
        return beam(name, model, None, "Glow", 120, pitch / 2, 60)

    ft.roots.append(light("Pixel", "Pixel"))
    pixel_root = geometry("Geometry", "Pixel Panel", "Panel")
    n = 0
    for r in range(PIXELS):
        for c in range(PIXELS):
            # Facing the audience, local +X is their left: pixel 1 is top left.
            x, y = 0.5 - pitch * (c + 0.5), 0.5 - pitch * (r + 0.5)
            ref = geometry("GeometryReference", f"Px {r + 1}-{c + 1}", "Pixel", matrix(x, y, -0.034))
            ref.set("Geometry", "Pixel")
            el(ref, "Break", DMXBreak=1, DMXOffset=1 + 3 * n)
            pixel_root.append(ref)
            n += 1
    ft.roots.append(pixel_root)
    whole = geometry("Geometry", "Whole Panel", "Panel")
    face = light("Panel Face", "Face")
    face.set("Position", matrix(z=-0.034))
    whole.append(face)
    ft.roots.append(whole)
    dimmer = Channel("Pixel", "Dimmer", highlight=255, virtual=True)
    ft.modes.append(("8x8 RGB", "Pixel Panel", [*rgb("Pixel"), dimmer], PIXELS * PIXELS))
    ft.modes.append(
        ("Whole panel", "Whole Panel", [Channel("Panel Face", "Dimmer", highlight=255), *rgb("Panel Face")], 0)
    )
    ft.files["thumbnail.png"] = _thumbnail(gobos.patterns()["Grid"])
    return ft


def _tile(size, name):
    """A downward-facing square with a back, so its height isn't zero."""
    m, h = Mesh(), size / 2
    m.quad([(-h, h, -0.002), (h, h, -0.002), (h, -h, -0.002), (-h, -h, -0.002)], name)
    m.quad([(-h, -h, 0.002), (h, -h, 0.002), (h, h, 0.002), (-h, h, 0.002)], name)
    return m.glb({name: {"color": (0.9, 0.9, 0.9)}}, name)


EDGE = 0.025  # width of the lit line, metres


def cube_edge():
    """A lit line around the front face of one cube, one mode per cube size.

    It shines by itself, like an LED strip, so the cube outlines show whatever
    else is lighting the set.
    """
    from . import layout as L

    ft = FixtureType("Cube Edge", "Edge", "RGB line around the front of a cube")
    # Sits inside the cube, because a fixture needs a body.
    ft.model("Body", (0.08, 0.08, 0.08), "Cube")
    for cells in (1, 2, 3):
        side = L.cube_side(cells)
        name = f"Frame {cells}"
        ft.model(name, (side, side, 0.004), glb=_frame(side, EDGE, "edge"))
        root = geometry("Geometry", f"Cube {cells}", "Body")
        lumens = round(4 * side * EDGE * 5000)
        root.append(beam(name, name, matrix(z=-L.EDGE_INSET - 0.008), "Glow", 120, EDGE / 2, lumens))
        ft.roots.append(root)
        ft.modes.append(
            (L.EDGE_MODES[cells], f"Cube {cells}", [Channel(name, "Dimmer", highlight=255), *rgb(name)], 0)
        )
    ft.files["thumbnail.png"] = _thumbnail(gobos.patterns()["Square"])
    return ft


def _frame(size, width, name):
    """A square ring made like `_tile`: front faces down, with a back."""
    m, h = Mesh(), size / 2
    i = h - width
    for x0, y0, x1, y1 in ((-h, i, h, h), (-h, -h, h, -i), (-h, -i, -i, i), (i, -i, h, i)):
        m.quad([(x0, y1, -0.002), (x1, y1, -0.002), (x1, y0, -0.002), (x0, y0, -0.002)], name)
        m.quad([(x0, y0, 0.002), (x1, y0, 0.002), (x1, y1, 0.002), (x0, y1, 0.002)], name)
    return m.glb({name: {"color": (0.9, 0.9, 0.9)}}, name)


def projector():
    from . import layout as L

    ft = FixtureType("Mapping Projector", "Projector", "Projector light: opens the image on the cube set")
    ft.model("Body", (0.60, 0.28, 0.75), "Cube")
    ft.model("Lens", (0.14, 0.14, 0.04), "Cylinder")
    body = geometry("Geometry", "Body", "Body")
    throw = (L.IMAGE_PLANE_Y - L.PROJECTOR[1]) / L.IMAGE_W
    body.append(
        beam("Beam", "Lens", matrix(z=-0.40), "Rectangle", 38, 0.05, 20000,
             ThrowRatio=f"{throw:.4f}", RectangleRatio="1.7778")
    )
    ft.roots.append(body)
    ft.modes.append(("Standard", "Body", [Channel("Beam", "Dimmer", highlight=255), *rgb("Beam")], 0))
    ft.files["thumbnail.png"] = _thumbnail(gobos.patterns()["Square"])
    return ft


def all_types():
    return {
        "spot": spot(), "wash": wash(), "strobe": strobe(),
        "laser": laser(), "panel": panel(), "projector": projector(),
        "edge": cube_edge(), "fan": laser_fan(),
    }
