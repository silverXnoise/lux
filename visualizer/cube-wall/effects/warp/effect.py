import numpy as np

from library import BOOTH, CENTRES, FAR, N, RANDOM, SWARM_AXIS, quaternion, smooth

ABOUT = "Light speed: stars stretch into lines that pour out of the middle, faster and faster. The cubes shake loose with it. For a build-up"
LEVEL = 0.65
LASERS = "warp"
LASER_COLOURS = ((1, 1, 1), (0.4, 0.7, 1))
LASER_LEVEL = (0.3, 1.0)
KICKS = SNARES = ""
SETTINGS = {
    "slow": 0.35,  # speed at the start
    "fast": 3.2,  # speed at the end
    "cold": (0.2, 0.5, 1.9),
    "hot": (1.6, 0.25, 1.3),
    "shake": 1.0,
}


def uniforms(now):
    x = now.done
    return {"run": now.span * (now.slow * x + (now.fast - now.slow) * x ** 3 / 3), "quick": x ** 2}


def pose(now):
    x = now.done ** 2 * now.shake
    d = (CENTRES - CENTRES[BOOTH]) * [1, 0, 1]
    pump = 0.5 + 0.5 * np.sin(now.t * (6 + 14 * now.done) - FAR * 2.2)
    p = CENTRES + d * 0.07 * x + np.column_stack([np.zeros(N), -0.55 * x * pump * smooth(FAR, 0.5, 2.5), np.zeros(N)])
    return p, quaternion(SWARM_AXIS, 0.30 * x * pump * (RANDOM[:, 1] - 0.5) * (FAR > 0.1)), np.ones(N)
