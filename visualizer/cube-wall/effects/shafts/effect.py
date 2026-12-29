import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, SWARM_AXIS, quaternion, smooth

ABOUT = "Pale light comes down at a slant through a moving sky, in shafts that open and close. Every stone throws a real shadow. It shows best what is left of an old wall"
LEVEL = 0.55
LASERS = "none"
KICKS, SNARES = "x...............", ""
SETTINGS = {
    "from_side": -0.8,  # where the light comes from: -1 left, 1 right
    "from_side_end": -0.4,
    "steep": 0.75,  # how high it stands
    "open": 0.5,  # 0 to 1: how much of the sky is open
    "speed": 0.5,
    "relief": 0.30,  # metres the stones stand out
    "light": (1.55, 1.55, 1.45),
    "shade": (0.10, 0.12, 0.20),
}


def uniforms(now):
    d = np.array([now.from_side + (now.from_side_end - now.from_side) * now.done, -0.75, now.steep])
    return {"sun": d / np.linalg.norm(d), "other": now.clip.start % 47}


def pose(now):
    p = CENTRES.copy()
    k = smooth(now.t, 0, 2.5)
    p[:, 1] -= now.relief * k * np.where(RANDOM[:, 1] > 0.6, (RANDOM[:, 1] - 0.6) / 0.4, 0) * (np.arange(N) != BOOTH)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
