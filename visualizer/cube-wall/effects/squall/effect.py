import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, SIDE, UP, quaternion

ABOUT = "Rain driven sideways in sheets. Each gust crosses the wall as a bank of thin light, and the stones shudder as it goes by. The snare sends a harder one"
LEVEL = 0.6
LASERS = "drizzle"
LASER_COLOURS = ((0.62, 0.78, 1), (0.9, 0.93, 1))
SETTINGS = {
    "bars_each": 1.0,  # for one gust to cross
    "slant": 0.75,  # how far the rain leans
    "heavy": 0.6,  # as the clip starts, 0 to 1
    "heavy_end": 0.6,
    "shudder": 0.22,  # metres
    "way": 1,  # 1 to the right, -1 to the left
    "light": (1.0, 1.25, 1.55),
}


def uniforms(now):
    return {"much": now.heavy + (now.heavy_end - now.heavy) * now.done, "gust": now.bar / now.bars_each}


def pose(now):
    x = SIDE if now.way > 0 else 1 - SIDE
    f = (now.bar / now.bars_each - 0.75 * x - 0.15 * UP + 0.05 * RANDOM[:, 0]) % 1
    k = np.exp(-f * 5) * np.clip(f / 0.05, 0, 1) + 0.6 * np.exp(-now.snare_ago * 4) * RANDOM[:, 1]
    k *= (now.heavy + (now.heavy_end - now.heavy) * now.done) * (np.arange(N) != BOOTH)
    p = CENTRES.copy()
    p[:, 1] -= now.shudder * k * (1 + 0.4 * np.sin(now.t * 23 + 9 * RANDOM[:, 2]))
    p[:, 0] += 0.25 * now.shudder * k * (1 if now.way > 0 else -1)
    return p, quaternion(np.tile([0, 0, 1.0], (N, 1)), 0.5 * k * now.shudder * (1 if now.way > 0 else -1)), np.ones(N)
