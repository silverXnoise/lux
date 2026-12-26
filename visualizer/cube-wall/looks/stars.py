import numpy as np

from lasers import _dim
from library import WIDTH, effect, raised

ABOUT = "Draws the threads between the stars, the newest ones brightest. Goes with the constellation effect"


def draw(laser, now, a, b):
    if now.clip.name != "constellation":
        return []
    mine = [x for x in effect("constellation").threads(now)
            if int(np.clip(((x[0][0] + x[1][0]) / 2 + WIDTH / 2) / WIDTH * 4, 0, 3)) == laser and abs(x[1][0]) < 4.4 and abs(x[0][0]) < 4.4]
    out = [(raised(np.linspace(p, q, 12)), _dim(b if n == len(mine) - 1 else a, 0.6 * k + 0.1)) for n, (p, q, k) in enumerate(mine)]
    return out[-9:]
