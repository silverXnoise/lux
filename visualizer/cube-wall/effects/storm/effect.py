import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, UP, quaternion

ABOUT = "A black sky, low and heavy, rolls over the wall. Lightning goes off inside the clouds on every hit, and part of the sky stays dark, as if something were in the way"
LEVEL = 0.6
LASERS = "bolt"
LASER_COLOURS = ((0.85, 0.92, 1), (0.6, 0.7, 0.85))
SETTINGS = {
    "speed": 0.5,  # how fast the clouds move
    "low": 0.0,  # 0 to 1: how far they hang down the wall
    "low_end": 0.35,  # and as the clip ends
    "shape": 0.8,  # 0 to 1: how much of the light something up there keeps out
    "size": 1.0,  # of the part that stays dark
    "forks": 0.0,  # 0 to 1: how bright the lightning bolts are
    "flare": (1.7, 1.85, 2.1),
    "glow": (0.20, 0.23, 0.27),  # the clouds between flashes
}


def where(now):
    """Where the last lightning went off."""
    r = np.random.default_rng(int(now.hits) + 21)
    return float(r.uniform(-3.0, 3.0)), float(r.uniform(2.9, 4.6))


def flicker(now):
    """Lightning: a flash, a gap, and a longer one."""
    x = now.hit_ago
    return float(np.exp(-x * 26) + 0.9 * np.exp(-max(0.0, x - 0.085) * 6.5) * (x > 0.085))


def uniforms(now):
    return {"other": now.clip.start % 97, "at": where(now), "zap": flicker(now), "hang": now.low + (now.low_end - now.low) * now.done}


def pose(now):
    """The top of the wall leans out with the clouds."""
    p = CENTRES.copy()
    roll = 0.5 + 0.5 * np.sin(CENTRES[:, 0] * 1.1 - now.t * 0.9 + 2.2 * UP)
    p[:, 1] -= 0.55 * np.clip(UP * 1.6 - 0.5, 0, 1) * roll * (np.arange(N) != BOOTH)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
