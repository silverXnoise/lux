"""What the lasers draw to the track: the master's looks, plus three new ones.

    python lights.py    # works out the whole show, into dist/lasers.npz

Ripple  outlines spread from the big cube on every kick
Hits    a few cubes flash on each drum hit, and nothing in between
Meter   four level lines, one per laser, that follow the sound
"""

import math
import multiprocessing
import time

import numpy as np

import master  # noqa: F401  (finds the master's modules)
import lasers
import motion
import music
from lasers import AMBER, CYAN, GREEN, ICE, OWNER, RED, WHITE, _dim, _front, _hash
from stage import BOOTH, CENTRES, HEIGHT, WIDTH

FPS = 30
FILE = music.DIST / "lasers.npz"
_FAR = np.hypot(CENTRES[:, 0] - CENTRES[BOOTH, 0], CENTRES[:, 2] - CENTRES[BOOTH, 2])
_meters = None

# (from bar, look): what plays when Lux doesn't ask for something else.
PLAN = [(0, "Web"), (8, "Fly"), (12, "Turn"), (18, "Ripple"), (24, "Trace"), (30, "Blink"), (36, "Hits"),
        (44, "Ripple"), (50, "Turn"), (53, "Ripple"), (56, "Meter"), (68, "Fly"), (70, "Contour")]
COLOURS = {1: (ICE, WHITE), 2: (WHITE, ICE), 3: (WHITE, CYAN), 4: (ICE, WHITE), 5: (WHITE, AMBER),
           6: (AMBER, RED), 7: (WHITE, GREEN), 8: (WHITE, ICE), 9: (CYAN, ICE)}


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


def meter(laser, scene, t, a, b):
    global _meters
    if _meters is None:
        _meters = music.meters(FPS)[1]
    row = _meters[min(len(_meters) - 1, max(0, round((t + music.START) * FPS)))]
    lo, hi = -WIDTH / 2 + laser * WIDTH / 4, -WIDTH / 2 + (laser + 1) * WIDTH / 4
    level = row[laser * 8:laser * 8 + 8].mean()
    _, kick = music.since(music.KICKS, t / music.BAR)
    n, _ = music.since(music.HITS, t / music.BAR)
    out = [("level", lo, hi, (0.05 + 0.9 * level ** 1.8) * HEIGHT, a)]
    out.append(("upright", 0.0, HEIGHT, lo + (hi - lo) * _hash(n, laser, 2), _dim(b, 0.25 + math.exp(-kick * 3))))
    return out


for name, shape in (("Ripple", ripple), ("Hits", hits), ("Meter", meter)):
    if name not in lasers.SHAPES:
        lasers.LOOKS.append(name)
        lasers.SHAPES[name] = shape
lasers.COLOURS.clear()
lasers.COLOURS.update(COLOURS)


def look_at(bar):
    return [name for start, name in PLAN if start <= bar + 1e-6][-1]


def level_at(bar):
    """Fades in and out, and goes dark for the beat before the big drop."""
    k = motion.smooth(bar, 0.5, 3.0) * (1 - motion.smooth(bar, 82, 85))
    return float(0 if 43.75 <= bar < 44 else k)


def draw(laser, t, look=0):
    """[(points on the set, rgb)] at t seconds into the file."""
    since = t - music.START
    bar = since / music.BAR
    level = level_at(bar)
    if bar < 0 or bar >= music.BARS or level < 0.02:
        return []
    look = look or lasers.LOOKS.index(look_at(bar))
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
