import numpy as np

from library import BOOTH, CENTRES, FAR, HALVES, MID, N, RANDOM, SWARM_AXIS, flat, quaternion, smooth

ABOUT = "A black hole with a glowing disc that bends light around it. It drags the cubes in from the edges, spinning, and can swallow the whole wall"
LEVEL = 0.7
LASERS = "horizon"
LASER_COLOURS = ((1, 0.7, 0.35), (1, 1, 1))
KICKS = SNARES = ""
SETTINGS = {
    "size": 0.62,  # radius of the dark middle at the start, in metres
    "size_end": 0.62,  # and at the end
    "eat": 0.0,  # share of the wall it swallows by the end, 1 takes it all
    "lean": 0.13,  # how far the disc tips toward you, in radians
    "roll": -0.22,  # how far it leans to one side
    "speed": 1.0,  # of the disc
    "disc": (1.9, 0.78, 0.22),
    "close": 0.0,  # 1: it shuts to nothing in the last moment
}


def radius(now):
    r = now.size + (now.size_end - now.size) * float(smooth(now.done, 0, 1))
    return r * (1 - now.close * float(smooth(now.t, now.span - 0.45, now.span - 0.05)))


def uniforms(now):
    return {"wide": max(0.01, radius(now))}


_order = np.argsort(np.argsort(-FAR + 0.9 * RANDOM[:, 0])) / N  # the edges go first


def fallen(now):
    """0 to 1 for each cube: how far down it is."""
    when = _order / max(now.eat, 1e-6) * 0.80  # the first ones leave at once, the last ones with time to fall
    s = (now.done ** 1.25 - when) / 0.20
    s[BOOTH] = (now.done - 0.93) / 0.07 if now.eat >= 1 else 0
    return np.clip(s, 0, 1) if now.eat > 0 else np.zeros(N)


def pose(now):
    s = fallen(now)
    d = CENTRES[:, [0, 2]] - CENTRES[BOOTH, [0, 2]]
    a = np.arctan2(d[:, 1], d[:, 0]) + 5.0 * s ** 2 * (0.8 + 0.5 * RANDOM[:, 1])
    r = np.hypot(*d.T) * (1 - s ** 2.2)
    squash = 1 - 0.45 * smooth(s, 0, 0.6)
    p = np.column_stack([CENTRES[BOOTH, 0] + r * np.cos(a), CENTRES[:, 1] - 1.0 * np.sin(np.pi * np.minimum(s * 1.2, 1)) - 0.5 * s,
                         CENTRES[BOOTH, 2] + r * np.sin(a) * squash])
    p[:, 0] += 0.012 * np.sin(now.t * 31 + 9 * RANDOM[:, 2]) * (now.eat > 0) * now.done  # the ones that are left tremble
    p[BOOTH] = CENTRES[BOOTH]
    wide = max(0.05, radius(now))
    solid = np.where(s > 0, smooth(r, 0.55 * wide, 1.15 * wide), 1.0)  # gone once they cross the edge
    solid[BOOTH] = 1 - s[BOOTH]
    return p, quaternion(SWARM_AXIS, s ** 1.4 * (5 + 6 * RANDOM[:, 3]) * (FAR > 0.1)), solid
