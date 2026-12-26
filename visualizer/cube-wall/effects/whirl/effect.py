import numpy as np

from library import BOOTH, CENTRES, HEIGHT, RANDOM, SWARM_AXIS, WIDTH, quaternion, smooth

ABOUT = "The wall is torn into a whirlwind around the big cube, faster and brighter, and slams home as the clip ends. For a build-up"
LEVEL = 0.6  # brightness when there is no track to follow
LASERS = "fly"
LASER_COLOURS = ((1, 1, 1), (0.3, 0.6, 1))
LASER_LEVEL = (0.15, 1.0)
KICKS = ""
SNARES = ""
SETTINGS = {
    "turns": 2.5,  # how many times it goes round
    "tear": 2.0,  # seconds until every cube is loose
    "slam": 0.30,  # seconds to fly home
    "glow": (0.35, 0.75, 1.7),  # colour of the edges
}


def pose(now):
    r, x = RANDOM, now.done
    loose = smooth(now.t - now.tear * (0.55 * r[:, 0]), 0, 0.45 * now.tear) * (1 - smooth(now.t, now.span - now.slam, now.span - 0.02) ** 2)
    u, v = CENTRES[:, 0] / (WIDTH / 2), CENTRES[:, 2] / (HEIGHT / 2) - 0.9
    angle = np.arctan2(v, u) + 2 * np.pi * now.turns * (0.35 * x + 0.65 * x ** 2.4) * (0.7 + 0.6 * r[:, 1])
    radius = (0.35 + 0.65 * r[:, 2]) * (1.05 - 0.25 * x)
    orbit = np.column_stack([radius * np.cos(angle) * WIDTH / 2, -0.7 - 0.9 * r[:, 3] - 0.3 * np.sin(angle),
                             HEIGHT * (0.45 + 0.5 * radius * np.sin(angle))])
    p = CENTRES + (orbit - CENTRES) * loose[:, None]
    turn = loose * (r[:, 4] - 0.5) * (3 + 26 * x ** 1.6)
    p[BOOTH], turn[BOOTH] = CENTRES[BOOTH], 0
    return p, quaternion(SWARM_AXIS, turn), np.ones(len(p))
