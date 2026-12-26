"""Layers built in Blender: a scene of loose cubes, rendered from the projectors."""

import json
import subprocess
from pathlib import Path

import bpy
import numpy as np
import stage

from . import api, core, render, setup
from .studio import FPS, dirty

NAME = "Lux layer"
_running = {}
WORK = """
import bpy, json, sys
from pathlib import Path
job = json.loads(sys.argv[sys.argv.index("--") + 1])
scene = bpy.data.scenes[job["scene"]]
for view, (w, h) in job["views"].items():
    scene.camera = bpy.data.objects[job["cameras"][view]]
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.filepath, r.use_file_extension = str(Path(job["folder"]) / (view + ".mp4")), False
    bpy.ops.render.render(animation=True, scene=scene.name)
"""


def new(clip, node):
    """A scene with every cube as an object of its own, seen by the three projectors."""
    # The master show's builder makes this scene. It ends by running itself, so leave that line out.
    path = core.MASTER / "build_blender.py"
    space = {"__file__": str(path), "__name__": "lux_layer"}
    exec(compile(path.read_text(encoding="utf-8").rsplit("\nmain()", 1)[0], str(path), "exec"), space)
    scene = bpy.data.scenes.new(f"{NAME} {clip.lux_clip.label}")
    space["author"](scene, space["image"]("Set mask", mask(space["rays"])))
    scene.camera.name = "Projector front"
    for side, at in stage.SIDE_PROJECTORS.items():
        scene.collection.objects.link(setup.projector(f"Projector {side}", at))
    a, b = api.span(clip.users_scene[0], clip)
    scene.frame_start, scene.frame_end = 1, b - a
    node.scene = scene
    return scene


def mask(rays):
    """Which pixels land on the set. It takes a while to work out, so it is kept until the set changes."""
    import hashlib
    mark = hashlib.md5(np.concatenate([np.ravel(stage.LO), np.ravel(stage.HI)]).tobytes()).hexdigest()[:10]
    file = core.VISUALIZER / "lux-blender" / "dist" / f"mask-{mark}.npy"
    if not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True)
        np.save(file, rays() > 0)
    return np.load(file).astype(float)


def cameras(scene):
    found = {v: next((o.name for o in scene.objects if o.type == "CAMERA" and o.name.startswith(f"Projector {v}")), None) for v in render.VIEWS}
    return {v: n for v, n in found.items() if n}


def start(clip, node):
    """Render the layer in a second Blender, so this one stays free."""
    scene = node.scene
    if not scene:
        raise ValueError("Make a Blender scene for this layer first.")
    folder = core.VISUALIZER / "lux-blender" / "dist" / "layers" / bpy.path.clean_name(scene.name)
    folder.mkdir(parents=True, exist_ok=True)
    copy = folder / "layer.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(copy), copy=True)
    script = folder / "work.py"
    script.write_text(WORK, encoding="utf-8")
    seen = cameras(scene)
    job = {"scene": scene.name, "folder": str(folder), "cameras": seen, "views": {v: render.SIZES[v] for v in seen}}
    log = open(folder / "render.log", "w")
    process = subprocess.Popen([bpy.app.binary_path, "-b", "--factory-startup", str(copy), "--python", str(script), "--", json.dumps(job)], stdout=log, stderr=log,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    _running[node.id_data.name, node.name] = process
    node.progress = "Rendering..."
    total = len(seen) * (scene.frame_end - scene.frame_start + 1)

    def watch():
        from . import film
        text = (folder / "render.log").read_text(errors="replace")
        done = text.count("Saved:") or text.count("Append frame")
        if process.poll() is None:
            node.progress = f"Rendering: {min(99, 100 * done // total)}%"
            return 1.0
        log.close()
        _running.pop((node.id_data.name, node.name), None)
        for v in render.VIEWS:
            film.close(folder / f"{v}.mp4")
        ok = all((folder / f"{v}.mp4").exists() for v in seen) and not process.returncode
        node.progress = "Rendered" if ok else f"It failed. See {folder / 'render.log'}"
        node.folder = str(folder) if ok else node.folder
        dirty()
        return None

    bpy.app.timers.register(watch, first_interval=1.0)
    return folder


def running():
    return bool(_running)
