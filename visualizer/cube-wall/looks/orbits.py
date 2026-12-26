import numpy as np

from lasers import OWNER, _dim, _front
from library import BOOTH, effect, raised

ABOUT = "Draws the paths the planets fly on, with a pulse of light running round each. Goes with the orbits effect"


def draw(laser, now, a, b):
    if now.clip.name != "orbits":
        return []
    line = effect("orbits").lines(now)[laser]
    lead = (now.t * now.speed * (0.27, 0.18, 0.13, 0.10)[laser]) % 1
    out = []
    for k in range(0, 48, 6):
        behind = (lead - k / 48) % 1
        out.append((raised(line[k:k + 7]), _dim(b, 0.22 + 0.78 * (1 - behind) ** 5)))
    if laser == OWNER[BOOTH]:
        out += _front(BOOTH, _dim(a, 0.5 + 0.5 * np.exp(-now.kick_ago * 5)))
    return out
