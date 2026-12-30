uniform vec3 light, heat;

vec3 picture(Hit h, float t) {
  float e = max(h.edge, 0.), hot = row(int(h.id - .5)).x, s = stone(h);
  float l = lamp(h, vec3(-3.9, -4.4, 4.8), 3.6) + .8 * lamp(h, vec3(4.3, -4.4, 4.8), 3.6);
  vec3 c = light * s * l * .85 + light * line(e, .010) * (l * .8 + .012);
  float flank = abs(h.n.x);
  c += heat * hot * (flank * (.55 + .5 * s) + (1. - flank) * exp(-e * 26.) * .85);
  return punch(c, 1.15, 1.75);
}
