"""Reads videos frame by frame, through ffmpeg."""

import subprocess
from collections import OrderedDict

import numpy as np

from . import mapping


class Film:
    def __init__(self, path, wide=1280, fps=30):
        self.path, self.fps = str(path), fps
        self.info = mapping.probe(path)
        w, h = self.info["width"], self.info["height"]
        k = min(1.0, wide / w)
        self.size = max(2, round(w * k / 2) * 2), max(2, round(h * k / 2) * 2)
        self.frames = max(1, int(self.info["seconds"] * fps))
        self.pipe, self.next = None, -1
        self.kept = OrderedDict()

    def close(self):
        if self.pipe:
            self.pipe.kill()
            self.pipe.stdout.close()
            self.pipe.wait()
        self.pipe = None

    def _seek(self, i):
        self.close()
        w, h = self.size
        self.pipe = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", f"{i / self.fps:.4f}", "-i", self.path, "-vf", f"fps={self.fps},scale={w}:{h},vflip",
                                      "-f", "rawvideo", "-pix_fmt", "rgba", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=w * h * 4,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.next = i

    def frame(self, i, loop=True):
        """Frame `i` as (height, width, 4) bytes, bottom row first. None after the end."""
        if not loop and i >= self.frames:
            return None
        i = int(i) % self.frames
        if i in self.kept:
            self.kept.move_to_end(i)
            return self.kept[i]
        if self.pipe is None or not 0 <= i - self.next < 40:
            self._seek(i)
        w, h = self.size
        got = None
        while self.next <= i:
            raw = self.pipe.stdout.read(w * h * 4)
            if len(raw) < w * h * 4:  # shorter than it says
                self.close()
                if self.next > 0:
                    self.frames = max(1, self.next)
                return self.kept[next(reversed(self.kept))] if self.kept else np.zeros((h, w, 4), np.uint8)
            got = np.frombuffer(raw, np.uint8).reshape(h, w, 4)
            self.next += 1
        self.kept[i] = got
        while len(self.kept) > 24:
            self.kept.popitem(last=False)
        return got


_open = {}


def get(path, wide=1280):
    key = str(path), wide
    if key not in _open:
        _open[key] = Film(path, wide)
    return _open[key]


def close(path=None):
    for key in [k for k in _open if path is None or k[0] == str(path)]:
        _open.pop(key).close()
