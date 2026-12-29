import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, quaternion, smooth

ABOUT = "Black water climbs the wall. Its surface is one pale moving line, thin light wanders below it, and the stones under it come loose and sway"
LEVEL = 0.55
LASERS = "waterline"
LASER_COLOURS = ((0.7, 0.85, 1), (0.4, 0.5, 0.7))
SETTINGS = {
    "level": 0.4,  # metres above the floor as the clip starts
    "level_end": 3.2,  # and as it ends
    "swell": 0.10,  # metres, the waves on it
    "sway": 0.16,  # metres the stones under it move
    "light": (1.15, 1.35, 1.55),
    "deep": (0.055, 0.085, 0.125),
}


def surface(x, now):
    """The height of the water at x. The same as in picture.glsl."""
    top = now.level + (now.level_end - now.level) * float(0.5 * now.done + 0.5 * smooth(now.done, 0, 1))
    t, k = now.t, 1 + 1.6 * np.exp(-now.kick_ago * 1.6)
    return top + now.swell * k * (0.6 * np.sin(1.3 * x + 0.9 * t) + 0.4 * np.sin(2.9 * x - 1.3 * t + 1.0))


def uniforms(now):
    return {"top": now.level + (now.level_end - now.level) * float(0.5 * now.done + 0.5 * smooth(now.done, 0, 1)), "wave": now.swell * (1 + 1.6 * float(np.exp(-now.kick_ago * 1.6)))}


def pose(now):
    under = smooth(surface(CENTRES[:, 0], now) - CENTRES[:, 2], -0.1, 0.9) * (np.arange(N) != BOOTH)
    a = now.t * (0.7 + 0.4 * RANDOM[:, 0]) + 6.3 * RANDOM[:, 1]
    p = CENTRES + (now.sway * under)[:, None] * np.column_stack([0.5 * np.sin(a), -0.9 + 0.6 * np.cos(0.8 * a), 0.45 * np.sin(1.2 * a + 1)])
    axis = np.column_stack([RANDOM[:, 2] - 0.5, 0.5 * np.ones(N), RANDOM[:, 3] - 0.5])
    return p, quaternion(axis / np.linalg.norm(axis, axis=1)[:, None], 0.28 * under * np.sin(0.9 * a)), np.ones(N)
