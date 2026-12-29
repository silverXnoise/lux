import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, WIDTH, quaternion, smooth

ABOUT = "Tall, dim shapes cross the wall in a slow line, one step on every beat. Each carries a small low light. The stones lean out as they pass, and nothing is ever clear"
LEVEL = 0.55
LASERS = "none"
KICKS, SNARES = "x...............", ""
SETTINGS = {
    "many": 5,  # how many there are
    "way": 1,  # 1 to the right, -1 to the left
    "stride": 0.42,  # metres for each step
    "every": 1.0,  # beats for each step
    "relief": 0.32,  # metres the stones lean out
    "back": (0.10, 0.135, 0.21),  # the light behind them
    "carried": (1.55, 0.95, 0.48),
}


def walkers(now):
    """(x, height, bob, light) for each: they move, stop, and move again."""
    n = int(now.many)
    beat = now.beat / now.every
    step, x = divmod(beat, 1)
    walk = (step + float(smooth(x, 0.0, 0.62))) * now.stride
    gap = (WIDTH + 2.4) / n
    r = np.random.default_rng(int(now.clip.start * 10)).random((n, 3))
    at = (np.arange(n) * gap + 0.35 * gap * (r[:, 0] - 0.5) + walk) % (WIDTH + 2.4) - WIDTH / 2 - 1.2
    bob = 0.06 * np.sin(np.pi * smooth(x, 0.0, 0.62)) * np.ones(n)
    return np.column_stack([at * (1 if now.way > 0 else -1), 2.5 + 1.1 * r[:, 1], bob, 0.75 + 0.25 * np.sin(now.t * (1.7 + r[:, 2]) + 9 * r[:, 2])])


def data(now):
    return walkers(now)


def pose(now):
    p = CENTRES.copy()
    for x, tall, bob, _ in walkers(now):
        p[:, 1] -= now.relief * np.exp(-((CENTRES[:, 0] - x) / 0.42) ** 2) * smooth(CENTRES[:, 2], tall + 0.2, tall - 0.5) * (np.arange(N) != BOOTH)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
