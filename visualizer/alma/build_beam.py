"""Build the Beam stage for this show: dist/alma.beam. Run content.py first.

The set, projectors and lasers are the master's; only the videos differ.
"""

import json
import sys
import zipfile

import content
import master
import music

_master = master.load("build_beam")
_master.videos = lambda: [content.CONTENT / content.filename(v) for v in content.VIEWS]


def main():
    missing = [p.name for p in _master.videos() if not p.exists()]
    if missing:
        sys.exit(f"Run content.py first. Missing: {', '.join(missing)}")
    show = _master.show()
    for v in show["videoInputs"]:
        v["uid"] = f"alma-{v['id']}"
    out = music.DIST / "alma.beam"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as beam:
        beam.writestr("manifest.json", json.dumps({"format": 1, "app": "lux"}))
        beam.writestr("show.json", json.dumps(show, indent=1))
        for name, glb in _master.models().items():
            beam.writestr(f"Library/Objects/Lux/{name}.glb", glb)
        for p in _master.videos():
            beam.write(p, "Library/Media/" + p.name, zipfile.ZIP_STORED)
    print(f"{out} ({out.stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
