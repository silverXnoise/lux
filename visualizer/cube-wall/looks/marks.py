from lasers import OWNER, _dim, _front

ABOUT = "Rings the cubes that the effect itself has lit. Goes with the strain, beacon, settle, ask and withdraw effects"


def draw(laser, now, a, b):
    get = getattr(now.clip.effect, "marks", None)
    out = []
    for i, level, *which in get(now) if get else []:
        if i >= 0 and level > 0.05 and OWNER[i] == laser:
            out += _front(i, _dim(b if which and which[0] else a, level))
    return out[:9]
