"""Plays a built show, and keeps Beam's projectors and lasers on it.

    python play.py shows/starter.toml          # wait for Lux to start it
    python play.py shows/starter.toml --now    # start by itself
    python play.py shows/alma.toml --now --mute
    python play.py sets/signs-of-distress.toml --now   # a set: one show after another. See setlist.py

Listens for OSC on port 8010:
    /cubes/play        beats already gone in the one-bar count-in: 0, 1, 2 or 3
    /cubes/stop        any value
    /cubes/projector   0 to 1
    /cubes/laser       0 to 1
    /cubes/look        0 as the show says, or a laser look by number, in the
                       order that library.py lists them
    /cubes/clip        jump to a clip, 1 for the first. Add a second value of 1
                       to wait for the next bar. Starts the show if it's stopped
    /cubes/seek        jump to a time in seconds, with the same second value
    /cubes/song        in a set, go to a song, 1 for the first. When the set is stopped, the next start begins there
    /cubes/pause       1 to freeze the show, 0 to go on
    /cubes/loop        1 to stay in the clip that is playing, 0 to go on
    /cubes/blackout    1 to go dark while the show runs on, 0 to come back
    /cubes/reveal      1 to light the DJ, 0 to leave them to the show
    /cubes/master      0 to 1, on top of these levels, which are 0 to 1 too:
    /cubes/front  left  right  dj  laser1  laser2  laser3  laser4
    /cubes/watch       sends /cubes/status back to whoever asked, for 3 seconds:
                       what is playing, as JSON

Sends sACN universe 1 (three projectors: dimmer, then video) and the lasers as
Ponk. The spotlights on the DJ are in the same universe, from channel 7. The DJ
moves, and the videos jump, through Beam's developer port on this PC.
A show with a track plays it through Windows' own sound output; elsewhere use --mute.
"""

import argparse
import ctypes
import json
import math
import select
import socket
import struct
import subprocess
import threading
import time
from pathlib import Path

import numpy as np

import beam_stage
import booth
import build
import master
import lasers
import setlist
from library import FPS, Flash, Now, Show as File, look_names
from lux_console import osc_messages, osc_packet, sacn_packet

_master = master.load("player")
LEVELS = ("front", "left", "right", "dj", "laser1", "laser2", "laser3", "laser4")
OPENING = 0.3  # seconds that Beam gets to open the videos when a stopped show starts in the middle


class Track:
    """The music, through Windows' MCI, as a WAV so it starts at an exact moment."""

    many = 0

    def __init__(self, show, volume):
        Track.many += 1
        self.name = f"track{Track.many}"  # what Windows calls it
        self.mci = ctypes.windll.winmm.mciSendStringW
        wav = show.dist / f"track-{volume:g}.wav"
        if not wav.exists() or wav.stat().st_mtime < show.track.stat().st_mtime:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(show.track), "-ar", "48000",
                            "-filter:a", f"volume={volume}", str(wav)], check=True)
        self.send(f'open "{wav}" type waveaudio alias {self.name}')
        self.send(f"set {self.name} time format milliseconds")
        self.ready()

    def send(self, command):
        answer = ctypes.create_unicode_buffer(256)
        code = self.mci(command, answer, 256, None)
        if code:
            raise RuntimeError(f"Windows sound: {command!r} failed ({code})")
        return answer.value

    def ready(self):
        self.send(f"stop {self.name}")
        self.send(f"seek {self.name} to start")
        self.send(f"cue {self.name} output")

    def play(self, at=0.0):
        self.send(f"play {self.name}" + (f" from {round(at * 1000)}" if at > 0.02 else ""))

    def position(self):
        return int(self.send(f"status {self.name} position")) / 1000


class Lasers:
    """The worked-out lasers, read back frame by frame."""

    def __init__(self, show):
        z = np.load(show.dist / "lasers.npz")
        self.points, self.colours, self.strokes, self.index = z["points"], z["colours"], z["strokes"], z["index"]

    def frame(self, i, laser):
        k = i * 4 + laser
        if not 0 <= k < len(self.index) - 1:
            return []
        return [(self.points[self.strokes[s]:self.strokes[s + 1]], self.colours[s])
                for s in range(self.index[k], self.index[k + 1])]


class Dj:
    """The worked-out DJ and spotlights. The DJ moves from just before the light comes on until just after."""

    def __init__(self, show):
        path = show.dist / "performer.npz"
        self.light = None
        if path.exists():
            z = np.load(path)
            self.rows, self.light = z["rows"], z["light"]
            on = np.flatnonzero(self.light.max((1, 2)) > 0)
            self.seen = np.zeros(len(self.light), bool)
            for k in (-2, -1, 0, 1):
                self.seen[np.clip(on + k, 0, len(self.light) - 1)] = True
        else:
            print("player: this show has no DJ yet. Add them with: python build.py <show> --only dj", flush=True)

    def levels(self, i):
        return self.light[i] if self.light is not None and 0 <= i < len(self.light) else np.zeros((4, 3))

    def move(self, dancer, i, held=False):
        if self.light is not None:
            k = min(max(i + 1, 0), len(self.rows) - 1)  # Beam draws it about a frame later
            dancer.show(self.rows[k], held or 0 <= i < len(self.seen) and bool(self.seen[i]))


class Screens:
    """Keeps the videos in Beam at the show's time after a jump, from a thread of its own.

    Beam starts a video when DMX selects it, and DMX has no word for a place in a
    video. So this goes through Beam's developer port, on this PC only.
    """

    LATE = 0.045  # seconds a video may be off

    def __init__(self, beam=None, say=print):
        self.beam, self.say = beam or beam_stage._plugin(), say
        self.want, self.done, self.trouble = None, None, None
        self.seek = 0.08  # how long Beam takes to jump. It's measured each time
        self.news = threading.Event()
        threading.Thread(target=self._work, daemon=True).start()

    def go(self, t, playing, first=0):
        """The show is at `t` seconds now, and running or frozen. Its videos are Beam's inputs from `first`, counting from 0."""
        self.want = (time.time() - t, t, playing, first)
        self.news.set()

    def ready(self):
        """True once the videos are where the last jump sent them."""
        return self.want is self.done or self.trouble is not None

    def script(self, zero, t, playing, first):
        """JavaScript that moves every video that is off, and says by how much each one was."""
        want = f"Date.now() / 1000 - {zero:.4f}" if playing else f"{t:.4f}"
        return f"""(async () => {{ {self.beam.MODULE}
          const router = await load('/src/plugins/visualizer/video_router.js');
          const feeds = router.inputs().slice({first}, {first + 3}).map((i) => router.feedFor(i.id)).filter((f) => f && f.seek && f.duration);
          return feeds.map((f) => {{ const want = {want}; const off = f.currentTime - want;
            {'if (!f.playing) f.play();' if playing else 'f.pause();'}
            if (Math.abs(off) > {self.LATE}) f.seek(want + {self.seek if playing else 0:.3f}); return off; }}); }})()"""

    def _work(self):
        line = None
        while True:
            self.news.wait()
            self.news.clear()
            want = self.want
            for tries in range(12):
                if want is not self.want:
                    break  # it moved again
                try:
                    line = line or self.beam.Line(5)
                    off = self.beam.run(self.script(*want), line=line)
                    self.trouble = None
                except (self.beam.BeamError, OSError, ValueError) as e:
                    if line:
                        line.close()
                    line = None
                    if self.trouble is None:
                        self.say(f"The videos can't jump in Beam: {e}")
                    self.trouble = str(e)
                    time.sleep(0.5)  # it may just be busy
                    continue
                if off and max(map(abs, off)) <= self.LATE:
                    break
                if off and tries and want[2] and max(map(abs, off)) < 0.5:
                    self.seek = min(0.5, max(0.0, self.seek - sum(off) / len(off)))
                time.sleep(0.25 if off else 0.05)  # let it land, or let Beam open them
            if want is self.want:
                self.done = want


class Show:
    """What is playing: one show, or the songs of a set one after another."""

    def __init__(self, args, files, gap=0.0):
        self.args, self.files, self.gap = args, files, gap
        self.song = 0  # which of the files plays, counting from 0
        self.began = None  # when the file's first moment is due
        self.held = None  # where it stands while it is frozen
        self.projector = self.laser = self.master = 1.0
        self.level = dict.fromkeys(LEVELS, 1.0)
        self.look = 0
        self.loop = None  # the clip it stays in
        self.next = None  # a jump that waits: (when, where to), in the show's seconds
        self.blackout = self.reveal = False
        self.cuts = 0  # goes up whenever the show's time jumps, stops or goes on
        self.cold = False  # started in the middle, so Beam's videos are still at their start

    @property
    def file(self):
        return self.files[self.song]

    def go_to(self, song, now):
        """Start another song. When nothing plays, the next start begins with it."""
        self.song = song
        self.loop = self.next = None
        if self.began is not None:
            self.began, self.held = now + OPENING, None
            self.cuts += 1

    def finish(self, now):
        """At the end of a show: go on to the next song of a set, or stop. True when it stops."""
        end = self.file.length
        t = self.time(now)
        if self.began is None or self.held is not None:
            return False
        if self.song + 1 < len(self.files):
            if t > end + self.gap - 0.5:  # early, so that Beam gets time to open the videos
                self.began += end + self.gap
                self.song += 1
                self.loop = self.next = None
                self.cuts += 1
                print(f"player: song {self.song + 1}, {self.file.name}", flush=True)
        elif t > end + 1:
            self.stop()
            self.song = 0
            return True
        return False

    def handle(self, address, values, now):
        name = address.rsplit("/", 1)[-1]
        numbers = [0.0 if isinstance(v, str) else float(v) for v in values]
        if not all(map(math.isfinite, numbers)):
            return
        value = numbers[0] if numbers else 0.0
        clips = self.file.clips
        if name == "play" and self.began is None:
            # The first downbeat falls exactly one bar after Lux's first beat.
            self.began = now + self.file.BAR - value * self.file.BEAT - self.file.start
            self.cold, self.held = False, None
            self.cuts += 1
            print(f"player: starting, count-in beat {value:g}", flush=True)
        elif name == "stop":
            self.stop()
        elif name == "song" and 1 <= round(value) <= len(self.files):
            self.go_to(round(value) - 1, now)
        elif name == "seek":
            self.jump(value, now, bool(numbers[1:] and numbers[1]))
        elif name == "clip" and 1 <= round(value) <= len(clips):
            self.jump(clips[round(value) - 1].start, now, bool(numbers[1:] and numbers[1]))
        elif name == "pause" and self.began is not None and bool(value) != (self.held is not None):
            if value:
                self.held = self.time(now)
            else:
                self.began, self.held = now - self.held, None
            self.cuts += 1
        elif name == "loop":
            self.loop = self.file.clip(max(self.file.start, self.time(now))) if value and self.began is not None else None
        elif name in ("blackout", "reveal"):
            setattr(self, name, bool(value))
        elif name in ("projector", "laser", "master"):
            setattr(self, name, min(1.0, max(0.0, value)))
        elif name in self.level:
            self.level[name] = min(1.0, max(0.0, value))
        elif name == "look" and 0 <= round(value) <= len(look_names()):
            self.look = round(value)

    def stop(self):
        self.began = self.held = self.loop = self.next = None
        self.cuts += 1

    def time(self, now):
        """Where the show is, in seconds. Far below 0 when it's stopped."""
        return -99.0 if self.began is None else self.held if self.held is not None else now - self.began

    def jump(self, to, now, on_bar=False):
        to = min(max(0.0, to), self.file.length - 0.05)
        t = self.time(now)
        if on_bar and self.held is None and t >= self.file.start:
            c = self.file.clip(t)
            bar = c.start + math.ceil((t - c.start) / self.file.BAR + 1e-3) * self.file.BAR
            self.next = (min(bar, c.start + c.bars * self.file.BAR), to)
            return
        self.next = None
        if self.began is None:
            self.began, self.cold = now + OPENING - to, True
        elif self.held is not None:
            self.held = to
        else:
            self.began = now - to
        self.landed(to)

    def landed(self, to):
        self.cuts += 1
        if self.loop:
            self.loop = self.file.clip(to)

    def step(self, now):
        """Make the jump that is due, if any. The beat goes on through it."""
        if self.began is None or self.held is not None:
            return
        t = self.time(now)
        if self.next and t >= self.next[0]:
            (when, to), self.next = self.next, None
        elif self.loop and t >= (when := self.loop.start + self.loop.bars * self.file.BAR):
            to = self.loop.start
        else:
            return
        self.began += when - to
        self.landed(to)

    def dmx(self, t, spots, dark=False):
        data = bytearray(512)
        lead = t + self.args.delay  # Beam needs a moment to open the videos
        up = 0.0 if self.blackout else self.projector * self.master
        running = (0 <= lead or self.cold and self.began is not None) and t < self.file.length - 0.2
        if running:
            for n, side in enumerate(LEVELS[:3]):
                data[2 * n], data[2 * n + 1] = round(255 * up * self.level[side]) if t > 0.15 and not dark else 0, 3 * self.song + n + 1
        if running or self.reveal:
            beam_stage.dmx(data, spots * up * self.level["dj"])
        return bytes(data)

    def status(self, now, trouble):
        t = self.time(now)
        clips = self.file.clips
        return json.dumps({
            "show": str(self.file.path), "song": self.song + 1, "songs": len(self.files), "state": "stopped" if self.began is None else "playing" if self.held is None else "paused",
            "t": round(t, 3), "clip": clips.index(self.file.clip(max(self.file.start, t))) + 1 if self.began is not None else 0,
            "next": clips.index(self.file.clip(self.next[1])) + 1 if self.next else 0, "loop": self.loop is not None, "look": self.look,
            "blackout": self.blackout, "reveal": self.reveal, "master": self.master, "levels": self.level, "trouble": trouble})


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("show", type=Path)
    p.add_argument("--osc", default="127.0.0.1:8010")
    p.add_argument("--to", default="127.0.0.1", help="the PC that runs Beam (default: this one)")
    p.add_argument("--delay", type=float, default=0.065, help="seconds from choosing a video to its first frame in Beam")
    p.add_argument("--sound-delay", type=float, default=0.0, help="seconds your speakers lag behind; raise it if the picture is early")
    p.add_argument("--volume", type=float, default=0.8, help="0 to 1")
    p.add_argument("--mute", action="store_true")
    p.add_argument("--now", action="store_true", help="start without Lux")
    args = p.parse_args()
    one = setlist.Set(args.show) if setlist.is_set(args.show) else None
    files = one.shows if one else [File(args.show)]
    for file in files:
        if not (file.dist / "lasers.npz").exists():
            raise SystemExit(f"Build it first: python build.py {file.path}")
    if any(f.track for f in files) and not args.mute and not hasattr(ctypes, "windll"):
        raise SystemExit("The player's music needs Windows. Add --mute to play the show without it.")
    tracks = [Track(f, args.volume) if f.track and not args.mute else None for f in files]
    plans, djs = [Lasers(f) for f in files], [Dj(f) for f in files]
    def say(text):
        print(f"player: {text}", flush=True)
    dancer, screens = beam_stage.Dancer(say=say), Screens(say=say)
    host, port = args.osc.rsplit(":", 1)
    osc = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    osc.bind((host, int(port)))
    osc.setblocking(False)
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    show = Show(args, files, one.gap if one else 0.0)
    if args.now:
        show.handle("/cubes/play", [0], time.perf_counter())
    print(f"player: {one.name if one else files[0].name}. OSC on {args.osc}, sACN and Ponk to {args.to}. Ready.", flush=True)
    number, sounding, last, worst, reported = 0, False, -1, 0.0, 0.0
    cuts, check, watchers, told, dark = 0, None, {}, 0.0, False
    file, track, plan, dj = files[0], tracks[0], plans[0], djs[0]
    lit = booth.levels(Flash(1.0))
    if hasattr(ctypes, "windll"):
        ctypes.windll.winmm.timeBeginPeriod(1)
    while True:
        select.select([osc], [], [], 0.004)
        now = time.perf_counter()
        while True:
            try:
                data, sender = osc.recvfrom(65536)
            except BlockingIOError:
                break
            except ConnectionResetError:  # Windows: whoever watched has closed
                continue
            try:
                for address, values in osc_messages(data):
                    if address.endswith("/watch"):
                        watchers[sender] = now + 3
                    else:
                        show.handle(address, values, now)
            except (ValueError, struct.error) as e:
                print(f"player: bad OSC packet: {e}", flush=True)
        show.step(now)
        if show.finish(now):
            print("player: finished. Ready for another run.", flush=True)
        t = show.time(now)
        playing = show.began is not None and show.held is None
        if cuts != show.cuts:
            cuts = show.cuts
            if track and sounding:
                track.ready()
            sounding, check = False, None
            file, track, plan, dj = show.file, tracks[show.song], plans[show.song], djs[show.song]
            if show.began is not None and (show.cold or t > 0):
                screens.go(t, playing, 3 * show.song)
                dark = show.cold
        dark = dark and not screens.ready()
        if track and not sounding and playing and -args.sound_delay - 0.012 <= t < file.length:
            track.play(max(0.0, t + args.sound_delay))
            sounding, check = True, now + 0.3 if t > 1 else None
        if check and now >= check:
            # Windows takes a moment to find a place in the track. The show waits for the music.
            late, check = t + args.sound_delay - track.position(), None
            if 0.015 < abs(late) < 0.5:
                show.began += late
                t -= late
                screens.go(t, True, 3 * show.song)
        if watchers and now - told > 1 / 15:
            told, watchers = now, {who: until for who, until in watchers.items() if now < until}
            for who in watchers:
                osc.sendto(osc_packet("/cubes/status", show.status(now, screens.trouble)), who)
        if track and sounding and now - reported > 20 and 1 < t < file.length:
            print(f"player: {t:.1f} s, music is {1000 * (track.position() - t - args.sound_delay):+.0f} ms from the show, "
                  f"slowest frame {worst * 1000:.0f} ms", flush=True)
            reported, worst = now, 0.0
        frame = int(t * FPS // 1)
        beat = frame if playing else ("still", int(now * FPS))  # keep sending when nothing moves
        if beat == last:
            continue
        last = beat
        spots = np.maximum(dj.levels(frame), lit) if show.reveal else dj.levels(frame)
        out.sendto(sacn_packet(1, number & 255, show.dmx(t, spots, dark)), (args.to, 5568))
        dj.move(dancer, -1 if show.began is None else frame, show.reveal)
        moment = Now(file, t) if show.look and show.began is not None else None
        for n in range(len(lasers.LASERS)):
            level = 0.0 if show.blackout else show.laser * show.master * show.level[f"laser{n + 1}"]
            if show.began is None or level < 0.01:
                drawn = []
            elif show.look:
                drawn = [(lasers.scan(n, points), rgb) for points, rgb in build.draw(n, moment, look_names()[show.look - 1])]
            else:
                drawn = plan.frame(frame, n)
            lines = [(points, [round(255 * min(1.0, float(v)) * level) for v in rgb]) for points, rgb in drawn]
            for packet in _master.ponk(_master.PONK_FIRST + n, f"Lux laser {n + 1}", number & 255, lines):
                out.sendto(packet, (args.to, 5583))
        number += 1
        worst = max(worst, time.perf_counter() - now)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
