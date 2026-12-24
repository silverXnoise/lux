"""Vector artwork: laser patterns, test charts and the outline of the set."""

import io
import math

from PIL import Image, ImageDraw, ImageFont

from . import layout as L

SIZE = 512
R = SIZE / 2
LASER_ZOOM = 45.0  # degrees; the outline pattern is drawn for this zoom


def _circle_points(n, r=0.8, turn=0.0):
    return [
        (r * math.sin(2 * math.pi * i / n + turn), r * math.cos(2 * math.pi * i / n + turn))
        for i in range(n)
    ]


def _closed(points):
    return [*points, points[0]]


def _cube():
    a = [(-0.6, -0.6), (0.3, -0.6), (0.3, 0.3), (-0.6, 0.3)]
    b = [(x + 0.32, y + 0.32) for x, y in a]
    return [_closed(a), _closed(b), *([p, q] for p, q in zip(a, b))]


def outline_paths(lens=L.OUTLINE_LASER_POS, zoom=LASER_ZOOM):
    """Front edges of every cube as seen from the front-of-house laser."""
    k = math.tan(math.radians(zoom / 2))
    paths = []
    for b in L.blocks():
        y = b.lo[1]
        pts = [(b.lo[0], b.lo[2]), (b.hi[0], b.lo[2]), (b.hi[0], b.hi[2]), (b.lo[0], b.hi[2])]
        d = y - lens[1]
        paths.append(_closed([((x - lens[0]) / d / k, (z - lens[2]) / d / k) for x, z in pts]))
    return paths


def patterns():
    """name -> list of polylines in a unit circle, +X right and +Y up."""
    star = _circle_points(5)
    lissajous = [
        (0.8 * math.sin(3 * t / 60 * math.pi), 0.8 * math.sin(2 * t / 60 * math.pi)) for t in range(121)
    ]
    spiral = [
        (0.85 * t / 150 * math.cos(t / 9), 0.85 * t / 150 * math.sin(t / 9)) for t in range(151)
    ]
    wave = [(x / 50, 0.35 * math.sin(x / 50 * 2 * math.pi)) for x in range(-45, 46)]
    grid = [[(-0.6, y / 5), (0.6, y / 5)] for y in range(-3, 4)]
    grid += [[(x / 5, -0.6), (x / 5, 0.6)] for x in range(-3, 4)]
    return {
        "Dot": [[(0, 0), (0.001, 0)]],
        "Line H": [[(-0.95, 0), (0.95, 0)]],
        "Line V": [[(0, -0.95), (0, 0.95)]],
        "Cross": [[(-0.9, 0), (0.9, 0)], [(0, -0.9), (0, 0.9)]],
        "Circle": [_closed(_circle_points(72))],
        "Triangle": [_closed(_circle_points(3))],
        "Square": [_closed(_circle_points(4, turn=math.pi / 4))],
        "Hexagon": [_closed(_circle_points(6))],
        "Star": [_closed([star[i * 2 % 5] for i in range(5)])],
        "Cube": _cube(),
        "Grid": grid,
        "Beams": [[p, (p[0] + 0.001, p[1])] for p in _circle_points(12)],
        "Wave": [wave],
        "Lissajous": [lissajous],
        "Spiral": [spiral],
        "Set Outline": outline_paths(),
    }


def png(image):
    buf = io.BytesIO()
    image.save(buf, "PNG")
    return buf.getvalue()


def gobo_png(paths, width=5):
    """White lines on black, drawn at 2x and reduced for clean edges."""
    s = 2
    im = Image.new("L", (SIZE * s, SIZE * s), 0)
    d = ImageDraw.Draw(im)
    for path in paths:
        pts = [((R + x * R) * s, (R - y * R) * s) for x, y in path]
        if math.dist(pts[0], pts[-1]) < 4 and len(pts) == 2:
            r = 7 * s
            d.ellipse([pts[0][0] - r, pts[0][1] - r, pts[0][0] + r, pts[0][1] + r], fill=255)
        else:
            d.line(pts, fill=255, width=width * s, joint="curve")
    return png(im.resize((SIZE, SIZE), Image.LANCZOS).convert("RGB"))


def chart(width, height, cols, rows, title, tint, paint=18):
    """Alignment chart: numbered grid, circle, border and an 'up' arrow."""
    im = Image.new("RGB", (width, height), (paint, paint, paint + 4))
    d = ImageDraw.Draw(im)
    small = ImageFont.load_default(size=height // 40)
    big = ImageFont.load_default(size=height // 14)
    for r in range(rows):
        for c in range(cols):
            box = [c * width / cols, r * height / rows, (c + 1) * width / cols, (r + 1) * height / rows]
            if (r + c) % 2:
                d.rectangle(box, fill=tuple(min(255, int(paint + v * (0.12 + 0.3 * c / cols))) for v in tint))
            d.text((box[0] + 4, box[1] + 3), f"{chr(65 + r)}{c + 1}", fill=(210, 210, 210), font=small)
    for c in range(cols + 1):
        d.line([(c * width / cols, 0), (c * width / cols, height)], fill=(120, 120, 130), width=1)
    for r in range(rows + 1):
        d.line([(0, r * height / rows), (width, r * height / rows)], fill=(120, 120, 130), width=1)
    rad = height * 0.45
    d.ellipse([width / 2 - rad, height / 2 - rad, width / 2 + rad, height / 2 + rad], outline=(255, 255, 255), width=3)
    d.rectangle([1, 1, width - 2, height - 2], outline=(255, 60, 60), width=4)
    d.text((width / 2, height / 2), title, fill=(255, 255, 255), font=big, anchor="mm")
    top = height * 0.12
    d.polygon([(width / 2, top), (width / 2 - 22, top + 40), (width / 2 + 22, top + 40)], fill=(255, 220, 60))
    return im
