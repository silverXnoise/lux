import numpy as np

from library import BOOTH, CENTRES, FAR, N, RANDOM, SWARM_AXIS, quaternion, smooth

ABOUT = "A light burns in front of the big cube, close to the wall. Every cube that stands out throws a shadow away from it, and the shadows stretch as it flares on each kick"
LEVEL = 0.75
LASERS = "rim"
SETTINGS = {
    "relief": 0.7,  # metres the cubes stand out
    "hover": 1.0,  # metres from the big cube to the light
    "swing": 0.7,  # metres it circles
    "turn": 0.25,  # circles in a measure
    "reach": 1.9,  # metres, how far it lights
    "low_end": 1.0,  # its strength as the clip starts
    "high_end": 1.0,  # and as it ends
    "light": (1.6, 1.75, 1.9),
    "deep": (0.0, 0.0, 0.0),  # the colour of the shadows
}


def ring(now):
    """0 to 1 for each cube: a ring that runs out from the light after each kick."""
    return np.exp(-((FAR - 0.7 - now.kick_ago * 6.5) / 0.6) ** 2) * np.exp(-now.kick_ago * 1.2)


def uniforms(now):
    a = 2 * np.pi * now.show_bar * now.turn
    k = float(np.exp(-now.kick_ago * 5))
    return {"from": (0.2 + now.swing * np.cos(a), -1.45 - now.hover + 0.25 * k, 1.5 + now.swing * np.sin(a) * 0.8),
            "power": (now.low_end + (now.high_end - now.low_end) * now.done) * (0.65 + 0.75 * k)}


def pose(now):
    out = np.where(RANDOM[:, 0] > 0.5, (RANDOM[:, 1] * 0.7 + 0.3), 0) * smooth(FAR, 0.7, 1.4)
    p = CENTRES.copy()
    p[:, 1] -= now.relief * out + 0.45 * ring(now) * (np.arange(N) != BOOTH)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
