import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, UP, quaternion, smooth

ABOUT = "The earth from a balloon. Fields and a river slide by far below, then cloud, then the edge of the world, bent, with a thin line of air on it and the dark above. The stones hang in it and bob"
LEVEL = 0.68
LASERS = "none"
LASER_COLOURS = ((1, 0.80, 0.50), (0.45, 0.70, 1))
SETTINGS = {
    "high": 0.1,  # how high as the clip starts: 0 just over the fields, 0.45 in the clouds, 1 where the sky is black
    "high_end": 0.3,
    "look": 0.5,  # 0 straight down, 1 at the horizon
    "look_end": 0.6,
    "wind": 1.0,  # how fast the ground goes by
    "turn_": 0.15,  # how far the basket turns in the clip, in radians
    "cloud": 0.55,  # 0 to 1
    "bob": 0.22,  # metres
    "sun": (1.75, 0.95, 0.42),
    "air": (0.22, 0.46, 1.0),
    "land": (0.36, 0.34, 0.16),
}


def uniforms(now):
    k = float(smooth(now.done, 0, 1)) * 0.6 + now.done * 0.4
    high = now.high + (now.high_end - now.high) * k
    look = now.look + (now.look_end - now.look) * k
    alt = 0.75 * np.exp(high * 4.8) + 0.03 * np.sin(now.seconds_in * 0.7)  # in km. Its world is small, so it bends early
    return {"alt": alt, "pitch": -1.45 + 1.35 * look + 0.02 * np.sin(now.seconds_in * 0.43), "gone": now.seconds_in * 0.16 * now.wind,
            "head_": now.turn_ * (now.done - 0.5) + 0.3 * np.sin(now.clip.first), "high_": high}


def pose(now):
    p = CENTRES.copy()
    x, z, t = CENTRES[:, 0], CENTRES[:, 2], now.seconds_in
    wave = np.sin(0.8 * x + 0.9 * t) * np.cos(0.7 * z - 0.55 * t + 0.4 * x)
    push = 0.16 * np.exp(-now.kick_ago * 4.5) * min(1.0, now.kick_ago / 0.03)
    p[:, 1] -= now.bob * (0.9 + wave) + push * (0.4 + UP)
    turn = 0.10 * now.bob / 0.22 * np.cos(0.8 * x + 0.9 * t)
    p[BOOTH], turn[BOOTH] = CENTRES[BOOTH], 0
    return p, quaternion(np.tile([0.0, 0.0, 1.0], (N, 1)), turn), np.ones(N)
