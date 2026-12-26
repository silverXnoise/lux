"""Turn a show file into something Beam can play.

    python build.py shows/starter.toml                  # videos, lasers and the Beam file, into dist/starter
    python build.py shows/starter.toml --still 0.5 9    # just pictures of these bars, to check a change quickly
    python build.py shows/starter.toml --only lasers    # one part again: videos, lasers or beam

Needs ffmpeg and Beam's npm packages (npm install in inc/Beam).
"""

import argparse
import json
import math
import multiprocessing
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import numpy as np

import master
import lasers
import motion
import stage
from library import CENTRES, FPS, HERE, N, Now, Show, look, smooth

_content = master.load("content")
VIEWS = ["front", "left", "right"]


# --- Pictures -----------------------------------------------------------------
def values(now, loud):
    """What engine/shared.glsl knows about one moment."""
    c = now.clip
    first_note = min(now.note_ago, 20.0)
    out = {
        "time": now.t, "span": now.span, "done": now.done, "bar": now.BAR,
        "kick": math.exp(-now.kick_ago * c.effect.DECAY), "snare": math.exp(-now.snare_ago * c.effect.DECAY),
        "hat": math.exp(-(now.beat % 1) * now.BEAT * 9),
        "kicks": now.kicks % 512, "snares": now.snares % 512, "hits": now.hits % 512, "notes": now.notes, "note": first_note,
        "breath": now.breath, "loud": float(loud), "gain": now.lit * (0.25 + 1.1 * float(loud)),
        "flash": c.flash * math.exp(-max(0.0, now.t) * 4.5), "seam": float(c.loop), "hue": c.hue, "tint": c.tint,
    }
    out.update({k: list(v) if isinstance(v, (list, tuple)) else float(v) for k, v in c.settings.items()})
    return out


def table(pose):
    """The cubes, as the shader reads them. A turned cube has no body behind it."""
    t = _content.table(pose)
    t[2 * N:, 3][np.abs(t[N:2 * N, 3]) < 0.9999] = 0
    return t


def render(show, times, view, folder, codec, stills=None):
    loud = show.loudness()
    names = sorted({c.name for c in show.clips})
    poses = [_content.table((CENTRES, motion.quaternion(motion._axis, np.zeros(N)), np.ones(N)), True)]
    frames = []
    for t in times:
        now = Now(show, t)
        f = values(now, loud[min(len(loud) - 1, round(t * FPS))])
        f.update(picture=names.index(now.clip.name), pose=0)
        if now.clip.effect.pose:
            f["pose"] = len(poses)
            poses.append(table(now.pose()))
        frames.append(f)
    folder = Path(folder)
    set_ = json.loads((stage.DIST / "stage.json").read_text())
    if view != "front":
        set_["projector"] = stage.SIDE_PROJECTORS[view].tolist()
    (folder / f"poses-{view}.bin").write_bytes(np.concatenate(poses).astype(np.float32).tobytes())
    job = {"master": str(master.ROOT), "pictures": [str(HERE / "effects" / n / "picture.glsl") for n in names], "frames": frames,
           "poses": str(folder / f"poses-{view}.bin"), "size": _content.SIZE if view == "front" else _content.SIDE_SIZE,
           "side": view != "front", "fps": FPS, "supersample": 2, "codec": codec, "out": str(video(show, view)),
           "stills": [str(s) for s in stills] if stills else None, "stage": set_}
    path = folder / f"job-{view}.json"
    path.write_text(json.dumps(job))
    return subprocess.Popen([str(_content.ELECTRON), str(HERE / "engine" / "render.js"), str(path)], stdout=sys.stdout, stderr=subprocess.DEVNULL)


def video(show, view):
    return show.dist / f"{show.slug}-{view}.mp4"


def stills(show, bars):
    from PIL import Image
    out = show.dist / "stills"
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        raw = [Path(folder) / f"{i}.raw" for i in range(len(bars))]
        if render(show, [show.start + b * show.BAR for b in bars], "front", folder, None, raw).wait():
            sys.exit(1)
        for b, r in zip(bars, raw):
            w, h = _content.SIZE
            im = np.frombuffer(r.read_bytes(), np.uint8).reshape(h, w, 4)[::-1, :, :3]
            Image.fromarray(im.copy()).save(out / f"bar{b:g}.png")
            print(out / f"bar{b:g}.png")


def videos(show, codec):
    with tempfile.TemporaryDirectory() as folder:
        jobs = [render(show, np.arange(int(show.length * FPS)) / FPS, v, folder, codec) for v in VIEWS]
        if any([j.wait() for j in jobs]):
            sys.exit(1)


# --- Lasers -------------------------------------------------------------------
_current = {}
lasers.LOOKS.append("template")
lasers.SHAPES["template"] = lambda laser, scene, t, a, b: _current["look"].draw(laser, _current["now"], a, b)
TEMPLATE = lasers.LOOKS.index("template")


def draw(laser, now, name=None):
    """[(points on the set, rgb)] for one laser. `name` plays a look the show didn't ask for."""
    c = now.clip
    if not 0 <= now.show_bar < now.show.bars:
        return []
    name = name or c.looks[min(len(c.looks) - 1, int(now.done * len(c.looks)))]
    level = now.lit * (c.laser_level[0] + (c.laser_level[1] - c.laser_level[0]) * float(smooth(now.done, 0, 1)))
    if not name or level < 0.02:
        return []
    _current.update(look=look(name), now=now)
    lasers.COLOURS[0] = tuple(map(tuple, c.laser_colours))
    return [(p, tuple(v * level for v in rgb)) for p, rgb in lasers.paths(laser, 0, now.t, TEMPLATE)]


def _begin(path):
    _current["show"] = Show(path)


def _frame(i):
    now = Now(_current["show"], (i + 0.5) / FPS)  # the middle of the time this frame is on show
    return [[(lasers.scan(n, p).astype(np.float16), np.array(c, np.float32)) for p, c in draw(n, now)] for n in range(4)]


def laser_file(show):
    with multiprocessing.Pool(initializer=_begin, initargs=(show.path,)) as pool:
        frames = pool.map(_frame, range(int(show.length * FPS)), chunksize=60)
    drawn = [laser for f in frames for laser in f]
    strokes = [s for laser in drawn for s in laser]
    np.savez(show.dist / "lasers.npz", points=np.concatenate([p for p, _ in strokes] or [np.zeros((0, 2), np.float16)]),
             colours=np.array([c for _, c in strokes], np.float32).reshape(-1, 3),
             strokes=np.cumsum([0] + [len(p) for p, _ in strokes]), index=np.cumsum([0] + [len(d) for d in drawn]))
    print(f"lasers: {len(frames)} frames, at most {max(sum(len(p) for p, _ in d) for d in drawn)} points a laser")


# --- Beam ---------------------------------------------------------------------
LUX = """# {name}: starts the show from Lux, and shows how to ride its levels.
# Written by visualizer/cube-wall/build.py. Copy it before you change it.
#
# Lux's bar 0 is a silent count-in, so Lux bar = show bar + 1.
lux_show: 1
name: "{name}"
clock: {{ bpm: {bpm:g} }}
devices:
  player: {{ adapter: osc, send: "127.0.0.1:8010" }}
mappings:
  - on: /clock/beat
    when: "a1 == 0"
    do: {{ emit: /osc/out/player/cubes/play, args: ["a2"] }}
  - on: /clock/beat
    do:
      - {{ set: /osc/out/player/cubes/projector, value: "1" }}
      - {{ set: /osc/out/player/cubes/laser, value: "1" }}
"""


def beam_file(show):
    build = master.load("build_beam")
    files = [video(show, v) for v in VIEWS]
    missing = [p.name for p in files if not p.exists()]
    if missing:
        sys.exit(f"Build the videos first. Missing: {', '.join(missing)}")
    build.videos = lambda: files
    data = build.show()
    for v in data["videoInputs"]:
        v["uid"] = f"{show.slug}-{v['id']}"
    out = show.dist / f"{show.slug}.beam"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as beam:
        beam.writestr("manifest.json", json.dumps({"format": 1, "app": "lux"}))
        beam.writestr("show.json", json.dumps(data, indent=1))
        for name, glb in build.models().items():
            beam.writestr(f"Library/Objects/Lux/{name}.glb", glb)
        for p in files:
            beam.write(p, "Library/Media/" + p.name, zipfile.ZIP_STORED)
    (show.dist / "show.lux.yaml").write_text(LUX.format(name=show.name.replace('"', "'"), bpm=show.bpm), encoding="utf-8", newline="\n")
    print(f"{out} ({out.stat().st_size / 1e6:.0f} MB)")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("show", type=Path)
    p.add_argument("--still", nargs="+", type=float, metavar="BAR")
    p.add_argument("--only", choices=["videos", "lasers", "beam"])
    p.add_argument("--cpu", action="store_true", help="encode without an NVIDIA card")
    args = p.parse_args()
    if not _content.ELECTRON.exists():
        sys.exit("Run npm install in inc/Beam first: this uses its copy of Electron.")
    if not args.show.exists():
        sys.exit(f"There is no show file at {args.show}")
    if not (stage.DIST / "stage.json").exists():
        stage.export()
    show = Show(args.show)
    show.dist.mkdir(parents=True, exist_ok=True)
    print(f"{show.name}: {len(show.clips)} clips, {show.bars:g} bars at {show.bpm:g} BPM, {show.length:.0f} s", flush=True)
    if args.still:
        return stills(show, args.still)
    began = time.perf_counter()
    if args.only in (None, "videos"):
        videos(show, _content.X264 if args.cpu else _content.NVENC)
    if args.only in (None, "lasers"):
        laser_file(show)
    if args.only in (None, "beam"):
        beam_file(show)
    print(f"done in {time.perf_counter() - began:.0f} s")


if __name__ == "__main__":
    main()
