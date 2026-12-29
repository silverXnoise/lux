import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, SIDE, UP, quaternion, times

ABOUT = "Rain driven sideways in sheets. Each gust crosses the wall as a bank of thin light, and the stones shudder as it goes by. The snare sends a harder one. For a build, it can end with the wind turning in on itself: gusts come faster, and rain, light and stones are drawn toward one place"
LEVEL = 0.6
LASERS = "drizzle"
LASER_COLOURS = ((0.62, 0.78, 1), (0.9, 0.93, 1))
SETTINGS = {
    "bars_each": 1.0,  # for one gust to cross
    "slant": 0.75,  # how far the rain leans
    "heavy": 0.6,  # as the clip starts, 0 to 1
    "heavy_end": 0.6,
    "shudder": 0.22,  # metres
    "gather": 0.0,  # bars at the end in which it is all drawn in, 0 for never
    "across": 0.0,  # where to, and the size of the ring it closes into: the same as an eclipse that follows
    "high": 2.05,
    "size": 1.2,
    "way": 1,  # 1 to the right, -1 to the left
    "light": (1.0, 1.25, 1.55),
}


def drawn(now):
    """How far it has been drawn in, 0 to 1."""
    return min(1.0, max(0.0, 1 - (now.clip.bars - now.bar) / now.gather)) if now.gather else 0.0


def gust(now):
    return (now.bar + now.gather * drawn(now) ** 2) / now.bars_each  # up to three times as fast


def uniforms(now):
    return {"much": now.heavy + (now.heavy_end - now.heavy) * now.done, "gust": gust(now), "drawn": drawn(now), "aim": (now.across, now.high, now.size)}


def pose(now):
    x = SIDE if now.way > 0 else 1 - SIDE
    f = (gust(now) - 0.75 * x - 0.15 * UP + 0.05 * RANDOM[:, 0]) % 1
    k = np.exp(-f * 5) * np.clip(f / 0.05, 0, 1) + 0.6 * np.exp(-now.snare_ago * 4) * RANDOM[:, 1]
    k *= (now.heavy + (now.heavy_end - now.heavy) * now.done) * (np.arange(N) != BOOTH)
    p = CENTRES.copy()
    p[:, 1] -= now.shudder * k * (1 + 0.4 * np.sin(now.t * 23 + 9 * RANDOM[:, 2]))
    p[:, 0] += 0.25 * now.shudder * k * (1 if now.way > 0 else -1)
    turn = quaternion(np.tile([0, 0, 1.0], (N, 1)), 0.5 * k * now.shudder * (1 if now.way > 0 else -1))
    g = drawn(now)
    if g:  # the stones strain toward the ring, those nearest to it most
        d = np.hypot(CENTRES[:, 0] - now.across, CENTRES[:, 2] - now.high)
        out = np.column_stack([CENTRES[:, 0] - now.across, np.zeros(N), CENTRES[:, 2] - now.high]) / np.maximum(d, 0.3)[:, None]
        pull = g ** 2 * np.exp(-np.maximum(0, d - now.size) / 1.6) * (np.arange(N) != BOOTH)
        pull *= 1 + 0.18 * g * np.sin(now.t * 31 + 9 * RANDOM[:, 2])
        p -= out * (0.12 * pull)[:, None]
        p[:, 1] -= 0.45 * pull
        axis = np.column_stack([-out[:, 2], np.zeros(N), out[:, 0]]) + [1e-6, 0, 0]
        turn = times(quaternion(axis / np.linalg.norm(axis, axis=1)[:, None], -0.38 * pull), turn)
    return p, turn, np.ones(N)
