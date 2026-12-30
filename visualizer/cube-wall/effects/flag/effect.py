import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, SWARM_AXIS, quaternion

ABOUT = "Stripes and a dark corner full of lights, too big for the wall. They turn, slowly, until they hang upside down. Every stone turns its own piece a little late, so the flag comes apart on the way and is whole again when it stops"
LEVEL = 0.7
LASERS = "none"
SETTINGS = {
    "first": 0.06,  # when it starts to turn, 0 to 1 through the clip
    "last": 0.92,  # and when it has settled
    "turn": 0.5,  # how far round: 0.5 is upside down
    "late": 1.6,  # seconds the last stones are behind
    "billow": 0.22,  # metres
    "stripe": (0.52, 0.018, 0.012),
    "pale": (0.50, 0.56, 0.68),
    "corner": (0.016, 0.03, 0.20),
    "star": (1.5, 1.6, 1.8),
}
MIDDLE = np.array([0.0, 2.24])


def angle(now, late=0.0):
    a, b = now.first * now.span, now.last * now.span
    t = now.t - late
    s = np.clip((t - a) / (b - a), 0, 1)
    swing = 0.045 * np.sin((t - b) * 1.9) * np.exp(-np.maximum(t - b, 0) / 1.6) * (t > b)  # it is heavy
    return 2 * np.pi * now.turn * s * s * (3 - 2 * s) + swing


def data(now):
    """Every stone's own angle."""
    out = np.zeros((N, 4))
    out[:, 0] = angle(now, now.late * RANDOM[:, 1])
    return out


def uniforms(now):
    return {"whole": angle(now)}


def pose(now):
    a = angle(now, now.late * RANDOM[:, 1])
    q = CENTRES[:, [0, 2]] - MIDDLE
    x = q[:, 0] * np.cos(a) - q[:, 1] * np.sin(a)  # along the stripes
    z = q[:, 0] * np.sin(a) + q[:, 1] * np.cos(a)
    kick = np.exp(-now.kick_ago * 4)
    p = CENTRES.copy()
    p[:, 1] -= now.billow * (1 + np.sin(1.25 * x + 0.35 * z - 1.5 * now.t)) * (0.8 + 0.5 * kick)
    p[BOOTH] = CENTRES[BOOTH]
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
