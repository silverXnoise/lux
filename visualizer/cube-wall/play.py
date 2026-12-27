"""Plays a built show, and keeps Beam's projectors and lasers on it.

    python play.py shows/starter.toml          # wait for Lux to start it
    python play.py shows/starter.toml --now    # start by itself
    python play.py shows/alma.toml --now --mute

Listens for OSC on port 8010:
    /cubes/play        beats already gone in the one-bar count-in: 0, 1, 2 or 3
    /cubes/stop        any value
    /cubes/projector   0 to 1
    /cubes/laser       0 to 1
    /cubes/look        0 as the show says, or a laser look by number, in the
                       order that library.py lists them

Sends sACN universe 1 (three projectors: dimmer, then video) and the lasers as
Ponk. The spotlights on the DJ are in the same universe, from channel 7. The DJ
themselves, and the front of their cube, move through Beam's developer port on this PC.
A show with a track plays it through Windows' own sound output; elsewhere use --mute.
"""

import argparse
import ctypes
import select
import socket
import struct
import subprocess
import time
from pathlib import Path

import numpy as np

import beam_stage
import build
import master
import lasers
from library import FPS, Now, Show as File, look_names
from lux_console import osc_messages, sacn_packet

_master = master.load("player")


class Track:
    """The music, through Windows' MCI, as a WAV so it starts at an exact moment."""

    def __init__(self, show, volume):
        self.mci = ctypes.windll.winmm.mciSendStringW
        wav = show.dist / f"track-{volume:g}.wav"
        if not wav.exists() or wav.stat().st_mtime < show.track.stat().st_mtime:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(show.track), "-ar", "48000",
                            "-filter:a", f"volume={volume}", str(wav)], check=True)
        self.send(f'open "{wav}" type waveaudio alias track')
        self.send("set track time format milliseconds")
        self.ready()

    def send(self, command):
        answer = ctypes.create_unicode_buffer(256)
        code = self.mci(command, answer, 256, None)
        if code:
            raise RuntimeError(f"Windows sound: {command!r} failed ({code})")
        return answer.value

    def ready(self):
        self.send("stop track")
        self.send("seek track to start")
        self.send("cue track output")

    def play(self):
        self.send("play track")

    def position(self):
        return int(self.send("status track position")) / 1000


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
    """The worked-out DJ and spotlights. The cube opens just before the light comes on and closes just after."""

    def __init__(self, show):
        path = show.dist / "performer.npz"
        self.light = None
        if path.exists():
            z = np.load(path)
            self.rows, self.light = z["rows"], z["light"]
            on = np.flatnonzero(self.light.max((1, 2)) > 0)
            self.open = np.zeros(len(self.light), bool)
            for k in (-2, -1, 0, 1):
                self.open[np.clip(on + k, 0, len(self.light) - 1)] = True
        else:
            print("player: this show has no DJ yet. Add them with: python build.py <show> --only dj", flush=True)

    def levels(self, i):
        return self.light[i] if self.light is not None and 0 <= i < len(self.light) else np.zeros((4, 3))

    def move(self, dancer, i):
        if self.light is not None:
            k = min(max(i + 1, 0), len(self.rows) - 1)  # Beam draws it about a frame later
            dancer.show(self.rows[k], 0 <= i < len(self.open) and bool(self.open[i]))


class Show:
    def __init__(self, args, file):
        self.args, self.file = args, file
        self.began = None  # when the file's first moment is due
        self.projector = self.laser = 1.0
        self.look = 0

    def handle(self, address, values, now):
        name = address.rsplit("/", 1)[-1]
        value = float(values[0]) if values and not isinstance(values[0], str) else 0.0
        if name == "play" and self.began is None:
            # The first downbeat falls exactly one bar after Lux's first beat.
            self.began = now + self.file.BAR - value * self.file.BEAT - self.file.start
            print(f"player: starting, count-in beat {value:g}", flush=True)
        elif name == "stop":
            self.began = None
        elif name == "projector":
            self.projector = min(1.0, max(0.0, value))
        elif name == "laser":
            self.laser = min(1.0, max(0.0, value))
        elif name == "look" and 0 <= round(value) <= len(look_names()):
            self.look = round(value)

    def dmx(self, t, spots):
        data = bytearray(512)
        lead = t + self.args.delay  # Beam needs a moment to open the videos
        if 0 <= lead and t < self.file.length - 0.2:
            for n in range(3):
                data[2 * n], data[2 * n + 1] = round(255 * self.projector) if t > 0.15 else 0, n + 1
            beam_stage.dmx(data, spots * self.projector)
        return bytes(data)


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
    file = File(args.show)
    if not (file.dist / "lasers.npz").exists():
        raise SystemExit(f"Build it first: python build.py {args.show}")
    if file.track and not args.mute and not hasattr(ctypes, "windll"):
        raise SystemExit("The player's music needs Windows. Add --mute to play the show without it.")
    track = Track(file, args.volume) if file.track and not args.mute else None
    plan, dj = Lasers(file), Dj(file)
    dancer = beam_stage.Dancer(say=lambda text: print(f"player: {text}", flush=True))
    host, port = args.osc.rsplit(":", 1)
    osc = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    osc.bind((host, int(port)))
    osc.setblocking(False)
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    show = Show(args, file)
    if args.now:
        show.handle("/cubes/play", [0], time.perf_counter())
    print(f"player: {file.name}. OSC on {args.osc}, sACN and Ponk to {args.to}. Ready.", flush=True)
    number, sounding, last, worst, reported = 0, False, -1, 0.0, 0.0
    if hasattr(ctypes, "windll"):
        ctypes.windll.winmm.timeBeginPeriod(1)
    while True:
        select.select([osc], [], [], 0.004)
        now = time.perf_counter()
        while True:
            try:
                data = osc.recv(65536)
            except (BlockingIOError, ConnectionResetError):
                break
            try:
                for address, values in osc_messages(data):
                    show.handle(address, values, now)
            except (ValueError, struct.error) as e:
                print(f"player: bad OSC packet: {e}", flush=True)
        t = -99.0 if show.began is None else now - show.began
        if track and not sounding and t >= -args.sound_delay - 0.012 and t < 1:
            track.play()
            sounding = True
        elif track and sounding and show.began is None:
            track.ready()
            sounding = False
        if track and sounding and now - reported > 20 and 1 < t < file.length:
            print(f"player: {t:.1f} s, music is {1000 * (track.position() - t - args.sound_delay):+.0f} ms from the show, "
                  f"slowest frame {worst * 1000:.0f} ms", flush=True)
            reported, worst = now, 0.0
        frame = int(now * FPS) if show.began is None else int(t * FPS // 1)
        if frame == last:
            continue
        last = frame
        out.sendto(sacn_packet(1, number & 255, show.dmx(t, dj.levels(frame))), (args.to, 5568))
        dj.move(dancer, -1 if show.began is None else frame)
        moment = Now(file, t) if show.look and show.began is not None else None
        for n in range(len(lasers.LASERS)):
            if show.began is None or show.laser < 0.01:
                drawn = []
            elif show.look:
                drawn = [(lasers.scan(n, points), rgb) for points, rgb in build.draw(n, moment, look_names()[show.look - 1])]
            else:
                drawn = plan.frame(frame, n)
            lines = [(points, [round(255 * min(1.0, float(v)) * show.laser) for v in rgb]) for points, rgb in drawn]
            for packet in _master.ponk(_master.PONK_FIRST + n, f"Lux laser {n + 1}", number & 255, lines):
                out.sendto(packet, (args.to, 5583))
        number += 1
        worst = max(worst, time.perf_counter() - now)
        if show.began is not None and t > file.length + 1:
            print("player: finished. Ready for another run.", flush=True)
            show.began, last = None, -1


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
