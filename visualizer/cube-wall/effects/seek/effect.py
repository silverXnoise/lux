from functools import lru_cache

import numpy as np

from library import BOOTH, CENTRES, HALVES, N, SWARM_AXIS, quaternion, smooth

ABOUT = "A lantern goes looking through the dark. Somewhere ahead there is another light, small and blue. Each time the lantern gets there, on a note, it has gone somewhere else"
LEVEL = 0.62
LASERS = "marks"
LASER_COLOURS = ((1, 0.68, 0.28), (0.25, 0.75, 1))
KICKS = SNARES = ""
NOTES = "x.......x......."
SETTINGS = {
    "reach": 1.45,  # metres the lantern's light carries
    "lean": 0.45,  # metres the stones lean out to look
    "early": 0.75,  # how soon the other light goes: 1 only as the lantern arrives
    "meet": 0.0,  # 1: at the end of the clip it stays, and the two lights meet on the big cube
    "lantern": (2.0, 1.02, 0.36),
    "other": (0.14, 0.72, 1.35),
    "stone_": (0.05, 0.075, 0.15),
}
FRONT = np.array([0, 1.75, 0])


@lru_cache(maxsize=4096)
def place(n, first):
    """Where the other light is after note `n`: a stone, never close to the last one."""
    r = np.random.default_rng([int(n), int(first), 13])
    can = [i for i in range(N) if i != BOOTH and 0.5 < CENTRES[i, 2] < 4.1 and abs(CENTRES[i, 0]) < 3.5]
    left = n % 2
    can = [i for i in can if (CENTRES[i, 0] < -0.5) == bool(left) and (left or CENTRES[i, 0] > 0.8)]
    return can[r.integers(len(can))]


def state(now):
    """(the lantern, the stone with the other light, how bright that is, how close they are)."""
    all_, end = now.show.beats["notes"], now.clip.start + now.span
    n = now.notes
    began = max(now.clip.start, all_[n - 1]) if n else now.clip.start
    due = min(end, all_[n]) if n < len(all_) else end
    last = now.meet > 0 and due >= end - 1e-6
    a = CENTRES[place(n - 1, now.clip.first)]
    goal = BOOTH if last else place(n, now.clip.first)
    x = np.clip((now.seconds_in - began) / max(0.2, due - began), 0, 1)
    s = float(smooth(x, 0, 1)) ** 1.15
    at = a + (CENTRES[goal] - a) * s
    sway = np.array([0.10 * np.sin(now.seconds_in * 2.1), 0, 0.10 * np.sin(now.seconds_in * 3.3) + 0.35 * np.sin(np.pi * s)])
    at = at * [1, 0, 1] - FRONT + sway * (1 - x if last else 1)
    glow = float(smooth(x, 0.0, 0.10)) * (1.0 if last else 1 - float(smooth(x, now.early - 0.12, now.early + 0.10)))
    return at, goal, glow, x


def pose(now):
    at, goal, glow, _ = state(now)
    p = CENTRES.copy()
    d = np.hypot(CENTRES[:, 0] - at[0], CENTRES[:, 2] - at[2])
    p[:, 1] -= now.lean * np.exp(-((d - 0.75) / 0.5) ** 2) * 0.8
    if goal != BOOTH:
        p[goal, 1] = CENTRES[goal, 1] - 0.5 * glow
    p[BOOTH] = CENTRES[BOOTH]
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)


def marks(now):
    at, goal, glow, x = state(now)
    near = int(np.argmin(np.hypot(CENTRES[:, 0] - at[0], CENTRES[:, 2] - at[2])))
    return [(goal, glow, 1), (near, 0.7, 0)]


def data(now):
    at, goal, glow, x = state(now)
    p = now.pose()[0][goal]
    return [(*at, 1), (p[0], p[1] - HALVES[goal, 1] - 0.22, p[2], glow), (goal, x, now.meet, 0)]
