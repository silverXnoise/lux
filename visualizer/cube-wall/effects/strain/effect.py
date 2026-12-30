import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, SWARM_AXIS, quaternion

ABOUT = "The wall is under load, and the load can be seen. Bands of light crowd round each place that is pressed, the way stress shows in clear plastic, and break at every cube. Each kick presses harder"
LEVEL = 0.6
LASERS = "marks"
LASER_COLOURS = ((1, 0.55, 0.1), (0.2, 0.9, 0.85))
SETTINGS = {
    "loads": 3,  # places that are pressed, up to 6
    "press": 0.5,  # how hard as the clip starts
    "press_end": 0.9,  # and as it ends. More gives more bands
    "jolt": 0.5,  # what each kick adds
    "bands": 1.0,  # more is finer
    "wander": 0.25,  # metres the places drift
    "one": (1.9, 0.66, 0.10),
    "two": (0.06, 0.50, 0.53),
}


def loads(now):
    """[(x, z, how hard, which way it leans)]"""
    r = np.random.default_rng(now.clip.first + 21)
    n = int(now.loads)
    x = (np.linspace(-3.1, 3.1, n) if n > 1 else np.array([1.2])) + r.uniform(-0.4, 0.4, n)
    z, lean = r.uniform(0.7, 3.6, n), r.uniform(-0.9, 0.9, n)
    hard = now.press + (now.press_end - now.press) * now.done
    mine = np.where(np.arange(n) == now.kicks % n, 1.0, 0.35)  # the kicks go round them
    ring = np.exp(-now.kick_ago * 3.4) * (0.8 + 0.2 * np.cos(now.kick_ago * 30))
    w = now.t * 0.5 + np.arange(n) * 2.1
    return np.column_stack([x + now.wander * np.sin(w), z + now.wander * np.cos(w * 0.8), hard * (0.75 + 0.25 * np.sin(w * 1.3)) + now.jolt * ring * mine, lean])


def near(now):
    """How hard every cube is pressed, 0 to about 1."""
    k = np.zeros(N)
    for x, z, hard, _ in loads(now):
        k += hard * np.exp(-(np.hypot(CENTRES[:, 0] - x, CENTRES[:, 2] - z) / 0.75) ** 2)
    return k


def data(now):
    return loads(now)


def marks(now):
    k = near(now)
    return [(i, min(1.0, k[i])) for i in np.argsort(-k)[:10] if k[i] > 0.45]


def pose(now):
    k = near(now) * (np.arange(N) != BOOTH)
    p = CENTRES.copy()
    p[:, 1] += 0.35 * k - 0.12 * np.exp(-now.kick_ago * 6) * RANDOM[:, 0]
    return p, quaternion(SWARM_AXIS, 0.22 * np.minimum(k, 1.2) * (RANDOM[:, 1] - 0.5)), np.ones(N)
