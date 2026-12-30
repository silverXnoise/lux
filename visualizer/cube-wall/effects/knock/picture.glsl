uniform vec2 at;
uniform float flare;
uniform vec3 light, shade;

vec3 picture(Hit h, float t) {
  float e = max(h.edge, 0.), s = stone(h), d = length(h.now.xz - at);
  float l = lamp(h, vec3(at.x, -2.15, at.y), 1.35), l2 = lamp(h, vec3(-3.8, -4.5, 6.), 4.4);
  vec3 c = light * flare * l * (s * 1.7 + 1.1 * line(e, .010));
  c += shade * s * l2 * .62 + shade * line(e, .010) * (.05 + .6 * l2);
  c += light * flare * exp(-d * d * 5.) * .35 * s;
  return punch(c, 1.1, 1.6);
}
