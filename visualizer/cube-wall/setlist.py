"""Join finished shows into one set: a single Beam file that play.py runs from the first song to the last.

    python setlist.py sets/signs-of-distress.toml     # into dist/signs-of-distress
    python play.py sets/signs-of-distress.toml --now

Build every show with build.py first. Beam can't open a file over 2 GB, so the set
carries copies of the videos that are packed tighter. A copy is only made again when
its show has been built again.
"""

import argparse
import subprocess
import sys
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import build
from library import HERE, Show

ROOM = 1.85e9  # bytes for all the videos
MOST = 2 ** 31 - 1  # the biggest file Beam can read


class Set:
    def __init__(self, path):
        self.path = Path(path).resolve()
        data = tomllib.loads(self.path.read_text(encoding="utf-8"))
        self.name, self.slug = data.get("name", self.path.stem), self.path.stem
        self.gap = max(1.0, float(data.get("gap", 2.0)))
        self.dist = HERE / "dist" / self.slug
        if self.dist in [HERE / "dist" / Path(s).stem for s in data["shows"]]:
            raise SystemExit(f"The set and one of its shows are both called {self.slug}. Rename the set's file.")
        self.shows = [Show(self.path.parent / s) for s in data["shows"]]

    @property
    def length(self):
        return sum(s.length for s in self.shows) + self.gap * (len(self.shows) - 1)


def is_set(path):
    return "shows" in tomllib.loads(Path(path).read_text(encoding="utf-8"))


def pack(source, out, rate, force):
    """A smaller copy of one video. It keeps a full picture every half second, so that jumps land quickly."""
    if not force and out.exists() and out.stat().st_mtime > source.stat().st_mtime:
        return
    part = out.with_suffix(".part.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(source), "-an", "-c:v", "libx264", "-preset", "medium", "-b:v", str(int(rate)),
                    "-maxrate", str(int(rate * 2.5)), "-bufsize", str(int(rate * 5)), "-g", "15", "-bf", "2", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(part)], check=True, creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
    part.replace(out)
    print(f"{out.name}: {out.stat().st_size / 1e6:.0f} MB", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("set", type=Path)
    p.add_argument("--again", action="store_true", help="make every copy again")
    p.add_argument("--videos", action="store_true", help="only make copies, of the shows that are built so far")
    p.add_argument("--jobs", type=int, default=2)
    args = p.parse_args()
    one = Set(args.set)
    one.dist.mkdir(parents=True, exist_ok=True)
    began = time.perf_counter()
    sources = [(n, s, v, build.video(s, v)) for n, s in enumerate(one.shows, 1) for v in build.VIEWS]
    missing = sorted({s.slug for _, s, _, f in sources if not f.exists() or not (s.dist / "lasers.npz").exists()})
    if missing and not args.videos:
        sys.exit(f"Build these shows first: {', '.join(missing)}")
    seconds, jobs, outs = sum(s.length for s in one.shows), [], []
    for n, s, v, f in sources:
        out = one.dist / f"{n:02d}-{s.slug}-{v}.mp4"
        outs.append(out)
        if s.slug not in missing:
            # The same share of the room for every second. The sides are mostly dark and need little.
            jobs.append((f, out, min(ROOM * 8 / seconds * (0.86 if v == "front" else 0.07), f.stat().st_size * 8 / s.length), args.again))
    with ThreadPoolExecutor(args.jobs) as pool:
        for _ in pool.map(lambda j: pack(*j), jobs):
            pass
    if args.videos:
        return
    out = one.dist / f"{one.slug}.beam"
    build.pack(out, outs, one.slug)
    if out.stat().st_size > MOST:
        sys.exit("That is too big for Beam. Take a show out of the set.")
    at = 0.0
    for n, s in enumerate(one.shows, 1):
        print(f"{n:3}  {int(at // 60):2}:{int(at % 60):02}  {s.name}")
        at += s.length + one.gap
    print(f"{int(one.length // 60)}:{int(one.length % 60):02} in all. Done in {time.perf_counter() - began:.0f} s")


if __name__ == "__main__":
    main()
