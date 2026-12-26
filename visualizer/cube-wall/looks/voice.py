import numpy as np

from lasers import _dim
from library import MID, effect, raised

ABOUT = "All four lasers draw the track's own waveform across the wall. Goes with the voice effect"


def draw(laser, now, a, b):
    if now.clip.name != "voice" or max(now.voice, now.low) < 0.05:
        return []
    w = effect("voice").shape(now, 160)[laser * 40:laser * 40 + 41]
    x = np.linspace(-3.9, 3.9, 160)[laser * 40:laser * 40 + 41]
    return [(raised(np.column_stack([x, MID[1] + w * now.height])), _dim(a, 0.3 + 0.9 * now.voice))]
