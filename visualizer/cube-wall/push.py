"""Plays the shows in Beam from an Ableton Push 2, or from its emulator in a window beside Beam.

    python push.py shows/drive.toml            # opens Beam, the show and the Push window
    python push.py shows/drive.toml --mute     # without the music
    python push.py                             # pick a show on the Push

It starts what isn't running yet: the emulator (tools/push2-sim), Beam with the show,
and play.py. Close the Push window to end. The README says what every control does.
"""

import argparse
import colorsys
import json
import queue
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import beam_stage
import library
from lux_console import osc_messages, osc_packet
from play import LEVELS

REPO = library.HERE.parents[1]
beam = beam_stage._plugin()

# --- The Push -----------------------------------------------------------------------
# What its controls are called, by MIDI number. From Ableton's Push 2 manual.
PLAY, STOP, REPEAT, QUANTIZE, MUTE, MASTER = 85, 29, 56, 116, 60, 28
LEFT, RIGHT, UP, DOWN, PAGE_LEFT, PAGE_RIGHT = 44, 45, 46, 47, 62, 63
NOTE, SESSION, BROWSE, SHIFT, DELETE = 50, 51, 111, 49, 118
ABOVE, BELOW = range(102, 110), range(20, 28)
TEMPO, ENCODERS, MASTER_ENCODER, STRIP = 14, range(71, 79), 79, 12
STEPS = 128  # encoder steps from 0 to full: a bit more than half a turn
SYSEX = b"\xf0\x00\x21\x1d\x01\x01"
STILL, PULSE, BLINK = 0, 9, 14  # a light's MIDI channel: still, or moving on every beat
SHAPING = np.frombuffer(b"\xe7\xf3\xe7\xff" * 512, np.uint8)
HEADER = b"\xff\xcc\xaa\x88" + bytes(12)
LIVE, FRAME, CAPTIONS = 1, 3, 4  # packets on the emulator's link


def pad(row, column):
    """The note of a pad, counting rows from the top."""
    return 36 + 8 * (7 - row) + column


def frame(image):
    """A 960 x 160 picture as the Push's display takes it over USB."""
    c = np.asarray(image.convert("RGB")).astype(np.uint16)
    lines = np.zeros((160, 1024), "<u2")
    lines[:, :960] = c[..., 0] >> 3 | c[..., 1] >> 2 << 5 | c[..., 2] >> 3 << 11
    return HEADER + (lines.view(np.uint8) ^ SHAPING).tobytes()


class Push:
    """A Push at the other end of the emulator's link. It only sends what changes."""

    def __init__(self, address):
        self.socket = socket.create_connection(address, 5)
        self.socket.settimeout(None)  # the 5 s are for connecting: a Push may be quiet for hours
        self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.lights, self.colours, self.captions = {}, {(0, 0, 0): 0}, None
        self.heard = queue.Queue()  # MIDI messages, then None when the Push is gone
        threading.Thread(target=self._listen, daemon=True).start()
        self.midi(SYSEX + b"\x0a\x00\xf7")  # the Live port
        self.midi(SYSEX + b"\x17\x03\xf7")  # the touch strip's lights are ours

    def _listen(self):
        file = self.socket.makefile("rb")
        try:
            while len(head := file.read(5)) == 5:
                kind, size = struct.unpack(">BI", head)
                body = file.read(size)
                if kind == LIVE:
                    self.heard.put(body)
        except OSError:
            pass
        self.heard.put(None)

    def packet(self, kind, body):
        self.socket.sendall(struct.pack(">BI", kind, len(body)) + body)

    def midi(self, message):
        self.packet(LIVE, bytes(message))

    def colour(self, rgb):
        """The palette number of a colour. New colours are taught to the Push."""
        rgb = tuple(max(0, min(255, int(v))) for v in rgb)
        if rgb not in self.colours:
            if len(self.colours) > 120:  # full: the nearest one will do
                return self.colours[min(self.colours, key=lambda c: sum((a - b) ** 2 for a, b in zip(c, rgb)))]
            n = self.colours[rgb] = len(self.colours)
            self.midi(SYSEX + bytes([3, n]) + bytes(x for v in (*rgb, 0) for x in (v & 127, v >> 7)) + b"\xf7")
            self.midi(SYSEX + b"\x05\xf7")
        return self.colours[rgb]

    def _light(self, status, n, a, b, way):
        if self.lights.get((status, n)) != (a, b, way):
            self.lights[status, n] = a, b, way
            self.midi([status, n, a])
            if way:
                self.midi([status | way, n, b])

    def pad(self, note, rgb, to=None, way=STILL):
        self._light(0x90, note, self.colour(rgb), self.colour(to or rgb), way)

    def button(self, cc, rgb, to=None, way=STILL):
        self._light(0xB0, cc, self.colour(rgb), self.colour(to or rgb), way)

    def white(self, cc, level):
        """A button with a white light: 0 off, 1 dim, 2 full."""
        self._light(0xB0, cc, (0, 16, 127)[level], 0, STILL)

    def strip(self, at, mark=None):
        """The touch strip as a bar up to `at`, 0 to 1, with a bright point at `mark`."""
        v = [5 if at is not None and i <= at * 30 else 1 for i in range(31)]
        if mark is not None:
            v[round(mark * 30)] = 7
        if self.lights.get("strip") != v:
            self.lights["strip"] = v
            self.midi(SYSEX + bytes([0x19, *(a | b << 3 for a, b in zip(v[::2], [*v[1::2], 0]))]) + b"\xf7")

    def words(self, captions):
        """What the emulator writes on its pads. A real Push has nowhere to show it."""
        if captions != self.captions:
            self.captions = captions
            self.packet(CAPTIONS, json.dumps(captions).encode())

    def dark(self):
        for status, n in [k for k in self.lights if k != "strip"]:
            self.midi([status, n, 0])
        self.strip(None)
        self.words({})
        self.packet(FRAME, frame(Image.new("RGB", (960, 160))))


# --- What there is to play -----------------------------------------------------------
_tones = {}


def tone(effect):
    """A colour for an effect's pads: the strongest one in its preview picture."""
    if effect not in _tones:
        path = library.HERE / "effects" / effect / "preview.jpg"
        hue, strength = hash(effect) % 100 / 100, 0.0
        if path.exists():
            c = np.asarray(Image.open(path).convert("HSV").resize((48, 27))).reshape(-1, 3) / 255
            weight = c[:, 1] * c[:, 2] ** 2
            angle = np.angle((weight * np.exp(2j * np.pi * c[:, 0])).sum())
            hue, strength = angle / (2 * np.pi) % 1, float(weight.sum() / (c[:, 2] ** 2).sum())
        r, g, b = colorsys.hsv_to_rgb(hue, min(1.0, 0.25 + 1.3 * strength), 1)
        _tones[effect] = (round(255 * r), round(255 * g), round(255 * b))
    return _tones[effect]


def dim(rgb, k):
    return tuple(int(v * k) for v in rgb)


class Item:
    """A show file, and whether it can be played."""

    def __init__(self, path):
        self.path = Path(path).resolve()
        self.beam = library.HERE / "dist" / self.path.stem / f"{self.path.stem}.beam"
        self.name, self.show, self.trouble = self.path.stem.replace("-", " ").capitalize(), None, None

    @property
    def built(self):
        return self.beam.exists()

    def load(self):
        if self.show is None:
            try:
                self.show = library.Show(self.path)
                self.name = self.show.name
            except SystemExit as e:  # that's how the library reports a bad show file
                self.trouble = str(e)
            except (OSError, ValueError) as e:
                self.trouble = f"{self.path.name}: {e}"
        return self.show


# --- The surface ------------------------------------------------------------------------
TABS = ("Clips", "Lasers", "Shows")
CAMERAS = ("front", "audience", "close", "dj")
NAMES = ("Front", "Left", "Right", "DJ light", "Laser 1", "Laser 2", "Laser 3", "Laser 4")
HOLDS = (("blackout", "Blackout", (255, 40, 30)), ("reveal", "Show the DJ", (255, 170, 60)),
         ("projector", "No video", (90, 120, 255)), ("laser", "No lasers", (60, 255, 140)))
WHITE, GREEN, RED, AMBER = (255, 255, 255), (30, 255, 80), (255, 40, 30), (255, 160, 40)


class Surface:
    """What the Push does and shows. Knows nothing of sockets: `osc` sends to the player."""

    def __init__(self, push, items, osc, choose, camera):
        self.push, self.items, self.osc, self.choose, self.camera = push, items, osc, choose, camera
        self.item = None  # the show that is open
        self.now = {"state": "none", "t": 0.0, "clip": 0, "next": 0, "loop": False, "look": 0, "blackout": False, "reveal": False,
                    "master": 1.0, "levels": dict.fromkeys(LEVELS, 1.0), "trouble": None}
        self.levels, self.master, self.muted = dict.fromkeys(LEVELS, 1.0), 1.0, set()
        self.tab, self.page, self.view = 0, 0, None
        self.on_bar, self.shift, self.held, self.touched, self.scrub = True, False, set(), None, None
        self.busy = self.note = None  # what is being opened, and a message with its end time
        self.looks = library.look_names()

    @property
    def clips(self):
        return self.item.show.clips if self.item and self.item.show else []

    @property
    def running(self):
        return self.now["state"] in ("playing", "paused")

    def say(self, text, seconds=5):
        self.note = str(text), time.monotonic() + seconds

    # --- To the player ---
    def set_level(self, name):
        self.osc(f"/cubes/{name}", 0.0 if name in self.muted else float(self.levels[name]))

    def catch_up(self):
        """Tell a player that has just started how everything is set here."""
        for name in LEVELS:
            self.set_level(name)
        self.osc("/cubes/master", float(self.master))

    def jump(self, clip):
        if 1 <= clip <= len(self.clips):
            self.osc("/cubes/clip", clip, int(self.on_bar and not self.shift and self.now["state"] == "playing"))

    # --- From the Push ---
    def hear(self, m):
        kind, n = m[0] & 0xF0, m[1] if len(m) > 1 else 0
        if kind == 0x90 and 36 <= n < 100:
            self.pad(n, True)
        elif kind == 0x80 and 36 <= n < 100:
            self.pad(n, False)
        elif kind == 0x90 and n < 9:
            self.touched = n if m[2] else None if self.touched == n else self.touched
        elif kind == 0x90 and n == STRIP and not m[2] and self.scrub is not None:
            self.osc("/cubes/seek", self.scrub, 0)
            self.scrub = None
        elif kind == 0xE0 and self.clips:
            show = self.item.show
            at = show.start + (m[2] / 127) * (show.length - show.start)
            c = show.clip(at)
            self.scrub = c.start + int((at - c.start) / show.BAR) * show.BAR
        elif kind == 0xB0 and (n in ENCODERS or n in (TEMPO, MASTER_ENCODER)):
            self.turn(n, m[2] - 128 if m[2] > 63 else m[2])
        elif kind == 0xB0:
            self.button(n, m[2] > 0)

    def turn(self, n, steps):
        if n == TEMPO:
            if self.running and self.clips:
                show = self.item.show
                t = min(max(show.start, self.now["t"] + steps * show.BAR), show.length - show.BEAT)
                self.osc("/cubes/seek", float(t), 0)
        elif n == MASTER_ENCODER:
            self.master = min(1.0, max(0.0, self.master + steps / STEPS))
            self.osc("/cubes/master", float(self.master))
        else:
            name = LEVELS[n - ENCODERS[0]]
            self.levels[name] = min(1.0, max(0.0, self.levels[name] + steps / STEPS))
            self.set_level(name)

    def button(self, n, down):
        if n == SHIFT:
            self.shift = down
        elif n == MUTE:
            self.osc("/cubes/blackout", int(down))
        elif not down:
            return
        elif n == PLAY:
            state = self.now["state"]
            if state == "none":
                self.say("Pick a show first")
                self.tab = 2
            elif self.shift and self.running:
                self.osc("/cubes/pause", 0)
                self.osc("/cubes/seek", 0.0, 0)
            elif state == "stopped":
                self.osc("/cubes/play", 3)  # the last beat of the count-in
            else:
                self.osc("/cubes/pause", int(state == "playing"))
        elif n == STOP:
            self.osc("/cubes/stop", 1)
        elif n == REPEAT:
            self.osc("/cubes/loop", int(not self.now["loop"]))
        elif n == QUANTIZE:
            self.on_bar = not self.on_bar
            self.say("Jumps wait for the next bar" if self.on_bar else "Jumps happen at once", 2)
        elif n == DELETE:
            self.osc("/cubes/look", 0)
        elif n == MASTER:
            self.levels, self.master, self.muted = dict.fromkeys(LEVELS, 1.0), 1.0, set()
            self.catch_up()
            self.say("Everything back to full", 2)
        elif n in (LEFT, RIGHT):
            clip = self.now["next"] or self.now["clip"]
            self.jump(max(1, clip - 1) if n == LEFT else clip + 1)
        elif n in (UP, DOWN, PAGE_LEFT, PAGE_RIGHT):
            self.page = min(max(0, self.page + (1 if n in (DOWN, PAGE_RIGHT) else -1)), max(0, len(self.clips) - 1) // 64)
        elif n in (SESSION, NOTE, BROWSE):
            self.tab = (SESSION, NOTE, BROWSE).index(n)
        elif n in ABOVE and n - ABOVE[0] < len(TABS):
            self.tab = n - ABOVE[0]
        elif n in ABOVE and n >= ABOVE[4]:
            self.view = CAMERAS[n - ABOVE[4]]
            self.camera(self.view)
        elif n in BELOW:
            name = LEVELS[n - BELOW[0]]
            self.muted ^= {name}
            self.set_level(name)

    def pad(self, note, down):
        row, column = 7 - (note - 36) // 8, (note - 36) % 8
        i = row * 8 + column
        if self.tab == 1 and row == 7 or note in self.held:
            if down and column < len(HOLDS):
                self.held.add(note)
                self.hold(HOLDS[column][0], True)
            elif not down and note in self.held:
                self.held.discard(note)
                self.hold(HOLDS[column][0], False)
        elif not down:
            return
        elif self.tab == 0:
            self.jump(self.page * 64 + i + 1)
        elif self.tab == 1 and i <= len(self.looks):
            self.osc("/cubes/look", 0 if i == self.now["look"] else i)
        elif self.tab == 2 and i < len(self.items):
            item = self.items[i]
            if not item.built:
                self.say(f"{item.name} isn't built yet. In cube-wall, run: python build.py {item.path.name}", 8)
            elif self.busy:
                self.say(f"Still opening {self.busy}", 3)
            else:
                self.choose(item)

    def hold(self, name, down):
        self.osc(f"/cubes/{name}", int(down) if name in ("blackout", "reveal") else float(not down))

    # --- To the Push ---
    def lights(self):
        p, now = self.push, self.now
        state, words = now["state"], {}
        for n in ABOVE:
            i = n - ABOVE[0]
            p.button(n, WHITE if i == self.tab or i >= 4 and CAMERAS[i - 4] == self.view else dim(WHITE, 0.12) if i != 3 else (0, 0, 0))
        for n, name in zip(BELOW, LEVELS):
            p.button(n, dim(RED, 0.5) if name in self.muted else (30, 110, 255) if n < BELOW[3] else AMBER if n == BELOW[3] else GREEN)
        p.button(PLAY, *((dim(GREEN, 0.4), GREEN, PULSE) if state == "playing" else (GREEN, dim(GREEN, 0.1), BLINK) if state == "paused" else (dim(GREEN, 0.25),)))
        p.button(STOP, dim(RED, 0.8 if self.running else 0.15))
        p.button(MUTE, RED if now["blackout"] else dim(AMBER, 0.3))
        pages = max(0, len(self.clips) - 1) // 64
        for cc, level in ((REPEAT, 1 + now["loop"]), (QUANTIZE, 1 + self.on_bar), (MASTER, 1), (SHIFT, 1 + self.shift), (DELETE, 2 if now["look"] else 1),
                          (LEFT, int(self.running)), (RIGHT, int(self.running)), (SESSION, 1 + (self.tab == 0)), (NOTE, 1 + (self.tab == 1)), (BROWSE, 1 + (self.tab == 2)),
                          *((n, int(self.page > 0)) for n in (UP, PAGE_LEFT)), *((n, int(self.page < pages)) for n in (DOWN, PAGE_RIGHT))):
            p.white(cc, level)
        for row in range(8):
            for column in range(8):
                note, i = pad(row, column), row * 8 + column
                light, word = self.pad_look(row, column, i)
                p.pad(note, *light)
                if word:
                    words[note] = word
        show = self.item.show if self.clips else None
        part = (lambda t: min(1.0, max(0.0, (t - show.start) / (show.length - show.start)))) if show else None
        p.strip(part(now["t"]) if show and self.running else None, part(self.scrub) if show and self.scrub is not None else None)
        p.words({"note": words, "cc": self.help(), "encoder": {TEMPO: "a bar back or on", MASTER_ENCODER: "every level", **{n: f"{name} level" for n, name in zip(ENCODERS, NAMES)}},
                 "strip": {0: "go to any place in the show"}})

    def pad_look(self, row, column, i):
        """((colour, second colour, movement), caption) of a pad."""
        now, off = self.now, ((0, 0, 0),)
        if self.tab == 0:
            n = self.page * 64 + i + 1
            if n > len(self.clips):
                return off, None
            clip = self.clips[n - 1]
            c = tone(clip.name)
            light = (c, WHITE, PULSE) if n == now["clip"] else (dim(c, 0.2), WHITE, BLINK) if n == now["next"] else (dim(c, 0.3),)
            return light, f"{n}\n{clip.name}"
        if self.tab == 1:
            if row == 7 and column < len(HOLDS):
                _, word, c = HOLDS[column]
                return (WHITE if pad(row, column) in self.held else dim(c, 0.5),), word
            if i > len(self.looks) or row == 7:
                return off, None
            c = WHITE if i == 0 else tuple(int(255 * v) for v in colorsys.hsv_to_rgb(0.33 + 0.5 * i / len(self.looks), 0.85, 1))
            return ((dim(c, 0.5), WHITE, PULSE) if i == now["look"] else (dim(c, 0.25),)), "As the show says" if i == 0 else self.looks[i - 1]
        if i >= len(self.items):
            return off, None
        item = self.items[i]
        if not item.built:
            return (dim(WHITE, 0.06),), f"{item.name}\nnot built"
        return ((AMBER, dim(AMBER, 0.1), BLINK) if self.busy == item.name else (dim(GREEN, 0.4), GREEN, PULSE) if item is self.item else (dim((90, 160, 255), 0.6),)), item.name

    def help(self):
        out = {PLAY: "play and pause. With Shift, from the top", STOP: "stop the show", REPEAT: "stay in this clip", QUANTIZE: "jump on the next bar, or at once",
               MUTE: "hold for a blackout", MASTER: "every level back to full", DELETE: "lasers as the show says", LEFT: "the clip before", RIGHT: "the next clip",
               SHIFT: "hold it and a jump happens at once", SESSION: "clips", NOTE: "lasers", BROWSE: "shows"}
        out |= {n: "clips before these" for n in (UP, PAGE_LEFT)} | {n: "more clips" for n in (DOWN, PAGE_RIGHT)}
        out |= dict(zip(ABOVE, TABS)) | {ABOVE[4 + i]: f"Beam's {'DJ' if c == 'dj' else c} camera" for i, c in enumerate(CAMERAS)}
        return out | {n: f"{name} on or off" for n, name in zip(BELOW, NAMES)}

    # --- The display ---
    def picture(self):
        image = Image.new("RGB", (960, 160))
        d = ImageDraw.Draw(image)
        now, clips = self.now, self.clips
        grey, line = (150, 156, 162), (54, 58, 62)
        for i, word in enumerate([*TABS, "", "Front view", "Audience", "Close", "DJ view"]):
            on = i == self.tab or i >= 4 and CAMERAS[i - 4] == self.view
            if on:
                d.rectangle((i * 120, 0, i * 120 + 113, 19), fill=(225, 228, 231))
            d.text((i * 120 + 57, 9), word, (0, 0, 0) if on else grey, font(13), "mm")
        note = self.note[0] if self.note and time.monotonic() < self.note[1] else now["trouble"] and f"Beam: {now['trouble']}"
        if note and not self.busy:
            fitted(d, (0, 27), note, 940, 17, AMBER)
        elif self.busy:
            fitted(d, (0, 27), f"Opening {self.busy} in Beam. This can take a minute.", 940, 17, AMBER)
        if clips:
            self.clip_lines(d, now, clips, bool(note or self.busy), grey, line)
        elif not (note or self.busy):
            d.text((0, 34), "Pick a show" if self.tab == 2 else "No show is open", WHITE, font(24))
            d.text((0, 66), "Shows that are lit can be played. Press Browse to see them." if self.tab != 2 else "Press a lit pad to open it in Beam.", grey, font(14))
        for i, (key, name) in enumerate(zip(LEVELS, NAMES)):
            x, muted, level = i * 120, key in self.muted, self.levels[key]
            c = (95, 100, 105) if muted else (90, 150, 255) if i < 3 else AMBER if i == 3 else (70, 230, 120)
            d.text((x, 119), name, WHITE if self.touched == i else grey, font(13))
            d.text((x + 113, 119), "Off" if muted else f"{level * 100:.0f}%", WHITE if self.touched == i else grey, font(13), "ra")
            d.rectangle((x, 140, x + 113, 151), fill=line)
            if level > 0:
                d.rectangle((x, 140, x + 113 * level, 151), fill=c)
        if self.master < 0.995 or self.touched == 8:
            d.text((953, 98), f"Master {self.master * 100:.0f}%", WHITE, font(13), "ra")
        return image

    def clip_lines(self, d, now, clips, covered, grey, line):
        show, t = self.item.show, now["t"]
        n = now["clip"]
        clock = lambda s: f"{int(max(0, s)) // 60}:{int(max(0, s)) % 60:02d}"  # noqa: E731
        if not covered:
            state = {"playing": "", "paused": "Paused", "stopped": "Stopped", "none": "Starting"}[now["state"]]
            fitted(d, (0, 24), show.name, 230, 22, WHITE)
            d.text((0, 53), f"{clock(t)} / {clock(show.length)}" + (f"   {state}" if state else ""), grey, font(14))
            if n:
                clip = clips[n - 1]
                bar = min(clip.bars, max(0.0, (t - clip.start) / show.BAR))
                fitted(d, (240, 24), clip.name.capitalize(), 230, 22, tone(clip.name))
                d.text((240, 53), f"Bar {int(bar) + 1} of {clip.bars:g}" + ("   Looping" if now["loop"] else ""), grey, font(14))
                after = now["next"] or (n if now["loop"] else n + 1)
                if after <= len(clips):
                    fitted(d, (480, 24), clips[after - 1].name.capitalize(), 230, 22, dim(tone(clips[after - 1].name), 0.75))
                    left = clip.start + clip.bars * show.BAR - t
                    d.text((480, 53), "Jumping" if now["next"] else f"Next, in {left:.0f} s", grey, font(14))
            fitted(d, (720, 24), self.looks[now["look"] - 1].capitalize() if now["look"] else "Show's lasers", 230, 22, WHITE if now["look"] else grey)
            d.text((720, 53), "Blackout" if now["blackout"] else "Laser look", RED if now["blackout"] else grey, font(14))
        x = lambda s: 953 * min(1.0, max(0.0, (s - show.start) / (show.length - show.start)))  # noqa: E731
        for i, c in enumerate(clips, 1):
            a, b = x(c.start), x(c.start + c.bars * show.BAR)
            d.rectangle((a, 80, max(a, b - 1.5), 93), fill=dim(tone(c.name), 1 if i == n else 0.35))
        if self.running:
            d.rectangle((x(t) - 1, 76, x(t) + 1, 97), fill=WHITE)
        if self.scrub is not None:
            d.rectangle((x(self.scrub) - 1, 76, x(self.scrub) + 1, 97), fill=AMBER)
            c = show.clip(self.scrub)
            d.text((0, 98), f"Go to {clock(self.scrub)}, {c.name}", AMBER, font(13))


_fonts = {}


def font(size):
    if size not in _fonts:
        for name in ("segoeui.ttf", "Inter-Regular.otf", "DejaVuSans.ttf", "Arial.ttf"):
            try:
                _fonts[size] = ImageFont.truetype(name, size)
                break
            except OSError:
                continue
        else:
            _fonts[size] = ImageFont.load_default(size)
    return _fonts[size]


def fitted(d, at, text, width, size, colour):
    """Text that gets smaller, and then shorter, until it fits."""
    while size > 12 and d.textlength(text, font(size)) > width:
        size -= 1
    if d.textlength(text, font(size)) > width:
        while text and d.textlength(text + "…", font(size)) > width:
            text = text[:-1]
        text += "…"
    d.text(at, text, colour, font(size))


# --- Everything around it -------------------------------------------------------------------
class Studio:
    """Beam and the player: opens a show in both."""

    def __init__(self, args):
        self.args, self.player, self.heard = args, None, None
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind(("127.0.0.1", 0))
        self.socket.setblocking(False)
        self.to = ("127.0.0.1", args.player)
        self.done = queue.Queue()  # (item, what went wrong or None)

    def osc(self, address, *values):
        try:
            self.socket.sendto(osc_packet(address, *values), self.to)
        except OSError:
            pass

    def status(self):
        """The newest status from the player, or None."""
        got = None
        while True:
            try:
                for address, values in osc_messages(self.socket.recv(65536)):
                    if address == "/cubes/status":
                        got = json.loads(values[0])
            except BlockingIOError:
                break
            except (OSError, ValueError, IndexError):  # Windows says when nobody is listening
                continue
        if got:
            self.heard = time.monotonic()
        return got

    @property
    def alive(self):
        return self.heard is not None and time.monotonic() - self.heard < 2

    def open(self, item):
        threading.Thread(target=self._open, args=(item,), daemon=True).start()

    def _open(self, item):
        try:
            if item.load() is None:
                raise beam.BeamError(item.trouble)
            self.close()
            if self.args.beam:
                beam.start(REPO / "inc" / "Beam", item.beam)
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                try:
                    probe.bind(self.to)
                except OSError:
                    raise beam.BeamError(f"Port {self.args.player} is in use, perhaps by another play.py. Close that first") from None
            command = [sys.executable, str(library.HERE / "play.py"), str(item.path), "--osc", f"127.0.0.1:{self.args.player}", "--volume", str(self.args.volume)]
            self.player = subprocess.Popen(command + ["--mute"] * self.args.mute, cwd=library.HERE, stdin=subprocess.DEVNULL)
            until = time.monotonic() + 60
            while not self.alive:
                if self.player.poll() is not None:
                    raise beam.BeamError("The player stopped. The reason is in the terminal")
                if time.monotonic() > until:
                    raise beam.BeamError("The player didn't start in a minute")
                time.sleep(0.05)
            self.done.put((item, None))
        except (beam.BeamError, OSError) as e:
            self.done.put((item, str(e)))

    def close(self):
        if self.player and self.player.poll() is None:
            self.osc("/cubes/stop", 1)
            time.sleep(0.15)  # it sends one dark frame, or Beam would keep the last one
            self.player.terminate()
            self.player.wait(5)
        self.player = self.heard = None

    def camera(self, name, say):
        def go():
            try:
                beam.camera(name)
            except (beam.BeamError, OSError, ValueError) as e:
                say(e)
        threading.Thread(target=go, daemon=True).start()


def answers(port):
    try:
        socket.create_connection(("127.0.0.1", port), 0.5).close()
        return True
    except OSError:
        return False


def emulator(link):
    """Start the emulator, unless one is already there."""
    if answers(link):
        return None
    print("push: starting the Push 2 emulator. The first time, Rust builds it, which can take a few minutes.", flush=True)
    try:
        process = subprocess.Popen(["cargo", "run", "--release", "--quiet", "-p", "lux-push2-sim", "--", "--link", str(link), "--close-with-window"],
                                   cwd=REPO, stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        raise SystemExit("The emulator needs Rust. Install it from https://rustup.rs, then try again.") from None
    while not answers(link):
        if process.poll() is not None:
            raise SystemExit("The emulator didn't start.")
        time.sleep(0.2)
    return process


def run(args, items, first):
    signal.signal(signal.SIGTERM, lambda *_: sys.exit())  # so that the player ends too
    process = emulator(args.link)
    studio = Studio(args)
    push = Push(("127.0.0.1", args.link))
    surface = Surface(push, items, studio.osc, None, None)

    def choose(item):
        surface.busy = item.name
        studio.open(item)
    surface.choose, surface.camera = choose, lambda name: studio.camera(name, surface.say)
    surface.tab = 0 if first else 2
    if first:
        choose(first)
    print("push: ready. Close the Push window, or press Ctrl+C here, to end.", flush=True)
    asked = drawn = sent = 0.0
    shown = None
    try:
        while True:
            try:
                m = push.heard.get(timeout=0.02)
                while True:
                    if m is None:
                        print("push: the Push window has closed", flush=True)
                        return
                    surface.hear(m)
                    m = push.heard.get_nowait()
            except queue.Empty:
                pass
            now = time.monotonic()
            if now - asked > 1:
                asked = now
                studio.osc("/cubes/watch", 1)
            got = studio.status()
            if got and studio.player:
                surface.now = got
            elif surface.item and not studio.alive and not surface.busy:
                surface.item, surface.now = None, {**surface.now, "state": "none", "clip": 0, "next": 0}
                surface.say("The player has stopped. The reason is in the terminal", 10)
            while not studio.done.empty():
                item, trouble = studio.done.get()
                surface.busy = None
                if trouble:
                    surface.item = None
                    surface.now = {**surface.now, "state": "none", "clip": 0, "next": 0}
                    surface.say(trouble, 20)
                    print(f"push: {trouble}", flush=True)
                else:
                    surface.item, surface.page, surface.tab, surface.note = item, 0, 0, None
                    surface.catch_up()
            if now - drawn > 0.04:
                drawn = now
                surface.lights()
                picture = frame(surface.picture())
                if picture != shown or now - sent > 1:  # a Push goes dark after two seconds without one
                    shown, sent = picture, now
                    push.packet(FRAME, picture)
    except OSError:
        print("push: the Push is gone", flush=True)
    finally:
        studio.close()
        try:
            push.dark()
        except OSError:
            pass
        if process:
            process.terminate()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("shows", type=Path, nargs="*", help="show files. The first one is opened")
    p.add_argument("--mute", action="store_true", help="play without the music")
    p.add_argument("--volume", type=float, default=0.8, help="0 to 1")
    p.add_argument("--no-beam", dest="beam", action="store_false", help="don't open Beam, because it's already open")
    p.add_argument("--link", type=int, default=9202, help="the emulator's port")
    p.add_argument("--player", type=int, default=8010, help="the player's OSC port")
    args = p.parse_args()
    items = [Item(s) for s in args.shows]
    for i in items:
        if not i.path.exists():
            raise SystemExit(f"There is no show file at {i.path}")
    if items and not items[0].built:
        raise SystemExit(f"Build it first: python build.py {args.shows[0]}")
    known = {i.path for i in items}
    items += [Item(s) for s in sorted((library.HERE / "shows").glob("*.toml")) if s.resolve() not in known]
    try:
        run(args, items, items[0] if args.shows else None)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
