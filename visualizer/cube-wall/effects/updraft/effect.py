import numpy as np

from library import BOOTH, CENTRES, HEIGHT, N, RANDOM, WIDTH, quaternion, smooth

ABOUT = "Warm air climbs the wall in long bending streams. The stones in it come loose and ride up on it, and the snare sends a gust"
LEVEL = 0.66
LASERS = "updraft"
LASER_COLOURS = ((1, 0.72, 0.38), (0.55, 0.8, 1))
SETTINGS = {
    "streams": 3,
    "speed": 1.0,  # wall heights in a bar
    "lift": 0.32,  # metres
    "gust": 0.5,  # how much more on a snare
    "wander": 0.5,  # metres they bend
    "warm": (1.65, 0.72, 0.26),
    "cold": (0.12, 0.22, 0.52),
    "land_": 0.0,  # seconds before the end when all of it is home again
}


def middles(now):
    """Where each stream starts on the floor, and its phase."""
    n = int(now.streams)
    r = np.random.default_rng(now.clip.first + 31)
    x = (np.arange(n) + 0.5 + 0.5 * (r.random(n) - 0.5)) / n * WIDTH * 0.92 - WIDTH * 0.46
    return np.column_stack([x, r.random(n) * 6.28, 0.42 + 0.30 * r.random(n), r.random(n) * 9])


def bend(m, z, now):
    t = now.seconds_in
    return m[0] + now.wander * (np.sin(z * 1.15 - t * 0.8 + m[1]) + 0.4 * np.sin(z * 2.3 - t * 1.3 + 2 * m[1])) * (0.25 + 0.75 * np.asarray(z) / HEIGHT)


def uniforms(now):
    return {"clock_": now.seconds_in}


def data(now):
    return middles(now)


def pose(now):
    p = CENTRES.copy()
    x, z = CENTRES[:, 0], CENTRES[:, 2]
    keep = float(smooth(now.span - now.t, 0, now.land_)) if now.land_ else 1.0
    push = (1 + now.gust * np.exp(-now.snare_ago * 3) * min(1.0, now.snare_ago / 0.05) * 1.5) * keep
    amount = np.zeros(N)
    for m in middles(now):
        inside = np.exp(-((x - bend(m, z, now)) / m[2]) ** 2)
        wave = 0.5 + 0.5 * np.sin(2 * np.pi * (now.bar * now.speed - z / HEIGHT * 1.1) + m[3])
        amount = np.maximum(amount, inside * (0.35 + 0.65 * wave))
    amount *= push * np.minimum(1.0, now.t / 0.6)
    p[:, 1] -= now.lift * 2.2 * amount
    p[:, 2] += now.lift * amount * (0.4 + 0.6 * RANDOM[:, 4])
    turn = 0.9 * now.lift * amount * np.sin(now.seconds_in * 1.7 + RANDOM[:, 3] * 6.28)
    p[BOOTH], turn[BOOTH] = CENTRES[BOOTH], 0
    axis = np.column_stack([RANDOM[:, 0] - 0.5, RANDOM[:, 1] * 0.4, np.full(N, 0.6)])
    return p, quaternion(axis / np.linalg.norm(axis, axis=1)[:, None], turn), np.ones(N)
