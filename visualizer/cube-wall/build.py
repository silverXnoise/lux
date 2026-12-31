"""Turn a show file into something Beam can play.

    python build.py shows/starter.toml                  # videos, lasers and the Beam file, into dist/starter
    python build.py shows/starter.toml --still 0.5 9    # just pictures of these bars, to check a change quickly
    python build.py shows/starter.toml --only lasers    # one part again: videos, lasers, dj or beam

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
import beam_stage
import booth
import footage
import jolts
import lasers
import motion
import performer
import ruin
import stage
from library import BOOTH, CENTRES, FPS, HALVES, HERE, N, REVEAL_STYLES, WIDTH, Change, Now, Show, look, smooth

_content = master.load("content")
VIEWS = ["front", "left", "right"]
DATA = 256  # rows of four numbers an effect's data() can send to its picture
ALL_DATA = 2 * DATA  # and as many again for jolts.py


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
        "low": now.low, "voice": now.voice, "hiss": now.hiss, "noisy": now.noise, "breath": now.breath, "loud": float(loud), "gain": now.lit * (0.25 + 1.1 * float(loud)),
        "flash": c.flash * math.exp(-now.t * 4.5) if now.t >= 0 else 0.0, "seam": float(c.loop), "age": ruin.age(now) if now.old else 0.0, "jolted": float(now.shaken),
        "crest_light": now.clip.laser_colours[1], "break_light": now.clip.laser_colours[0], "hue": c.hue, "noir": now.show.noir, "tint": c.tint,
        "reveal": now.reveal.level, "revealed": now.reveal.ago, "reveal_style": list(REVEAL_STYLES).index(now.reveal.style), "reveal_colour": now.reveal.colour,
    }
    out.update(now.show.footage.values(now) if now.show.footage else footage.NOTHING)
    if c.effect.uniforms:
        c = c.effect.uniforms(now)
        out.update({k: list(map(float, v)) if isinstance(v, (list, tuple, np.ndarray)) else float(v) for k, v in c.items()})
        c = now.clip
    out.update({k: list(v) if isinstance(v, (list, tuple)) else float(v) for k, v in c.settings.items()})
    return out


def data(now):
    """(every row of numbers the picture can read, how many of them are the effect's own), or (None, 0)."""
    if not now.clip.effect.data and not now.shaken:
        return None, 0
    rows, n = np.zeros((ALL_DATA, 4), np.float32), 0
    if now.clip.effect.data:
        got = np.asarray(now.clip.effect.data(now), np.float32).reshape(-1, 4)[:DATA]
        n = len(got)
        rows[:n] = got
    if now.shaken:
        rows[jolts.ROWS:jolts.ROWS + N] = jolts.rows(now)
    return rows, n


def table(pose):
    """The cubes, as the shader reads them. A turned cube has no body behind it."""
    t = _content.table(pose)
    t[2 * N:, 3][np.abs(t[N:2 * N, 3]) < 0.9999] = 0
    return t


def render(show, times, view, folder, codec, stills=None):
    loud = show.loudness()
    names = sorted({c.name for c in show.clips})
    poses = [_content.table((CENTRES, motion.quaternion(motion._axis, np.zeros(N)), np.ones(N)), True)]
    frames, extra = [], []

    def one(now, level):
        f = values(now, level)
        f.update(picture=names.index(now.clip.name), extra=-1)
        rows, count = data(now)
        if rows is not None:
            f["extra"], f["rows"] = len(extra), count
            extra.append(rows)
        return f

    for t in times:
        now = Now(show, t)
        f = one(now, loud[min(len(loud) - 1, round(t * FPS))])
        f["pose"] = 0
        f["film"] = show.footage.picture(t) if show.footage else -1
        if now.changing:
            change = Change(now)
            f["to"] = one(change.b, loud[min(len(loud) - 1, math.ceil(change.b.clip.start * FPS) + 1)])
            f["over"] = [*map(float, change.w), *change.colour]
            f["pose"] = len(poses)
            poses.append(table(change.pose))
        elif now.moves:
            f["pose"] = len(poses)
            poses.append(table(now.pose()))
        frames.append(f)
    folder = Path(folder)
    set_ = json.loads((stage.DIST / "stage.json").read_text())
    if view != "front":
        set_["projector"] = stage.SIDE_PROJECTORS[view].tolist()
    (folder / f"poses-{view}.bin").write_bytes(np.concatenate(poses).astype(np.float32).tobytes())
    (folder / f"extra-{view}.bin").write_bytes(np.concatenate(extra or [np.zeros((ALL_DATA, 4), np.float32)]).tobytes())
    job = {"footage": str(show.footage.file) if show.footage else None, "footage_size": footage.SIZE, "extra": str(folder / f"extra-{view}.bin"), "master": str(master.ROOT), "pictures": [str(HERE / "effects" / n / "picture.glsl") for n in names], "frames": frames,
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
OWNER = int(lasers.OWNER[BOOTH])  # the laser that reaches the big cube


def draw(laser, now, name=None):
    """[(points on the set, rgb)] for one laser. `name` plays a look the show didn't ask for."""
    flash = now.reveal
    if flash.level < 0.05:
        return drawing(laser, now, name)
    # While the DJ shows, one laser frames the big cube and the others drop back.
    keep = 0.35 * (1 - flash.level) if flash.style != "halo" else 0.4
    out = [(p, tuple(v * keep for v in rgb)) for p, rgb in drawing(laser, now, name)] if laser != OWNER and keep > 0.02 else []
    if laser == OWNER:
        out += lasers._front(BOOTH, tuple(min(1.0, v) * flash.level for v in flash.colour), inset=booth.SKIN / 2)  # on the rim, not inside
    return out


def drawing(laser, now, name=None):
    """What draw() gives when the DJ is out of sight."""
    c = now.clip
    if not now.show.start <= now.seconds_in < now.show.length:
        return []
    if now.changing and not name:
        return crossing(laser, Change(now))
    name = name or c.looks[min(len(c.looks) - 1, int(now.done * len(c.looks)))]
    level = now.lit * (c.laser_level[0] + (c.laser_level[1] - c.laser_level[0]) * float(smooth(now.done, 0, 1)))
    if not name or level < 0.02:
        return []
    apart = jolts.boxes(now) if now.clip.glitch > 0 else []
    if apart:  # for as long as the wall is apart, the lasers are on the pieces
        p, q, _ = now.pose()
        mine = [(i, k) for i, k in apart if lasers.OWNER[i] == laser][:6]
        return [s for i, k in mine for s in lasers._box(p[i], HALVES[i], q[i], tuple(min(1.0, v) * k * level for v in c.laser_colours[0]))]
    _current.update(look=look(name), now=now)
    lasers.COLOURS[0] = tuple(map(tuple, c.laser_colours))
    return [(p, tuple(v * level for v in rgb)) for p, rgb in lasers.paths(laser, 0, now.t, TEMPLATE)]


def crossing(laser, change):
    """The lasers during a transition: boxes round the cubes that are changing over."""
    p, q, solid = change.pose
    slot = np.clip(((p[:, 0] + WIDTH / 2) / WIDTH * 4).astype(int), 0, 3)
    near = np.abs(change.w - 0.5)
    out = []
    level = max(0.45, change.b.clip.laser_level[0])
    for i in [i for i in np.argsort(near) if slot[i] == laser and near[i] < 0.42 and solid[i] > 0.4][:7]:
        k = level * (1 - near[i] * 1.6)
        out += lasers._box(p[i], HALVES[i], q[i], tuple(min(1.0, v) * k for v in change.colour))
    return out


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


# --- The DJ -------------------------------------------------------------------
def dj_file(show, rows=None, folder=None):
    """Where every part of the DJ is, and its spotlights, for every frame. `rows` is there when Blender worked them out."""
    times = (np.arange(int(show.length * FPS)) + 0.5) / FPS
    light = np.array([booth.levels(show.flash(t)) for t in times], np.float32)
    if rows is None:
        rows = [performer.rows(performer.solve(performer.now(show, t))) for t in times]
    np.savez_compressed((folder or show.dist) / "performer.npz", rows=np.array(rows, np.float32), light=light)
    print(f"DJ: shown {len(show.reveals)} times, {(light.max((1, 2)) > 0).sum() / FPS:.1f} s in all")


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


def pack(out, files, slug):
    """A Beam file with the stage and these videos, three to a show."""
    data = beam_stage.show(files)
    for v in data["videoInputs"]:
        v["uid"] = f"{slug}-{v['id']}"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as beam:
        beam.writestr("manifest.json", json.dumps({"format": 1, "app": "lux"}))
        beam.writestr("show.json", json.dumps(data, indent=1))
        for name, glb in beam_stage.models().items():
            beam.writestr(f"Library/Objects/Lux/{name}.glb", glb)
        for p in files:
            beam.write(p, "Library/Media/" + p.name, zipfile.ZIP_STORED)
    print(f"{out} ({out.stat().st_size / 1e6:.0f} MB)")


def beam_file(show):
    files = [video(show, v) for v in VIEWS]
    missing = [p.name for p in files if not p.exists()]
    if missing:
        sys.exit(f"Build the videos first. Missing: {', '.join(missing)}")
    pack(show.dist / f"{show.slug}.beam", files, show.slug)
    (show.dist / "show.lux.yaml").write_text(LUX.format(name=show.name.replace('"', "'"), bpm=show.bpm), encoding="utf-8", newline="\n")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("show", type=Path)
    p.add_argument("--still", nargs="+", type=float, metavar="BAR")
    p.add_argument("--only", choices=["videos", "lasers", "dj", "beam"])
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
    print(f"{show.name}: {len(show.clips)} clips at {show.bpm:g} BPM, {show.length:.0f} s", flush=True)
    if args.still:
        return stills(show, args.still)
    began = time.perf_counter()
    if args.only in (None, "videos"):
        videos(show, _content.X264 if args.cpu else _content.NVENC)
    if args.only in (None, "lasers"):
        laser_file(show)
    if args.only in (None, "lasers", "dj"):
        dj_file(show)
    if args.only in (None, "beam"):
        beam_file(show)
    print(f"done in {time.perf_counter() - began:.0f} s")


if __name__ == "__main__":
    main()
