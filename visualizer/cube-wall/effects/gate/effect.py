import numpy as np

from library import BOOTH, CENTRES, N, WIDTH, quaternion

ABOUT = "The wall is two great doors. They begin to swing open, and light comes through. On each kick they slam shut"
LEVEL = 0.68
LASERS = "hits"
LASER_COLOURS = ((1, 1, 1), (0.25, 0.4, 1))
SETTINGS = {
    "open": 0.62,  # radians they would open, given time
    "slow": 1.6,  # seconds: more opens more slowly
    "slam": 0.16,  # seconds to shut. They land on the kick
    "stay": 0,  # 1: the last time, they stay open
    "light": (1.75, 1.8, 1.9),
    "shade": (0.13, 0.21, 0.78),
}


def swing(now):
    """How far open, 0 to 1."""
    k = now.show.beats["kicks"]
    end = now.clip.start + now.span
    k = k[(k > now.seconds_in + 1e-6) & (k < end + 1e-3)]
    next_ = k[0] - now.seconds_in if len(k) else (99.0 if now.stay else end - now.seconds_in)
    ago = min(now.kick_ago, now.t)
    x = 1 - np.exp(-(max(0.0, ago - 0.12) / now.slow) ** 1.4)
    x = x * min(1.0, next_ / now.slam) ** 0.6
    return x + 0.05 * np.exp(-now.kick_ago * 9) * abs(np.sin(now.kick_ago * 24))


def uniforms(now):
    return {"ajar": swing(now)}


def pose(now):
    left = CENTRES[:, 0] < 0.2
    hinge = np.where(left, -WIDTH / 2, WIDTH / 2)
    a = np.where(left, -1, 1) * now.open * swing(now)
    a[BOOTH] = 0
    d = CENTRES - np.column_stack([hinge, np.zeros(N), CENTRES[:, 2]])
    p = np.column_stack([hinge + d[:, 0] * np.cos(a) - d[:, 1] * np.sin(a), d[:, 0] * np.sin(a) + d[:, 1] * np.cos(a), CENTRES[:, 2]])
    p[BOOTH] = CENTRES[BOOTH]
    return p, quaternion(np.array([0, 0, 1.0]), a), np.ones(N)
