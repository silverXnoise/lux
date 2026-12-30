uniform vec3 light, glow;

vec3 picture(Hit h, float t) {
  float e = max(h.edge, 0.), g = row(int(h.id - .5)).x, s = stone(h);
  float l = lamp(h, vec3(3.4 * sin(t * .22 + .8), -3.4, 3.4 + .8 * sin(t * .17)), 2.5);
  vec3 c = light * s * l * 1.1 + light * line(e, .009) * (l * .6 + .010);
  c += glow * g * (.28 + .30 * s + .9 * exp(-e * 20.));
  return punch(c, 1.15, 1.75);
}
