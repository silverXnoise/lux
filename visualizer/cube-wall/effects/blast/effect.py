import numpy as np

from library import BOOTH, CENTRES, FAR, N, RANDOM, SWARM_AXIS, WAY, quaternion, smooth

ABOUT = "The wall is blown apart from inside on the first beat, hangs there, and is sucked back in slowly until it slams shut as the clip ends"
LEVEL = 0.8
LASERS = "float"
SETTINGS = {
    "force": 1.0,  # how far the cubes fly
    "turn": 0.6,  # turns
    "slam": 0.12,  # seconds to close at the end
    "fire": (1.9, 0.38, 0.05),  # what is inside
    "light": (1.4, 1.6, 1.8),
}


def out(now):
    """0 whole, 1 blown apart."""
    left = now.span - now.t
    k = (1 - np.exp(-now.t * 9)) * (1 - 0.62 * smooth(now.t, 0.1, now.span) ** 1.4)
    return float(k * (1 - max(0.0, 1 - left / now.slam) ** 2) if left < now.slam else k)


def uniforms(now):
    return {"heat": float(np.exp(-now.t * 1.1) + 0.30 * np.exp(-now.kick_ago * 5))}


def pose(now):
    k = out(now) * now.force
    d = CENTRES - CENTRES[BOOTH]
    d /= np.maximum(np.linalg.norm(d, axis=1), 0.4)[:, None]
    near = np.exp(-FAR * 0.28)
    p = CENTRES + d * [1.25, 0, 1.0] * (k * near * (0.6 + 0.8 * RANDOM[:, 0]))[:, None]
    p[:, 1] -= k * near * (0.6 + 1.8 * RANDOM[:, 1])
    p += WAY * 0.18 * k
    p[:, 2] = np.maximum(p[:, 2], 0.12)
    p[BOOTH] = CENTRES[BOOTH] + [0, -0.4 * k, 0]
    turn = 2 * np.pi * now.turn * k * (RANDOM[:, 2] - 0.5) * 2 * near ** 0.5
    turn[BOOTH] = 0.25 * k
    return p, quaternion(SWARM_AXIS, turn), np.ones(N)
