"""The effect and laser templates, and the shows made from them.

    python library.py    # list every template and its settings
"""

import importlib.util
import math
import subprocess
import tomllib
from pathlib import Path

import numpy as np

import master
import lasers
import motion
from motion import quaternion, smooth  # noqa: F401
from stage import BOOTH, CELL, CENTRES, HALVES, HEIGHT, WIDTH  # noqa: F401

HERE = Path(__file__).resolve().parent
FPS = 30
N = len(CENTRES)

# The same random numbers every time, so a show always comes out alike.
SEED, COL, SWARM_AXIS = motion._seed, motion._col, motion._axis
_rng = np.random.default_rng(88)
RANDOM = _rng.random((N, 6))
WAY = _rng.normal(size=(N, 3))
WAY /= np.linalg.norm(WAY, axis=1)[:, None]
UP = CENTRES[:, 2] / HEIGHT  # 0 at the floor, 1 at the top
SIDE = CENTRES[:, 0] / WIDTH + 0.5  # 0 at the left, 1 at the right


# --- For the movements --------------------------------------------------------
def pick(turn, share):
    """A new random set of cubes for each hit, never the big one."""
    x = np.random.default_rng(int(turn) + 500).random(N)
    x[BOOTH] = 1
    return x < share


def quarter(ago, seconds):
    """How far round a cube is, 0 to 1: it starts hard and settles."""
    return 1 - (1 - np.clip(ago / seconds, 0, 1)) ** 3


def turned(s, axis, lift):
    """Every cube `s` of the way through a quarter turn, lifted clear of its neighbours."""
    p = CENTRES - np.array([0, 1.0, 0]) * (lift * np.sin(np.pi * s))[:, None]
    return p, quaternion(axis, s * np.pi / 2 * np.where(RANDOM[:, 2] > 0.5, 1, -1))


# --- Templates ----------------------------------------------------------------
DEFAULTS = {"LASERS": None, "LASER_COLOURS": ((1, 1, 1), (0.1, 0.8, 1)), "LASER_LEVEL": 1.0, "FLASH": 0.0, "LEVEL": 0.68, "DECAY": 4.5,
            "KICKS": "x...............", "SNARES": "........x.......", "NOTES": "", "SETTINGS": {}, "pose": None}


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def effect_names():
    return sorted(p.parent.name for p in HERE.glob("effects/*/effect.py"))


def look_names():
    return sorted(p.stem for p in HERE.glob("looks/*.py"))


_effects, _looks = {}, {}


def effect(name):
    if name not in _effects:
        path = HERE / "effects" / name / "effect.py"
        if not path.exists():
            raise SystemExit(f"There is no effect called {name!r}. Choose from: {', '.join(effect_names())}")
        e = _load(path, f"effect_{name}")
        for key, value in DEFAULTS.items():
            if not hasattr(e, key):
                setattr(e, key, value)
        _effects[name] = e
    return _effects[name]


def look(name):
    if name not in _looks:
        path = HERE / "looks" / f"{name}.py"
        if not path.exists():
            raise SystemExit(f"There is no laser look called {name!r}. Choose from: none, {', '.join(look_names())}")
        _looks[name] = _load(path, f"look_{name}")
    return _looks[name]


# --- Shows --------------------------------------------------------------------
CLIP_KEYS = {"effect", "bars", "lasers", "laser_colours", "laser_level", "kicks", "snares", "notes", "level", "hue", "tint",
             "flash", "fade_in", "fade_out", "dark_end", "loop", "settings"}


class Clip:
    def __init__(self, data, first):
        extra = set(data) - CLIP_KEYS
        if extra or "effect" not in data:
            raise SystemExit(f"Clip at bar {first:g}: " + (f"unknown setting {', '.join(sorted(extra))}" if extra else "no effect"))
        self.name, self.first, self.bars = data["effect"], first, float(data.get("bars", 8))
        self.effect = e = effect(self.name)
        self.settings = {**e.SETTINGS, **data.get("settings", {})}
        extra = set(self.settings) - set(e.SETTINGS)
        if extra or self.bars <= 0:
            raise SystemExit(f"{self.name} at bar {first:g}: " + (f"it has no setting called {', '.join(sorted(extra))}" if extra else "bars must be above 0"))
        looks = data.get("lasers", e.LASERS)
        looks = looks if isinstance(looks, list) else [looks]
        self.looks = [None if x in (None, "none") else x for x in looks]
        for x in filter(None, self.looks):
            look(x)
        self.laser_colours = data.get("laser_colours", e.LASER_COLOURS)
        level = data.get("laser_level", e.LASER_LEVEL)
        self.laser_level = tuple(level) if isinstance(level, (list, tuple)) else (level, level)
        self.level, self.hue, self.tint = data.get("level"), float(data.get("hue", 0)), list(data.get("tint", (1, 1, 1)))
        self.flash = float(data.get("flash", e.FLASH))
        self.fade_in, self.fade_out, self.dark_end = (float(data.get(k, 0)) for k in ("fade_in", "fade_out", "dark_end"))
        self.loop = bool(data.get("loop", False))
        self.beats = {k: self._pattern(data.get(k, getattr(e, k.upper()))) for k in ("kicks", "snares", "notes")}

    def _pattern(self, text):
        """Bars of every x: 16 steps to a bar, repeated through the clip. A lone "x" is one hit at the start."""
        steps = "".join(text.split())
        if steps == "x":
            return [self.first]
        if "x" not in steps:
            return []
        if len(steps) % 16 or set(steps) - set("x."):
            raise SystemExit(f"{self.name} at bar {self.first:g}: a pattern needs 16 steps a bar, each x or a dot: {text!r}")
        return [self.first + i / 16 for i in range(math.ceil(self.bars * 16)) if steps[i % len(steps)] == "x"]


class Show:
    def __init__(self, path):
        self.path = Path(path).resolve()
        data = tomllib.loads(self.path.read_text(encoding="utf-8"))
        self.name, self.slug = data.get("name", self.path.stem), self.path.stem
        self.bpm = float(data.get("bpm", 120))
        self.BEAT = 60 / self.bpm
        self.BAR = 4 * self.BEAT
        self.start = float(data.get("start", 0))  # seconds of the track before bar 0
        self.track = (self.path.parent / data["track"]).resolve() if "track" in data else None
        if self.track and not self.track.exists():
            raise SystemExit(f"The track is not there: {self.track}")
        self.clips, bar = [], 0.0
        for c in data.get("clips", []):
            self.clips.append(Clip(c, bar))
            bar += self.clips[-1].bars
        if not self.clips:
            raise SystemExit("The show has no clips.")
        self.bars, self.length = bar, self.start + bar * self.BAR
        self.beats = {k: np.sort(np.array([x for c in self.clips for x in c.beats[k]], float)) for k in ("kicks", "snares", "notes")}
        self.beats["hits"] = np.sort(np.concatenate([self.beats["kicks"], self.beats["snares"]]))
        self.firsts = [c.first for c in self.clips]
        self.dist = HERE / "dist" / self.slug

    def clip(self, bar):
        return self.clips[max(0, int(np.searchsorted(self.firsts, bar + 1e-6, "right")) - 1)]

    def loudness(self):
        """0..1 for every frame: how loud the track sounds, or each clip's own level.

        At 0.68 a picture is exactly as bright as its picture.glsl draws it.

        Low rumble counts for little, as it does to the ear. Each clip is measured
        by itself, so the light steps up where the clip starts.
        """
        out = np.array([self.clip((i / FPS - self.start) / self.BAR).level or 0.0 for i in range(int(self.length * FPS))], float)
        rate = 22050
        if self.track:
            raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(self.track), "-ac", "1", "-ar", str(rate),
                                  "-f", "s16le", "-"], capture_output=True, check=True).stdout
            x = np.frombuffer(raw, np.int16) / 32768
            f = np.fft.rfftfreq(len(x), 1 / rate)
            y = np.fft.irfft(np.fft.rfft(x) * f ** 2 / (f ** 2 + 300 ** 2), len(x)) ** 2
            total = np.concatenate([[0], np.cumsum(y)])
        for i in range(len(out)):
            bar = max(0.0, (i / FPS - self.start) / self.BAR)
            c = self.clip(bar)
            if c.level is not None:
                continue
            if not self.track:
                out[i] = c.effect.LEVEL
                continue
            a, b = max(bar - 1, c.first), min(max(bar + 1, c.first + 1), c.first + c.bars)
            u, v = (min(len(y), int((self.start + q * self.BAR) * rate)) for q in (a, b))
            db = 10 * np.log10((total[v] - total[u]) / max(1, v - u) + 1e-9)
            out[i] = np.clip((db + 53) / 28, 0, 1) ** 2
        return out


class Now:
    """One moment of a show. Movements and laser looks get this; a clip's settings are on it by name."""

    def __init__(self, show, seconds):
        self.show, self.seconds_in = show, seconds
        self.BAR, self.BEAT = show.BAR, show.BEAT
        self.show_bar = (seconds - show.start) / show.BAR
        self.clip = c = show.clip(self.show_bar)
        self.bar, self.bars = self.show_bar - c.first, c.bars
        self.t, self.span = self.bar * show.BAR, c.bars * show.BAR
        self.done = min(1.0, max(0.0, self.bar / c.bars))
        self.beat = self.t / show.BEAT
        for one, many in (("kick", "kicks"), ("snare", "snares"), ("hit", "hits"), ("note", "notes")):
            all_ = show.beats[many]
            n = int(np.searchsorted(all_, self.show_bar + 1e-6, "right"))
            setattr(self, many, n)  # how many so far in the show
            setattr(self, f"{one}_ago", (self.show_bar - all_[n - 1]) * show.BAR if n else 99.0)  # seconds
        for key, value in c.settings.items():
            setattr(self, key, value)
        # 0 (empty) to 1 (full): in as the clip begins, out before the next, with a small one between.
        x = self.bar * 2 / c.settings.get("breath_bars", 2)
        self.breath = float(0.78 * (0.5 + 0.5 * np.cos(np.pi * (x - 0.25))) + 0.22 * (0.5 + 0.5 * np.cos(2 * np.pi * (x - 0.2))))
        self._pose = None

    @property
    def lit(self):
        """0 to 1: the clip's fades, and its dark moment at the end."""
        c = self.clip
        k = 1.0
        if c.fade_in:
            k *= smooth(self.bar, 0, c.fade_in)
        if c.fade_out:
            k *= 1 - smooth(self.bar, c.bars - c.fade_out, c.bars)
        return 0.0 if c.dark_end and self.bar >= c.bars - c.dark_end else float(k)

    def pose(self):
        """(positions, quaternions xyzw, how solid 0..1) of every cube."""
        if self._pose is None:
            move = self.clip.effect.pose
            self._pose = move(self) if move else (CENTRES.copy(), quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N))
        return self._pose

    def before(self, seconds):
        """The same clip a moment ago."""
        return Now(self.show, self.seconds_in - min(seconds, max(0.0, self.t)))


if __name__ == "__main__":
    for kind, names, get in (("Effects", effect_names(), effect), ("Laser looks", look_names(), look)):
        print(f"{kind}:")
        for name in names:
            x = get(name)
            print(f"  {name:9} {getattr(x, 'ABOUT', '')}")
            if getattr(x, "SETTINGS", None):
                print(f"  {'':9} settings: " + ", ".join(f"{k} = {v}" for k, v in x.SETTINGS.items()))
        print()
