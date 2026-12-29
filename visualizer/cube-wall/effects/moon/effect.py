import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, UP, quaternion, smooth

ABOUT = "A pale round light behind a sky that never clears. It is made of the stones themselves, each one a little nearer to light or dark, and they roll like cloud. On an old wall it shines through where they are gone"
LEVEL = 0.6
LASERS = "orb"
LASER_COLOURS = ((0.95, 0.93, 0.85), (0.55, 0.62, 0.8))
KICKS, SNARES = "x...............", ""
SETTINGS = {
    "size": 1.05,  # metres from its middle to its rim
    "size_end": 1.05,
    "across": 0.0,  # metres from the middle of the wall as the clip starts
    "across_end": 0.0,
    "high": 2.2,  # metres above the floor
    "high_end": 2.2,
    "cloud": 0.6,  # 0 to 1: how much of it is hidden
    "cloud_end": 0.6,
    "drift": 0.5,  # how fast the sky moves
    "blocky": 0.7,  # 0 a smooth picture, 1 one tone for each stone
    "roll": 0.35,  # metres the stones roll with it
    "light": (1.75, 1.66, 1.42),
    "sky": (0.17, 0.22, 0.34),
}


def where(now):
    """(x, z, size) of the light in the flat picture."""
    k = float(smooth(now.done, 0, 1)) * 0.5 + now.done * 0.5
    return (now.across + (now.across_end - now.across) * k, now.high + (now.high_end - now.high) * k, now.size + (now.size_end - now.size) * k)


def uniforms(now):
    return {"at": where(now), "cover": now.cloud + (now.cloud_end - now.cloud) * now.done, "other": now.clip.start % 61}


def pose(now):
    p, t = CENTRES.copy(), now.t * now.drift + now.clip.start % 61
    x, z = CENTRES[:, 0], CENTRES[:, 2]
    wave = 0.5 + 0.5 * np.sin(1.1 * x - 0.9 * t + 0.8 * np.sin(1.3 * z + 0.35 * t)) * np.cos(0.8 * z + 0.4 * t + 0.6 * x)
    p[:, 1] -= now.roll * wave ** 1.5 * 1.6 * (np.arange(N) != BOOTH) * (0.6 + 0.6 * UP)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
