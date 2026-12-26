import math

from lasers import _CONTOUR

ABOUT = "The skyline of the set, with a wave of light running through it"


def draw(laser, now, a, b):
    out = []
    for path in _CONTOUR[laser]:
        wave = 0.5 + 0.5 * math.cos(path[:, 0].mean() * 1.4 + path[:, 2].mean() - now.t * 2 * math.pi / now.BAR)
        out.append((path, tuple(u * (0.25 + 0.75 * wave) + v * 0.35 * (1 - wave) for u, v in zip(a, b))))
    return out
