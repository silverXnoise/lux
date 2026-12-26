import numpy as np

from library import CENTRES, N, SWARM_AXIS, UP, pick, quaternion

ABOUT = "The breathing fog, and a few cubes that spark and twitch on each note. For clicks without drums"
LEVEL = 0.2  # brightness when there is no track to follow
LASERS = None
KICKS = ""
SNARES = ""
NOTES = "x...x.....x.x..."
SETTINGS = {
    "breath_bars": 2,
    "share": 0.10,  # how many cubes spark on each note
    "spark": (0.55, 0.85, 1.6),  # their colour
}


def pose(now):
    k = np.exp(-now.note_ago * 7) * pick(now.notes, now.share)
    p = CENTRES - np.array([0, 1.0, 0]) * (0.30 * k)[:, None]
    return p, quaternion(SWARM_AXIS, 0.35 * k * np.cos(now.note_ago * 40) * (0.5 + UP)), np.ones(N)
