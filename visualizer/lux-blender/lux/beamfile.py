"""Writes files for Beam. Runs in ordinary Python, because Beam's stage needs Pillow.

    python beamfile.py live out.beam        # the stage with live pictures from Blender
    python beamfile.py show my-show.toml    # a finished show, with its videos inside
"""

import json
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CUBE_WALL = Path(sys.argv[3]) if len(sys.argv) > 3 else HERE.parents[1] / "cube-wall"
sys.path[:0] = [str(CUBE_WALL)]

import beam_stage  # noqa: E402
import build  # noqa: E402
from library import Show  # noqa: E402


def live(out):
    data = beam_stage.show([Path(f"{v}.mp4") for v in build.VIEWS])
    data["videoInputs"] = [{"id": i, "uid": f"lux-live-{v}", "name": f"Lux {v}", "kind": "ndi"} for i, v in enumerate(build.VIEWS, 1)]
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as beam:
        beam.writestr("manifest.json", json.dumps({"format": 1, "app": "lux"}))
        beam.writestr("show.json", json.dumps(data, indent=1))
        for name, glb in beam_stage.models().items():
            beam.writestr(f"Library/Objects/Lux/{name}.glb", glb)
    print(out)


if sys.argv[1] == "live":
    live(Path(sys.argv[2]))
else:
    build.beam_file(Show(sys.argv[2]))
