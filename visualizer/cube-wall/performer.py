"""The DJ: a rag doll with joints, and the moves it knows.

    python performer.py    # list the moves

A move is a list of key poses on the beat. A pose says where the hips, hands and feet
are and how the back and head lean, and the arms and legs bend to fit. Blender's rig
has the same controls, so both show the same dance. Metres. The DJ faces the audience,
so its left is at positive x.
"""

import math

import numpy as np

from shapes import Solid

HEIGHT = 1.75
HIPS, CHEST, NECK = np.array([0, 0, 0.95]), np.array([0, 0, 1.07]), np.array([0, 0, 1.49])
SHOULDER, HIP = np.array([0.185, 0, 1.42]), np.array([0.095, 0, 0.92])
UPPER, FORE, THIGH, SHIN, ANKLE = 0.285, 0.255, 0.43, 0.41, 0.085
SIDES = {"L": 1.0, "R": -1.0}
MIRROR = np.array([-1.0, 1, 1])


def _bent(a, b, one, two, hint):
    """Where the elbow or knee is, when the ends are at `a` and `b` and it points to `hint`. Also `b`, if it was too far."""
    d = b - a
    far = np.linalg.norm(d)
    reach = min(max(far, abs(one - two) + 0.02), one + two - 0.002)
    way = d / max(far, 1e-6)
    out = hint - a
    out = out - way * (out @ way)
    n = np.linalg.norm(out)
    out = out / n if n > 1e-5 else np.cross(way, (1, 0, 0))
    along = (one * one - two * two + reach * reach) / (2 * reach)
    return a + way * along + out * math.sqrt(max(0.0, one * one - along * along)), a + way * reach


# The doll at rest: arms down, elbows and knees a little bent so they know which way to fold.
REST = {"hips": HIPS, "chest": CHEST, "head": NECK}
for _s, _k in SIDES.items():
    _side = np.array([_k, 1, 1])
    _hand, _foot = SHOULDER * _side + (_k * 0.05, -0.05, -(UPPER + FORE) + 0.012), np.array([_k * 0.11, 0, ANKLE])
    _elbow, _hand = _bent(SHOULDER * _side, _hand, UPPER, FORE, np.array([_k * 0.4, 0.6, 1.1]))
    _knee, _foot = _bent(HIP * _side, _foot, THIGH, SHIN, np.array([_k * 0.11, -1.0, 0.5]))
    REST.update({f"upper_arm.{_s}": SHOULDER * _side, f"forearm.{_s}": _elbow, f"hand.{_s}": _hand,
                 f"thigh.{_s}": HIP * _side, f"shin.{_s}": _knee, f"foot.{_s}": _foot})
PARTS = list(REST)  # each part turns about its point in REST
PARENT = {"hips": None, "chest": "hips", "head": "chest"}
for _s in SIDES:
    PARENT.update({f"upper_arm.{_s}": "chest", f"forearm.{_s}": f"upper_arm.{_s}", f"hand.{_s}": f"forearm.{_s}",
                   f"thigh.{_s}": "hips", f"shin.{_s}": f"thigh.{_s}", f"foot.{_s}": f"shin.{_s}"})

COLOURS = {"skin": (0.56, 0.36, 0.25), "shirt": (0.42, 0.43, 0.46), "trousers": (0.085, 0.09, 0.115), "shoes": (0.62, 0.62, 0.62),
           "hair": (0.05, 0.035, 0.03), "phones": (0.09, 0.09, 0.10), "pads": (0.70, 0.71, 0.74), "joint": (0.20, 0.20, 0.22)}


def bodies():
    """{part: Solid}, each standing where it is at rest."""
    out = {n: Solid() for n in PARTS}
    out["hips"].limb((-0.055, 0, 0.965), (0.055, 0, 0.965), 0.105, 0.105, "trousers", squash=(0.95, 1.0))
    c = out["chest"]
    c.limb((0, 0, 1.10), (0, 0, 1.33), 0.112, 0.150, "shirt", 20, (1.18, 0.78))
    c.limb((-0.150, 0, 1.415), (0.150, 0, 1.415), 0.066, 0.066, "shirt")
    c.limb((0, 0, 1.43), (0, -0.005, 1.53), 0.050, 0.048, "skin")
    h = out["head"]
    h.ball((0, -0.012, 1.632), (0.076, 0.094, 0.115), "skin")
    h.ball((0, 0.012, 1.660), (0.081, 0.095, 0.098), "hair")
    h.limb((0, -0.100, 1.612), (0, -0.108, 1.606), 0.012, 0.013, "skin", 8)
    turn = np.radians(np.linspace(-8, 188, 15))
    band = [(0.094 * math.cos(a), 0.008, 1.655 + 0.112 * math.sin(a)) for a in turn]
    for a, b in zip(band, band[1:]):
        h.tube(a, b, 0.0105, 0.0105, "phones", 8)
    for k in (-1, 1):
        h.tube((k * 0.072, 0.004, 1.628), (k * 0.108, 0.004, 1.628), 0.041, 0.037, "pads", 16)
    for s, k in SIDES.items():
        arm, elbow, hand = REST[f"upper_arm.{s}"], REST[f"forearm.{s}"], REST[f"hand.{s}"]
        out[f"upper_arm.{s}"].limb(arm, elbow, 0.058, 0.044, "shirt")
        out[f"forearm.{s}"].limb(elbow, hand, 0.042, 0.031, "skin")
        way = (hand - elbow) / np.linalg.norm(hand - elbow)
        out[f"hand.{s}"].limb(hand + way * 0.03, hand + way * 0.115, 0.041, 0.030, "skin", squash=(0.62, 1.05))
        out[f"hand.{s}"].limb(hand + way * 0.045 + (0, -0.035, 0), hand + way * 0.085 + (0, -0.062, 0), 0.015, 0.012, "skin", 8)
        hip, knee, foot = REST[f"thigh.{s}"], REST[f"shin.{s}"], REST[f"foot.{s}"]
        out[f"thigh.{s}"].limb(hip, knee, 0.084, 0.058, "trousers")
        out[f"shin.{s}"].limb(knee, foot, 0.055, 0.041, "trousers")
        out[f"foot.{s}"].limb(foot + (0, 0.035, -0.04), foot + (0, -0.135, -0.05), 0.045, 0.035, "shoes")
    return out


# --- Poses --------------------------------------------------------------------------
CONTROLS = ("hips", "lean", "chest", "head", "hand.L", "hand.R", "elbow.L", "elbow.R", "foot.L", "foot.R")
HOME = {
    "hips": (0, 0, -0.02),  # how far they moved, in metres
    "lean": (0, 0, 0), "chest": (6, 0, 0), "head": (8, 0, 0),  # degrees about x (nod), y (tip to a side) and z (turn)
    "hand.L": (0.30, -0.40, 1.115), "hand.R": (-0.30, -0.40, 1.115), "elbow.L": (0.62, 0.32, 1.10), "elbow.R": (-0.62, 0.32, 1.10),
    "foot.L": (0.13, 0, ANKLE), "foot.R": (-0.13, 0, ANKLE),
}
HOME = {k: np.array(v, float) for k, v in HOME.items()}


def pose(lift=0.0, **changes):
    """HOME with changes. Write hand_L for "hand.L". `lift` is a jump: everything but the hands goes up with it."""
    out = {k: v.copy() for k, v in HOME.items()}
    for k, v in changes.items():
        out[k.replace("_", ".")] = np.array(v, float)
    for k in ("hips", "foot.L", "foot.R"):
        out[k][2] += lift
    return out


def flipped(p):
    """The same pose the other way round."""
    out = {}
    for k, v in p.items():
        name = {"L": k[:-1] + "R", "R": k[:-1] + "L"}.get(k[-1], k) if "." in k else k
        out[name] = v * ((1, -1, -1) if k in ("lean", "chest", "head") else MIRROR)
    return out


def blend(a, b, w):
    return {k: a[k] * (1 - w) + b[k] * w for k in CONTROLS}


def turned(degrees):
    """The rotation that nods, then tips, then turns."""
    x, y, z = np.radians(degrees)
    (a, b), (c, d), (e, f) = (math.cos(x), math.sin(x)), (math.cos(y), math.sin(y)), (math.cos(z), math.sin(z))
    return np.array([[e, -f, 0], [f, e, 0], [0, 0, 1]]) @ np.array([[c, 0, d], [0, 1, 0], [-d, 0, c]]) @ np.array([[1, 0, 0], [0, a, -b], [0, b, a]])


def _swing(rest, now, turn):
    """`turn`, then the shortest way on from the bone's direction to `now`."""
    a, b = turn @ (rest / np.linalg.norm(rest)), now / np.linalg.norm(now)
    v, c = np.cross(a, b), float(a @ b)
    if c < -0.9999:
        v = np.cross(a, (1, 0, 0))
        v /= np.linalg.norm(v)
        return (2 * np.outer(v, v) - np.eye(3)) @ turn
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return (np.eye(3) + k + k @ k / (1 + c)) @ turn


def solve(p):
    """{part: (rotation, where its point is)} for a pose, from where the DJ stands."""
    hips = HIPS + p["hips"]
    r = turned(p["lean"])
    out = {"hips": (r, hips)}
    chest, rc = hips + r @ (CHEST - HIPS), r @ turned(p["chest"])
    out["chest"] = rc, chest
    out["head"] = rc @ turned(p["head"]), chest + rc @ (NECK - CHEST)
    for s, k in SIDES.items():
        side = np.array([k, 1, 1])
        for start, turn, names, end, sizes, hint in (
                (chest + rc @ (SHOULDER * side - CHEST), rc, ("upper_arm", "forearm", "hand"), p[f"hand.{s}"], (UPPER, FORE), p[f"elbow.{s}"]),
                (hips + r @ (HIP * side - HIPS), r, ("thigh", "shin", "foot"), p[f"foot.{s}"], (THIGH, SHIN), p[f"foot.{s}"] + (k * 0.10, -1.0, 0.4))):
            a, b, c = (f"{n}.{s}" for n in names)
            joint, end = _bent(start, end, *sizes, hint)
            ra = _swing(REST[b] - REST[a], joint - start, turn)
            rb = _swing(REST[c] - REST[b], end - joint, ra)
            out[a], out[b], out[c] = (ra, start), (rb, joint), (np.eye(3) if names[2] == "foot" else rb, end)
    return out


# --- Moves: (beats until they repeat, [(beat, pose), ...]) ----------------------------
UP_L, UP_R = (0.40, -0.10, 1.90), (-0.40, -0.10, 1.90)
WIDE = {"elbow_L": (1.2, 0.1, 1.3), "elbow_R": (-1.2, 0.1, 1.3)}


def _mix():
    keys = []
    for n in range(4):
        k = 1 if n % 2 else -1
        keys += [(n, pose(hips=(0.02 * k, 0, -0.045), head=(22, 0, 5 * k), chest=(10, 0, 3 * k), hand_L=(0.30, -0.40 - 0.02 * (n == 1), 1.115), hand_R=(-0.10, -0.40, 1.13) if n > 1 else (-0.30, -0.40, 1.115))),
                 (n + 0.5, pose(hips=(0.02 * k, 0, -0.01), head=(4, 0, 5 * k), chest=(6, 0, 3 * k), hand_L=(0.33, -0.39, 1.12), hand_R=(-0.10, -0.38, 1.135) if n > 1 else (-0.32, -0.39, 1.12)))]
    return 4, keys


def _headphones():
    """The usual one, and a calm one: only the head really moves, down on each beat."""
    ear = {"hand_L": (0.26, -0.125, 1.468), "elbow_L": (0.487, -0.391, 1.027), "hand_R": (-0.28, -0.40, 1.115)}
    return 1, [(0, pose(hips=(0.02, 0, -0.026), chest=(8, 3, 6), head=(17, 9, 8), **ear)),
               (0.5, pose(hips=(0.02, 0, -0.018), chest=(7, 3, 6), head=(5, 9, 8), **ear))]


def _pump():
    keys = []
    for n in range(4):
        base = {"hand_L": (0.30, -0.40, 1.115), "elbow_R": (-1.0, -0.2, 1.35), "chest": (4, 0, -8)}
        keys += [(n, pose(hips=(-0.01, 0, -0.01), head=(-6, 0, 4), hand_R=(-0.29, -0.14, 1.93), **base)),
                 (n + 0.5, pose(hips=(-0.01, 0, -0.06), head=(12, 0, 4), hand_R=(-0.34, -0.20, 1.60), **base))]
    return 4, keys


def _arms_up():
    keys = []
    for n in range(4):
        k = 1 if n % 2 else -1
        keys += [(n, pose(hips=(0.05 * k, 0, -0.04), lean=(0, 3 * k, 0), chest=(-4, 4 * k, 0), head=(-10, 3 * k, 0), hand_L=np.add(UP_L, (0.10 * k, 0, 0)), hand_R=np.add(UP_R, (0.10 * k, 0, 0)), **WIDE)),
                 (n + 0.5, pose(hips=(0, 0, 0), chest=(-4, 0, 0), head=(-4, 0, 0), hand_L=np.add(UP_L, (-0.02, 0, 0.03)), hand_R=np.add(UP_R, (0.02, 0, 0.03)), **WIDE))]
    return 4, keys


def _jump():
    keys = []
    for n in range(2):
        for x in (0.0, 0.18, 0.30, 0.42, 0.54, 0.66, 0.78, 0.90):  # down on the beat, and up between
            air = max(0.0, 1 - ((x - 0.54) / 0.30) ** 2) if 0.24 < x < 0.84 else 0.0
            crouch = -0.13 if x == 0 else -0.10 if x in (0.18, 0.90) else 0.0
            lift = 0.13 * air
            keys.append((n + x, pose(lift, hips=(0, 0, crouch), chest=(8 - 12 * air, 0, 0), head=(10 - 18 * air, 0, 0),
                                     hand_L=(0.42, -0.12, 1.72 + crouch * 0.6 + 0.20 * air), hand_R=(-0.42, -0.12, 1.72 + crouch * 0.6 + 0.20 * air), **WIDE)))
    return 2, keys


def _clap():
    keys = []
    for n in range(2):
        keys += [(n, pose(hips=(0, 0, -0.03), chest=(2, 0, 0), head=(8, 0, 0), hand_L=(0.045, -0.20, 1.87), hand_R=(-0.045, -0.20, 1.87), **WIDE)),
                 (n + 0.5, pose(hips=(0, 0, 0), chest=(-3, 0, 0), head=(-6, 0, 0), hand_L=(0.36, -0.12, 1.86), hand_R=(-0.36, -0.12, 1.86), **WIDE))]
    return 2, keys


def _point():
    keys = []
    for n in range(4):
        x = (0.10, -0.12, -0.34, -0.12)[n]
        base = {"hand_L": (0.30, -0.40, 1.115), "elbow_R": (-0.9, -0.1, 1.2)}
        keys += [(n, pose(hips=(0, 0, -0.04), chest=(8, 0, 12), head=(8, 0, -8), hand_R=(x, -0.52, 1.56), **base)),
                 (n + 0.5, pose(hips=(0, 0, -0.01), chest=(5, 0, 12), head=(0, 0, -8), hand_R=(x - 0.03, -0.50, 1.64), **base))]
    return 4, keys


def _rise():
    """Both arms come up through eight beats, faster at the end: for a build-up."""
    keys = []
    for n in range(17):
        x = (n / 16) ** 1.4
        up = pose(hips=(0, 0, 0), chest=(-8, 0, 0), head=(-14, 0, 0), hand_L=UP_L, hand_R=UP_R, **WIDE)
        low = pose(hips=(0, 0, -0.07), chest=(14, 0, 0), head=(18, 0, 0), hand_L=(0.42, -0.30, 1.12), hand_R=(-0.42, -0.30, 1.12), **WIDE)
        k = blend(low, up, x)
        k["head"][0] += 6 * (n % 2 == 0)
        keys.append((n / 2, k))
    return 8, keys[:-1] + [(7.98, keys[-1][1])]


USUAL = "headphones"  # what the DJ does unless a clip says otherwise
ABOUT = {
    "mix": "Works the mixer, and nods on the beat", "headphones": "Nods on the beat, one hand on the headphones and the other on a player",
    "pump": "Pumps a fist on every beat", "arms_up": "Both arms in the air, swaying", "jump": "Jumps on every beat, arms up",
    "clap": "Claps above the head on the beat", "point": "Points along the crowd", "rise": "Lifts both arms through two bars, for a build-up",
}
MOVES = {name: globals()["_" + name]() for name in ABOUT}
ONCE = {"rise"}  # these stay at the end instead of starting again
SOFT = 0.4  # beats from one move into the next


def at(name, beat):
    """A move's pose at a beat, counted from where the move starts."""
    length, keys = MOVES[name]
    if name in ONCE and beat >= length:
        return keys[-1][1]
    beat %= length
    n = max(i for i, (b, _) in enumerate(keys) if b <= beat + 1e-9)
    (a, one), (b, two) = keys[n], keys[n + 1] if n + 1 < len(keys) else (length, keys[0][1])
    x = (beat - a) / (b - a)
    return blend(one, two, x * x * (3 - 2 * x))


def now(show, seconds):
    """The DJ's pose at a moment of a show."""
    every = show.dance
    n = max((i for i, m in enumerate(every) if m[0] <= seconds + 1e-6), default=0)
    start, _, name = every[n]
    beat = (seconds - start) / show.BEAT
    got = at(name, max(0.0, beat))
    if n and beat < SOFT:
        before, _, old = every[n - 1]
        x = max(0.0, beat) / SOFT
        got = blend(at(old, (seconds - before) / show.BEAT), got, x * x * (3 - 2 * x))
    return got


# --- For the files Beam plays from -------------------------------------------------
def quaternion(r):
    """x, y, z, w of a rotation matrix."""
    w = math.sqrt(max(0.0, 1 + r[0, 0] + r[1, 1] + r[2, 2])) / 2
    if w > 0.05:
        return np.array([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1], 4 * w * w]) / (4 * w)
    i = int(np.argmax(np.diag(r)))
    j, k = (i + 1) % 3, (i + 2) % 3
    q = np.zeros(4)
    q[i] = math.sqrt(max(0.0, 1 + r[i, i] - r[j, j] - r[k, k])) / 2
    q[j], q[k], q[3] = (r[j, i] + r[i, j]) / (4 * q[i]), (r[k, i] + r[i, k]) / (4 * q[i]), (r[k, j] - r[j, k]) / (4 * q[i])
    return q


def rows(solved):
    """A solved pose as one row of 7 numbers for each part: where it is on the stage, and its rotation."""
    from booth import STAND
    return np.array([[*(STAND + solved[n][1]), *quaternion(solved[n][0])] for n in PARTS], np.float32)


if __name__ == "__main__":
    for name, text in ABOUT.items():
        print(f"  {name:11} {text}")
