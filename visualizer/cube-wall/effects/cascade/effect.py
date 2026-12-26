import numpy as np

from library import BOOTH, CELL, CENTRES, N, SWARM_AXIS, WIDTH, quaternion

ABOUT = "The columns jump one after another, like a hand run along piano keys, and flash as they land"
LASERS = "fly"
SETTINGS = {
    "steps": 16,  # how many columns go in a bar
    "jump": 0.75,  # metres
    "back": 1,  # 1: it runs back again in the next bar
    "key": (0.15, 1.1, 1.5),
    "land": (1.7, 0.5, 0.1),
}
_col = np.round((CENTRES[:, 0] + WIDTH / 2) / CELL - 0.5).astype(int)


def ago(now):
    """Seconds since each cube's column was struck."""
    turn, x = divmod(now.bar, 1)
    out = np.full(N, 99.0)
    for back in (0, 1):
        t = turn - back
        if t < 0:
            continue
        c = 18 - _col if now.back and int(t) % 2 else _col
        when = (t + c / 19 * 19 / max(19, now.steps)) if now.steps >= 19 else t + (c / 18) * (1 - 1 / now.steps)
        a = (now.bar - when) * now.BAR
        out = np.where((a >= 0) & (a < out), a, out)
    return out


def data(now):
    return np.column_stack([np.minimum(ago(now), 99), np.zeros((N, 3))])


def pose(now):
    a = ago(now)
    s = np.clip(a / 0.34, 0, 1)
    p = CENTRES - np.outer(np.sin(np.pi * s) ** 0.8, [0, now.jump, 0])
    p[BOOTH] = CENTRES[BOOTH] - [0, 0.25 * np.sin(np.pi * s[BOOTH]), 0]
    turn = np.pi / 2 * s * (a < 0.34)
    turn[BOOTH] = 0
    return p, quaternion(np.tile([1.0, 0, 0], (N, 1)), turn), np.ones(N)
