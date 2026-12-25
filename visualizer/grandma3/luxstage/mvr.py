"""Write the stage as an MVR 1.5 scene."""

import io
import uuid
import zipfile
from xml.etree import ElementTree as ET

import numpy as np

from .gdtf import NAMESPACE, el

STAMP = (2026, 12, 23, 0, 0, 0)


def uid(*parts):
    """Stable IDs, so re-importing a rebuilt stage matches the old one."""
    return str(uuid.uuid5(NAMESPACE, "/".join(map(str, parts)))).upper()


def matrix_text(rotation, position):
    """{u}{v}{w}{o}: the object's axes, then its origin in millimetres."""
    rows = [rotation[:, 0], rotation[:, 1], rotation[:, 2], np.asarray(position, float) * 1000]
    return "".join("{" + ",".join(f"{v + 0.0:.6f}" for v in r) + "}" for r in rows)


def build(objects, fixtures, types, materials):
    root = ET.Element(
        "GeneralSceneDescription", verMajor="1", verMinor="5", provider="Lux", providerVersion="0.0.1"
    )
    el(root, "UserData")
    scene = el(root, "Scene")
    layers = el(scene, "Layers")
    aux = el(scene, "AUXData")
    children, classes, files = {}, {}, {}

    def layer(name):
        if name not in children:
            node = el(layers, "Layer", name=name, uuid=uid("layer", name))
            children[name] = el(node, "ChildList")
            classes[name] = uid("class", name)
            el(aux, "Class", name=name, uuid=classes[name])
        return children[name]

    for number, (name, group, mesh, position) in enumerate(objects, 1):
        filename = name.lower().replace(" ", "_") + ".glb"
        files[filename] = mesh.glb(materials, name)
        node = el(layer(group), "SceneObject", name=name, uuid=uid("object", name))
        el(node, "Matrix").text = matrix_text(np.eye(3), position)
        el(node, "Classing").text = classes[group]
        geometry = el(el(node, "Geometries"), "Geometry3D", fileName=filename)
        el(geometry, "Matrix").text = matrix_text(np.eye(3), (0, 0, 0))
        el(node, "FixtureID").text = str(900 + number)
        el(node, "FixtureIDNumeric").text = str(900 + number)

    for f in fixtures:
        t = types[f.type]
        files.setdefault(t.filename, t.archive())
        node = el(layer(f.layer), "Fixture", name=f.name, uuid=uid("fixture", f.fid))
        el(node, "Matrix").text = matrix_text(f.matrix, f.pos)
        el(node, "Classing").text = classes[f.layer]
        el(node, "GDTFSpec").text = t.filename
        el(node, "GDTFMode").text = f.mode
        el(node, "CastShadow").text = "false"
        el(el(node, "Addresses"), "Address", **{"break": 0}).text = str(f.address)
        el(node, "FixtureID").text = str(f.fid)
        el(node, "FixtureIDNumeric").text = str(f.fid)
        el(node, "UnitNumber").text = str(f.fid % 100)
        el(node, "Color").text = "0.3127,0.3290,100"
    ET.indent(root)
    xml = b'<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n' + ET.tostring(root)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in {"GeneralSceneDescription.xml": xml, **files}.items():
            info = zipfile.ZipInfo(name, STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    return buf.getvalue()
