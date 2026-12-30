import numpy as np

from lasers import _dim
from library import HEIGHT, WIDTH, effect, raised

ABOUT = "Rides on the cars nearest to the camera, and draws the roof of a tower or two as they go by. Goes with the city effect"


def cut(p, q, lo, hi):
    """The part of a line that is inside this laser's slice of the wall."""
    d, a, b = q - p, 0.0, 1.0
    for k, (m, n) in enumerate(((lo, hi), (0.05, HEIGHT))):
        if abs(d[k]) < 1e-9:
            if not m <= p[k] <= n:
                return None
            continue
        u, v = sorted(((m - p[k]) / d[k], (n - p[k]) / d[k]))
        a, b = max(a, u), min(b, v)
    return (p + d * a, p + d * b) if b - a > 1e-3 else None


def draw(laser, now, a, b):
    if now.clip.name != "city":
        return []
    e = effect("city")
    view = e.camera(now)
    at, fwd = view[0], view[1]
    lo, hi = -WIDTH / 2 + laser * WIDTH / 4, -WIDTH / 2 + (laser + 1) * WIDTH / 4
    out, wake = [], min(1.0, 1.5 * e.lights(now))
    # Cars. The same sums as cars() in the picture.
    found = []
    bx, by = np.floor((at[0] + 14) / 32) * 32, np.floor((at[1] + 5) / 32) * 32
    for axis, middle, many, lane, n in ((1, bx + 1, 4, .21, 0), (1, bx + 9.5, 2, .2, 5), (1, bx + 17.5, 2, .2, 6), (0, by + 27, 4, .21, 20), (0, by + 20.5, 2, .2, 13)):
        for i in range(-many, many):
            way, m = (-1 if i < 0 else 1), i + n
            quick, gap = 1.6 + 0.9 * (m * 0.377 % 1), 1.55
            here = (at[axis] * way - e.drive(now) * quick * gap + m * 0.41) / gap
            k = np.floor(here) + np.arange(-9, 10)
            k = k[(k * 0.6180339 + m * 0.2763) % 1 <= now.traffic]
            y = ((k + 0.98) * gap + e.drive(now) * quick * gap - m * 0.41) * way
            for tip in y:
                p = np.empty((2, 3))
                p[:, 1 - axis], p[:, 2] = middle + (i + 0.5) * lane, 0.045
                p[:, axis] = tip, tip - way * 0.55
                s, far = e.seen(now, p, view)
                if far.min() < 0.12:
                    continue
                part = cut(s[0], s[1], lo, hi)
                size = np.linalg.norm(s[1] - s[0])
                if part and size > 0.05:
                    found.append((size, far.min(), part, way * (fwd[axis] if abs(fwd[axis]) > 0.05 else 1)))
    for size, far, part, way in sorted(found, key=lambda x: -x[0])[:4]:
        out.append((raised(np.array(part)), _dim(b if way > 0 else a, wake * min(1.0, 0.35 + size))))
    # Roofs, from above only.
    if at[2] > 2:
        mid = np.array([(lo + hi) / 2 / 2.5, 0.25 * np.sin(now.show_bar * 2 + laser * 2)])
        w = fwd * e.ZOOM + view[2] * mid[0] + view[3] * mid[1]
        if w[2] < -0.1:
            spot = at + w * (at[2] - 2) / -w[2]
            lot = np.floor(spot[:2]).astype(int) + np.array([(i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)])
            wide, whole, thin, step = e.box(lot)
            k = int(np.argmax(whole))
            r = thin[k] if whole[k] > step[k] else wide[k]
            c = lot[k] + 0.5
            ring = [[c[0] + r * u, c[1] + r * v, whole[k]] for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]
            s, far = e.seen(now, ring, view)
            if whole[k] > 0 and far.min() > 0.3 and np.ptp(s[:, 0]) > 0.08:
                for p, q in zip(s, s[1:]):
                    part = cut(p, q, lo, hi)
                    if part:
                        out.append((raised(np.array(part)), _dim(a, wake * (0.35 + 0.65 * np.exp(-now.kick_ago * 5)))))
    return out
