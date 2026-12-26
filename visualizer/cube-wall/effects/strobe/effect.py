import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, quaternion

ABOUT = "On every hit one hard light flashes from a new side and dies. Each flash finds the stone wall in a different shape"
LEVEL = 0.7
LASERS = "hits"
SETTINGS = {
    "relief": 0.75,  # metres the cubes stand out
    "share": 0.4,  # of the cubes
    "decay": 5.0,  # how fast the light dies
    "light": (1.6, 1.75, 1.9),
    "snare_light": (1.6, 1.75, 1.9),  # its own colour on the snare
}


def depth(n, share):
    r = np.random.default_rng(int(n) + 40).random((N, 2))
    out = np.where(r[:, 0] < share, 0.35 + 0.65 * r[:, 1], 0)
    out[BOOTH] = 0.5 * (n % 2)
    return out


def uniforms(now):
    r = np.random.default_rng(int(now.hits) + 7)
    a = 2.4 * now.hits + r.random() * 0.6  # never twice from the same side
    return {"from": (4.4 * np.cos(a), -2.9 - 0.5 * r.random(), 2.2 + 3.2 * np.sin(a)), "level": float(np.exp(-now.hit_ago * now.decay)),
            "back": float(now.snare_ago <= now.kick_ago)}


def pose(now):
    p = CENTRES.copy()
    p[:, 1] -= now.relief * depth(now.hits, now.share)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
