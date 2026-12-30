from library import HEIGHT, WIDTH, effect, raised
from lasers import _dim
import numpy as np

ABOUT = "Rides on the lights in the gaps. Goes with the stream effect"


def draw(laser, now, a, b):
    if now.clip.name != "stream":
        return []
    lo, hi = -WIDTH / 2 + laser * WIDTH / 4, -WIDTH / 2 + (laser + 1) * WIDTH / 4
    out = []
    for upright, at, way, tip in effect("stream").lights(now):
        end = tip - way * 0.5
        if upright:
            if lo <= at < hi and max(min(tip, end), 0.05) < min(max(tip, end), HEIGHT):
                out.append(([[at, max(0.05, min(tip, end))], [at, min(HEIGHT, max(tip, end))]], way))
        else:
            x, y = max(lo, min(tip, end)), min(hi, max(tip, end))
            if y - x > 0.04:
                out.append(([[x, at], [y, at]], way))
    return [(raised(np.array(p)), _dim(a if way < 0 else b, 0.8)) for p, way in out[:6]]
