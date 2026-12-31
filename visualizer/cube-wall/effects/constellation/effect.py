import functools

import numpy as np

from library import MID, smooth

ABOUT = "Every note lights a star and draws a line to it, until constellations turn slowly in deep space. It can end by diving in"
LEVEL = 0.55
LASERS = "stars"
LASER_COLOURS = ((0.6, 0.85, 1), (1, 1, 1))
KICKS = SNARES = ""
NOTES = "x...x...x...x..."  # one new star each
SETTINGS = {
    "ready": 6,  # stars that are there from the start
    "dive": 0.0,  # how far it flies in by the end of the clip, 0 to 1
    "turn": 0.10,  # how fast the sky turns, in radians a second
    "star": (0.75, 0.9, 1.6),
    "thread": (0.30, 0.55, 1.5),
    "haze": (0.12, 0.02, 0.16),  # the colour of the thicker haze
}
STARS = 74


@functools.cache
def _sky():
    """Star positions, and for each star the earlier ones it joins up with."""
    r = np.random.default_rng(31)
    p = [np.array([0.2, 0.0, 0.1])]
    while len(p) < STARS:
        q = r.uniform([-5.2, -2.6, -2.5], [5.2, 2.6, 2.5])
        d = min(np.linalg.norm((q - s) * [1, 0.45, 1]) for s in p)
        if 0.72 < d and (d < 1.7 or r.random() < 0.04):
            p.append(q)
    p = np.array(p)
    links = []
    for i in range(1, STARS):
        d = np.linalg.norm(p[:i] - p[i], axis=1)
        links.append((int(np.argmin(d)), i))
        if i > 3 and r.random() < 0.38:
            links.append((int(np.argsort(d)[1]), i))
    return p, links


def view(now):
    """(stars on the flat picture, how near each is, how lit each is, seconds since the newest one was lit)"""
    p, links = _sky()
    before = int(np.searchsorted(now.show.beats["notes"], now.clip.start - 1e-6))
    lit = min(STARS, int(now.ready) + now.notes - before)
    a = now.turn * (now.t - now.span / 2)
    x, y = p[:, 0] * np.cos(a) - p[:, 1] * np.sin(a), p[:, 0] * np.sin(a) + p[:, 1] * np.cos(a)
    away = 7.5 + y - now.dive * 10.5 * now.done ** 3
    k = 7.5 / np.maximum(away, 0.25)
    on = (np.arange(STARS) < lit) * smooth(away, 0.3, 1.6) * np.clip(k, 0.6, 2.2)
    return np.column_stack([x * k, p[:, 2] * k]) + MID, k, on, now.note_ago, lit


def threads(now):
    """[(from, to, brightness)] of the lines, the newest still growing."""
    at, _, on, ago, lit = view(now)
    out = []
    for a, b in _sky()[1]:
        if b < lit and on[a] > 0 and on[b] > 0:
            grown = float(smooth(ago, 0, 0.30)) if b == lit - 1 and lit > now.ready else 1.0
            fresh = np.exp(-ago * 2.5) if b == lit - 1 else 0
            out.append((at[a], at[a] + (at[b] - at[a]) * grown, min(on[a], on[b]) * (0.5 + 1.2 * fresh)))
    return out


def data(now):
    at, k, on, ago, lit = view(now)
    fresh = np.where(np.arange(STARS) == lit - 1, np.exp(-ago * 3.0), 0)
    rows = [np.column_stack([at, on * (0.7 + 2.2 * fresh), k])]
    for a, b, level in threads(now)[-90:]:
        rows.append([[*a, *b], [level, 0, 0, 0]])
    return np.concatenate(rows)
