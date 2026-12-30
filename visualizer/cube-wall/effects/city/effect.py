from functools import lru_cache

import numpy as np

from library import BOOTH, CENTRES, FPS, N, SWARM_AXIS, flat, quaternion

ABOUT = "A city at night, built from the wall's own cubes. The camera hangs far above it, dives into the streets, chases along them, comes out on a highway full of headlights, and sweeps back into the sky. The towers lean with the music, and the real cubes stand out where a tower is near"
LEVEL = 0.68
LASERS = "city"
LASER_COLOURS = ((1, 0.86, 0.62), (1, 0.10, 0.05))
SETTINGS = {
    "route": 1,  # 1 the whole flight (18 bars), 2 low and fast along the highway (8 bars), 3 straight up and away (14 bars). Other lengths stretch it
    "lean": 0.10,  # how far the towers sway, metres for each metre of height
    "kick_lean": 0.05,  # and how far a kick throws them
    "wake": 1.0,  # how much of the city has its lights on when the clip starts, 0 to 1
    "wake_end": 1.0,  # and when it ends
    "traffic": 0.6,  # how full the roads are
    "relief": 0.75,  # metres the real cubes stand out
    "sodium": (1.75, 0.72, 0.17),  # light from the streets
    "night": (0.10, 0.145, 0.27),  # the sky's
    "head": (2.0, 1.75, 1.35),
    "tail": (1.9, 0.10, 0.03),
}
MIDDLE = 2.2352

# --- The town: 32 by 32 lots, over and over ---------------------------------------
SIZE, TOP = 32, 7.5
UNIT = 0.25  # one cube of a tower
AVENUES, STREETS = (9, 17, 24), (0, 10, 20)  # one lot wide. The highways take two lots: x 0 and 1, y 26 and 27


def _town():
    rng = np.random.default_rng(2006)
    x, y = np.meshgrid(np.arange(SIZE), np.arange(SIZE), indexing="ij")
    middle = sum(a * np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / r) for cx, cy, r, a in ((13, 15, 34, 1), (21, 6, 20, .75), (20, 23, 14, .7), (5, 20, 12, .6)))
    h = 0.5 + 1.1 * rng.random(x.shape) ** 2 + middle * (1.2 + 3.6 * rng.random(x.shape) ** 1.4)
    h[rng.random(x.shape) < 0.05] = 0.25
    h = np.clip(np.round(h / UNIT), 1, TOP / UNIT - 1) * UNIT + 0.2 * UNIT * rng.random(x.shape)  # the rest is each lot's own random number
    h[[*AVENUES, 0, 1], :] = 0
    h[:, [*STREETS, 26, 27]] = 0
    return h


TOWN = _town()


def box(lot):
    """(half width, whole height, half width of the upper part, where that begins) of the tower on a lot."""
    v = TOWN[lot[..., 0] % SIZE, lot[..., 1] % SIZE]
    whole = np.floor(v / UNIT) * UNIT
    own = (v - whole) / (0.2 * UNIT)
    wide = 0.44 - 0.10 * own
    return wide, whole, wide * 0.66, np.where(whole > 1.9, np.floor(whole * (0.45 + 0.3 * own) / UNIT) * UNIT, whole)


# --- The camera ----------------------------------------------------------------------
def _along(keys, x):
    """A smooth line through (bar, value) pairs that never overshoots."""
    k = np.array(keys, float)
    a, v = k[:, 0], k[:, 1]
    d = np.diff(v) / np.diff(a)
    m = np.concatenate([[d[0]], np.where(d[1:] * d[:-1] > 0, 2 * d[1:] * d[:-1] / np.where(d[1:] + d[:-1] == 0, 1, d[1:] + d[:-1]), 0), [d[-1]]])
    x = np.clip(x, a[0], a[-1])
    i = int(np.clip(np.searchsorted(a, x, "right") - 1, 0, len(d) - 1))
    w = a[i + 1] - a[i]
    s = (x - a[i]) / w
    return float((1 + 2 * s) * (1 - s) ** 2 * v[i] + s * (1 - s) ** 2 * w * m[i] + s * s * (3 - 2 * s) * v[i + 1] + s * s * (s - 1) * w * m[i + 1])


def _road(corners, radius=0.8):
    """The way through the streets as points 0.05 apart, with its corners rounded."""
    p = [np.array(c, float) for c in corners]
    out = [p[0]]
    for a, b, c in zip(p, p[1:], p[2:]):
        u, v = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
        s = np.linspace(0, 1, 24)[:, None]
        out += list((b + u * radius) * (1 - s) ** 2 + 2 * s * (1 - s) * b + (b + v * radius) * s ** 2)
    out = np.array([*out, p[-1]])
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(out, axis=0), axis=1))])
    n = np.arange(0, far[-1], 0.05)
    return np.column_stack([np.interp(n, far, out[:, 0]), np.interp(n, far, out[:, 1])])


ROUTES = {
    1: {"bars": 18, "road": _road([(17.5, -36), (17.5, 20.5), (9.5, 20.5), (9.5, 52.5), (1.45, 52.5), (1.45, 230)]),
        "far": [(0, 0), (2, 17), (3, 25.5), (4, 37), (5, 51), (5.3, 55.8), (5.8, 63.2), (6.5, 72.5), (7.5, 89.5), (7.8, 94.5), (8.2, 102.6), (9, 113), (10, 127), (12, 156), (13, 169), (14, 178), (18, 192)],
        "high": [(0, 40), (2, 10.4), (3, 3.4), (4, .62), (5, .5), (6.5, .42), (7.5, .75), (8.2, .55), (9, .34), (10, .8), (11, .42), (12.2, .9), (13, 4.2), (14, 17), (16, 36), (18, 62)],
        "pitch": [(0, -90), (2.1, -90), (3, -58), (3.8, -14), (5, -2), (7.5, 4), (8.2, -4), (9, 1), (10, -7), (12.2, -3), (13, -34), (14, -62), (15, -66), (16.6, -34), (18, 22)],
        "yaw": [(0, 34), (2, 0), (9, 0), (10, 9), (10.6, -12), (11.2, -150), (12, -186), (12.6, -200), (14, -300), (18, -368)],
        "roll": [(0, 0), (3.6, 0), (4.4, 5), (5, -3), (9, 6), (10, -9), (11.2, 14), (12.2, -5), (13.2, -22), (14.4, -6), (16, 5), (18, 0)],
        "side": [(0, 0), (8.6, 0), (9.4, .3), (10.2, -.9), (11.4, .1), (12.4, -.5), (18, -.5)]},
    2: {"bars": 8, "road": _road([(1.0, -40), (1.0, 240)]),
        "far": [(0, 0), (2, 34), (4, 72), (6, 112), (8, 156)],
        "high": [(0, 7.5), (1, 1.1), (2, .3), (3, .5), (4, .26), (5, .9), (6, .3), (7, .5), (8, 9)],
        "pitch": [(0, -64), (1, -14), (2, 2), (4, 5), (6, 3), (7, 8), (8, 64)],
        "yaw": [(0, 70), (1, 12), (2, 0), (3, -7), (4, 5), (5, -6), (6, 0), (8, 0)],
        "roll": [(0, 30), (1, 8), (2, -7), (3, 9), (4, -11), (5, 12), (6, -9), (7, 4), (8, 0)],
        "side": [(0, 2), (1, .6), (2, -.35), (3, .45), (4, -.5), (5, .5), (6, 0), (8, 0)]},
    3: {"bars": 14, "road": _road([(12.5, 4), (12.5, 60)]),
        "far": [(0, 0), (14, 24)], "high": [(0, 10.4), (4, 19), (9, 46), (14, 120)],
        "pitch": [(0, -90), (14, -90)], "yaw": [(0, 0), (14, -52)], "roll": [(0, 0), (14, 0)], "side": [(0, 0), (14, 0)]},
}
ZOOM = 1.6


def camera(now, bar=None):
    """(where it is, and which way is forward, right and up)."""
    r = ROUTES[int(now.route)]
    x = (now.bar if bar is None else bar) * r["bars"] / now.bars
    far, road = _along(r["far"], x), r["road"]
    i = far / 0.05

    def spot(j):
        return np.array([np.interp(j, np.arange(len(road)), road[:, k]) for k in (0, 1)])

    ahead = spot(i + 18) - spot(i - 6)
    bend = np.arctan2(*(spot(i + 34) - spot(i + 8))) - np.arctan2(*ahead)
    yaw = np.radians(_along(r["yaw"], x)) - np.arctan2(ahead[0], ahead[1])
    pitch, high = np.radians(_along(r["pitch"], x)), np.exp(_along([(a, np.log(b)) for a, b in r["high"]], x))
    roll = np.radians(_along(r["roll"], x)) + 0.35 * np.sin(bend)
    c, s = np.cos(yaw), np.sin(yaw)
    level, up_ = np.array([-s, c, 0]), np.array([0, 0, 1.0])
    right = np.array([c, s, 0])
    fwd, up = level * np.cos(pitch) + up_ * np.sin(pitch), up_ * np.cos(pitch) - level * np.sin(pitch)
    right, up = right * np.cos(roll) + up * np.sin(roll), up * np.cos(roll) - right * np.sin(roll)
    at = np.array([*(spot(i) + right[:2] * 0), high])
    side = _along(r["side"], x)
    way = ahead / np.linalg.norm(ahead)
    at[:2] += side * np.array([way[1], -way[0]])
    return at, fwd, right, up


def leaning(now):
    """How far the towers lean, for each metre of height: a slow sway, thrown the other way by each kick."""
    a = 2 * np.pi * now.show_bar / 2
    k = now.kick_lean * np.exp(-now.kick_ago * 5) * np.sin(min(now.kick_ago, 2) * 14)
    way = 1 if now.kicks % 2 else -1
    return np.array([now.lean * np.sin(a) + k * way, 0.6 * now.lean * np.sin(a * 0.5 + 1) + 0.4 * k])


def drive(now):
    """How far the traffic has gone. It surges a little on every beat."""
    b = now.show_bar * 4
    return 0.62 * (b + 0.30 * np.sin(2 * np.pi * b) / (2 * np.pi))


def lights(now):
    return now.wake + (now.wake_end - now.wake) * now.done


def uniforms(now):
    at, fwd, right, up = camera(now)
    return {"cam": at, "fwd": fwd, "right_": right, "up_": up, "lean_": leaning(now), "drive_": drive(now), "wake_": lights(now)}


_table = TOWN.reshape(-1, 4)


def data(now):
    return _table


# --- What the real cubes do -------------------------------------------------------------
_flat = (flat(CENTRES) - [0, MIDDLE]) / 2.5


def cast(at, ways, lean, steps=48):
    """How far each ray goes before it meets the city, and how high up that is. The same as city() in picture.glsl."""
    o = np.broadcast_to(at - np.append(lean * at[2], 0), ways.shape).copy()
    d = ways - np.outer(ways[:, 2], [*lean, 0])
    d = np.where(np.abs(d) < 1e-6, 1e-6, d)
    best = np.where(d[:, 2] < 0, -o[:, 2] / d[:, 2], 90.0)
    t = np.where(o[:, 2] > TOP, np.where(d[:, 2] < 0, (TOP - o[:, 2]) / d[:, 2], 1e3), 0.0)
    lot = np.floor(o[:, :2] + d[:, :2] * t[:, None]).astype(int)
    for _ in range(steps):
        live = t < best
        if not live.any():
            break
        wide, whole, thin, step = box(lot)
        for w, lo, hi in ((wide, 0, step), (thin, step, whole)):
            c = np.column_stack([lot + 0.5, (lo + hi) / 2])
            half = np.column_stack([w, w, (hi - lo) / 2])
            a, b = (c - half - o) / d, (c + half - o) / d
            near, far = np.minimum(a, b).max(1), np.maximum(a, b).min(1)
            hit = live & (near < far) & (near > 0.01) & (near < best) & (half[:, 2] > 0.01)
            best = np.where(hit, near, best)
        edge = (lot + (d[:, :2] > 0) - o[:, :2]) / d[:, :2]
        k = edge.argmin(1)
        t = np.where(live, edge.min(1), t)
        lot[np.arange(len(lot)), k] += np.where(live, np.sign(d[np.arange(len(lot)), k]), 0).astype(int)
    return best, o[:, 2] + d[:, 2] * best


@lru_cache(4000)
def _relief(clip, show, frame):
    from library import Now
    now = Now(show, frame / FPS, clip)
    at, fwd, right, up = camera(now)
    ways = fwd * ZOOM + np.outer(_flat[:, 0], right) + np.outer(_flat[:, 1], up)
    ways /= np.linalg.norm(ways, axis=1)[:, None]
    far, high = cast(at, ways, leaning(now))
    return np.clip(np.exp(-far / 1.7) + 0.16 * np.clip(high, 0, TOP) * (at[2] > high), 0, 1.15)


def pose(now):
    f = now.seconds_in * FPS
    out = np.mean([_relief(now.clip, now.show, max(int(np.ceil(now.clip.start * FPS)), int(f) - k)) for k in range(5)], axis=0)
    p = CENTRES.copy()
    p[:, 1] -= now.relief * out * (1 + 0.25 * np.exp(-now.kick_ago * 5))
    p[BOOTH, 1] = CENTRES[BOOTH, 1] - 0.18 * np.exp(-now.kick_ago * 5)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)


# --- For the lasers -----------------------------------------------------------------------
def seen(now, points, view=None):
    """Where places in the city are in the flat picture, and how far away. Behind the camera, the distance is below 0."""
    at, fwd, right, up = view or camera(now)
    p = np.asarray(points, float).reshape(-1, 3)
    p = p + np.outer(p[:, 2], [*leaning(now), 0]) - at
    far = p @ fwd
    k = ZOOM / np.maximum(far, 1e-3) * 2.5
    return np.column_stack([p @ right * k, p @ up * k + MIDDLE]), far
