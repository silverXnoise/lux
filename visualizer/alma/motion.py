"""How the virtual cubes move to the track.

Stands in for the master's motion.py, so its lasers follow these moves. Scenes
are the sections in music.py, and `t` is seconds since the first downbeat.
"""

import numpy as np

import master
import music
from stage import BOOTH, CELL, CENTRES

BAR = music.BAR
_master = master.load("motion")
N, _axis, smooth, quaternion = _master.N, _master._axis, _master.smooth, _master.quaternion
MOVING = (2, 3, 8)  # Assemble, Shadows, Scatter
_BUILT, _LEAVE, _GONE = 11.2, 19.7, 24.0  # moments in the master's Assemble scene


def length(scene):
    return (music.FIRST[scene] - music.FIRST[scene - 1]) * BAR


def assemble_time(scene, t):
    """The master's Assemble clock: the last cube locks on the drums' first beat."""
    if scene == 2:
        return max(0.0, _BUILT + t - music.FIRST[2] * BAR)
    since = t - music.FIRST[7] * BAR
    return min(_GONE, _LEAVE + since * (_GONE - _LEAVE) / length(8))


def _pick(turn, share):
    """A new random set of cubes for each hit."""
    x = np.modf(np.abs(np.sin((np.arange(N) + 1) * 12.99 + turn * 78.2) * 43758.5))[0]
    x[BOOTH] = 1
    return x < share


def pose(scene, t):
    """(positions, quaternions xyzw, solidity 0..1)."""
    if scene in (2, 8):
        return _master._assemble(assemble_time(scene, t))
    p = CENTRES.copy()
    if scene == 3:  # the kick throws cubes out, the snare pulls them back
        for hits, share, reach, hold in ((music.KICKS, 0.24, 0.85, 2.0), (music.SNARES, 0.10, 0.5, 1.0)):
            n, ago = music.since(hits, t / BAR)
            if n:
                out = smooth(ago, -0.02, 0.09) * (1 - smooth(ago, (hold - 0.3) * music.BEAT, hold * music.BEAT))
                p[:, 1] -= _pick(n + 40 * share, share) * CELL * reach * out
    return p, quaternion(_axis, np.zeros(N)), np.ones(N)
