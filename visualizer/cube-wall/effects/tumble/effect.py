import numpy as np

from library import BOOTH, CENTRES, HALVES, N, RANDOM, UP, WAY, quaternion, smooth

ABOUT = "The wall jolts, topples from the top and lands in a heap. Give it at least 5 seconds"
LEVEL = 0.5  # brightness when there is no track to follow
LASERS = "fly"
LASER_COLOURS = ((1, 1, 1), (0.55, 0.8, 1))
LASER_LEVEL = (1, 0)  # they fade as the light goes
FLASH = 2.4
KICKS = "x"
SNARES = ""


def pose(now):
    s = now.t
    a, b, c, d = RANDOM[:, :4].T
    go = 0.35 + 1.7 * (1 - UP) + 1.1 * a  # when each cube lets go
    go[BOOTH] = 2.5
    fall = np.maximum(0.0, s - go)
    p = CENTRES + WAY * 0.10 * np.exp(-s * 5) * np.cos(s * 38)
    p[BOOTH] = CENTRES[BOOTH]
    p = p + np.column_stack([(b - 0.5) * 1.1 * fall, -0.9 * (1 - np.exp(-1.6 * fall)), -2.4 * fall ** 2])
    rest = HALVES[:, 2] + 0.75 * c * (np.arange(N) != BOOTH)  # where it lands in the heap
    landed = np.sqrt(np.maximum(0.0, CENTRES[:, 2] - rest) / 2.4)
    after = np.maximum(0.0, fall - landed)
    p[:, 2] = np.where(fall >= landed, rest + 0.16 * np.abs(np.sin(7 * after)) * np.exp(-4 * after), p[:, 2])
    spin = 0.5 * fall + 2.6 * np.minimum(fall, landed) ** 2 * (0.5 + d)
    lean = np.column_stack([np.ones(N), 0.25 * (a - 0.5), 0.8 * (b - 0.5)])
    lean /= np.linalg.norm(lean, axis=1)[:, None]
    spin[BOOTH] = 0.35 * smooth(fall[BOOTH], 0, 0.9)
    solid = 1 - smooth(s, now.span - 1.3 + 0.6 * c, now.span - 0.65 + 0.6 * c)
    return p, quaternion(lean, spin), solid
