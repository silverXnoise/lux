"""How the virtual cubes move, for the projected picture and the lasers alike.

`pose(scene, t)` gives every cube a position, a rotation and how solid it is.
At rest a cube sits exactly on its real one, so the picture locks to the set.
"""

import numpy as np

from stage import BOOTH, CELL, CENTRES, COLS, CUBES, HEIGHT

BPM = 120
BAR = 4 * 60 / BPM
# (name, bars). Every scene loops on its own.
SCENES = [("Assemble", 12), ("Shadows", 8), ("Smoke", 8), ("Fire", 8),
          ("Machine", 8), ("Windows", 8), ("Circuit", 8), ("Stars", 8)]
LENGTH = [bars * BAR for _, bars in SCENES]
CUSTOM_LENGTH = 8.0  # seconds the lasers take to repeat over a video of your own


def length(scene):
    return LENGTH[scene - 1] if scene <= len(LENGTH) else CUSTOM_LENGTH

N = len(CUBES)
_rng = np.random.default_rng(16)
_axis = _rng.normal(size=(N, 3))
_axis /= np.linalg.norm(_axis, axis=1)[:, None]
_seed = _rng.random((N, 4))
_col = np.array([c.col for c in CUBES]) / (COLS - 1)
_up = CENTRES[:, 2] / HEIGHT


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def quaternion(axis, angle):
    s = np.sin(angle / 2)
    return np.column_stack([axis * s[:, None], np.cos(angle / 2)])


def pose(scene, t):
    """(positions, quaternions xyzw, solidity 0..1) for scene 1-8 at t seconds."""
    if scene == 1:
        return _assemble(t)
    p, still = CENTRES.copy(), np.zeros(N)
    if scene == 2:  # single cubes slide out and back on the beat
        beat = t / (BAR / 4)
        turn = np.floor(beat / 2)
        chosen = (np.modf(np.sin((np.arange(N) + 1) * 12.99 + turn * 78.2) * 43758.5)[0] % 1) < 0.16
        x = (beat / 2) % 1
        p[:, 1] -= chosen * CELL * 0.8 * smooth(x, 0, 0.2) * (1 - smooth(x, 0.6, 1.0)) * (np.arange(N) != BOOTH)
    return p, quaternion(_axis, still), np.ones(N)


def _assemble(t):
    """Loose cubes swarm the big one, build the wall, slip, rebuild and scatter."""
    a, b, c, d = _seed.T
    # The swarm: a tumbling ring around the big cube.
    spin = 2 * np.pi * (a + t * (0.05 + 0.05 * b))
    radius = 0.9 + 2.6 * c
    swarm = np.column_stack([
        CENTRES[BOOTH, 0] + radius * 1.25 * np.cos(spin),
        -1.7 - 0.7 * d,
        CENTRES[BOOTH, 2] + 0.4 + radius * 0.72 * np.sin(spin) + 0.25 * np.sin(2.1 * t + 9 * b),
    ])
    # They arrive from stage right and leave upwards and outwards.
    arrive = smooth(t, 1.0 + 4.0 * a, 2.6 + 4.0 * a)
    swarm += (1 - arrive)[:, None] * np.column_stack([7 + 3 * b, 0 * a, -1.5 + 2 * c])
    lock = 7.0 + 4.2 * (0.75 * _up + 0.25 * b)  # from the floor up
    w = smooth(t, lock - 1.1, lock)
    # A slip runs through the lower left, then everything snaps back.
    slip = np.exp(-(((_col - 0.22) / 0.2) ** 2 + ((_up - 0.25) / 0.25) ** 2))
    drop = slip * smooth(t, 13.6, 14.6) * (1 - smooth(t, 15.4 + 0.6 * a, 16.4 + 0.6 * a))
    leave = 19.8 + 1.6 * (1 - _up) + 0.7 * a
    out = smooth(t, leave, leave + 1.9)
    fling = np.column_stack([(CENTRES[:, 0] - CENTRES[BOOTH, 0]) * 1.6 + 2 * (b - 0.5), -0.9 * c, 2.5 + 4 * d])
    p = swarm * (1 - w)[:, None] + CENTRES * w[:, None]
    p += drop[:, None] * np.column_stack([0.35 * (b - 0.5), -0.35 + 0 * a, -0.28 * c]) + out[:, None] * fling
    turn = (1 - w) * (2.0 + 5 * d + 1.1 * t * (0.4 + b)) + drop * (1.3 * (c - 0.3)) + out * (3 + 4 * b)
    solid = arrive * (1 - smooth(t, leave + 1.3, leave + 1.9))
    # The big cube never moves; it fades up first and out last.
    p[BOOTH], turn[BOOTH] = CENTRES[BOOTH], 0
    solid[BOOTH] = smooth(t, 0.2, 1.2) * (1 - smooth(t, 23.0, 23.8))
    return p, quaternion(_axis, turn), solid


def settled(scene, t):
    """0..1 for each cube: 1 when it rests exactly on the real one."""
    p, _, solid = pose(scene, t)
    return solid * (1 - np.clip(np.linalg.norm(p - CENTRES, axis=1) / 0.05, 0, 1))
