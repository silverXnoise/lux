uniform vec3 spark;
uniform float trail, fog_level;

vec3 picture(Hit h, float t) {
  vec3 c = fog(h, t, breath) * fog_level;
  float glow = 0., tip = 0., flare = 0.;
  for (int k = 0; k < 8; k++) { vec4 r = row(k); if (abs(r.x + 1. - h.id) < .5) flare += r.y; }
  for (int k = 8; k < int(rows); k += 2) {
    vec4 s = row(k); vec2 w = row(k + 1).xy;
    vec2 e = s.zw - s.xy, d = h.at.xz - s.xy;
    float u = clamp(dot(d, e) / dot(e, e), 0., 1.), off = length(d - e * u), ago = mix(w.x, w.y, u);
    if (ago < 0.) continue;
    float body = exp(-ago / trail * 1.6);
    glow = max(glow, body * (line(off, .013) + .16 * line(off, .055)));
    tip = max(tip, exp(-ago * 26.) * (line(off, .020) + .4 * exp(-off * off * 90.)));
  }
  c += spark * glow * 1.7 + vec3(1.5, 1.7, 1.9) * tip * 1.5;
  float snow = step(.45, hash(floor(h.at * 34.) + floor(t * 24.)));
  c += spark * flare * (1.6 * line(max(h.edge, 0.), .02) + .22 + .55 * snow);
  return c;
}
