"""Test loops for the two video surfaces: vector line art over animation.

`lux-projection-loop.webm` is drawn in the projector's view, so its shapes land
on the actual cube faces. `lux-ledwall-loop.webm` is for the upstage LED wall.
Both are VP8, 30 fps and loop without a jump.
"""

import math
import random
import subprocess

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from . import layout as L

FPS = 30
SCENE = 5  # seconds per scene
SCENES = 4
FRAMES = FPS * SCENE * SCENES
PROJECTION = (1280, 720)
WALL = (1248, 676)
FLOOR = 70  # darkest value on the cubes; black would swallow the laser lines


def _cubes(size):
    """Front face of each cube in image pixels, nearest cubes last."""
    w, h = size
    out = []
    for b in sorted(L.blocks(), key=lambda b: -b.lo[1]):
        y = b.lo[1]
        a = L.project((b.lo[0], y, b.hi[2]))
        c = L.project((b.hi[0], y, b.lo[2]))
        out.append((a[0] * w, a[1] * h, c[0] * w, c[1] * h, b))
    return out


def _glow(line_art, radius=10):
    """Lines plus a soft halo. The blur runs at quarter size."""
    w, h = line_art.size
    small = line_art.resize((w // 4, h // 4), Image.BILINEAR)
    halo = small.filter(ImageFilter.GaussianBlur(radius / 4)).resize((w, h), Image.BILINEAR)
    halo = halo.point(lambda v: min(255, int(v * 1.6)))
    return ImageChops.add(line_art, halo)


def _cloud(size, seed):
    """Tileable layered noise, 0-255, a quarter of the final size."""
    rng = np.random.default_rng(seed)
    w, h = size[0] // 4, size[1] // 4
    total = np.zeros((h, w))
    for octave in range(1, 6):
        n = 2**octave
        grid = Image.fromarray((rng.random((n, n * 2)) * 255).astype(np.uint8))
        wide = Image.new("L", (n * 6, n * 3))
        for i in range(3):
            for j in range(3):
                wide.paste(grid, (i * n * 2, j * n))
        big = wide.resize((w * 3, h * 3), Image.BICUBIC).crop((w, h, w * 2, h * 2))
        total += np.asarray(big, float) / 2**octave
    total -= total.min()
    total = np.clip(total / total.max() * 1.7 - 0.55, 0, 1)
    return (total * 255).astype(np.uint8)


def _tinted(cloud_a, cloud_b, phase, size, dark, light):
    """Two clouds drifting against each other; phase 0-1 loops."""
    w = cloud_a.shape[1]
    a = np.roll(cloud_a, int(phase * w), 1).astype(np.uint16)
    b = np.roll(cloud_b, -int(phase * w), 1).astype(np.uint16)
    v = np.minimum(255, a // 4 + a * b // 170).astype(np.uint8)
    ramp = np.linspace(0, 1, 256)[:, None]
    table = np.clip(np.array(dark) * ramp + np.array(light) * ramp**2.5, 0, 255).astype(np.uint8)
    return Image.fromarray(table[v]).resize(size, Image.BILINEAR)


def _trace(draw, box, t, colour, width=3):
    """Draw a rectangle's outline up to fraction t of its length."""
    x0, y0, x1, y1 = box
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    left = max(0.0, min(1.0, t)) * 2 * ((x1 - x0) + (y1 - y0))
    for p, q in zip(pts, pts[1:]):
        n = math.dist(p, q)
        if left <= 0:
            return
        k = min(1, left / n)
        draw.line([p, (p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k)], fill=colour, width=width)
        left -= n


def _fade(p):
    """Scene envelope: up over the first tenth, down over the last."""
    return max(0.0, min(1.0, p * 10, (1 - p) * 10))


class Projection:
    def __init__(self):
        self.size = PROJECTION
        self.cubes = _cubes(self.size)
        rng = random.Random(7)
        self.offsets = [rng.random() for _ in self.cubes]
        self.clouds = _cloud(self.size, 1), _cloud(self.size, 2)
        self.mask = Image.new("L", self.size, 0)
        d = ImageDraw.Draw(self.mask)
        for x0, y0, x1, y1, _ in self.cubes:
            d.rectangle([x0, y0, x1, y1], fill=255)
        self.black = Image.new("RGB", self.size)

    def frame(self, i):
        scene, p = i // (FPS * SCENE), (i % (FPS * SCENE)) / (FPS * SCENE)
        im = (self.outline, self.nebula, self.ember, self.machine)[scene](p)
        k = _fade(p)
        return im.point(lambda v: int(FLOOR + v * k * (255 - FLOOR) / 255))

    def lines(self):
        im = Image.new("RGB", self.size)
        return im, ImageDraw.Draw(im)

    def outline(self, p):
        """Cube edges draw themselves on, like a plotter."""
        im, d = self.lines()
        for (x0, y0, x1, y1, _), o in zip(self.cubes, self.offsets):
            _trace(d, (x0 + 3, y0 + 3, x1 - 3, y1 - 3), p * 2.6 - o, (190, 225, 255))
        return _glow(im)

    def nebula(self, p):
        """Drifting colour across the whole set with constellation lines."""
        base = _tinted(*self.clouds, p, self.size, (110, 70, 230), (145, 185, 25))
        base = Image.composite(base, self.black, self.mask)
        im, d = self.lines()
        pts = []
        for n, ((x0, y0, x1, y1, _), o) in enumerate(zip(self.cubes, self.offsets)):
            if n % 3 == 0:
                a = 2 * math.pi * (p + o)
                pts.append(((x0 + x1) / 2 + 14 * math.cos(a), (y0 + y1) / 2 + 14 * math.sin(a)))
        for n, a in enumerate(pts):
            for b in pts[n + 1 :]:
                gap = math.dist(a, b)
                if gap < 130:
                    v = int(200 * (1 - gap / 130))
                    d.line([a, b], fill=(v, v, v), width=2)
            d.ellipse([a[0] - 3, a[1] - 3, a[0] + 3, a[1] + 3], fill=(255, 255, 255))
        return ImageChops.add(base, _glow(im, 6))

    def ember(self, p):
        """Every cube smoulders on its own cycle."""
        im, d = self.lines()
        for (x0, y0, x1, y1, _), o in zip(self.cubes, self.offsets):
            heat = 0.5 + 0.5 * math.sin(2 * math.pi * (p * 2 + o))
            steps = 7
            for s in range(steps):
                k = s / steps
                inset = k * (x1 - x0) / 2
                v = heat * (0.18 + 0.82 * k)
                d.rectangle(
                    [x0 + inset + 2, y0 + inset + 2, x1 - inset - 2, y1 - inset - 2],
                    fill=(int(255 * v), int(105 * v**1.5), int(22 * v**2)),
                )
        return im

    def machine(self, p):
        """White blocks step on the beat while a scan bar crosses the set."""
        im, d = self.lines()
        beat = int(p * 20)
        scan = p * 2 % 1 * self.size[0]
        for n, (x0, y0, x1, y1, b) in enumerate(self.cubes):
            on = (n * 7 + beat * 5) % 11 < 3
            shade = 205 if on else 26
            d.rectangle([x0 + 2, y0 + 2, x1 - 2, y1 - 2], fill=(shade, shade, min(255, shade + 8)))
            d.rectangle([x0 + 2, y0 + 2, x1 - 2, y1 - 2], outline=(120, 130, 140), width=2)
        art, e = self.lines()
        e.line([(scan, 0), (scan, self.size[1])], fill=(255, 60, 40), width=5)
        return ImageChops.add(im, _glow(art, 16))


def _rotate(points, a, b):
    ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
    for x, y, z in points:
        x, z = x * ca - z * sa, x * sa + z * ca
        yield x, y * cb - z * sb, y * sb + z * cb


class Wall:
    CORNERS = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    EDGES = [(i, i ^ bit) for i in range(8) for bit in (1, 2, 4) if i < i ^ bit]

    def __init__(self):
        self.size = WALL
        self.clouds = _cloud(self.size, 3), _cloud(self.size, 4)
        rng = random.Random(5)
        self.stars = [(rng.uniform(-1, 1), rng.uniform(-1, 1), rng.random()) for _ in range(260)]

    def frame(self, i):
        p = i / FRAMES
        w, h = self.size
        im = _tinted(*self.clouds, p, self.size, (25, 35, 95), (60, 25, 80))
        d = ImageDraw.Draw(im)
        for x, y, o in self.stars:  # flying outwards, each on its own loop
            t = (o + p * 4) % 1
            r = 0.1 + t * 1.6
            v = int(255 * min(1, t * 2))
            sx, sy = w / 2 + x * r * w / 2, h / 2 + y * r * h / 2
            d.ellipse([sx - 1.5, sy - 1.5, sx + 1.5, sy + 1.5], fill=(v, v, v))
        art = Image.new("RGB", self.size)
        d = ImageDraw.Draw(art)
        turn = 2 * math.pi * p
        for k, (scale, colour) in enumerate(((0.34, (90, 230, 255)), (0.19, (255, 70, 190)))):
            sign = -1 if k else 1
            pts = [
                (w / 2 + x / (z + 3.2) * scale * h * 2.4, h / 2 + y / (z + 3.2) * scale * h * 2.4)
                for x, y, z in _rotate(self.CORNERS, sign * turn * 2, turn)
            ]
            for a, b in self.EDGES:
                d.line([pts[a], pts[b]], fill=colour, width=4)
        curve = [
            (w / 2 + 0.46 * w * math.sin(3 * s + turn * 3), h / 2 + 0.42 * h * math.sin(4 * s))
            for s in (2 * math.pi * n / 240 for n in range(241))
        ]
        d.line(curve, fill=(120, 255, 120), width=3, joint="curve")
        return ImageChops.add(im, _glow(art, 12))


def _encode(source, path):
    w, h = source.size
    command = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-c:v", "libvpx", "-b:v", "2500k",
        "-crf", "14", "-g", str(FPS), "-pix_fmt", "yuv420p", "-threads", "4", str(path),
    ]  # fmt: skip
    with subprocess.Popen(command, stdin=subprocess.PIPE) as p:
        for i in range(FRAMES):
            p.stdin.write(source.frame(i).tobytes())
        p.stdin.close()
        if p.wait():
            raise RuntimeError(f"ffmpeg failed on {path}")
    print(f"{path}: {w}x{h}, {FRAMES / FPS:.0f} s, {path.stat().st_size / 1e6:.1f} MB")


def render(folder):
    _encode(Projection(), folder / "lux-projection-loop.webm")
    _encode(Wall(), folder / "lux-ledwall-loop.webm")
