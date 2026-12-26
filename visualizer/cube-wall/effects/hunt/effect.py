import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, quaternion

ABOUT = "A narrow light comes down from something overhead and searches the wall. It stops, jumps to a new spot on each snare, and the cubes shrink back from it"
LEVEL = 0.65
LASERS = "hunt"
LASER_COLOURS = ((1, 0.06, 0.02), (0.8, 0.86, 0.95))
SETTINGS = {
    "lights": 1,  # up to 3
    "wide": 0.62,  # metres across the pool of light
    "relief": 0.5,  # metres the cubes stand out in the dark
    "light": (1.7, 1.85, 2.0),
}


def spots(now):
    """Where each light rests on the wall, x and z."""
    out = []
    s = 1 - (1 - min(1.0, now.snare_ago / 0.22)) ** 3
    for k in range(3):
        a, b = (np.random.default_rng([int(max(0, n)), k, 5]).uniform([-3.2, 0.4], [3.2, 3.6]) for n in (now.snares - 1, now.snares))
        w = now.t + 2.1 * k
        out.append(a + (b - a) * s + [0.35 * np.sin(w * 1.7), 0.22 * np.sin(w * 2.3)])
    return np.array(out)


def uniforms(now):
    p = spots(now)
    return {"one": tuple(p[0]), "two": tuple(p[1]), "three": tuple(p[2])}


def pose(now):
    f = CENTRES[:, [0, 2]]
    near = np.zeros(N)
    for s in spots(now)[:int(now.lights)]:
        near = np.maximum(near, np.exp(-(np.linalg.norm(f - s, axis=1) / (now.wide * 1.2)) ** 2))
    r = np.random.default_rng(4).random(N)
    p = CENTRES.copy()
    p[:, 1] -= now.relief * np.where(r > 0.4, r, 0) * (1 - near) * (np.arange(N) != BOOTH)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
