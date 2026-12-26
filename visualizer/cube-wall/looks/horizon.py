import numpy as np

from lasers import _box, _dim
from library import CENTRES, HALVES, MID, WIDTH, effect, raised

ABOUT = "A thin burning ring round the black hole, and boxes round the cubes it pulls in. Goes with the blackhole effect"


def draw(laser, now, a, b):
    if now.clip.name != "blackhole":
        return []
    e = effect("blackhole")
    r = e.radius(now)
    out = []
    if r > 0.05:
        turn = np.linspace(laser, laser + 1, 19) * np.pi / 2
        for k, wide in enumerate((1.04, 1.12)):
            beat = 0.75 + 0.25 * np.sin(now.t * 23 + laser * 1.7 + k)
            out.append((raised(MID + r * wide * np.column_stack([np.cos(turn), np.sin(turn)])), _dim(b if k == 0 else a, beat * (1 - 0.5 * k))))
    s = e.fallen(now)
    p, q, solid = now.pose()
    slot = np.clip(((p[:, 0] + WIDTH / 2) / WIDTH * 4).astype(int), 0, 3)
    for i in [i for i in np.argsort(-s) if 0.05 < s[i] < 0.95 and slot[i] == laser and solid[i] > 0.3][:6]:
        out += _box(p[i], HALVES[i], q[i], _dim(a, 0.5 + 0.5 * s[i]))
    return out
