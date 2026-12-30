uniform float from_, fresh;
uniform vec3 light, shade;

vec3 picture(Hit h, float t) {
  float e = max(h.edge, 0.), s = stone(h);
  float l = lamp(h, vec3(-6.4 * from_, -4.4, 3.4), 3.3), back_ = max(dot(h.n, normalize(vec3(from_, -.8, .25))), 0.);
  vec3 c = light * s * l * (.62 + .5 * fresh) + light * line(e, .010) * (l * 1.1 + .01);
  c += shade * s * back_ * back_ * (.34 + .25 * fresh) + shade * line(e, .010) * back_ * .5;
  return punch(c, 1.1, 1.6);
}
