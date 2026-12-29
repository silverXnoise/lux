import numpy as np

from library import CENTRES, N, SWARM_AXIS, quaternion

ABOUT = "Fine grains let go of the stone and drift off through a low, pale light, until there is nothing left. Give the clip an age that ends at 1. For an ending"
LEVEL = 0.5
LASERS = "none"
KICKS = SNARES = ""
SETTINGS = {
    "grains": 0.4,  # 0 to 1: how many, as the clip starts
    "grains_end": 0.9,
    "wind": 0.25,  # metres a second, sideways
    "fall": 0.35,  # metres a second
    "light": (1.4, 1.36, 1.22),
    "shade": (0.10, 0.12, 0.20),
}


def uniforms(now):
    return {"much": now.grains + (now.grains_end - now.grains) * now.done}


def pose(now):
    return CENTRES.copy(), quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
