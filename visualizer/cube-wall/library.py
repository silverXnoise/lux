"""The effect and laser templates, and the shows made from them.

    python library.py    # list every template and its settings
"""

import importlib.util
import math
import subprocess
import tomllib
from pathlib import Path

import numpy as np

import footage
import master
import lasers
import motion
import performer
from motion import quaternion, smooth  # noqa: F401
from stage import BOOTH, CELL, CENTRES, HALVES, HEIGHT, PROJECTOR, WIDTH  # noqa: F401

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


FAR = np.hypot(CENTRES[:, 0] - CENTRES[BOOTH, 0], CENTRES[:, 2] - CENTRES[BOOTH, 2])  # metres from the big cube


def _crawl():
    """0 to 1 for every cube: when a spark that jumps to the nearest cube it hasn't touched gets there."""
    left, at, order = set(range(N)), int(np.argmin(CENTRES[:, 0] + CENTRES[:, 2])), np.zeros(N)
    for k in range(N):
        order[at] = k / N
        left.discard(at)
        if left:
            at = min(left, key=lambda i: np.linalg.norm((CENTRES[i] - CENTRES[at])[[0, 2]]) + 0.02 * RANDOM[i, 5])
    return order


ORDER = _crawl()


PLANE = -1.2  # how far out the projector is in focus (y): a flat picture is drawn on this plane


def flat(points):
    """Where points in space sit in the flat picture, as (x, z). The same as screen() in the shaders."""
    p = np.asarray(points, float)
    k = (PLANE - PROJECTOR[1]) / (p[..., 1] - PROJECTOR[1])
    return np.stack([p[..., 0] * k, PROJECTOR[2] + (p[..., 2] - PROJECTOR[2]) * k], -1)


def raised(xz):
    """Points of the flat picture, back in space for the lasers."""
    xz = np.asarray(xz, float)
    return np.stack([xz[..., 0], np.full(xz.shape[:-1], PLANE), xz[..., 1]], -1)


MID = flat(CENTRES[BOOTH] - [0, HALVES[BOOTH, 1], 0])  # the big cube's middle in the flat picture


def rings(now, speed, width, fade):
    """How hard every cube is pushed, 0 to about 1, by rings that run out from the big cube on each kick."""
    ago = now.seconds_in - np.array([k for k in now.show.beats["kicks"] if now.clip.start <= k + 1e-6 and 0 <= now.seconds_in - k < 6 * fade])
    push = np.zeros(N)
    for s in ago:
        push += np.exp(-((FAR - 0.3 - speed * s) / width) ** 2) * np.exp(-s / fade) * min(1.0, s / 0.03)
    return np.minimum(push, 1.15)


# --- Templates ----------------------------------------------------------------
DEFAULTS = {"LASERS": None, "LASER_COLOURS": ((1, 1, 1), (0.1, 0.8, 1)), "LASER_LEVEL": 1.0, "FLASH": 0.0, "LEVEL": 0.68, "DECAY": 4.5,
            "KICKS": "x...............", "SNARES": "........x.......", "NOTES": "", "SETTINGS": {}, "pose": None,
            "uniforms": None, "data": None}


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def effect_names():
    return sorted(p.parent.name for p in HERE.glob("effects/*/effect.py"))


def look_names():
    return sorted(p.stem for p in HERE.glob("looks/*.py"))


def transition_names():
    return sorted(p.stem for p in HERE.glob("transitions/*.py"))


_effects, _looks, _transitions = {}, {}, {}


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


def transition(name):
    if name not in _transitions:
        path = HERE / "transitions" / f"{name}.py"
        if not path.exists():
            raise SystemExit(f"There is no transition called {name!r}. Choose from: {', '.join(transition_names())}")
        _transitions[name] = _load(path, f"transition_{name}")
    return _transitions[name]


def times(p, q):
    """Two rotations, q first."""
    a, b = p[:, :3], q[:, :3]
    return np.column_stack([p[:, 3:] * b + q[:, 3:] * a + np.cross(a, b), p[:, 3] * q[:, 3] - (a * b).sum(1)])


def half_turn(w):
    """The angle of a cube that turns over as `w` goes 0 to 1. It changes sides halfway, when it is edge-on."""
    return np.pi / 2 * np.where(w < 0.5, 2 * w, 2 * w - 2)


class Change:
    """A moment on the way from one clip to the next. The change ends exactly as the next clip starts."""

    def __init__(self, now):
        c, after = now.clip, now.clip.next
        self.a, self.b = now, Now(now.show, now.seconds_in, after)
        self.kind = after.transition
        self.x = 1 - (after.start - now.seconds_in) / min(after.transition_seconds, c.bars * c.BAR)
        self.colour = after.transition_colour or self.kind.COLOUR
        self.w, move, axis, angle = self.kind.move(self.x, self)  # w: how far each cube has gone over, 0 to 1
        (pa, qa, sa), (pb, qb, sb) = self.a.pose(), self.b.pose()
        w = np.clip(self.w, 0, 1)
        k = (w * w * (3 - 2 * w))[:, None]
        q = qa * (1 - k) + qb * k * np.where((qa * qb).sum(1) < 0, -1, 1)[:, None]
        q = times(quaternion(axis, angle), q / np.linalg.norm(q, axis=1)[:, None])
        self.pose = pa * (1 - k) + pb * k + move, q, sa * (1 - k[:, 0]) + sb * k[:, 0]
        if now.show.footage:
            self.pose = now.show.footage.turned(now.seconds_in, self.pose)


# --- Shows --------------------------------------------------------------------
CLIP_KEYS = {"effect", "bars", "lasers", "laser_colours", "laser_level", "kicks", "snares", "notes", "level", "hue", "tint",
             "flash", "fade_in", "fade_out", "dark_end", "loop", "settings", "at", "breath", "age",
             "ripple", "ripple_hits", "glitch", "glitch_hits",
             "transition", "transition_seconds", "transition_colour", "reveal", "reveal_style", "reveal_colour", "dj"}
REVEAL_STYLES = {
    "frame": "Square frames run out from the big cube over a dim wall", "burst": "Rays shoot out from behind the big cube",
    "black": "The whole wall goes black and only the big cube's outline is left", "halo": "A soft glow round the big cube, with the picture still there",
}


class Flash:
    """What the DJ's spotlights do at one moment."""

    def __init__(self, level=0.0, ago=99.0, seconds=0.0, style="frame", colour=(1, 1, 1)):
        self.level, self.ago, self.seconds, self.style, self.colour = level, ago, seconds, style, colour


class Clip:
    def __init__(self, data, first, bars, start, BAR, drums=()):
        extra = set(data) - CLIP_KEYS
        if extra or "effect" not in data:
            raise SystemExit(f"Clip at bar {first:g}: " + (f"unknown setting {', '.join(sorted(extra))}" if extra else "no effect"))
        self.name, self.first, self.bars = data["effect"], first, bars
        self.start, self.BAR = start, BAR  # seconds into the track, and seconds in a bar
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
        age = data.get("age", 0)  # how old the wall is, 0 new to 1 dust, or [from, to]
        self.age = tuple(map(float, age)) if isinstance(age, (list, tuple)) else (float(age), float(age))
        self.ripple, self.glitch = float(data.get("ripple", 0)), float(data.get("glitch", 0))  # how hard thumps and clicks shake the wall
        self.follow, self.next = data.get("breath") == "track", None
        self.transition = transition(data["transition"]) if data.get("transition", "none") != "none" else None
        self.transition_seconds = float(data.get("transition_seconds", getattr(self.transition, "SECONDS", 0)))
        self.transition_colour = data.get("transition_colour")
        self.reveal_style, self.reveal_colour = data.get("reveal_style", "frame"), tuple(data.get("reveal_colour", (1, 1, 1)))
        if self.reveal_style not in REVEAL_STYLES:
            raise SystemExit(f"{self.name} at bar {first:g}: there is no reveal called {self.reveal_style!r}. Choose from: {', '.join(REVEAL_STYLES)}")
        self.reveals = self._reveals(data.get("reveal", ""))
        self.dance = self._dance(data.get("dj", performer.USUAL))
        self.beats = {k: self._times(data.get(k, getattr(e, k.upper()))) for k in ("kicks", "snares", "notes")}
        # None: as they are heard in the track.
        self.ripple_hits, self.glitch_hits = (self._times(data[k]) if data.get(k, "auto") != "auto" else None for k in ("ripple_hits", "glitch_hits"))
        for d in drums:  # the show's own drums, where the clip says nothing else
            if d["at"] <= start + 1e-6 < d["end"]:
                for k in ("kicks", "snares"):
                    if k not in data:
                        self.beats[k] = self._drums(d, k)

    def _bar(self, text, what):
        """A bar of the clip as seconds of the track. Below 0 it counts back from the clip's end."""
        try:
            bar = float(text)
        except ValueError:
            raise SystemExit(f"{self.name} at bar {self.first:g}: {what} needs a bar number, not {text!r}") from None
        bar += self.bars if text.startswith("-") else 0
        if not -1e-6 <= bar < self.bars:
            raise SystemExit(f"{self.name} at bar {self.first:g}: {what} at bar {text} is outside the clip, which has {self.bars:g} bars")
        return self.start + max(0.0, bar) * self.BAR

    def _reveals(self, text):
        """"6 2, -0.5 1" shows the DJ at bar 6 for two beats, and half a bar before the end for one: [(start, seconds)]."""
        out = []
        for part in filter(None, (x.split() for x in text.split(","))):
            if len(part) != 2:
                raise SystemExit(f"{self.name} at bar {self.first:g}: write each reveal as a bar and how many beats, like 6 2: {text!r}")
            try:
                beats = float(part[1])
            except ValueError:
                beats = 0
            if beats <= 0:
                raise SystemExit(f"{self.name} at bar {self.first:g}: a reveal's beats must be a number above 0: {text!r}")
            out.append((self._bar(part[0], "a reveal"), beats * self.BAR / 4))
        return sorted(out)

    def _dance(self, text):
        """"mix, -2 rise" mixes, then lifts both arms from two bars before the end: [(start, clip's start, move)]."""
        out = []
        for part in filter(None, (x.split() for x in text.split(","))):
            name = part[-1]
            if name not in performer.MOVES or len(part) > 2:
                raise SystemExit(f"{self.name} at bar {self.first:g}: write the DJ's moves like: mix, -2 rise. The moves are: {', '.join(performer.MOVES)}")
            out.append((self._bar(part[0], "a move") if len(part) == 2 else self.start, self.start, name))
        out.sort(key=lambda m: m[0])
        if not out or out[0][0] > self.start + 1e-6:
            out.insert(0, (self.start, self.start, performer.USUAL))
        return out

    def _drums(self, d, kind):
        """The show's drums that fall in this clip. Their patterns count from where the drums begin."""
        steps = "".join(d.get(kind, "").split())
        if "x" not in steps:
            return []
        if len(steps) % 16 or set(steps) - set("x."):
            raise SystemExit(f"drums at {d['at']}: a pattern needs 16 steps a bar, each x or a dot: {steps!r}")
        step, end = self.BAR / 16, min(d["end"], self.start + self.bars * self.BAR)
        first = math.ceil((self.start - d["at"]) / step - 1e-6)
        out = [d["at"] + i * step for i in range(first, math.ceil((end - d["at"]) / step - 1e-6)) if steps[i % len(steps)] == "x"]
        return [max(x, self.start) for x in out]

    def _times(self, text):
        """When every hit falls, in seconds of the track.

        Either a list of those, or 16 steps to a bar, repeated through the clip.
        A lone "x" is one hit at the start.
        """
        if isinstance(text, list):
            return [x for x in text if self.start <= x < self.start + self.bars * self.BAR]
        steps = "".join(text.split())
        if steps == "x":
            return [self.start]
        if "x" not in steps:
            return []
        if len(steps) % 16 or set(steps) - set("x."):
            raise SystemExit(f"{self.name} at bar {self.first:g}: a pattern needs 16 steps a bar, each x or a dot: {text!r}")
        return [self.start + i / 16 * self.BAR for i in range(math.ceil(self.bars * 16 - 1e-6)) if steps[i % len(steps)] == "x"]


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
        self.quiet, self.loud = data.get("loudness", (-53, -25))  # decibels at brightness 0 and 1
        self.noir = float(data.get("noir", 0))  # 0 to 1: pull every colour to cold white and deep red
        clips = data.get("clips", [])
        if not clips:
            raise SystemExit("The show has no clips.")
        self.clips, first, at = [], 0, self.start
        for n, c in enumerate(clips):
            at = float(c.get("at", at))
            if n + 1 < len(clips) and "at" in clips[n + 1]:
                end = float(clips[n + 1]["at"])
            elif n + 1 == len(clips) and "end" in data:
                end = float(data["end"])
            else:
                end = at + float(c.get("bars", 8)) * self.BAR
            clip = Clip(c, first, (end - at) / self.BAR, at, self.BAR, data.get("drums", ()))
            self.clips.append(clip)
            first += math.ceil(clip.bars - 1e-6)  # so the laser looks step in time with each clip
            at = end
        self.length = at
        for one, after in zip(self.clips, self.clips[1:]):
            one.next = after
        self.beats = {k: np.sort(np.array([x for c in self.clips for x in c.beats[k]], float)) for k in ("kicks", "snares", "notes")}
        self.beats["hits"] = np.sort(np.concatenate([self.beats["kicks"], self.beats["snares"]]))
        self.starts = [c.start for c in self.clips]
        self.dance = [m for c in self.clips for m in c.dance]
        self.reveals = sorted(((*r, c) for c in self.clips for r in c.reveals), key=lambda r: r[0])
        self.dist = HERE / "dist" / self.slug
        self.footage = footage.Footage(data["footage"], self.path.parent) if data.get("footage") else None

        self._swell = self._bands = self._wave = None

    def clip(self, seconds):
        return self.clips[max(0, int(np.searchsorted(self.starts, seconds + 1e-6, "right")) - 1)]

    def flash(self, seconds):
        """The DJ's spotlights at a moment: on at once, a little lower while they hold, and out in a blink."""
        best = Flash()
        for start, length, clip in self.reveals:
            ago = seconds - start
            if ago < -1e-6 or ago > length + 0.25:
                continue
            level = 0.82 + 0.18 * math.exp(-ago * 7) if ago < length else 0.82 * math.exp(-(ago - length) / 0.045)
            if level > max(0.01, best.level):
                best = Flash(level, max(0.0, ago), length, clip.reveal_style, clip.reveal_colour)
        return best

    def _sound(self, low, high, rate=22050):
        """The track's power, sample by sample: from about `low` hertz up, and under `high`."""
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(self.track), "-ac", "1", "-ar", str(rate),
                              "-f", "s16le", "-"], capture_output=True, check=True).stdout
        x = np.frombuffer(raw, np.int16) / 32768
        f = np.fft.rfftfreq(len(x), 1 / rate)
        return np.fft.irfft(np.fft.rfft(x) * f ** 2 / (f ** 2 + low ** 2) * (f < high), len(x)) ** 2

    def swell(self, seconds):
        """0..1: how far the track's chords have swelled, against the rest of the clip."""
        if self._swell is None:
            step = 22050 // FPS
            y = self._sound(600, 2500)
            y = y[:len(y) // step * step].reshape(-1, step).mean(1)
            bell = np.hanning(int(0.7 * FPS) + 2)
            y = np.log10(np.convolve(y, bell / bell.sum(), "same") + 1e-7)
            self._swell = np.zeros(int(self.length * FPS) + 2)
            for c in self.clips:
                a, b = int(c.start * FPS), min(len(self._swell), int((c.start + c.bars * self.BAR) * FPS) + 2)
                part = y[a:b]
                lo, hi = np.percentile(part, 8), np.percentile(part, 97)
                self._swell[a:a + len(part)] = smooth(part, lo, max(hi, lo + 0.3))
        return float(np.interp(seconds * FPS, np.arange(len(self._swell)), self._swell))

    def sound(self, seconds):
        """The track right now: bass, the voice's range, and hiss, each 0 to 1, and how noisy (not sung) it is."""
        if self._bands is None:
            n = int(self.length * FPS) + 2
            self._bands, self._wave = np.zeros((n, 4)), np.zeros(1)
            if self.track:
                raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(self.track), "-ac", "1", "-ar", "22050",
                                      "-f", "s16le", "-"], capture_output=True, check=True).stdout
                self._wave = x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
                f = np.fft.rfftfreq(1024, 1 / 22050)
                step = 22050 / FPS
                pad = np.concatenate([np.zeros(512, np.float32), x, np.zeros(2048, np.float32)])
                k = np.minimum((np.arange(n) * step).astype(int), len(pad) - 1024)
                p = np.concatenate([np.abs(np.fft.rfft(pad[k[i:i + 1000, None] + np.arange(1024)] * np.hanning(1024))) ** 2
                                    for i in range(0, n, 1000)]) + 1e-7
                for j, (lo, hi) in enumerate(((20, 150), (350, 3500), (3500, 9000))):
                    e = np.log10(p[:, (f >= lo) & (f < hi)].mean(1))
                    self._bands[:, j] = smooth(e, np.percentile(e, 25), np.percentile(e, 98))
                m = p[:, (f >= 350) & (f < 3500)]
                self._bands[:, 3] = smooth(np.exp(np.log(m).mean(1)) / m.mean(1), 0.05, 0.45)
        return self._bands[min(len(self._bands) - 1, max(0, round(seconds * FPS)))]

    def wave(self, seconds, points, spread=0.012):
        """The track's own waveform at this moment, `spread` seconds of it, about -1 to 1."""
        self.sound(0)
        x, i, n = self._wave, int(seconds * 22050), int(spread * 22050)
        part = x[max(0, i):i + 2 * n + 64]
        if len(part) < 2 * n + 64:
            return np.zeros(points)
        part = np.diff(np.convolve(part, np.hanning(26) / 12.5, "valid"))  # less bass and less hiss
        up = np.flatnonzero((part[:n] <= 0) & (part[1:n + 1] > 0))  # start on a rising edge, so it stands still
        j = up[0] if len(up) else 0
        part = part[j:j + n]
        return np.interp(np.linspace(0, len(part) - 1, points), np.arange(len(part)), part) * 18

    def loudness(self):
        """0..1 for every frame: how loud the track sounds, or each clip's own level.

        At 0.68 a picture is exactly as bright as its picture.glsl draws it.

        Low rumble counts for little, as it does to the ear. Each clip is measured
        by itself, so the light steps up where the clip starts.
        """
        out = np.array([self.clip(i / FPS).level or 0.0 for i in range(int(self.length * FPS))], float)
        rate = 22050
        if self.track:
            y = self._sound(300, rate)
            total = np.concatenate([[0], np.cumsum(y)])
        for i in range(len(out)):
            t = max(self.start, i / FPS)
            c = self.clip(t)
            if c.level is not None:
                continue
            if not self.track:
                out[i] = c.effect.LEVEL
                continue
            a, b = max(t - self.BAR, c.start), min(max(t + self.BAR, c.start + self.BAR), c.start + c.bars * self.BAR)
            u, v = (min(len(y), int(q * rate)) for q in (a, b))
            db = 10 * np.log10((total[v] - total[u]) / max(1, v - u) + 1e-9)
            out[i] = np.clip((db - self.quiet) / (self.loud - self.quiet), 0, 1) ** 2
        return out


class Now:
    """One moment of a show. Movements and laser looks get this; a clip's settings are on it by name."""

    def __init__(self, show, seconds, clip=None):
        self.show, self.seconds_in = show, seconds
        self.BAR, self.BEAT = show.BAR, show.BEAT
        self.clip = c = clip or show.clip(seconds)
        self.bar, self.bars = (seconds - c.start) / show.BAR, c.bars
        self.show_bar = c.first + self.bar
        self.t, self.span = self.bar * show.BAR, c.bars * show.BAR
        self.done = min(1.0, max(0.0, self.bar / c.bars))
        self.beat = self.t / show.BEAT
        for one, many in (("kick", "kicks"), ("snare", "snares"), ("hit", "hits"), ("note", "notes")):
            all_ = show.beats[many]
            n = int(np.searchsorted(all_, seconds + 1e-6, "right"))
            setattr(self, many, n)  # how many so far in the show
            setattr(self, f"{one}_ago", seconds - all_[n - 1] if n else 99.0)  # seconds
        for key, value in c.settings.items():
            setattr(self, key, value)
        # 0 (empty) to 1 (full): in as the clip begins, out before the next, with a small one between.
        x = self.bar * 2 / c.settings.get("breath_bars", 2)
        self.breath = float(0.78 * (0.5 + 0.5 * np.cos(np.pi * (x - 0.25))) + 0.22 * (0.5 + 0.5 * np.cos(2 * np.pi * (x - 0.2))))
        if c.follow and show.track:
            self.breath = show.swell(seconds)
        self.low, self.voice, self.hiss, self.noise = map(float, show.sound(seconds)) if show.track else (0.5, 0.5, 0.3, 0.0)
        self._pose = None
        self.reveal = show.flash(seconds)

    @property
    def changing(self):
        """True while the next clip's transition runs."""
        after = self.clip.next
        return bool(after and after.transition and self.seconds_in >= after.start - min(after.transition_seconds, self.span) + 1e-6)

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
            if self.old:
                import ruin
                self._pose = ruin.worn(self, self._pose)
            if self.shaken:
                import jolts
                self._pose = jolts.shaken(self, self._pose)
            if self.show.footage:
                self._pose = self.show.footage.turned(self.seconds_in, self._pose)
        return self._pose

    @property
    def old(self):
        """True when the clip's wall has any age, so its cubes are out of place."""
        return max(self.clip.age) > 0

    @property
    def moves(self):
        """True when the cubes may be anywhere but at home."""
        cut = self.show.footage and self.show.footage.cut(self.seconds_in)
        return bool(self.clip.effect.pose) or self.old or self.shaken or bool(cut and cut["turns"])

    @property
    def shaken(self):
        """True when the track's own thumps or clicks go through the clip's wall."""
        return max(self.clip.ripple, self.clip.glitch) > 0

    def before(self, seconds):
        """The same clip a moment ago."""
        return Now(self.show, self.seconds_in - min(seconds, max(0.0, self.t)), self.clip)


if __name__ == "__main__":
    for kind, names, get in (("Effects", effect_names(), effect), ("Laser looks", look_names(), look),
                             ("Transitions", transition_names(), transition)):
        print(f"{kind}:")
        for name in names:
            x = get(name)
            print(f"  {name:9} {getattr(x, 'ABOUT', '')}")
            if getattr(x, "SETTINGS", None):
                print(f"  {'':9} settings: " + ", ".join(f"{k} = {v}" for k, v in x.SETTINGS.items()))
        print()
    print("Reveals of the DJ:")
    for name, about in REVEAL_STYLES.items():
        print(f"  {name:10} {about}")
    print("\nThe DJ's moves:")
    for name, about in performer.ABOUT.items():
        print(f"  {name:10} {about}")
