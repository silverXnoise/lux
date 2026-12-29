import numpy as np

from library import BOOTH, CENTRES, N, quaternion, smooth

ABOUT = "The round light is covered from one side until only its rim burns. Pale streamers reach out of it on each kick, and the stones around it are pushed outward"
LEVEL = 0.65
LASERS = "orb"
LASER_COLOURS = ((1, 0.97, 0.9), (0.5, 0.45, 0.75))
SETTINGS = {
    "size": 1.15,  # metres from its middle to its rim
    "across": 0.0,
    "high": 2.05,
    "cover": 0.0,  # 0 a full round light, 1 fully covered
    "cover_end": 1.0,
    "reach": 1.0,  # how far the streamers go
    "push": 0.55,  # metres
    "light": (1.75, 1.68, 1.50),
    "far": (0.34, 0.26, 0.58),
}


def where(now):
    return now.across, now.high, now.size


def covered(now):
    return now.cover + (now.cover_end - now.cover) * float(smooth(now.done, 0, 0.85))


def uniforms(now):
    return {"at": where(now), "gone": covered(now)}


def pose(now):
    p = CENTRES.copy()
    d = np.hypot(CENTRES[:, 0] - now.across, CENTRES[:, 2] - now.high)
    k = covered(now) ** 3 * np.exp(-((d - now.size - 0.35) / 0.8) ** 2) * (0.45 + 0.75 * np.exp(-now.kick_ago * 2.2)) * (np.arange(N) != BOOTH)
    p[:, 1] -= now.push * k
    out = np.column_stack([CENTRES[:, 0] - now.across, np.zeros(N), CENTRES[:, 2] - now.high]) / np.maximum(d, 0.3)[:, None]
    p += out * (0.10 * k)[:, None]
    axis = np.column_stack([-out[:, 2], np.zeros(N), out[:, 0]]) + [1e-6, 0, 0]
    return p, quaternion(axis / np.linalg.norm(axis, axis=1)[:, None], 0.35 * k), np.ones(N)
