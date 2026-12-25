"""Tiny mesh builder that writes glTF 2.0 binary files.

Geometry is built in stage coordinates (metres, X right, Y upstage, Z up) and
converted to glTF's Y-up axes on export. Only features the GDTF/MVR specs allow
are used: float attributes, no extensions, PNG textures.
"""

import json
import struct

import numpy as np


class Mesh:
    def __init__(self):
        self.groups = {}  # material name -> [positions, normals, uvs, indices]

    def _group(self, material):
        return self.groups.setdefault(material, [[], [], [], []])

    @property
    def vertex_count(self):
        return sum(len(g[0]) for g in self.groups.values())

    def quad(self, corners, material, uvs=((0, 1), (1, 1), (1, 0), (0, 0))):
        """Add a flat quad. Corners run counter-clockwise seen from its front."""
        pos, nrm, uv, idx = self._group(material)
        c = [np.asarray(p, float) for p in corners]
        n = np.cross(c[1] - c[0], c[3] - c[0])
        n = n / np.linalg.norm(n)
        base = len(pos)
        pos.extend(c)
        nrm.extend([n] * 4)
        uv.extend(uvs)
        idx.extend(base + i for i in (0, 1, 2, 0, 2, 3))

    def box(self, lo, hi, material, skip=(), **kwargs):
        for name, corners in box_faces(lo, hi).items():
            if name not in skip:
                self.quad(corners, material, **kwargs)

    def bounds(self):
        p = np.concatenate([np.array(g[0]) for g in self.groups.values()])
        return p.min(0), p.max(0)

    def glb(self, materials, name="mesh"):
        """Serialise. `materials` maps name -> {"color": rgb, "png": bytes|None}."""
        blob, views, accessors, prims, mats = bytearray(), [], [], [], []
        images, textures = [], []

        def view(data, target=None):
            while len(blob) % 4:
                blob.append(0)
            v = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)}
            if target:
                v["target"] = target
            blob.extend(data)
            views.append(v)
            return len(views) - 1

        def accessor(arr, ctype, kind, target, bounds=False):
            a = {
                "bufferView": view(arr.tobytes(), target),
                "componentType": ctype,
                "count": len(arr),
                "type": kind,
            }
            if bounds:
                a["min"] = arr.min(0).tolist()
                a["max"] = arr.max(0).tolist()
            accessors.append(a)
            return len(accessors) - 1

        for mat_name, (pos, nrm, uv, idx) in self.groups.items():
            spec = materials[mat_name]
            p = _y_up(np.array(pos, np.float32))
            n = _y_up(np.array(nrm, np.float32))
            t = np.array(uv, np.float32)
            i = np.array(idx, np.uint16)
            pbr = {
                "baseColorFactor": [*spec["color"], 1.0],
                "metallicFactor": 0.0,
                "roughnessFactor": 0.9,
            }
            if spec.get("png"):
                images.append({"bufferView": view(spec["png"]), "mimeType": "image/png"})
                textures.append({"source": len(images) - 1})
                pbr["baseColorTexture"] = {"index": len(textures) - 1}
            mats.append(
                {"name": mat_name, "pbrMetallicRoughness": pbr, "doubleSided": True}
            )
            prims.append(
                {
                    "attributes": {
                        "POSITION": accessor(p, 5126, "VEC3", 34962, True),
                        "NORMAL": accessor(n, 5126, "VEC3", 34962),
                        "TEXCOORD_0": accessor(t, 5126, "VEC2", 34962),
                    },
                    "indices": accessor(i, 5123, "SCALAR", 34963),
                    "material": len(mats) - 1,
                }
            )

        while len(blob) % 4:
            blob.append(0)
        doc = {
            "asset": {"version": "2.0", "generator": "lux-stage"},
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [{"mesh": 0, "name": name}],
            "meshes": [{"name": name, "primitives": prims}],
            "materials": mats,
            "accessors": accessors,
            "bufferViews": views,
            "buffers": [{"byteLength": len(blob)}],
        }
        if images:
            doc.update(images=images, textures=textures)
        js = json.dumps(doc, separators=(",", ":")).encode()
        js += b" " * (-len(js) % 4)
        total = 12 + 8 + len(js) + 8 + len(blob)
        return (
            struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<I4s", len(js), b"JSON")
            + js
            + struct.pack("<I4s", len(blob), b"BIN\0")
            + bytes(blob)
        )


def _y_up(a):
    return np.stack([a[:, 0], a[:, 2], -a[:, 1]], axis=1).astype(np.float32)


def box_faces(lo, hi):
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    return {
        "front": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
        "back": [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)],
        "left": [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)],
        "right": [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
        "top": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
        "bottom": [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)],
    }
