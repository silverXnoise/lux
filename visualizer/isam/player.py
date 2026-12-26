"""Plays the show live: takes cues from Lux, sends DMX and laser points to Beam.

    python player.py                     # cues on OSC port 8010, output to this PC
    python player.py --scene 3           # start in a scene, without Lux

OSC in, as Lux sends it:
    /isam/scene N        cue a scene from its start: 1 to 8, then your own videos
    /isam/projector V    picture level, 0 to 1
    /isam/laser V        laser level, 0 to 1
    /isam/look N         what the lasers draw: 0 follows the scene, 1 Fly, 2 Turn,
                         3 Contour, 4 Slice, 5 Trace, 6 Blink, 7 Web

DMX out is three projectors on universe 1, front, left and right, with two
channels each: dimmer, then video. Videos 1-8 are the front, 9-16 the left and
17-24 the right. Your own scenes, 9 and up, are videos 25 and up, front only.
"""

import argparse
import socket
import struct
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "console"))

import lasers  # noqa: E402
import motion  # noqa: E402
from lux_console import osc_messages, sacn_packet  # noqa: E402

OFF, DIP = 0.1, 0.35  # on a cue: when the next video is selected, and when its light comes up
PONK_FIRST = 901


class Show:
    def __init__(self, delay):
        self.scene, self.look, self.delay = 0, 0, delay
        self.projector = self.laser = 1.0
        self.cued = 0.0

    def handle(self, address, args, now):
        name = address.rsplit("/", 1)[-1]
        value = float(args[0]) if args and not isinstance(args[0], str) else 0.0
        if name == "scene" and 1 <= round(value) <= 255:
            # A repeat of the scene that is playing would only knock it out of step.
            if round(value) != self.scene:
                self.scene, self.cued = round(value), now
                print(f"player: scene {self.scene}", flush=True)
        elif name == "projector":
            self.projector = min(1.0, max(0.0, value))
        elif name == "laser":
            self.laser = min(1.0, max(0.0, value))
        elif name == "look" and 0 <= round(value) < len(lasers.LOOKS):
            self.look = round(value)

    def time(self, now):
        """Where the scene's video is by now."""
        return max(0.0, now - self.cued - self.delay) % motion.length(self.scene)

    def dmx(self, now):
        data = bytearray(512)
        if self.scene:
            since = now - self.cued
            up = min(1.0, max(0.0, (since - DIP) / 0.1))
            level, own = round(255 * self.projector * up), self.scene > len(motion.SCENES)
            for n in range(1 if own else 3):
                data[2 * n] = level
                if since > OFF:  # off first, so Beam opens the video afresh, at its start
                    data[2 * n + 1] = self.scene + (16 if own else 8 * n)
        return bytes(data)


def ponk(sender, name, number, paths, chunk=1400):
    data = b""
    for points, rgb in paths:
        body = np.zeros(len(points), np.dtype([("xy", "<f4", 2), ("rgb", "u1", 3)]))
        body["xy"], body["rgb"] = points, rgb
        data += struct.pack("<BBH", 1, 0, len(points)) + body.tobytes()
    chunks = [data[i:i + chunk] for i in range(0, len(data), chunk)] or [b""]
    crc = sum(data) & 0xFFFFFFFF
    for i, part in enumerate(chunks):
        yield struct.pack("<8sBI32sBBBI", b"PONK-UDP", 0, sender, name.encode(), number, len(chunks), i, crc) + part


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--osc", default="127.0.0.1:8010")
    p.add_argument("--to", default="127.0.0.1", help="the PC that runs Beam (default: this one)")
    p.add_argument("--delay", type=float, default=0.185, help="seconds from a cue to the first frame of its video in Beam")
    p.add_argument("--scene", type=int, default=0)
    p.add_argument("--fps", type=float, default=30)
    p.add_argument("--no-dmx", action="store_true", help="leave the projectors to Lux's own sACN output")
    args = p.parse_args()
    host, port = args.osc.rsplit(":", 1)
    osc = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    osc.bind((host, int(port)))
    osc.setblocking(False)
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    show = Show(args.delay)
    if args.scene:
        show.handle("/isam/scene", [args.scene], time.perf_counter())
    print(f"player: OSC on {args.osc}, sACN and Ponk to {args.to}", flush=True)
    number, due, slow, last = 0, time.perf_counter(), 0.0, time.perf_counter()
    took = [0.0] * len(lasers.LASERS)
    while True:
        while True:
            try:
                data = osc.recv(65536)
            except (BlockingIOError, ConnectionResetError):
                break
            try:
                for address, values in osc_messages(data):
                    show.handle(address, values, time.perf_counter())
            except (ValueError, struct.error) as e:
                print(f"player: bad OSC packet: {e}", flush=True)
        now = time.perf_counter()
        if not args.no_dmx:
            out.sendto(sacn_packet(1, number & 255, show.dmx(now)), (args.to, 5568))
        for n in range(len(lasers.LASERS)):
            lines, began = [], time.perf_counter()
            if show.scene and show.laser > 0.01:
                for points, rgb in lasers.paths(n, show.scene, show.time(began + took[n]), show.look):
                    lines.append((lasers.scan(n, points), [round(255 * v * show.laser) for v in rgb]))
            took[n] = time.perf_counter() - began  # aim the next frame at the moment it goes out
            for packet in ponk(PONK_FIRST + n, f"Lux laser {n + 1}", number & 255, lines):
                out.sendto(packet, (args.to, 5583))
        slow = max(slow, time.perf_counter() - now)
        if now - last > 10:
            print(f"player: slowest frame {slow * 1000:.0f} ms", flush=True)
            slow, last = 0.0, now
        number += 1
        due = max(due + 1 / args.fps, time.perf_counter() - 0.1)
        time.sleep(max(0, due - time.perf_counter()))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
