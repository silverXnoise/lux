import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, SWARM_AXIS, quaternion

ABOUT = "A lamp is carried past a pierced screen, and its stars and crosses slide over the wall, near and far. Each note lights one star more"
LEVEL = 0.68
LASERS = "lattice"
LASER_COLOURS = ((1, 0.70, 0.30), (0.20, 0.62, 1))
NOTES = "x...x...x...x..."
SETTINGS = {
    "size": 1.0,  # metres from star to star when the lamp is far away
    "near": 0.35,  # how much bigger they get as it comes close, 0 to 1
    "bars_each": 4.0,  # for the lamp to go there and back
    "turn_": 0.12,  # how far the screen swings, in radians
    "swell": 0.12,  # how far a kick opens it
    "relief": 0.35,
    "lamp_": (1.85, 0.92, 0.34),
    "sky": (0.05, 0.20, 0.42),
    "crosses": 0.35,  # how much light the crosses let through
}


def lamp(now):
    """(x, z of the lamp, size of a star, turn)."""
    a = 2 * np.pi * now.bar / now.bars_each + now.clip.first
    size = now.size * (1 + now.near * (0.5 - 0.5 * np.cos(a * 0.5 + 1)) + now.swell * np.exp(-now.kick_ago * 4) * min(1.0, now.kick_ago / 0.04))
    return 2.6 * np.sin(a * 0.5), 2.3 + 0.8 * np.sin(a * 0.31 + 2), size, now.turn_ * np.sin(a * 0.25)


def uniforms(now):
    x, z, size, turn = lamp(now)
    return {"at": (x, z, size), "swing": turn}


def lit(now):
    """The stars the last notes have lit: [(column, row, how bright)]."""
    out, all_ = [], now.show.beats["notes"]
    for n in range(max(0, now.notes - 6), now.notes):
        if all_[n] < now.clip.start - 1e-6:
            continue
        r = np.random.default_rng([int(n), 77])
        ago = now.seconds_in - all_[n]
        out.append((int(r.integers(-3, 4)), int(r.integers(-1, 3)), float(np.exp(-ago * 1.5) * min(1, ago / 0.04))))
    return out


def data(now):
    return [(*s, 0) for s in lit(now)] or [(99, 99, 0, 0)]


def pose(now):
    p = CENTRES.copy()
    x, z, *_ = lamp(now)
    d = np.hypot(CENTRES[:, 0] - x, CENTRES[:, 2] - z)
    p[:, 1] -= now.relief * (0.25 + RANDOM[:, 1]) * np.exp(-(d / 1.9) ** 2) + 0.10 * np.exp(-now.kick_ago * 5) * RANDOM[:, 3]
    p[BOOTH] = CENTRES[BOOTH]
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
