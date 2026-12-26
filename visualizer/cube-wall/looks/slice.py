import math

from library import HEIGHT, WIDTH

ABOUT = "Sheets of light that cut the set and wrap over every cube they cross"


def draw(laser, now, a, b):
    p = now.done
    lo, hi = -WIDTH / 2 + laser * WIDTH / 4, -WIDTH / 2 + (laser + 1) * WIDTH / 4
    level = 0.5 - 0.48 * math.cos(2 * math.pi * p * 2)  # the same line as in the Circuit picture
    out = [("level", lo, hi, level * HEIGHT, a)]
    if now.clip.name != "circuit":
        out.append(("level", lo, hi, (1 - level) * HEIGHT, b))
    across = lo + (hi - lo) * (0.5 - 0.5 * math.cos(math.pi * now.t / now.BAR + laser * 0.8))
    out.append(("upright", 0.0, HEIGHT, across, b))
    return out
