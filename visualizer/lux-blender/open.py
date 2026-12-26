"""Opens Blender with Lux on, straight from this folder, without installing it.

    blender --python visualizer/lux-blender/open.py
"""

import sys
from pathlib import Path

import bpy

HERE = str(Path(bpy.context.space_data.text.filepath if getattr(bpy.context, "space_data", None) and getattr(bpy.context.space_data, "text", None) else __file__).resolve().parent)
if not hasattr(bpy.types.Scene, "lux"):
    sys.path.insert(0, HERE)
    import lux
    lux.register()
