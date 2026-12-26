import numpy as np

from library import BOOTH, CENTRES, HEIGHT, WIDTH
from lasers import OWNER, _dim, _front

ABOUT = "Lightning: on every hit a jagged run of cubes lights up from the top of the wall to the floor, flickers, and is gone"


def draw(laser, now, a, b):
    ago = now.hit_ago
    level = np.exp(-ago * 20) + 0.8 * np.exp(-max(0.0, ago - 0.085) * 7) * (ago > 0.085)
    if level < 0.08:
        return []
    r = np.random.default_rng(int(now.hits) + 77)
    x, out, seen = r.uniform(-0.42, 0.42) * WIDTH, [], set()
    for z in np.arange(HEIGHT - 0.2, 0, -0.4064):
        i = int(np.argmin(np.hypot(CENTRES[:, 0] - x, CENTRES[:, 2] - z)))
        if i != BOOTH and i not in seen and OWNER[i] == laser:
            out += _front(i, _dim(a, level))
        seen.add(i)
        x = np.clip(x + r.choice([-1, 0, 0, 1]) * 0.4064, -WIDTH / 2, WIDTH / 2)
    return out
