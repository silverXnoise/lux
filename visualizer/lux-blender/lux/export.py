"""The live link to Beam, and the final build of a show."""

import subprocess
import time
from pathlib import Path

import bpy
import numpy as np

import beam_stage
import booth
import build
import lasers
import library

from . import api, beam, core, render, rig, showfile
from .studio import FPS, Moment, dirty, ready, studio

HIDE = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def beamfile(*args):
    done = subprocess.run([*beam.python(), str(core.HERE / "beamfile.py"), *map(str, args), str(core.CUBE_WALL)], capture_output=True, text=True, creationflags=HIDE)
    if done.returncode:
        raise ValueError((done.stderr or done.stdout).strip()[-400:])
    return done.stdout.strip()


# --- Live -------------------------------------------------------------------------
class Live:
    """Sends what the preview shows to Beam, about 30 times a second."""

    def __init__(self):
        self.ndi, self.wire, self.dancer, self.on, self.sent, self.bound = None, None, None, False, None, False

    def start(self):
        if self.on:
            return
        self.ndi, self.wire = beam.Ndi(core.BEAM), beam.Wire()
        self.dancer = beam_stage.Dancer(beam)
        self.on, self.sent = True, None
        bpy.app.timers.register(self.tick, first_interval=0.05)

    def stop(self):
        if self.on:
            self.on = False
            try:
                self.wire.send(0, [[] for _ in lasers.LASERS])
            finally:
                self.dancer.close()
                self.ndi.close()
                self.wire.close()

    def tick(self):
        if not self.on:
            return None
        began = time.perf_counter()
        scene = api.lux_scene()
        if scene and not maker.busy:
            try:
                self.push(scene)
            except Exception as e:  # a missed frame must not end the link
                print("Lux live:", e)
        return max(0.005, 1 / 30 - (time.perf_counter() - began))

    def push(self, scene):
        new = studio.update(scene, bpy.context.evaluated_depsgraph_get())
        key = scene.frame_current, id(studio.pictures)
        if (new or key != self.sent or time.time() - getattr(self, "at", 0) > 0.5) and len(studio.pictures) == 3:
            for v in render.VIEWS:
                self.ndi.send(v, studio.view(v, float(scene.lux.quality), 1).read())
            self.sent, self.at = key, time.time()
        k = scene.lux.laser_level if scene.lux.lasers else 0
        light = booth.levels(studio.flash)
        self.wire.send(scene.lux.projector_level, [[(lasers.scan(n, p), np.multiply(c, k)) for p, c in one] for n, one in enumerate(studio.light)],
                       lambda data: beam_stage.dmx(data, light))
        if studio.parts:
            self.dancer.show(rig.rows(studio.parts), light.max() > 0)


live = Live()


def live_file():
    path = core.VISUALIZER / "lux-blender" / "dist" / "lux-live.beam"
    newest = max(Path(m.__file__).stat().st_mtime for m in (beam_stage, booth, beam_stage.performer))
    if not path.exists() or path.stat().st_mtime < newest:  # the stage has changed since
        beamfile("live", path)
    return path


def open_live(foreground=True):
    """Beam with this stage, following Blender."""
    path = live_file()
    live.start()
    now = beam.start(core.BEAM, path, foreground)
    beam.bind()
    beam.house(False)
    return now


# --- The finished show --------------------------------------------------------------
class Maker:
    """Draws every frame at full size and hands it to ffmpeg, a little at a time so Blender stays awake."""

    def __init__(self):
        self.busy, self.message, self.done, self.error, self.result = False, "", 0.0, "", None

    def start(self, scene, slug=None, first=None, last=None):
        if self.busy:
            raise ValueError("A build is already running.")
        if not api.clips(scene):
            raise ValueError("The show has no clips yet.")
        self.scene, self.kept = scene, scene.frame_current
        self.slug = bpy.path.clean_name(slug or scene.lux.name).strip("_").lower() or "show"
        if (core.SHOWS / f"{self.slug}.toml").exists():
            self.slug += "-blender"  # leave the videos of the show it came from alone
        self.folder = core.CUBE_WALL / "dist" / self.slug
        self.folder.mkdir(parents=True, exist_ok=True)
        ready(scene)
        self.show = studio.current_show(scene)
        self.first, self.frame, self.last = 0, 0, int(self.show.length * FPS) - 1
        self.views = {v: render.View(v, 1.0, 2) for v in render.VIEWS}
        codec = build._content.NVENC if nvenc() else build._content.X264
        self.pipes = {}
        for v, view in self.views.items():
            w, h = view.size
            self.pipes[v] = subprocess.Popen(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
                 "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                 "-color_range", "tv", *codec, "-movflags", "+faststart", str(self.folder / f"{self.slug}-{v}.mp4")],
                stdin=subprocess.PIPE, creationflags=HIDE)
        self.lasers, self.rows, self.began = [], [], time.time()
        self.busy, self.error, self.result, self.done = True, "", None, 0.0
        self.message = "Drawing"
        bpy.app.timers.register(self.tick, first_interval=0.01)
        return self.folder

    def tick(self):
        if not self.busy:
            return None
        try:
            until = time.perf_counter() + 0.25
            while time.perf_counter() < until and self.frame <= self.last:
                self.one()
            total = self.last - self.first + 1
            self.done = (self.frame - self.first) / total
            left = (time.time() - self.began) / max(1, self.frame - self.first) * (self.last - self.frame + 1)
            self.message = f"{self.done:.0%}, about {left / 60:.0f} min left" if left > 60 else f"{self.done:.0%}, about {left:.0f} s left"
            redraw()
            if self.frame <= self.last:
                return 0.01
            self.finish()
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.stop(f"{type(e).__name__}: {e}")
        return None

    def one(self):
        self.scene.frame_set(self.frame)
        now = Moment(self.scene, self.show)
        for v, view in self.views.items():
            now.picture(view)
            self.pipes[v].stdin.write(view.read().tobytes())
        graph = bpy.context.evaluated_depsgraph_get()
        self.lasers.append([[(lasers.scan(n, p).astype(np.float16), np.array(c, np.float32)) for p, c in one] for n, one in enumerate(now.light(graph))])
        self.rows.append(rig.rows(rig.solved(self.scene, graph, self.show, now.t)))
        self.frame += 1

    def finish(self):
        for v, p in self.pipes.items():
            p.stdin.close()
            if p.wait():
                raise RuntimeError(f"ffmpeg could not write the {v} video")
        drawn = [laser for f in self.lasers for laser in f]
        strokes = [s for laser in drawn for s in laser]
        np.savez(self.folder / "lasers.npz", points=np.concatenate([p for p, _ in strokes] or [np.zeros((0, 2), np.float16)]),
                 colours=np.array([c for _, c in strokes], np.float32).reshape(-1, 3), strokes=np.cumsum([0] + [len(p) for p, _ in strokes]),
                 index=np.cumsum([0] + [len(d) for d in drawn]))
        build.dj_file(self.show, self.rows, self.folder)
        plan = self.folder / f"{self.slug}.toml"
        plan.write_text(showfile.toml(showfile.full(self.scene)), encoding="utf-8", newline="\n")
        beamfile("show", plan)
        self.result = {"beam": str(self.folder / f"{self.slug}.beam"), "show": str(plan), "seconds": round(time.time() - self.began)}
        self.message = f"Done in {self.result['seconds']} s"
        self.end()

    def stop(self, why="Stopped"):
        for p in self.pipes.values():
            p.kill()
        self.error = self.message = why
        self.end()

    def end(self):
        self.busy, self.views = False, {}
        self.scene.frame_set(self.kept)
        dirty()
        redraw()


maker = Maker()


def redraw():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type in ("VIEW_3D", "NODE_EDITOR"):
                a.tag_redraw()


_nvenc = []


def nvenc():
    if not _nvenc:
        _nvenc.append(subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=black:s=320x240", "-frames:v", "2", "-c:v", "h264_nvenc", "-f", "null", "-"],
                                     capture_output=True, creationflags=HIDE).returncode == 0)
    return _nvenc[0]


_player = []


def play(toml, mute=False):
    """Plays a finished show into Beam, with its music."""
    stop_player()
    _player.append(subprocess.Popen([*beam.python(), str(core.CUBE_WALL / "play.py"), str(toml), "--now", *(["--mute"] if mute else [])], cwd=str(core.CUBE_WALL), creationflags=HIDE))


def stop_player():
    while _player:
        p = _player.pop()
        if p.poll() is None:
            p.terminate()
            p.wait(5)


def unregister():
    live.stop()
    stop_player()
    if maker.busy:
        maker.stop()
