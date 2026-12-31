import numpy as np

from lasers import _dim
from library import WIDTH, effect, raised

ABOUT = "Sews along with the needle: the newest stitches, brightest at the point. Goes with the stitch effect"


def draw(laser, now, a, b):
    if now.clip.name != "stitch":
        return []
    e, out = effect("stitch"), []
    lo, hi = -WIDTH / 2 + laser * WIDTH / 4, -WIDTH / 2 + (laser + 1) * WIDTH / 4
    for k in range(int(now.threads)):
        q, s = e.path(now.clip.first, k, now.loops)
        head = min(1.0, e.sewn(now, k)) * s[-1]
        for n in range(int(head / 0.36), max(-1, int(head / 0.36) - 14), -1):
            u = np.linspace(n * 0.36 + 0.01, min(head, n * 0.36 + 0.22), 5)
            if u[-1] - u[0] < 0.02:
                continue
            p = np.column_stack([np.interp(u, s, q[:, 0]), np.interp(u, s, q[:, 1])])
            if lo <= p[2, 0] < hi:
                level = 0.25 + 0.75 * np.exp(-(head - u[0]) * 0.7) + 0.4 * np.exp(-now.kick_ago * 6)
                out.append((raised(p), _dim(b if k == 1 else a, level)))
    return out[:9]
