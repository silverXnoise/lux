import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, SWARM_AXIS, UP, quaternion, smooth

ABOUT = "The ground falls away. Every cube comes loose and hangs weightless over a sea of cloud, turning slowly, and settles back as the clip ends"
LEVEL = 0.6
LASERS = "float"
LASER_COLOURS = ((1, 0.6, 0.75), (0.5, 0.75, 1))
SETTINGS = {
    "rise": 0.45,  # metres they drift apart
    "turn": 0.16,  # turns a bar
    "loose": 0.8,  # seconds to come loose
    "land": 1.5,  # seconds to settle again at the end
    "cloud": (0.20, 0.34, 1.35),
    "light": (1.9, 0.55, 0.55),  # from below
}


def slack(now):
    k = smooth(now.t - 0.35 * RANDOM[:, 0] * now.loose, 0, now.loose)
    if now.land:
        k = k * (1 - smooth(now.t - now.span + now.land * (0.75 + 0.25 * UP), 0, now.land * 0.75) ** 2)
    return k


def pose(now):
    k = slack(now)
    t = now.t
    drift = np.column_stack([np.sin(t * 0.5 + RANDOM[:, 1] * 6.3) - np.sin(RANDOM[:, 1] * 6.3) * np.exp(-t),
                             -1.1 - 0.6 * np.sin(t * 0.4 + RANDOM[:, 2] * 6.3),
                             0.35 + np.sin(t * 0.62 + RANDOM[:, 3] * 6.3) * 0.9])
    spread = (CENTRES - CENTRES[BOOTH]) * [0.22, 0, 0.12]
    p = CENTRES + (drift * now.rise + spread) * k[:, None]
    p[:, 1] -= 0.10 * np.exp(-now.kick_ago * 5) * k
    turn = k * 2 * np.pi * now.turn * (t / now.BAR + 0.4) * (0.5 + RANDOM[:, 4])
    p[BOOTH] = CENTRES[BOOTH] + [0, -0.3 * k[BOOTH], 0.18 * k[BOOTH] * np.sin(t * 0.8)]
    turn[BOOTH] = 0.10 * k[BOOTH] * np.sin(t * 0.55)
    return p, quaternion(SWARM_AXIS, turn), np.ones(N)
