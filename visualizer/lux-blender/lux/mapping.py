"""Works out how a video should land on the set. No Blender in here.

    python mapping.py my-video.mp4    # what it would choose, and why
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

W, H, SAMPLES = 160, 90, 14
WAYS = {
    "projector": "Made for this set: every pixel goes where the front projector would put it",
    "wall": "Flat across the whole wall, as if it were a screen",
    "wrap": "Across the whole wall, wrapped round the sides of the cubes",
    "big_cube": "On the big cube only",
    "each_cube": "The whole picture on every cube",
    "three": "A wide picture split between the left, front and right projectors",
}
CODES = {"projector": 0, "wall": 0, "wrap": 1, "big_cube": 2, "each_cube": 3, "three": 4}


def probe(path):
    got = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,avg_frame_rate,nb_frames,duration:stream_side_data=rotation:format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True)
    data = json.loads(got.stdout or "{}")
    if not data.get("streams"):
        raise ValueError(f"{Path(path).name} has no picture that ffmpeg can read.")
    s = data["streams"][0]
    a, _, b = s.get("avg_frame_rate", "30/1").partition("/")
    fps = float(a) / float(b or 1) if float(b or 1) and float(a) else 30.0
    seconds = float(s.get("duration") or data.get("format", {}).get("duration") or 0)
    w, h = s["width"], s["height"]
    if any(abs(int(x.get("rotation", 0))) % 180 == 90 for x in s.get("side_data_list", ())):
        w, h = h, w
    return {"width": w, "height": h, "fps": fps, "seconds": seconds or 1 / fps}


def look(path, info):
    """A few small frames spread over the video, 0 to 1, bottom row first."""
    out = []
    for k in range(SAMPLES if info["seconds"] > 0.5 else 1):
        at = info["seconds"] * (k + 0.5) / SAMPLES
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{at:.3f}", "-i", str(path), "-frames:v", "1", "-vf", f"scale={W}:{H}",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        if len(raw) == W * H * 3:
            out.append(np.frombuffer(raw, np.uint8).reshape(H, W, 3)[::-1] / 255.0)
    if not out:
        raise ValueError(f"No frame of {Path(path).name} could be read.")
    return np.array(out)


def silhouette():
    """Where the set is in the front projector's picture, in the same small size."""
    import stage
    x, z = np.meshgrid((np.arange(W) + 0.5) / W - 0.5, (np.arange(H) + 0.5) / H - 0.5)
    d = np.stack([x * stage.IMAGE_W, np.full_like(x, stage.IMAGE_Y), z * stage.IMAGE_H + stage.IMAGE_Z], -1).reshape(-1, 3) - stage.PROJECTOR
    return np.isfinite(stage.first_hit(stage.PROJECTOR, d / np.linalg.norm(d, axis=1)[:, None])[0]).reshape(H, W)


def span(lit):
    at = np.flatnonzero(lit)
    return (at[0], at[-1] + 1) if len(at) else (0, len(lit))


def judge(frames, aspect, mask):
    """[(score 0 to 1, way, reason)], best first, and the part of the picture that is used."""
    grey = frames.mean(3)
    peak = np.maximum(grey.max(0), grey.mean(0))
    lit = peak > 0.06
    if not lit.any():
        return [(0.5, "wall", "it is almost black, so there is little to go by")], (0, 0, 1, 1), (0.5, 0.5)
    (x0, x1), (y0, y1) = span(lit.mean(0) > 0.02), span(lit.mean(1) > 0.02)
    crop = (x0 / W, y0 / H, (x1 - x0) / W, (y1 - y0) / H)
    bars = crop[2] * crop[3] < 0.97 and max(crop[2:]) > 0.97 and lit[y0:y1, x0:x1].mean() > 0.9  # black bars beside a full picture
    whole = crop if bars else (0, 0, 1, 1)
    shape = aspect * whole[2] / whole[3]
    # Where the eye goes: contrast and movement.
    gx, gy = np.gradient(grey.mean(0))
    busy = np.hypot(gx, gy) + (np.abs(np.diff(grey, axis=0)).mean(0) if len(grey) > 1 else 0)
    busy = np.where(lit, busy, 0) + 1e-6
    xs, ys = (np.arange(W) + 0.5) / W, (np.arange(H) + 0.5) / H
    focus = float((busy.sum(0) * xs).sum() / busy.sum()), float((busy.sum(1) * ys).sum() / busy.sum())
    votes = []
    # Drawn for this set: light stays on the cubes' outline, and reaches most of it.
    near = mask.copy()  # a small margin, because shrinking the picture blurs its edges
    for _ in range(3):
        near = near | np.roll(near, 1, 0) | np.roll(near, -1, 0) | np.roll(near, 1, 1) | np.roll(near, -1, 1)
    inside, outside = peak[mask].mean(), peak[~near].mean()
    cover = (lit & mask).sum() / mask.sum()
    if abs(aspect - 16 / 9) < 0.03 and cover > 0.45:
        clean = 1 - min(1, outside / max(inside, 1e-3) * 4)
        spill = (lit & ~near).sum() / max(1, (~near).sum())
        votes.append((0.99 * clean * (1 - min(1, spill * 5)), "projector", "its light follows the outline of the cubes, so it was made for this set"))
    area = lit.mean()
    middle = 1 - abs((x0 + x1) / 2 / W - 0.5) * 2
    if not bars and crop[2] < 0.72 and area < 0.42:
        votes.append((0.9 * middle * (1 - area), "big_cube", "it is one shape on black, so it becomes the centrepiece"))
    if shape > 2.6:
        votes.append((0.92, "three", f"it is {shape:.1f} times as wide as it is high, enough for all three projectors"))
    if 0.85 < shape < 1.18:
        ends = np.abs(grey[:, :, 0] - grey[:, :, -1]).mean() + np.abs(grey[:, 0] - grey[:, -1]).mean()
        inner = np.abs(np.diff(grey, axis=2)).mean() + np.abs(np.diff(grey, axis=1)).mean()
        tile = ends < 0.05 + 2.5 * inner and area > 0.42
        votes.append((0.86 if tile else 0.55, "each_cube", "it is square and its edges meet, so it repeats well on the cubes" if tile else "it is square, like the cubes"))
        votes.append((0.6, "big_cube", "it is square, like the big cube"))
    if shape <= 0.85:
        votes.append((0.8, "big_cube", "it is upright, and the wall would cut most of it away"))
    # Fine detail reads better flat; soft, moving texture looks better wrapped round the cubes.
    detail = float((np.abs(np.diff(grey, axis=2)) > 0.1).mean()) > 0.012
    votes.append((0.7 if detail else 0.62, "wall", "it is a full picture with detail that should stay undistorted" if detail else "it is a full picture"))
    votes.append((0.6 if detail else 0.72, "wrap", "it is soft, so it can wrap round the cubes" if not detail else "it would also work wrapped round the cubes"))
    votes.sort(key=lambda v: -v[0])
    if votes[0][1] == "big_cube" and not bars and shape > 0.85 and area < 0.42:
        pad = 0.04
        a, b = max(0, crop[0] - pad), max(0, crop[1] - pad)
        whole = (a, b, min(1 - a, crop[2] + 2 * pad), min(1 - b, crop[3] + 2 * pad))
    return votes, tuple(float(v) for v in whole), focus


def place(way, crop, aspect, focus=(0.5, 0.5)):
    """The numbers film.glsl needs: the crop, where the middle lands, and its size."""
    import stage
    x, y, w, h = crop
    if way == "projector":
        return {"crop": (0, 0, 1, 1), "middle": (0.0, stage.IMAGE_Z), "extent": (stage.IMAGE_W, stage.IMAGE_H)}
    target = {"wall": stage.WIDTH / stage.HEIGHT, "wrap": stage.WIDTH / stage.HEIGHT, "three": 3 * stage.WIDTH / stage.HEIGHT}.get(way, 1.0)
    shape = aspect * w / h
    if way == "three":  # keep all of it, unless it would stretch
        target = min(target, max(shape, target * 0.6))
    # Fill the space: cut the longer side, and keep the busiest part.
    if shape > target:
        keep = w * target / shape
        x, w = float(np.clip(x + w * 0 + (focus[0] - keep / 2 - x), 0, w - keep) + x), keep
    else:
        keep = h * shape / target
        y, h = float(np.clip(focus[1] - keep / 2 - y, 0, h - keep) + y), keep
    if way in ("big_cube", "each_cube"):
        return {"crop": (x, y, w, h), "middle": (0.0, 0.0), "extent": (1.0, 1.0)}
    return {"crop": (x, y, w, h), "middle": (0.0, stage.HEIGHT / 2), "extent": (stage.WIDTH, stage.HEIGHT)}


def choose(path, way=None):
    """Everything about how a video lands. `way` skips the choice but keeps the rest."""
    info = probe(path)
    aspect = info["width"] / info["height"]
    votes, crop, focus = judge(look(path, info), aspect, silhouette())
    best = {}
    for score, name, why in votes:
        best.setdefault(name, (score, why))
    picked = way or votes[0][1]
    return {**info, "way": picked, "why": best.get(picked, (0, "you chose it"))[1] if not way else "you chose it", "focus": focus, "used": crop,
            "others": [{"way": n, "score": round(s, 2), "why": w} for n, (s, w) in best.items() if n != picked],
            **place(picked, crop, aspect, focus)}


if __name__ == "__main__":
    sys.path[:0] = [str(Path(__file__).resolve().parents[2] / d) for d in ("isam-master",)]
    print(json.dumps(choose(sys.argv[1], *sys.argv[2:3]), indent=1))
