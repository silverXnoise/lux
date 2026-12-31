import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, half_turn, pick, quaternion

ABOUT = "Every stone is a scrap of something else: a few lit windows, a bit of sky, hatching, an ember, a line of rain. On each hit some of them turn over and are something new"
LEVEL = 0.66
LASERS = "marks"
LASER_COLOURS = ((1, 0.62, 0.3), (0.35, 0.95, 0.8))
SETTINGS = {
    "share": 0.55,  # how many stones carry a scrap as the clip starts, 0 to 1. The rest are bare
    "share_end": 0.75,
    "swaps": 0.16,  # how many turn over on each hit
    "seconds": 0.32,  # for a turn
    "relief": 0.5,  # metres the lit ones stand out
    "one": (1.55, 0.62, 0.24),
    "two": (0.20, 0.72, 0.60),
    "three": (1.15, 1.05, 0.88),
}
BACK = 36  # hits a stone remembers


def turns(now):
    """For every stone: how many times it has turned over, and how far the last turn has come."""
    at = now.show.beats["hits"]
    count, w = np.zeros(N), np.ones(N)
    for n in range(max(0, now.hits - BACK), now.hits):
        if at[n] < now.clip.start - 1e-6:
            continue
        chosen = pick(n + 3 * now.clip.first, now.swaps)
        count += chosen
        w[chosen] = min(1.0, (now.seconds_in - at[n]) / now.seconds)
    return count, w


def data(now):
    count, w = turns(now)
    seen = count - (w < 0.5)  # it changes when it is edge-on
    share = now.share + (now.share_end - now.share) * now.done
    on = (RANDOM[:, 0] * 0.97 + 0.618034 * seen + 0.13 * now.clip.first) % 1 < share
    fresh = np.where(w < 1, 1.0, 0.0) * on
    return np.column_stack([on, seen + 7 * now.clip.first, fresh, w])


def pose(now):
    d = data(now)
    _, w = turns(now)
    k = 1 - (1 - w) ** 3
    p = CENTRES.copy()
    p[:, 1] -= now.relief * d[:, 0] * (0.25 + 0.75 * RANDOM[:, 1]) + 0.5 * np.sin(np.pi * k)
    a = half_turn(k)
    a[BOOTH], p[BOOTH, 1] = 0, CENTRES[BOOTH, 1]
    upright = RANDOM[:, 2] > 0.5
    return p, quaternion(np.where(upright[:, None], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]), a), np.ones(N)


def marks(now):
    d = data(now)
    k = d[:, 2] * np.exp(-now.hit_ago * 3)
    return [(int(i), float(k[i]), int(d[i, 1]) % 2) for i in np.argsort(-k)[:16] if i != BOOTH]
