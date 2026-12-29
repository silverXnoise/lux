import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, WIDTH, quaternion

ABOUT = "Long threads of light sag across the wall. The melody makes them tremble and swell, and their light runs down the stone below them. Best with a track"
LEVEL = 0.55
LASERS = "threads"
LASER_COLOURS = ((0.95, 0.92, 0.82), (0.55, 0.45, 0.8))
KICKS, SNARES = "x...............", ""
SETTINGS = {
    "threads": 5,  # 1 to 8
    "sag": 0.35,  # metres
    "tremble": 0.20,  # metres
    "pull": 0.30,  # metres the stones near them come out
    "light": (1.55, 1.45, 1.2),
    "runs": (0.42, 0.28, 0.62),  # the light that runs down
}


def voice(now, late=0.0):
    """The melody, a little smoothed, 0 to 1."""
    if not now.show.track:
        return 0.5 + 0.4 * np.sin(1.7 * (now.t - late))
    return float(np.mean([now.show.sound(max(0.0, now.seconds_in - late - k / 30))[1] for k in range(6)]))


def lines(now):
    """(height, how hard it trembles, how it swings, brightness) of every thread. Each hears the melody later than the one above it."""
    n = int(now.threads)
    out = []
    for k in range(n):
        v = voice(now, 0.24 * k)
        out.append((4.25 - 3.7 * (k + 0.5) / n + 0.10 * np.sin(0.5 * now.t + 2 * k), now.tremble * v ** 1.4, 2 * np.pi * (1.3 + 0.17 * k) * now.t + k, 0.18 + 0.95 * v ** 1.5))
    return np.array(out)


def at(x, one, now):
    """The height of a thread at x. The same as in picture.glsl."""
    z, much, swing, _ = one
    u = x / WIDTH + 0.5
    return z - now.sag * 4 * u * (1 - u) + much * (0.6 * np.sin(np.pi * 3 * u) * np.sin(swing) + 0.4 * np.sin(np.pi * 7 * u) * np.sin(1.7 * swing))


def data(now):
    return lines(now)


def pose(now):
    p = CENTRES.copy()
    for one in lines(now):
        p[:, 1] -= now.pull * one[3] * np.exp(-((CENTRES[:, 2] - at(CENTRES[:, 0], one, now)) / 0.24) ** 2) * (np.arange(N) != BOOTH)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
