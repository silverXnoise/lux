"""Plays the track, and keeps Beam's projectors and lasers on it.

    python player.py                  # wait for Lux to start it
    python player.py --now            # start by itself
    python player.py --now --mute

Listens for OSC on port 8010:
    /alma/play        beats already gone in the one-bar count-in: 0, 1, 2 or 3
    /alma/stop        any value
    /alma/projector   0 to 1
    /alma/laser       0 to 1
    /alma/look        0 as planned in lights.py, or the number of a laser look

Sends sACN universe 1 (three projectors: dimmer, then video) and the lasers as
Ponk. The music plays through Windows' own sound output.
"""

import argparse
import ctypes
import select
import socket
import struct
import subprocess
import time

import master
import lasers
import lights
import music
from lux_console import osc_messages, sacn_packet

_master = master.load("player")


class Track:
    """The music, through Windows' MCI, as a WAV so it starts at an exact moment."""

    def __init__(self, volume):
        self.mci = ctypes.windll.winmm.mciSendStringW
        wav = music.DIST / f"alma-{volume:g}.wav"
        if not wav.exists() or wav.stat().st_mtime < music.TRACK.stat().st_mtime:
            music.DIST.mkdir(exist_ok=True)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(music.TRACK), "-ar", "48000",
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


class Show:
    def __init__(self, args):
        self.args = args
        self.began = None  # when the file's first moment is due
        self.projector = self.laser = 1.0
        self.look = 0

    def handle(self, address, values, now):
        name = address.rsplit("/", 1)[-1]
        value = float(values[0]) if values and not isinstance(values[0], str) else 0.0
        if name == "play" and self.began is None:
            # The first downbeat falls exactly one bar after Lux's first beat.
            self.began = now + music.BAR - value * music.BEAT - music.START
            print(f"player: starting, count-in beat {value:g}", flush=True)
        elif name == "stop":
            self.began = None
        elif name == "projector":
            self.projector = min(1.0, max(0.0, value))
        elif name == "laser":
            self.laser = min(1.0, max(0.0, value))
        elif name == "look" and 0 <= round(value) < len(lasers.LOOKS):
            self.look = round(value)

    def dmx(self, t):
        data = bytearray(512)
        lead = t + self.args.delay  # Beam needs a moment to open the videos
        if 0 <= lead and t < music.LENGTH - 0.2:
            for n in range(3):
                data[2 * n], data[2 * n + 1] = round(255 * self.projector) if t > 0.15 else 0, n + 1
        return bytes(data)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--osc", default="127.0.0.1:8010")
    p.add_argument("--to", default="127.0.0.1", help="the PC that runs Beam (default: this one)")
    p.add_argument("--delay", type=float, default=0.065, help="seconds from choosing a video to its first frame in Beam")
    p.add_argument("--sound-delay", type=float, default=0.0, help="seconds your speakers lag behind; raise it if the picture is early")
    p.add_argument("--volume", type=float, default=0.8, help="0 to 1")
    p.add_argument("--mute", action="store_true")
    p.add_argument("--now", action="store_true", help="start without Lux")
    args = p.parse_args()
    track = None if args.mute else Track(args.volume)
    plan = lights.Show()
    host, port = args.osc.rsplit(":", 1)
    osc = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    osc.bind((host, int(port)))
    osc.setblocking(False)
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    show = Show(args)
    if args.now:
        show.handle("/alma/play", [0], time.perf_counter())
    print(f"player: OSC on {args.osc}, sACN and Ponk to {args.to}. Ready.", flush=True)
    number, sounding, last, worst, reported = 0, False, -1, 0.0, 0.0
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
        if track and sounding and now - reported > 20 and 1 < t < music.LENGTH:
            print(f"player: {t:.1f} s, music is {1000 * (track.position() - t - args.sound_delay):+.0f} ms from the show, "
                  f"slowest frame {worst * 1000:.0f} ms", flush=True)
            reported, worst = now, 0.0
        frame = int(now * lights.FPS) if show.began is None else int(t * lights.FPS // 1)
        if frame == last:
            continue
        last = frame
        out.sendto(sacn_packet(1, number & 255, show.dmx(t)), (args.to, 5568))
        for n in range(len(lasers.LASERS)):
            if show.began is None or show.laser < 0.01:
                drawn = []
            elif show.look:
                drawn = [(lasers.scan(n, points), rgb) for points, rgb in lights.draw(n, max(0.0, t), show.look)]
            else:
                drawn = plan.frame(frame, n)
            lines = [(points, [round(255 * min(1.0, float(v)) * show.laser) for v in rgb]) for points, rgb in drawn]
            for packet in _master.ponk(_master.PONK_FIRST + n, f"Lux laser {n + 1}", number & 255, lines):
                out.sendto(packet, (args.to, 5583))
        number += 1
        worst = max(worst, time.perf_counter() - now)
        if show.began is not None and t > music.LENGTH + 1:
            print("player: finished. Ready for another run.", flush=True)
            show.began, last = None, -1


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
