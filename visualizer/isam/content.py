"""Render the projector's picture for every scene.

    python content.py                     # every video, into dist/content
    python content.py --only 3 4          # just these scenes
    python content.py --still 1:12.5 4:6  # single frames, as PNG

The picture is drawn from the projector's own position, so it lands on the
real cubes. Needs ffmpeg and Beam's npm packages (npm install in inc/Beam).
"""

import argparse
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

import motion
import stage

HERE = Path(__file__).resolve().parent
ELECTRON = HERE.parent.parent / "inc" / "Beam" / "node_modules" / "electron" / "dist" / "electron.exe"
CONTENT = stage.DIST / "content"
SIZE, SIDE_SIZE, FPS = (1920, 1080), (1280, 720), 30
NVENC = ["-c:v", "h264_nvenc", "-preset", "p6", "-rc", "vbr", "-cq", "20", "-b:v", "0", "-g", "30"]
X264 = ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-g", "30"]


def filename(scene, view="front"):
    side = "" if view == "front" else f"-{view}"
    return f"isam-{scene}-{motion.SCENES[scene - 1][0].lower()}{side}.mp4"


def table(pose, rest=False):
    """One pose as the three texture rows the shader reads."""
    p, q, solid = pose
    settled = solid * (1 - np.clip(np.linalg.norm(p - stage.CENTRES, axis=1) / 0.05, 0, 1))
    if not rest:  # a cube that slides out keeps its body
        settled = np.where(np.abs(p[:, [0, 2]] - stage.CENTRES[:, [0, 2]]).max(1) < 0.02, solid, settled)
    return np.concatenate([np.column_stack([p, solid]), q, np.column_stack([stage.HALVES, settled])]).astype(np.float32)


def start(scene, times, folder, stills=None, codec=NVENC, supersample=2, view="front"):
    moving = scene <= 2
    rest = table((stage.CENTRES, motion.quaternion(motion._axis, np.zeros(motion.N)), np.ones(motion.N)), True)
    poses = [rest] + ([table(motion.pose(scene, t)) for t in times] if moving else [])
    folder = Path(folder)
    set_ = json.loads((stage.DIST / "stage.json").read_text())
    if view != "front":
        set_["projector"] = stage.SIDE_PROJECTORS[view].tolist()
    (folder / f"poses{scene}.bin").write_bytes(np.concatenate(poses).tobytes())
    job = {
        "scene": scene, "times": list(map(float, times)), "length": motion.LENGTH[scene - 1], "bar": motion.BAR,
        "moving": moving, "poses": str(folder / f"poses{scene}.bin"), "size": SIZE if view == "front" else SIDE_SIZE, "side": view != "front", "fps": FPS,
        "supersample": supersample, "codec": codec, "out": str(CONTENT / filename(scene, view)),
        "stills": [str(s) for s in stills] if stills else None,
        "stage": set_,
    }
    path = folder / f"job{scene}.json"
    path.write_text(json.dumps(job))
    return subprocess.Popen([str(ELECTRON), str(HERE / "render.js"), str(path)], stdout=sys.stdout, stderr=subprocess.DEVNULL)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--only", type=int, nargs="+", default=range(1, len(motion.SCENES) + 1))
    p.add_argument("--views", nargs="+", default=["front", "left", "right"], choices=["front", "left", "right"])
    p.add_argument("--still", nargs="+", metavar="SCENE:SECONDS")
    p.add_argument("--out", type=Path, default=stage.DIST / "stills")
    p.add_argument("--cpu", action="store_true", help="encode without an NVIDIA card")
    args = p.parse_args()
    if not ELECTRON.exists():
        sys.exit("Run npm install in inc/Beam first: this uses its copy of Electron.")
    stage.export()
    CONTENT.mkdir(parents=True, exist_ok=True)
    began = time.perf_counter()
    with tempfile.TemporaryDirectory() as folder:
        if args.still:
            from PIL import Image
            args.out.mkdir(parents=True, exist_ok=True)
            wanted = {}
            for item in args.still:
                scene, _, t = item.partition(":")
                wanted.setdefault(int(scene), []).append(float(t or 5))
            for scene, times in wanted.items():
                raw = [Path(folder) / f"{scene}-{i}.raw" for i in range(len(times))]
                if start(scene, times, folder, raw).wait():
                    sys.exit(1)
                for t, r in zip(times, raw):
                    im = np.frombuffer(r.read_bytes(), np.uint8).reshape(SIZE[1], SIZE[0], 4)[::-1, :, :3]
                    Image.fromarray(im.copy()).save(args.out / f"scene{scene}-{t:g}.png")
            return
        for scene in args.only:
            times = np.arange(round(motion.LENGTH[scene - 1] * FPS)) / FPS
            for view in args.views:
                if start(scene, times, folder, codec=X264 if args.cpu else NVENC, view=view).wait():
                    sys.exit(1)
                out = CONTENT / filename(scene, view)
                print(f"{out.name}: {len(times) / FPS:.0f} s, {out.stat().st_size / 1e6:.1f} MB", flush=True)
    print(f"done in {time.perf_counter() - began:.0f} s")


if __name__ == "__main__":
    main()
