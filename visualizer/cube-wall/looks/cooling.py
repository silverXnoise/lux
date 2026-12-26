import numpy as np

from lasers import OWNER, _box, _dim
from library import HALVES, effect

ABOUT = "Rings each cube that ticks, and nothing else. Goes with the cooling effect"


def draw(laser, now, a, b):
    if now.clip.name != "cooling":
        return []
    p, q, _ = now.pose()
    return [s for k, (i, level) in enumerate(effect("cooling").ticking(now)) if OWNER[i] == laser and level > 0.06
            for s in _box(p[i], HALVES[i], q[i], _dim(b if k % 3 else a, level))]
