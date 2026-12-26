"""Puts the Lux plugin in Blender, with a note of where this repository is.

    python visualizer/lux-blender/install.py
"""

import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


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
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "lux.zip"
        pack(file)
        done = subprocess.run([exe, "--command", "extension", "install-file", "--repo", "user_default", "--enable", str(file)])
    sys.exit(done.returncode or print("Lux is on. Open Blender and press N in the 3D view for the Lux tab."))
