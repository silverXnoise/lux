import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, UP, quaternion, smooth

ABOUT = "Something passes overhead, and it is never shown. The dim sky goes out from the top down, and the cubes are pushed aside where it moves"
LEVEL = 0.5
LASERS = "none"
KICKS, SNARES = "x...............", ""
SETTINGS = {
    "above": 1.6,  # metres above the wall as the clip starts
    "above_end": 0.0,  # and as it ends: lower is darker and closer
    "side": -3.5,  # metres from the middle where it starts
    "side_end": 3.5,  # and where it has gone by the end
    "crowd": 0.40,  # metres the cubes near it are pushed
    "sky": (0.31, 0.35, 0.40),
}


def where(now):
    k = float(smooth(now.done, 0, 1))
    return now.side + (now.side_end - now.side) * now.done, now.above + (now.above_end - now.above) * k


def uniforms(now):
    x, down = where(now)
    return {"past": x, "down": down, "other": now.clip.start % 97}  # another sky in each clip


def push(now):
    """No shape, only its weight: a slow swell that follows it, strongest at the top."""
    x, down = where(now)
    d = CENTRES[:, 0] - x + 0.5 * np.sin(UP * 4 + now.t * 0.6)
    return np.exp(-(d / 1.5) ** 2) * np.clip(UP * 1.5 - 0.25 - 0.35 * down, 0, 1)


def data(now):
    return np.column_stack([push(now), np.zeros((N, 3))])


def pose(now):
    p, near = CENTRES.copy(), push(now)
    shiver = 1 + 0.35 * np.sin(now.t * 5.0 + CENTRES[:, 0] * 3 + UP * 9) * np.exp(-now.kick_ago * 3)
    free = np.arange(N) != BOOTH
    p[:, 1] -= now.crowd * 2.0 * near * shiver * free
    return p, quaternion(SWARM_AXIS, 0.16 * near * np.sin(now.t * 0.9 + CENTRES[:, 0] * 2) * free), np.ones(N)
