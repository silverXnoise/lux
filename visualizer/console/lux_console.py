"""Stand-in lighting console for the Lux test stage.

grandMA3 turns the OSC that Lux sends (level faders and look keys) into DMX by
itself. Other visualizers only take DMX, so this does that job for them: same
OSC addresses, same looks, same patch, sent as sACN or Art-Net. Lasers can
also be sent as real point streams over Ponk.

    python lux_console.py                    # sACN multicast
    python lux_console.py --artnet 127.0.0.1 # Art-Net to one address
    python lux_console.py --ponk             # also stream the lasers' points
    python lux_console.py --look 3 --level 255 --once frame.json
"""

import argparse
import json
import math
import socket
import struct
import sys
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "grandma3"))

from luxstage import gdtf, gobos, layout  # noqa: E402

# Kept in step with grandma3/plugin/LuxStage.lua (LEVELS, COLOURS and LOOKS).
LEVELS = {
    201: range(601, 603), 202: range(501, 517), 203: range(401, 403), 204: range(403, 409),
    205: range(101, 113), 206: range(201, 209), 207: range(301, 305), 208: range(701, 702),
    209: range(801, 900),
}
COLOURS = {
    "white": (100, 100, 100), "ice": (45, 75, 100), "blue": (0, 12, 100), "cyan": (0, 90, 100),
    "green": (0, 100, 25), "magenta": (100, 0, 70), "violet": (45, 0, 100), "red": (100, 0, 0),
    "ember": (100, 28, 0), "amber": (100, 60, 8),
}
LASER_SHAPES = list(gobos.patterns())
SPOT_SHAPES = ["Open", *gdtf.SPOT_GOBOS]


def look(name, projector, led, wash, booth, edges, spots, pan, tilt, outline, shapes, air):
    return locals()


LOOKS = [
    look("Outline", "white", "ice", "blue", "ice", "ice", ("ice", "Open", 20), (50, 50), (42, 42),
         "white", ("cyan", "Cube", 25, 54), ("white", 50, 50, 50, 50)),
    look("Nebula", "white", "violet", "violet", "cyan", "magenta", ("blue", "Spiral", 70), (42, 58), (45, 45),
         "cyan", ("magenta", "Lissajous", 45, 56), ("blue", 35, 65, 45, 55)),
    look("Ember", "amber", "ember", "ember", "amber", "amber", ("ember", "Grid", 60), (40, 60), (40, 40),
         "ember", ("amber", "Grid", 60, 50), ("ember", 50, 50, 35, 65)),
    look("Vector", "ice", "green", "cyan", "green", "green", ("cyan", "Triangle", 25), (35, 65), (55, 55),
         "green", ("cyan", "Triangle", 40, 62), ("green", 20, 80, 50, 50)),
    look("Machine", "white", "white", "white", "white", "white", ("white", "Beams", 30), (50, 50), (35, 65),
         "white", ("white", "Square", 30, 50), ("white", 50, 50, 60, 60)),
    look("Redline", "red", "red", "red", "red", "red", ("red", "Open", 5), (30, 70), (60, 60),
         "red", ("red", "Wave", 60, 50), ("red", 0, 100, 50, 50)),
]
RGB = ("ColorAdd_R", "ColorAdd_G", "ColorAdd_B")
EDGE_STREAM = 800  # Ponk only: the cube edges, traced by one more laser
OUTLINE_ZOOM = (gobos.LASER_ZOOM - 1) / (60 - 1) * 100


class Head:
    """One patched fixture: its attribute values in percent, turned into DMX."""

    def __init__(self, fixture, fixture_type):
        self.fixture = fixture
        channels, cells = next((m[2], m[3]) for m in fixture_type.modes if m[0] == fixture.mode)
        self.level = 0.0
        self.values = {}
        self.slots = []  # (attribute, first DMX index, bytes)
        start, offset = fixture.address - 1, 0
        for ch in (c for c in channels if not c.per_cell and not c.virtual):
            self.slots.append((ch.attribute, start + offset, ch.size))
            offset += ch.size
        for _ in range(max(1, cells)):
            for ch in (c for c in channels if c.per_cell and not c.virtual):
                self.slots.append((ch.attribute, start + offset, ch.size))
                offset += ch.size
        for ch in channels:
            # 16-bit defaults name the coarse byte, so 128 is the middle.
            self.values[ch.attribute] = 50.0 if ch.size == 2 or ch.default == 128 else ch.default / 255 * 100
        self.dims_colour = not any(a == "Dimmer" for a, _, _ in self.slots)

    def write(self, frame):
        for attribute, at, size in self.slots:
            value = self.level * 100 if attribute == "Dimmer" else self.values[attribute]
            if self.dims_colour and attribute in RGB:
                value *= self.level
            top = 256 ** size - 1
            raw = max(0, min(top, round(value / 100 * top)))
            frame[at:at + size] = raw.to_bytes(size, "big")


def shape_percent(names, wanted):
    step = 256 // len(names)
    return (names.index(wanted) * step + step / 2) / 255 * 100


class Console:
    def __init__(self):
        types, fixtures = gdtf.all_types(), layout.fixtures()
        layout.patch(fixtures, {(k, m[0]): t.footprint(m[0]) for k, t in types.items() for m in t.modes})
        self.heads = {f.fid: Head(f, types[f.type]) for f in fixtures}
        self.universes = max(f.address - 1 for f in fixtures) // 512 + 1
        self.name = "none"

    def group(self, first, last):
        return [h for fid, h in sorted(self.heads.items()) if first <= fid <= last]

    def spread(self, heads, attribute, start, end=None):
        end = start if end is None else end
        for i, h in enumerate(heads):
            h.values[attribute] = start + (end - start) * i / max(1, len(heads) - 1)

    def colour(self, heads, name):
        for attribute, value in zip(RGB, COLOURS[name]):
            self.spread(heads, attribute, value)

    def fader(self, number, value):
        for fid in LEVELS.get(number, ()):
            if fid in self.heads:
                self.heads[fid].level = max(0.0, min(1.0, value / 255))

    def key(self, number):
        if not 0 <= number - 301 < len(LOOKS):
            return
        k = LOOKS[number - 301]
        self.name = k["name"]
        for first, last, part in ((601, 602, "projector"), (501, 516, "led"), (201, 208, "wash"),
                                  (701, 701, "booth"), (801, 899, "edges")):
            self.colour(self.group(first, last), k[part])
        spots = self.group(101, 112)
        self.colour(spots, k["spots"][0])
        self.spread(spots, "Gobo1", shape_percent(SPOT_SHAPES, k["spots"][1]))
        self.spread(spots, "Zoom", k["spots"][2])
        self.spread(spots, "Pan", *k["pan"])
        self.spread(spots, "Tilt", *k["tilt"])
        self.laser(401, k["outline"], "Set Outline", OUTLINE_ZOOM, 50)
        self.laser(402, *k["shapes"])
        air = self.group(403, 408)
        self.colour(air, k["air"][0])
        self.spread(air, "Pan", k["air"][1], k["air"][2])
        self.spread(air, "Tilt", k["air"][3], k["air"][4])

    def laser(self, fid, colour, shape, zoom, spin):
        head = self.heads[fid]
        self.colour([head], colour)
        head.values.update(Gobo1=shape_percent(LASER_SHAPES, shape), Zoom=zoom, Gobo1PosRotate=spin)
        head.shape = shape

    def handle(self, address, args):
        """OSC as grandMA3 takes it: /Page1/Fader201 0-255, /Page1/Key301 1 then 0."""
        name = address.rsplit("/", 1)[-1]
        value = float(args[0]) if args and not isinstance(args[0], str) else 0.0
        if name.startswith("Fader") and name[5:].isdigit():
            self.fader(int(name[5:]), value)
        elif name.startswith("Key") and name[3:].isdigit() and value > 0:
            self.key(int(name[3:]))

    def frames(self):
        data = bytearray(512 * self.universes)
        for head in self.heads.values():
            head.write(data)
        return [bytes(data[i:i + 512]) for i in range(0, len(data), 512)]

    # --- Lasers as points -------------------------------------------------
    def laser_paths(self, fid, now, field=60.0):
        """What a laser draws now, as (points in -1..1, rgb 0-255) per path.

        The field is the projector's full scan angle in degrees, and shapes
        take the size that their Zoom gives them inside it.
        """
        if fid == EDGE_STREAM:
            return self.edge_paths(field)
        head = self.heads[fid]
        rgb = [round(head.values[a] / 100 * head.level * 255) for a in RGB]
        if not any(rgb):
            return []
        if fid in (401, 402):
            zoom = 1 + head.values["Zoom"] / 100 * 59
            size = math.tan(math.radians(zoom / 2)) / math.tan(math.radians(field / 2))
            turn = math.radians((head.values["Gobo1PosRotate"] - 50) / 50 * 180 * now)
            c, s = math.cos(turn), math.sin(turn)
            art = gobos.patterns()[getattr(head, "shape", "Set Outline")]
            return [([((x * c - y * s) * size, (x * s + y * c) * size) for x, y in p], rgb) for p in art]
        # Fans: eight still beams, tilted as a row. Roll turns the row.
        half = math.tan(math.radians(field / 2))
        roll = math.radians((head.values["Pan"] - 50) / 50 * 90)
        lift = math.tan(math.radians((head.values["Tilt"] - 50) / 50 * 45)) / half
        out = []
        for n in range(gdtf.RAYS):
            x = math.tan(math.radians(gdtf.FAN * (n / (gdtf.RAYS - 1) - 0.5))) / half
            px, py = x * math.cos(roll), x * math.sin(roll) + lift
            out.append(([(px, py)] * 12, rgb))
        return out


    def edge_paths(self, field):
        """The cube edges as one laser would trace them, each in its own colour."""
        size = math.tan(math.radians(gobos.LASER_ZOOM / 2)) / math.tan(math.radians(field / 2))
        blocks = layout.blocks()
        order = sorted(range(len(blocks)), key=lambda i: (blocks[i].lo[0] + blocks[i].hi[0], blocks[i].lo[2]))
        fids = {block: 801 + n for n, block in enumerate(order)}
        out = []
        for i, path in enumerate(gobos.patterns()["Set Outline"]):
            head = self.heads[fids[i]]
            rgb = [round(head.values[a] / 100 * head.level * 255) for a in RGB]
            if any(rgb):
                out.append(([(x * size, y * size) for x, y in path], rgb))
        return out


# --- Wire formats -----------------------------------------------------------
def osc_messages(data):
    """(address, args) for each message in an OSC packet, bundles included."""
    def text(at):
        end = data.index(b"\0", at)
        return data[at:end].decode("utf-8", "replace"), (end + 4) & ~3

    if data[:8] == b"#bundle\0":
        at = 16
        while at + 4 <= len(data):
            size = struct.unpack_from(">i", data, at)[0]
            if size <= 0:
                return
            yield from osc_messages(data[at + 4:at + 4 + size])
            at += 4 + size
        return
    address, at = text(0)
    if at >= len(data):
        yield address, []
        return
    tags, at = text(at)
    args = []
    for tag in tags[1:]:
        if tag in "ifhd":
            args.append(struct.unpack_from({"i": ">i", "f": ">f", "h": ">q", "d": ">d"}[tag], data, at)[0])
            at += 4 if tag in "if" else 8
        elif tag == "s":
            value, at = text(at)
            args.append(value)
        elif tag in "TF":
            args.append(1 if tag == "T" else 0)
        else:
            break
    yield address, args


def osc_packet(address, *values):
    """One OSC message. Whole numbers go as ints, words as strings, and the rest as floats."""
    def text(s):
        raw = s.encode() + b"\0"
        return raw + b"\0" * (-len(raw) % 4)

    tags, data = ",", b""
    for v in values:
        if isinstance(v, str):
            tags, data = tags + "s", data + text(v)
        elif isinstance(v, int):
            tags, data = tags + "i", data + struct.pack(">i", v)
        else:
            tags, data = tags + "f", data + struct.pack(">f", v)
    return text(address) + text(tags) + data


CID = uuid.uuid5(uuid.NAMESPACE_DNS, "lux-console").bytes


def sacn_packet(universe, sequence, dmx, priority=100):
    dmp = struct.pack(">HBBHHH", 0x7000 | (10 + 1 + len(dmx)), 0x02, 0xA1, 0, 1, len(dmx) + 1) + b"\0" + dmx
    frame = struct.pack(">HI64sBHBBH", 0x7000 | (77 + len(dmp)), 2, b"Lux console", priority, 0, sequence, 0, universe)
    root = struct.pack(">HH12sHI16s", 0x10, 0, b"ASC-E1.17\0\0\0", 0x7000 | (22 + len(frame + dmp)), 4, CID)
    return root + frame + dmp


def artnet_packet(universe, sequence, dmx):
    return struct.pack("<8sH", b"Art-Net\0", 0x5000) + struct.pack(">HBB", 14, sequence, 0) \
        + struct.pack("<H", universe) + struct.pack(">H", len(dmx)) + dmx


def ponk_packets(sender, name, number, paths, field=60.0, chunk=1400):
    data = b""
    half = math.radians(field / 2)
    flat = math.tan(half)
    for points, rgb in paths:
        # Ponk is drawn point to point, so long lines need points along them.
        dense = [points[0]]
        for a, b in zip(points, points[1:]):
            steps = max(1, int(math.dist(a, b) / 0.01))
            dense += [(a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps) for i in range(1, steps + 1)]
        # A galvo turns by an angle, so a flat position becomes its scan angle.
        dense = [(math.atan(x * flat) / half, math.atan(y * flat) / half) for x, y in dense]
        data += struct.pack("<BBH", 1, 0, len(dense))
        data += b"".join(struct.pack("<ff3B", x, y, *rgb) for x, y in dense)
    chunks = [data[i:i + chunk] for i in range(0, len(data), chunk)] or [b""]
    crc = sum(data) & 0xFFFFFFFF
    for i, part in enumerate(chunks):
        yield struct.pack("<8sBI32sBBBI", b"PONK-UDP", 0, sender, name.encode(), number, len(chunks), i, crc) + part


def main():
    parser = argparse.ArgumentParser(description="Stand-in console: grandMA3-style OSC in, DMX out")
    parser.add_argument("--osc", default="127.0.0.1:8000", help="address to listen on (default %(default)s)")
    parser.add_argument("--sacn", nargs="?", const="multicast", help="send sACN: multicast, or one address")
    parser.add_argument("--artnet", metavar="ADDRESS", help="send Art-Net to this address")
    parser.add_argument("--artnet-first", type=int, default=0, help="Art-Net number of universe 1 (default 0)")
    parser.add_argument("--ponk", nargs="?", const="239.255.10.24", help="stream the lasers' points over Ponk")
    parser.add_argument("--fps", type=float, default=40)
    parser.add_argument("--look", type=int, help="start with this look, 1 to 6")
    parser.add_argument("--level", type=float, help="start with every fader but the strobes here, 0 to 255")
    parser.add_argument("--once", metavar="FILE", help="write one frame of every universe as JSON and stop")
    args = parser.parse_args()

    console = Console()
    if args.look:
        console.key(300 + args.look)
    if args.level is not None:
        for number in LEVELS:
            console.fader(number, 0 if number == 207 else args.level)
    if args.once:
        Path(args.once).write_text(json.dumps([list(f) for f in console.frames()]))
        return
    if not args.artnet and not args.sacn:
        args.sacn = "multicast"

    host, port = args.osc.rsplit(":", 1)
    osc = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    osc.bind((host, int(port)))
    osc.setblocking(False)
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    out.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
    out.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
    print(f"console: OSC on {args.osc}, {console.universes} universes, "
          f"sACN {args.sacn or 'off'}, Art-Net {args.artnet or 'off'}, Ponk {args.ponk or 'off'}", flush=True)

    number, seen, last_name, start = 0, 0, None, time.perf_counter()
    due = start
    while True:
        while True:
            try:
                data = osc.recv(65536)
            except (BlockingIOError, ConnectionResetError):
                break
            try:
                for address, values in osc_messages(data):
                    console.handle(address, values)
                    seen += 1
            except (ValueError, struct.error) as e:
                print(f"console: bad OSC packet: {e}", flush=True)
        if console.name != last_name:
            last_name = console.name
            print(f"console: look {last_name} ({seen} OSC messages so far)", flush=True)
        for i, dmx in enumerate(console.frames()):
            if args.sacn:
                u = i + 1
                target = f"239.255.{u >> 8}.{u & 255}" if args.sacn == "multicast" else args.sacn
                out.sendto(sacn_packet(u, number & 255, dmx), (target, 5568))
            if args.artnet:
                out.sendto(artnet_packet(i + args.artnet_first, number % 255 + 1, dmx), (args.artnet, 6454))
        if args.ponk:
            for fid in (*range(401, 409), EDGE_STREAM):
                paths = console.laser_paths(fid, time.perf_counter() - start)
                for packet in ponk_packets(fid, f"Lux {fid}", number & 255, paths):
                    out.sendto(packet, (args.ponk, 5583))
        number += 1
        due = max(due + 1 / args.fps, time.perf_counter() - 0.1)
        time.sleep(max(0, due - time.perf_counter()))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
