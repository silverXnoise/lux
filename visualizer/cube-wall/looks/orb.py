import numpy as np

from lasers import _dim
from library import WIDTH, raised

ABOUT = "Two short arcs that slide round the rim of the round light, never the whole circle. Goes with the moon and eclipse effects"


def draw(laser, now, a, b):
    where = getattr(now.clip.effect, "where", None)
    if now.clip.name not in ("moon", "eclipse"):
        return []
    x, z, size = where(now)
    slow = getattr(now, "drift", 0.4)
    out, steps = [], 40
    turn = np.linspace(0, 2 * np.pi, steps + 1)
    ring = np.column_stack([x + size * np.cos(turn), z + size * np.sin(turn)])
    for k in range(steps):
        mid = (ring[k] + ring[k + 1]) / 2
        if int(np.clip((mid[0] + WIDTH / 2) / WIDTH * 4, 0, 3)) != laser:
            continue
        long = max(0.0, np.cos(turn[k] - 0.5 * now.t * slow - 2.2)) ** 5
        short = max(0.0, np.cos(turn[k] + 0.35 * now.t * slow - 5.0)) ** 14
        cloud = max(long, 0.7 * short)
        level = cloud * (0.6 + 0.3 * np.exp(-now.kick_ago * 2))
        if level > 0.05:
            out.append((raised(ring[k:k + 2]), _dim(a if cloud > 0.4 else b, level)))
    return out
