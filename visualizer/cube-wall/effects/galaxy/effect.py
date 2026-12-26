import numpy as np

from library import BOOTH, CENTRES, FAR, N, RANDOM, SWARM_AXIS, quaternion, rings, smooth

ABOUT = "A crash zoom through one galaxy into the next. Every kick punches the view further in"
LEVEL = 0.7
LASERS = "warp"
LASER_COLOURS = ((1, 1, 1), (0.7, 0.4, 1))
SETTINGS = {
    "drift": 0.10,  # galaxies a second, all the time
    "punch": 0.35,  # galaxies on each kick
    "rush": 0.0,  # galaxies more by the end of the clip, faster and faster
    "first": 0.0,  # where the journey starts: use another number for other galaxies
    "push": 0.35,  # metres the cubes jump out on a kick
}


def zoom(now):
    before = np.array([k for k in now.show.beats["kicks"] if now.clip.start - 1e-6 <= k <= now.seconds_in])
    jumps = float(np.sum(1 - np.exp(-(now.seconds_in - before) * 7))) if len(before) else 0.0
    return now.first + now.drift * now.t + now.punch * jumps + now.rush * now.done ** 3


def speed(now):
    return (zoom(now) - zoom(now.before(0.04))) / 0.04 if now.t > 0.05 else float(now.drift)


def uniforms(now):
    return {"zoom": zoom(now), "fast": min(3.0, speed(now))}


def pose(now):
    s = np.minimum(1.4, speed(now))
    out = rings(now, 9.0, 0.7, 0.25) * now.push + 0.10 * s * RANDOM[:, 0] * (now.push > 0)
    p = CENTRES + (CENTRES - CENTRES[BOOTH]) * [1, 0, 1] * (0.05 * s * smooth(FAR, 0, 4))[:, None]  # it swells as it dives
    p[:, 1] -= out
    p[BOOTH] = CENTRES[BOOTH]
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
