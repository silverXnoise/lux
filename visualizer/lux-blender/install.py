"""Puts the Lux plugin in Blender, with a note of where this repository is.

    python visualizer/lux-blender/install.py
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


# Runs inside Blender. Other add-ons can print errors of their own there, so this keeps only what Lux says.
INSIDE = """
import contextlib, io, json, sys, traceback
import bpy
file, result = sys.argv[-2:]
enabled = lambda: {a.module for a in bpy.context.preferences.addons}
running = lambda: name in enabled() and bool(getattr(sys.modules.get(name), "__addon_enabled__", False))
said, before, name = io.StringIO(), enabled(), "bl_ext.user_default.lux"
with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
    try:
        bpy.ops.extensions.package_install_files(filepath=file, repo="user_default", enable_on_install=True)
        if not running():  # Blender doesn't start it again if the Lux it replaces was broken
            bpy.ops.preferences.addon_enable(module=name)
    except Exception:
        traceback.print_exc()
on = running()
lost = sorted(before - enabled() - {name})
saved = (on and not lost and "FINISHED" in bpy.ops.wm.save_userpref())
with open(result, "w", encoding="utf-8") as f:
    json.dump({"on": on, "lost": lost, "saved": saved, "said": said.getvalue()}, f)
"""


def pack(out):
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted((HERE / "lux").rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                z.write(p, p.relative_to(HERE / "lux").as_posix())
        z.writestr("repo.txt", str(HERE.parents[1]))


def blender():
    every = sorted(Path(os.environ.get("ProgramFiles", "C:/Program Files"), "Blender Foundation").glob("Blender */blender.exe"), reverse=True)
    return os.environ.get("LUX_BLENDER") or shutil.which("blender") or next(map(str, every), None)


if __name__ == "__main__":
    exe = blender()
    if not exe:
        sys.exit("Blender wasn't found. Set LUX_BLENDER to blender.exe and run this again.")
    print("Installing Lux in Blender...", flush=True)
    with tempfile.TemporaryDirectory() as folder:
        file, script, result = (Path(folder) / name for name in ("lux.zip", "inside.py", "result.json"))
        pack(file)
        script.write_text(INSIDE, encoding="utf-8")
        done = subprocess.run([exe, "--background", "--python", str(script), "--", str(file), str(result)],
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        if not result.exists():
            sys.exit(f"{done.stdout[-3000:]}\nBlender stopped before Lux was installed. Its last messages are above.")
        got = json.loads(result.read_text(encoding="utf-8"))
    if not got["on"]:
        sys.exit(f"{got['said']}\nLux didn't start. The reason is above.")
    if got["lost"]:
        sys.exit(f"Installing Lux would switch off {', '.join(got['lost'])}, so Blender's settings weren't saved.")
    if not got["saved"]:
        sys.exit("Lux is installed, but Blender couldn't save its settings. Turn Lux on in Edit > Preferences > Add-ons.")
    print("Lux is on. Open Blender and press N in the 3D view for the Lux tab.")
