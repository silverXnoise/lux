import numpy as np

from library import BOOTH, CENTRES, FAR, HALVES, N, RANDOM, SWARM_AXIS, UP, quaternion, smooth

ABOUT = "A few stones each keep a small, low light. They waver, and one by one they go out, or come on. For the quietest parts"
LEVEL = 0.5
LASERS = "none"
KICKS = SNARES = ""
NOTES = "x...............  x..............."
SETTINGS = {
    "lights": 14,  # how many are lit as the clip starts, up to 40
    "lights_end": 14,  # and as it ends
    "waver": 0.35,  # 0 to 1
    "flame": (1.65, 0.98, 0.46),
    "dim": (0.10, 0.12, 0.19),
}
ORDER = np.argsort(RANDOM[:, 3] + 0.9 * UP + 0.02 * FAR + 9.0 * (np.arange(N) == BOOTH))[:40]  # low ones first: they stand the longest


def levels(now):
    """How bright each light is."""
    many = now.lights + (now.lights_end - now.lights) * now.done
    k = np.clip(many - np.arange(len(ORDER)), 0, 1)
    k = np.where((k > 0) & (k < 1), smooth(k, 0.0, 0.5) * (0.55 + 0.45 * np.sin(now.t * 21 + ORDER)), k)  # it gutters before it goes
    slow = np.sin(now.t * (1.1 + 1.3 * RANDOM[ORDER, 0]) + 6.3 * RANDOM[ORDER, 1]) * np.sin(now.t * (2.9 + RANDOM[ORDER, 2]) + ORDER)
    return k * (1 - now.waver * (0.5 + 0.5 * slow)) * (1 + 0.5 * np.exp(-now.note_ago * 1.8))


def data(now):
    p, _, solid = now.pose()  # each light goes where its stone goes
    return np.column_stack([p[ORDER] - np.array([0, 1.0, 0]) * (HALVES[ORDER, 1] + 0.10)[:, None], levels(now) * (solid[ORDER] > 0.6)])


def pose(now):
    p = CENTRES.copy()
    p[ORDER, 1] -= 0.10 * np.minimum(levels(now), 1)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
