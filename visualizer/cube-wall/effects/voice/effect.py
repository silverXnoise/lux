import numpy as np

ABOUT = "The track itself, drawn as one bright line across the wall like a heart monitor. Noise tears it apart. Needs a track"
LEVEL = 0.6
LASERS = "voice"
LASER_COLOURS = ((1, 1, 1), (0.3, 0.8, 1))
KICKS = SNARES = ""
SETTINGS = {
    "height": 1.5,  # metres the line swings
    "copies": 1,  # softer copies above and below
    "one": (0.25, 0.9, 1.9),
    "two": (1.8, 0.08, 0.7),
}


def shape(now, points=250):
    w = np.tanh(now.show.wave(now.seconds_in, points, 0.007) * 1.5)
    return w * np.sin(np.linspace(0, np.pi, points)) ** 0.5


def data(now):
    n = shape(now)
    return np.column_stack([n, np.roll(n, 6), np.roll(n, -6), n * 0])
