"""Render the projectors' pictures for the whole track, one video each.

    python content.py                  # front, left and right, into dist/content
    python content.py --still 12.0 44  # single frames at these bars, as PNG

Needs ffmpeg and Beam's npm packages (npm install in inc/Beam).
"""

import argparse
import json
import math
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

import master
import motion
import music
import stage

HERE = Path(__file__).resolve().parent
_master = master.load("content")
CONTENT, FPS = music.DIST / "content", _master.FPS
VIEWS = ["front", "left", "right"]
# How hard each new section lands.
IMPACT = {12: 1.6, 24: 0.8, 36: 0.5, 44: 2.4, 56: 1.6, 68: 2.4}


def filename(view):
    return f"alma-{view}.mp4"


def state(seconds, power):
    """Everything the shader needs to know at one moment of the file."""
    since = seconds - music.START
    bar = since / music.BAR
    scene = music.section(max(0.0, bar))
    kicks, kick = music.since(music.KICKS, bar)
    snares, snare = music.since(music.SNARES, bar)
    hits, _ = music.since(music.HITS, bar)
    first = music.FIRST[scene - 1]
    beat = (bar * 4) % 1 * music.BEAT
    hats = 12 <= bar < 68.65
    notes, note = music.since(music.NOTES, bar)
    slow = 1.6 if scene == 5 else 4.5  # breakdown hits hang in the air
    gain = float(motion.smooth(bar, 0, 1.5) * (1 - motion.smooth(bar, 82, 85.2)))
    if 43.75 <= bar < 44:  # dark for the beat before the big drop
        gain = 0.0
    out = {
        "scene": scene, "bars": bar, "time": since - first * music.BAR, "span": motion.length(scene),
        "kick": math.exp(-kick * slow), "snare": math.exp(-snare * slow), "hat": math.exp(-beat * 9) if hats else 0.0,
        "kicks": kicks % 512, "snares": snares % 512, "hits": hits % 512, "loud": float(power), "gain": gain * (0.25 + 1.1 * float(power)),
        "breath": music.breath(bar), "notes": notes, "note": min(note, 20.0),
        "impact": IMPACT.get(first, 0) * math.exp(-(bar - first) * music.BAR * 4.5),
    }
    return out


def render(times, view, folder, stills=None, supersample=2):
    power = music.intensity(FPS)
    rest = _master.table((stage.CENTRES, motion.quaternion(motion._axis, np.zeros(motion.N)), np.ones(motion.N)), True)
    poses, frames = [rest], []
    for t in times:
        i = min(len(power) - 1, round(t * FPS))
        s = state(t, power[i])
        s["pose"] = 0
        if s["scene"] in motion.MOVING:
            s["pose"] = len(poses)
            table = _master.table(motion.pose(s["scene"], t - music.START))
            table[2 * motion.N:, 3][np.abs(table[motion.N:2 * motion.N, 3]) < 0.9999] = 0  # no body behind a turning cube
            poses.append(table)
        frames.append(s)
    folder = Path(folder)
    set_ = json.loads((stage.DIST / "stage.json").read_text())
    if view != "front":
        set_["projector"] = stage.SIDE_PROJECTORS[view].tolist()
    (folder / f"poses-{view}.bin").write_bytes(np.concatenate(poses).astype(np.float32).tobytes())
    job = {"master": str(master.ROOT), "frames": frames, "bar": music.BAR, "poses": str(folder / f"poses-{view}.bin"),
           "size": _master.SIZE if view == "front" else _master.SIDE_SIZE, "side": view != "front", "fps": FPS,
           "supersample": supersample, "codec": _master.NVENC, "out": str(CONTENT / filename(view)),
           "stills": [str(s) for s in stills] if stills else None, "stage": set_}
    path = folder / f"job-{view}.json"
    path.write_text(json.dumps(job))
    return subprocess.Popen([str(_master.ELECTRON), str(HERE / "render.js"), str(path)], stdout=sys.stdout, stderr=subprocess.DEVNULL)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--views", nargs="+", default=VIEWS, choices=VIEWS)
    p.add_argument("--still", nargs="+", type=float, metavar="BAR")
    p.add_argument("--out", type=Path, default=music.DIST / "stills")
    args = p.parse_args()
    if not _master.ELECTRON.exists():
        sys.exit("Run npm install in inc/Beam first: this uses its copy of Electron.")
    CONTENT.mkdir(parents=True, exist_ok=True)
    began = time.perf_counter()
    with tempfile.TemporaryDirectory() as folder:
        if args.still:
            from PIL import Image
            args.out.mkdir(parents=True, exist_ok=True)
            raw = [Path(folder) / f"{i}.raw" for i in range(len(args.still))]
            if render([music.START + b * music.BAR for b in args.still], "front", folder, raw).wait():
                sys.exit(1)
            for b, r in zip(args.still, raw):
                w, h = _master.SIZE
                im = np.frombuffer(r.read_bytes(), np.uint8).reshape(h, w, 4)[::-1, :, :3]
                Image.fromarray(im.copy()).save(args.out / f"bar{b:g}.png")
            return
        jobs = [render(np.arange(int(music.LENGTH * FPS)) / FPS, v, folder) for v in args.views]
        if any([j.wait() for j in jobs]):
            sys.exit(1)
    print(f"done in {time.perf_counter() - began:.0f} s")


if __name__ == "__main__":
    main()
