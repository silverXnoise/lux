uniform vec3 key, land;

vec3 picture(Hit h, float t) {
  float a = row(int(h.id - .5)).x, e = max(h.edge, 0.);
  float up = step(a, .34), after = exp(-max(a - .34, 0.) * 5.) * step(.34, a) * step(a, 20.);
  vec3 c = key * up * (.30 + .5 * max(h.n.z, 0.) + 1.8 * line(e, .02));
  c += land * after * (.45 + 1.7 * line(e, .018)) + vec3(1.) * line(e, .012) * (up + after * after);
  return punch(c, 1.3, 1.5) * .9 + key * .06 * line(e, .010) + key * .10 * kick * (h.big ? 2. : .3);
}
