"""Finds the rest of Lux: the cube wall, its effects and shows, and Beam."""

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _repo():
    """The Lux folder: from LUX_ROOT, from the note install.py leaves, or the folder this sits in."""
    note = HERE / "repo.txt"
    for at in (os.environ.get("LUX_ROOT"), note.read_text(encoding="utf-8").strip() if note.exists() else None, HERE.parents[2]):
        if at and (Path(at) / "visualizer" / "cube-wall" / "library.py").exists():
            return Path(at)
    raise ImportError("Lux can't find its folder. Run install.py again from the lux repository, or set LUX_ROOT to it.")


REPO = _repo()
VISUALIZER = REPO / "visualizer"
CUBE_WALL, MASTER = VISUALIZER / "cube-wall", VISUALIZER / "isam-master"
BEAM = REPO / "inc" / "Beam"
PRESETS = VISUALIZER / "lux-blender" / "presets"
SHOWS = CUBE_WALL / "shows"

for _p in (CUBE_WALL, MASTER, VISUALIZER / "console"):
    if str(_p) not in sys.path:
        sys.path.append(str(_p))
