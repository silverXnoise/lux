from library import HEIGHT, WIDTH, effect

ABOUT = "A sheet of light that crosses the wall and wraps over every cube. With the sweep effect it is the blade itself"


def draw(laser, now, a, b):
    e = effect("sweep")
    if now.clip.name == "sweep":
        axis, at, _ = e.blade(now)
    else:
        axis, at = 0, (WIDTH + 0.6) * (now.bar % 1 - 0.5)
    lo, hi = -WIDTH / 2 + laser * WIDTH / 4, -WIDTH / 2 + (laser + 1) * WIDTH / 4
    if axis == 2:
        return [("level", lo, hi, at, a)] if 0.02 < at < HEIGHT - 0.02 else []
    if lo <= at < hi:
        return [("upright", 0.0, HEIGHT, at, a)]
    return []
