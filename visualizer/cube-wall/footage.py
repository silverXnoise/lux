"""Old film on the wall: on the faces of the big cube as it turns, or across every cube.

A show lists it as [[footage]], timed in seconds of the track (see README.md). The film itself is
downloaded the first time, into dist/footage, and cut and levelled there.

    python footage.py                          # every film that shows can use, and where it is from
    python footage.py shows/still-no.toml      # get and cut a show's film now
"""

import hashlib
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np

import master  # noqa: F401  (finds motion)
from motion import quaternion
from stage import BOOTH, CENTRES, HALVES

FPS = 30
SIZE = 320  # pixels each way: a picture is stretched to a square here, and back on the wall
FOLDER = Path(__file__).resolve().parent / "dist" / "footage"
ARCHIVE = "https://archive.org/download/"
SOURCES = {  # name: (where it is from, what it is)
    "inauguration-1941": (ARCHIVE + "youtube-XyGDokPfxi8/XyGDokPfxi8.mp4", "Castle Films newsreel of Roosevelt's third inauguration. FDR Library, video 234 (CC0)"),
    "crowds-1941": (ARCHIVE + "gov.fdr.131/gov.fdr.131_512kb.mp4", "Silent colour film of the same day: crowds, flags, tanks. FDR Library, video 131 (CC0)"),
    "congress-1979": ("https://catalog.archives.gov/medialz/mopix/306/GENERAL/40461.wmv", "Carter's State of the Union, January 23, 1979: the first two minutes. National Archives, NAID 50498"),
    "carter-1979": (None, "The whole of that speech. Download it by hand from https://millercenter.org/the-presidency/presidential-speeches/january-23-1979-state-union-address"),
}
KEYS = {"at", "seconds", "source", "from", "speed", "times", "crop", "level", "leak", "on", "turns", "fade"}
NOTHING = {"foot": (0.0, 0.0, 0.0, 0.0), "foot_run": 0.0}


def source(name):
    """The file of a film, downloaded if it isn't here yet. A path to your own film works too."""
    if name not in SOURCES:
        if Path(name).exists():
            return Path(name)
        raise SystemExit(f"There is no film called {name!r}. Choose from: {', '.join(SOURCES)}, or give the path of a film")
    url, about = SOURCES[name]
    have = sorted(FOLDER.glob(f"{name}.*"))
    have = [f for f in have if f.suffix != ".part"]
    if have:
        return have[0]
    if not url:
        raise SystemExit(f"The film {name!r} is not here. {about}, and save it as {FOLDER / (name + '.mp4')}")
    FOLDER.mkdir(parents=True, exist_ok=True)
    file = FOLDER / (name + Path(url).suffix)
    part = file.with_suffix(".part")
    print(f"Getting {name}: {about}", flush=True)
    urllib.request.urlretrieve(url, part)
    part.replace(file)
    return file


class Footage:
    """The film of one show."""

    def __init__(self, entries, folder):
        self.cuts, count = [], 0
        for e in sorted(entries, key=lambda e: e["at"]):
            extra = set(e) - KEYS
            if extra or not {"at", "seconds", "source"} <= set(e):
                raise SystemExit(f"footage at {e.get('at')}: " + (f"unknown setting {', '.join(sorted(extra))}" if extra else "it needs at, seconds and source"))
            if e.get("on", "cube") not in ("cube", "wall"):
                raise SystemExit(f"footage at {e['at']}: `on` is \"cube\" or \"wall\"")
            c = {"from": 0.0, "speed": 1.0, "crop": [0, 0, 1, 1], "level": 1.0, "leak": 0.0, "on": "cube", "turns": 0, "fade": 0.0, **e}
            if c["source"] not in SOURCES:
                c["source"] = str((folder / c["source"]).resolve())
            c["first"], c["count"] = count, int(np.ceil(c["seconds"] * FPS)) + 1
            count += c["count"]
            self.cuts.append(c)
        self.count, self._frames = count, None

    def _film_times(self, c):
        t = np.arange(c["count"]) / FPS
        if "times" in c:  # [[second of the track, second of the film], ...]
            a = np.array(c["times"], float)
            return np.interp(c["at"] + t, a[:, 0], a[:, 1])
        return c["from"] + t * c["speed"]

    @property
    def file(self):
        """Every picture the show uses, one after another, SIZE x SIZE grey bytes each. Made when first needed."""
        plan = [[c[k] for k in ("at", "seconds", "source", "from", "speed", "crop")] + [c.get("times")] for c in self.cuts]
        file = FOLDER / f"cut-{hashlib.md5(json.dumps([SIZE, FPS, plan]).encode()).hexdigest()[:12]}.bin"
        if not file.exists():
            FOLDER.mkdir(parents=True, exist_ok=True)
            part = file.with_suffix(".part")
            with part.open("wb") as f:
                for c in self.cuts:
                    f.write(self._cut(c).tobytes())
            part.replace(file)
        return file

    def _cut(self, c):
        want = self._film_times(c)
        a, (x, y, w, h) = max(0.0, want.min() - 0.1), c["crop"]
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(a), "-t", str(want.max() - a + 0.3), "-i", str(source(c["source"])),
                              "-vf", f"fps=60,crop=iw*{w}:ih*{h}:iw*{x}:ih*{y},scale={SIZE}:{SIZE}:flags=lanczos,format=gray",
                              "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        v = np.frombuffer(raw, np.uint8).reshape(-1, SIZE, SIZE)
        if not len(v):
            raise SystemExit(f"footage at {c['at']}: the film {c['source']} has nothing at {c['from']} s")
        v = v[np.clip(np.round((want - a) * 60).astype(int), 0, len(v) - 1)]
        lo, hi = np.percentile(v[::5], (2, 98.5))
        return (np.clip((v - lo) / max(20.0, hi - lo), 0, 1) * 255).astype(np.uint8)

    def cut(self, t):
        """The piece of film that is on at this second of the track, or None. The last one listed wins."""
        return next((c for c in reversed(self.cuts) if c["at"] <= t + 1e-6 < c["at"] + c["seconds"]), None)

    def picture(self, t):
        """The number of the picture to show, or -1."""
        c = self.cut(t)
        return c["first"] + min(c["count"] - 1, int((t - c["at"]) * FPS + 1e-3)) if c else -1

    def frame(self, number):
        if self._frames is None:
            self._frames = np.memmap(self.file, np.uint8, "r").reshape(-1, SIZE, SIZE)
        return self._frames[number]

    def values(self, now):
        """For engine/main.glsl: how bright, how far it leaks, on the cube (0) or the wall (1), and seconds since the cut."""
        c = self.cut(now.seconds_in)
        if not c:
            return NOTHING
        ago = now.seconds_in - c["at"]
        done = ago / c["seconds"]
        level = c["level"] * now.lit
        if c["fade"]:
            level *= np.clip(ago / c["fade"], 0, 1) * np.clip((c["seconds"] - ago) / c["fade"], 0, 1)
        leak = c["leak"] if isinstance(c["leak"], (int, float)) else np.interp(done, np.linspace(0, 1, len(c["leak"])), c["leak"])
        return {"foot": (float(level), float(leak), float(c["on"] == "wall"), float(ago)), "foot_run": float(c["first"] % 97)}

    def turned(self, t, pose):
        """The big cube turning with the film on it, a quarter at a time: it lingers with a face to the front."""
        c = self.cut(t)
        if not c or not c["turns"]:
            return pose
        x = np.clip((t - c["at"]) / c["seconds"], 0, 1) * abs(c["turns"])
        x -= 0.82 * np.sin(2 * np.pi * x) / (2 * np.pi)
        p, q, solid = (np.array(v, float) for v in pose)
        a = np.zeros(len(p))
        a[BOOTH] = np.sign(c["turns"]) * x * np.pi / 2
        q[BOOTH] = quaternion(np.tile([0.0, 0, 1], (len(p), 1)), a)[BOOTH]
        out = 0.12 + (np.abs(np.sin(2 * (x % 1) * np.pi / 2)) * 0.42) * HALVES[BOOTH, 1]  # its corners need the room
        p[BOOTH] = CENTRES[BOOTH] - [0, out, 0]
        solid[BOOTH] = 1
        return p, q, solid


if __name__ == "__main__":
    if len(sys.argv) > 1:
        import library
        f = library.Show(sys.argv[1]).footage
        print(f"{f.file}: {f.count} pictures" if f else "This show has no footage.")
    else:
        for name, (url, about) in SOURCES.items():
            print(f"{name}\n  {about}\n  {url or 'by hand'}")
