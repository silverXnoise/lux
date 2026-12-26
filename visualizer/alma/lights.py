"""What the lasers draw to the track: the master's looks, plus three new ones.

    python lights.py    # works out the whole show, into dist/lasers.npz

Ripple  outlines spread from the big cube on every kick
Hits    a few cubes flash on each drum hit, and nothing in between
Spin    boxes in the cubes that are turning, and nothing else
"""

import math
import multiprocessing
import time

import numpy as np

import master  # noqa: F401  (finds the master's modules)
import lasers
import motion
import music
from lasers import AMBER, CYAN, ICE, OWNER, RED, WHITE, _box, _dim, _front, _hash
from stage import BOOTH, CENTRES, HALVES, WIDTH

FPS = 30
FILE = music.DIST / "lasers.npz"
_FAR = np.hypot(CENTRES[:, 0] - CENTRES[BOOTH, 0], CENTRES[:, 2] - CENTRES[BOOTH, 2])

# (from bar, look): what plays when Lux doesn't ask for something else.
# Nothing before the drums or after the fall: a laser can only draw sharp lines.
PLAN = [(0, None), (12, "Spin"), (24, "Trace"), (30, "Blink"), (36, "Hits"),
        (44, "Ripple"), (56, "Spin"), (68, "Fly"), (70, None)]
VIOLET = (0.55, 0.15, 1)
COLOURS = {1: (ICE, WHITE), 2: (WHITE, ICE), 3: (WHITE, CYAN), 4: (ICE, WHITE), 5: (WHITE, AMBER),
           6: (AMBER, RED), 7: (WHITE, VIOLET), 8: (WHITE, ICE), 9: (CYAN, ICE)}


def ripple(laser, scene, t, a, b):
    """A ring of outlined cubes runs out from the big one after each kick."""
    _, ago = music.since(music.KICKS, t / music.BAR)
    out = []
    if laser == OWNER[BOOTH]:
        out += _front(BOOTH, _dim(a, 0.35 + math.exp(-ago * 4)))
    front = 0.9 + ago * 5.0
    near = [(abs(_FAR[i] - front), i) for i in np.flatnonzero(OWNER == laser) if i != BOOTH and abs(_FAR[i] - front) < 0.5]
    for gap, i in sorted(near)[:11]:
        out += _front(i, _dim(a if _FAR[i] < front else b, 1.15 - gap * 1.6))
    # The snare answers with cubes at the edge of the set.
    n, ago = music.since(music.SNARES, t / music.BAR)
    if ago < 0.45:
        far = sorted(np.flatnonzero((OWNER == laser) & (_FAR > 1.6)), key=lambda i: _hash(i, n, 21))[:6]
        for i in far:
            out += _front(i, _dim(b, 1.1 - ago * 2.2))
    return out


def hits(laser, scene, t, a, b):
    n, ago = music.since(music.HITS, t / music.BAR)
    level = math.exp(-max(0.0, ago - 0.08) * 2.2)
    if level < 0.05:
        return []
    mine = [i for i in np.flatnonzero(OWNER == laser) if i != BOOTH]
    out = []
    for i in sorted(mine, key=lambda i: _hash(i, n, 13))[:8]:
        out += _front(i, _dim(a, level))
    if laser == OWNER[BOOTH]:
        out += _front(BOOTH, _dim(b, level))
    return out


def spin(laser, scene, t, a, b):
    """Box in the cubes that are turning, in 3D, and flash each one as it lands. Nothing else is drawn."""
    p, q, solid = motion.pose(scene, t)
    away = CENTRES[:, 1] - p[:, 1]
    slot = np.clip(((p[:, 0] + WIDTH / 2) / WIDTH * 4).astype(int), 0, 3)
    mine = [i for i in np.argsort(-away) if slot[i] == laser and solid[i] > 0.5 and away[i] > 0.04]
    n, _ = music.since(music.HITS, t / music.BAR)
    if scene == 7:  # they all turn: follow a third of them
        mine = [i for i in mine if i == BOOTH or _hash(i, n, 41) < 0.33]
    out = []
    for i in mine[:7]:
        out += _box(p[i], HALVES[i], q[i], a)
    before = CENTRES[:, 1] - motion.pose(scene, max(0.0, t - 0.2))[0][:, 1]
    for i in np.flatnonzero((away <= 0.04) & (before > 0.04) & (solid > 0.3) & (slot == laser))[:max(0, 9 - len(mine))]:
        out += _front(i, b)
    return out


for name, shape in (("Ripple", ripple), ("Hits", hits), ("Spin", spin)):
    if name not in lasers.SHAPES:
        lasers.LOOKS.append(name)
        lasers.SHAPES[name] = shape
lasers.COLOURS.clear()
lasers.COLOURS.update(COLOURS)


def look_at(bar):
    return [name for start, name in PLAN if start <= bar + 1e-6][-1]


def level_at(bar):
    """Brighter as the track builds, dark for the beat before the big drop, and out as the wall falls."""
    if 43.75 <= bar < 44:
        return 0.0
    return float((0.5 + 0.5 * motion.smooth(bar, 12, 56)) * (1 - motion.smooth(bar, 68.6, 69.8)))


def draw(laser, t, look=0):
    """[(points on the set, rgb)] at t seconds into the file."""
    since = t - music.START
    bar = since / music.BAR
    level = level_at(bar)
    if bar < 0 or bar >= music.BARS or level < 0.02:
        return []
    look = look or (look_at(bar) and lasers.LOOKS.index(look_at(bar)))
    if not look:
        return []
    return [(p, _dim(c, level)) for p, c in lasers.paths(laser, music.section(bar), since, look)]


def _frame(i):
    # Aim for the middle of the time this frame is on show.
    return [[(lasers.scan(n, p).astype(np.float16), np.array(c, np.float32)) for p, c in draw(n, (i + 0.5) / FPS)]
            for n in range(4)]


class Show:
    """The worked-out show, read back frame by frame."""

    def __init__(self):
        z = np.load(FILE)
        self.points, self.colours, self.strokes, self.index = z["points"], z["colours"], z["strokes"], z["index"]

    def frame(self, i, laser):
        k = i * 4 + laser
        if not 0 <= k < len(self.index) - 1:
            return []
        return [(self.points[self.strokes[s]:self.strokes[s + 1]], self.colours[s])
                for s in range(self.index[k], self.index[k + 1])]


def main():
    began = time.perf_counter()
    with multiprocessing.Pool() as pool:
        frames = pool.map(_frame, range(int(music.LENGTH * FPS)), chunksize=60)
    drawn = [laser for f in frames for laser in f]
    strokes = [s for laser in drawn for s in laser]
    music.DIST.mkdir(exist_ok=True)
    np.savez(FILE, points=np.concatenate([p for p, _ in strokes]), colours=np.array([c for _, c in strokes]),
             strokes=np.cumsum([0] + [len(p) for p, _ in strokes]), index=np.cumsum([0] + [len(d) for d in drawn]))
    most = max(sum(len(p) for p, _ in d) for d in drawn)
    print(f"{FILE}: {len(frames)} frames, at most {most} points a laser, {FILE.stat().st_size / 1e6:.0f} MB, "
          f"{time.perf_counter() - began:.0f} s")


if __name__ == "__main__":
    main()
