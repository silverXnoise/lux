"""Build the grandMA3 test stage.

    python build.py             stage, plugin and alignment charts
    python build.py --content   also render the two video loops (needs ffmpeg)

Writes dist/gma3_library, laid out like grandMA3's own library folder.
"""

import argparse
import shutil
from pathlib import Path

from luxstage import content, gdtf, layout, mvr, scenery

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description="Build the grandMA3 test stage")
    parser.add_argument("--content", action="store_true", help="also render the video loops (needs ffmpeg)")
    parser.add_argument("--out", type=Path, default=HERE / "dist", help="output folder (default: dist)")
    args = parser.parse_args()

    library = args.out / "gma3_library"
    folders = {
        "mvr": library / "mvr",
        "plugins": library / "datapools" / "plugins",
        "images": library / "media" / "images",
        "videos": library / "media" / "videos",
    }
    for folder in folders.values():
        folder.mkdir(parents=True, exist_ok=True)

    types = gdtf.all_types()
    fixtures = layout.fixtures()
    footprints = {(k, mode[0]): t.footprint(mode[0]) for k, t in types.items() for mode in t.modes}
    layout.patch(fixtures, footprints)
    materials = scenery.materials()
    objects = scenery.objects()

    stage = folders["mvr"] / "lux-stage.mvr"
    stage.write_bytes(mvr.build(objects, fixtures, types, materials))
    for name in ("LuxStage.xml", "LuxStage.lua"):
        shutil.copyfile(HERE / "plugin" / name, folders["plugins"] / name)
    for material, filename in (("lux_projection", "lux-projection-chart"), ("lux_ledwall", "lux-ledwall-chart")):
        (folders["images"] / f"{filename}.png").write_bytes(materials[material]["png"])

    print(f"{stage}: {len(fixtures)} fixtures, {len(objects)} scene objects, {stage.stat().st_size / 1e6:.1f} MB")
    for f in fixtures:
        universe, channel = divmod(f.address - 1, 512)
        print(f"  {f.fid}  {f.name:<20} {f.mode:<12} {universe + 1}.{channel + 1:03}")
    if args.content:
        content.render(folders["videos"])


if __name__ == "__main__":
    main()
