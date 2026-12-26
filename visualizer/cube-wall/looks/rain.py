import numpy as np

from lasers import _dim, _hash
from library import raised

ABOUT = "Thin threads of rain that fall down the wall, and one bright one on each note"


def draw(laser, now, a, b):
    out = []
    left = -3.7 + laser * 1.9
    for k in range(3):
        run = now.t * (0.35 + 0.25 * _hash(k, laser, 2)) + _hash(k, laser, 6)
        turn, x = divmod(run, 1)
        across, z = left + 1.8 * _hash(k, laser, turn, 4), 4.6 * (1 - x)
        out.append((raised([[across, z + 0.35], [across, max(0.05, z)]]), _dim(a, 0.30)))
    if now.note_ago < 0.9 and now.notes % 4 == laser:
        x, z = left + 1.8 * _hash(now.notes, 5), 4.4 * (1 - (now.note_ago / 0.9) ** 1.5)
        out.append((raised([[x, z + 0.8], [x, max(0.05, z)]]), _dim(b, 1 - now.note_ago / 0.9)))
    return out
