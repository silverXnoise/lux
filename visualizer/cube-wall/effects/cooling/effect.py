import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, quaternion

ABOUT = "Everything has stopped and the wall cools. The glow dies away unevenly, each kick makes the lights stutter, and each note is a tick from a single cube. For an ending"
LEVEL = 0.55
LASERS = "cooling"
LASER_COLOURS = ((1, 0.55, 0.2), (1, 0.85, 0.6))
KICKS = SNARES = ""
NOTES = "x............... ......x........."
SETTINGS = {
    "warm": 1.0,  # heat as the clip starts
    "warm_end": 0.0,  # and as it ends
    "ticks": 3,  # cubes on each note
    "metal": (1.9, 0.30, 0.04),
    "spark": (2.0, 1.3, 0.6),
}


def ticking(now):
    """[(cube, how bright)] for the last few notes."""
    out = []
    all_ = now.show.beats["notes"]
    for n in range(max(0, now.notes - 3), now.notes):
        ago = now.seconds_in - all_[n]
        if all_[n] >= now.clip.start - 1e-6 and ago < 2.5:
            for k, i in enumerate(np.random.default_rng(n + 9).permutation(N)[:int(now.ticks)]):
                if ago > 0.05 * k:
                    out.append((int(i), float(np.exp(-(ago - 0.05 * k) * 2.4) * 0.8 ** k)))
    return out


def data(now):
    out = np.zeros((N, 4))
    for i, level in ticking(now):
        out[i, 0] = max(out[i, 0], level)
    return out


def uniforms(now):
    return {"heat": now.warm + (now.warm_end - now.warm) * now.done ** 0.6}


def pose(now):
    p, turn = CENTRES.copy(), np.zeros(N)
    for i, level in ticking(now):
        if i != BOOTH:
            p[i, 1] -= 0.22 * level
            turn[i] = 0.12 * level
    return p, quaternion(SWARM_AXIS, turn), np.ones(N)
