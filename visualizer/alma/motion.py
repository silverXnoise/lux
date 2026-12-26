"""How the virtual cubes move to the track.

Stands in for the master's motion.py, so its lasers follow these moves. Scenes
are the sections in music.py, and `t` is seconds since the first downbeat.
"""

import numpy as np

import master
import music
from stage import BOOTH, CENTRES, HALVES, HEIGHT, WIDTH

BAR = music.BAR
_master = master.load("motion")
N, _axis, smooth, quaternion = _master.N, _master._axis, _master.smooth, _master.quaternion
MOVING = (2, 3, 7, 8)  # Gather, Spin, Flip, Tumble
_rng = np.random.default_rng(88)
_r = _rng.random((N, 6))
_way = _rng.normal(size=(N, 3))
_way /= np.linalg.norm(_way, axis=1)[:, None]
_up = CENTRES[:, 2] / HEIGHT
_side = CENTRES[:, 0] / WIDTH + 0.5


def length(scene):
    return (music.FIRST[scene] - music.FIRST[scene - 1]) * BAR


def _pick(turn, share):
    """A new random set of cubes for each hit."""
    x = np.random.default_rng(int(turn) + 500).random(N)
    x[BOOTH] = 1
    return x < share


def pose(scene, t):
    """(positions, quaternions xyzw, solidity 0..1)."""
    bar = t / BAR
    if scene == 2:
        return _gather(bar, t)
    if scene == 3:
        return _spin(bar)
    if scene == 7:
        return _flip(bar)
    if scene == 8:
        return _tumble(t - music.FIRST[7] * BAR)
    return CENTRES.copy(), quaternion(_axis, np.zeros(N)), np.ones(N)


def _gather(bar, t):
    """Lumps hang loose in the dark, breathe, and slam home on the drums' first beat."""
    loose = 1 - smooth(bar, 11.965, 12.0)
    size = (0.75 + 0.45 * music.breath(bar)) * (1 - 0.35 * smooth(bar, 8, 12)) * loose
    sway = 0.12 * np.sin(t * (0.6 + 0.5 * _r[:, 3:6]) + 6.28 * _r[:, :3])
    p = CENTRES + (_way * [0.85, 0.3, 0.7] - [0, 0.55, 0] + sway) * size
    turn = (0.6 + 2.2 * _r[:, 0] + 0.35 * t * (_r[:, 1] - 0.5)) * loose
    p[BOOTH], turn[BOOTH] = CENTRES[BOOTH], 0
    return p, quaternion(_axis, turn), smooth(bar - 1.2 * _r[:, 2], 8.0, 9.6)


def _quarter(ago, seconds):
    """A quarter turn that starts hard and settles: 0..1."""
    return 1 - (1 - np.clip(ago / seconds, 0, 1)) ** 3


def _turned(s, axis, lift):
    p = CENTRES - np.array([0, 1.0, 0]) * (lift * np.sin(np.pi * s))[:, None]
    return p, quaternion(axis, s * np.pi / 2 * np.where(_r[:, 2] > 0.5, 1, -1))


def _spin(bar):
    """Each hit swings some cubes round a quarter turn. Only those are lit; the rest of the wall is black."""
    n, ago = music.since(music.HITS, bar)
    grow = smooth(bar, 12, 23)
    late = ago - 0.10 * _r[:, 3]
    s = _quarter(late, 1.0)
    axis = np.where(_r[:, 1:2] > 0.5, [[1.0, 0, 0]], [[0, 0, 1.0]])
    p, q = _turned(np.where(s < 1, s, 0), axis, 0.45)  # once round, a cube is the same as at rest
    lit = _pick(n, 0.22 + 0.18 * grow) * smooth(late, -0.01, 0.02) * (1 - smooth(late, 0.95, 1.2))
    whole = 1 - smooth(bar, 12.08, 12.22)  # the first drum shows the whole wall, locked, for a moment
    return p, q, np.maximum(lit, whole)


def flip_delay(bar):
    """Seconds after the hit until each cube turns: out from the big cube, then across, then all at once."""
    x, z = CENTRES[:, 0], CENTRES[:, 2]
    if bar < 60:
        return 0.12 * np.hypot(x - x[BOOTH], z - z[BOOTH])
    n, _ = music.since(music.HITS, bar)
    if bar < 64:  # left to right, down, right to left, up
        return 0.5 * [_side, 1 - _up, 1 - _side, _up][n % 4]
    return 0.10 * _r[:, 3]


def _flip(bar):
    """Every hit turns the whole wall over to a new colour."""
    n, ago = music.since(music.HITS, bar)
    s = _quarter(ago - flip_delay(bar), 0.80)
    axis = np.tile([1.0, 0, 0] if n % 2 else [0, 0, 1.0], (N, 1))
    lift = np.full(N, 0.40 + 0.25 * smooth(bar, 63.9, 64))
    lift[BOOTH] = 0.9
    p, _ = _turned(s, axis, lift)
    # A cube that is round again is the same as at rest. 0.98 marks those still to go, for the colours.
    return p, quaternion(axis, np.where(s < 1, s, 0) * np.pi / 2), np.where(s < 1, 0.98, 1.0)


def _tumble(s):
    """The last hit jolts the wall, then it topples from the top and goes down in a heap."""
    a, b, c, d = _r[:, :4].T
    go = 0.35 + 1.7 * (1 - _up) + 1.1 * a
    go[BOOTH] = 2.5
    fall = np.maximum(0.0, s - go)
    p = CENTRES + _way * 0.10 * np.exp(-s * 5) * np.cos(s * 38)
    p[BOOTH] = CENTRES[BOOTH]
    p = p + np.column_stack([(b - 0.5) * 1.1 * fall, -0.9 * (1 - np.exp(-1.6 * fall)), -2.4 * fall ** 2])
    rest = HALVES[:, 2] + 0.75 * c * (np.arange(N) != BOOTH)  # where it lands in the heap
    landed = np.sqrt(np.maximum(0.0, CENTRES[:, 2] - rest) / 2.4)
    after = np.maximum(0.0, fall - landed)
    down = fall >= landed
    p[:, 2] = np.where(down, rest + 0.16 * np.abs(np.sin(7 * after)) * np.exp(-4 * after), p[:, 2])
    spin = 0.5 * fall + 2.6 * np.minimum(fall, landed) ** 2 * (0.5 + d)
    lean = np.column_stack([np.ones(N), 0.25 * (a - 0.5), 0.8 * (b - 0.5)])
    lean /= np.linalg.norm(lean, axis=1)[:, None]
    spin[BOOTH] = 0.35 * smooth(fall[BOOTH], 0, 0.9)
    end = music.BAR * 2
    solid = 1 - smooth(s, end - 1.3 + 0.6 * c, end - 0.65 + 0.6 * c)
    return p, quaternion(lean, spin), solid
