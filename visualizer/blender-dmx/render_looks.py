"""Render still pictures of the looks, without any network.

    blender -b dist/lux-stage.blend --python-use-system-env --python render_looks.py -- OUT LOOK[:CAMERA] ...

LOOK is 1 to 6. The DMX comes straight from the stand-in console.
"""

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import bpy

CONSOLE = Path(__file__).resolve().parent.parent / "console" / "lux_console.py"


def frame_for(look, level):
    path = Path(tempfile.mkdtemp()) / "frame.json"
    subprocess.run(["python", str(CONSOLE), "--look", look, "--level", level, "--once", str(path)], check=True)
    return json.loads(path.read_text())


def main():
    out, *jobs = sys.argv[sys.argv.index("--") + 1:]
    scene = bpy.context.scene
    set_value = bpy.app.driver_namespace["bdmx"].__globals__["DMX_Data"]
    bpy.context.window_manager.dmx.pause_render = False
    for job in jobs:
        look, _, camera = job.partition(":")
        for i, data in enumerate(frame_for(look, "255"), 1):
            set_value.set_universe(i, bytearray(data), scene.dmx.universes[i].input)
        started = time.perf_counter()
        scene.dmx.render()
        applied = time.perf_counter() - started
        scene.camera = bpy.data.objects[f"Camera {camera or 'Front'}"]
        scene.frame_set(120)
        scene.render.filepath = str(Path(out).resolve() / f"look{look}-{(camera or 'Front').lower()}.png")
        started = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        print(f"LUX: look {look}: DMX applied in {applied * 1000:.0f} ms, rendered in {time.perf_counter() - started:.1f} s")


main()
