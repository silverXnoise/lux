import numpy as np

from library import BOOTH, CENTRES, COL, SEED, UP, quaternion, smooth, SWARM_AXIS

ABOUT = "Loose cubes swarm in, build the wall, slip, rebuild and scatter"
LASERS = "fly"
LASER_COLOURS = ((1, 1, 1), (0.55, 0.8, 1))


def pose(now):
    t = 24 * now.done  # a 24-second script, stretched over the clip
    a, b, c, d = SEED.T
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
    lock = 7.0 + 4.2 * (0.75 * UP + 0.25 * b)  # from the floor up
    w = smooth(t, lock - 1.1, lock)
    # A slip runs through the lower left, then everything snaps back.
    slip = np.exp(-(((COL - 0.22) / 0.2) ** 2 + ((UP - 0.25) / 0.25) ** 2))
    drop = slip * smooth(t, 13.6, 14.6) * (1 - smooth(t, 15.4 + 0.6 * a, 16.4 + 0.6 * a))
    leave = 19.8 + 1.6 * (1 - UP) + 0.7 * a
    out = smooth(t, leave, leave + 1.9)
    fling = np.column_stack([(CENTRES[:, 0] - CENTRES[BOOTH, 0]) * 1.6 + 2 * (b - 0.5), -0.9 * c, 2.5 + 4 * d])
    p = swarm * (1 - w)[:, None] + CENTRES * w[:, None]
    p += drop[:, None] * np.column_stack([0.35 * (b - 0.5), -0.35 + 0 * a, -0.28 * c]) + out[:, None] * fling
    turn = (1 - w) * (2.0 + 5 * d + 1.1 * t * (0.4 + b)) + drop * (1.3 * (c - 0.3)) + out * (3 + 4 * b)
    solid = arrive * (1 - smooth(t, leave + 1.3, leave + 1.9))
    # The big cube never moves; it fades up first and out last.
    p[BOOTH], turn[BOOTH] = CENTRES[BOOTH], 0
    solid[BOOTH] = smooth(t, 0.2, 1.2) * (1 - smooth(t, 23.0, 23.8))
    return p, quaternion(SWARM_AXIS, turn), solid
