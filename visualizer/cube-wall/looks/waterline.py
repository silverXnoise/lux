import numpy as np

from lasers import _dim
from library import WIDTH, raised

ABOUT = "One line that lies on the water, and a fainter one just under it. Goes with the flood effect"


def draw(laser, now, a, b):
    if now.clip.name != "flood":
        return []
    from library import effect
    x = np.linspace(-WIDTH / 2 + laser * WIDTH / 4, -WIDTH / 2 + (laser + 1) * WIDTH / 4, 16)
    z = effect("flood").surface(x, now)
    k = 0.55 + 0.45 * np.exp(-now.kick_ago * 2)
    return [(raised(np.column_stack([x, z])), _dim(a, k)), (raised(np.column_stack([x, z - 0.16 - 0.05 * np.sin(3 * x + now.t)])), _dim(b, 0.45 * k))]
