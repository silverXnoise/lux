uniform float ajar;
uniform vec3 light, shade;

vec3 picture(Hit h, float t) {
  float e = max(h.edge, 0.), s = stone(h), on = smoothstep(.0, .6, ajar);
  float l = lamp(h, vec3(.2, -1.9 - 1.4 * ajar, 2.3), 2.1);
  float l2 = lamp(h, vec3(-2.5, -6., 7.), 5.);
  vec3 c = light * s * l * on * 1.5 + light * line(e, .010) * l * on * 1.2;
  c += shade * s * l2 * (.55 + .8 * kick) + shade * line(e, .011) * (.05 + l2 * .5 + .9 * kick);
  if (h.big) c += light * on * (.22 * s + .8 * exp(-e * 8.));
  // The slam: a hard white seam where the doors meet.
  c += light * kick * kick * line(h.at.x - .2, .50) * (.10 * s + 1.1 * exp(-e * 20.));
  return punch(c, 1.1, 1.6);
}
