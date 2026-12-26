ABOUT = "Light through a blind: hard bars of it slide over the stone and break on every cube. The snare tips the slats the other way"
LEVEL = 0.6
LASERS = "none"
SETTINGS = {
    "bars_wide": 0.42,  # metres from one bar of light to the next
    "open": 0.42,  # 0 to 1: how much of that is light
    "tilt": 0.35,  # radians
    "speed": 0.5,  # bars of light that pass in a measure
    "light": (1.5, 1.7, 1.9),
}


def uniforms(now):
    s = 1 - (1 - min(1.0, now.snare_ago / 0.18)) ** 3 if now.snares else 0
    n = now.snares - 1 + s if now.snares else 0
    side = 1 - 2 * abs((n % 2) - 1) if now.snares else 1.0
    return {"lean": now.tilt * float(side), "run": (now.show_bar * now.speed + 0.5 * n) % 100}
