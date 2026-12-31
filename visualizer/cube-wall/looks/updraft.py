import numpy as np

from lasers import _dim
from library import HEIGHT, WIDTH, effect, raised

ABOUT = "Long threads that climb with the warm air and bend as it does. Goes with the updraft effect"


def draw(laser, now, a, b):
    if now.clip.name != "updraft":
        return []
    e, out = effect("updraft"), []
    lo, hi = -WIDTH / 2 + laser * WIDTH / 4, -WIDTH / 2 + (laser + 1) * WIDTH / 4
    for n, m in enumerate(e.middles(now)):
        for k in (-0.55, 0.0, 0.55):
            at = (now.bar * now.speed * (0.6 + 0.15 * k) + 0.37 * n + 0.61 * k) % 1.35 - 0.2
            z = np.linspace(max(0.05, at * HEIGHT), min(HEIGHT - 0.05, (at + 0.22) * HEIGHT), 7)
            if z[-1] - z[0] < 0.1:
                continue
            x = e.bend(m, z, now) + k * m[2] * 1.5
            if lo <= x.mean() < hi and np.abs(x).max() < WIDTH / 2:
                level = (0.55 + 0.45 * np.exp(-now.snare_ago * 4)) * min(1.0, 1.3 - z.mean() / HEIGHT)
                out.append((raised(np.column_stack([x, z])), _dim(b if z.mean() > HEIGHT * 0.6 else a, level)))
    return out[:7]
