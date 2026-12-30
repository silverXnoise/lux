uniform float left;
uniform vec3 light, shade;

vec3 picture(Hit h, float t) {
  float e = max(h.edge, 0.), s = stone(h), k = row(int(h.id - .5)).x;
  float l = lamp(h, vec3(.2, -2.3, 1.9), 1.75), l2 = lamp(h, vec3(3.6, -6., 6.5), 5.);
  vec3 c = light * l * left * (s * 1.9 + 1.2 * line(e, .010));
  c += shade * k * (s * l2 * .7 + line(e, .010) * (.10 + .7 * l2 + .5 * kick));
  if (h.big) c += light * left * left * (.30 * s + .8 * exp(-e * 9.));
  return punch(c, 1.1, 1.6);
}
