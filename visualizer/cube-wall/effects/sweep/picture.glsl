uniform vec3 cut, blade, wake;

vec3 picture(Hit h, float t) {
  float x = cut.x > .5 ? h.now.x : h.now.z, d = (cut.y - x) * cut.z;
  float e = max(h.edge, 0.);
  vec3 c = blade * (1.8 * line(d, .035) + .45 * line(d, .16));
  float after = step(0., d) * exp(-max(d, 0.) * .62);
  c += wake * after * (.42 + 1.5 * line(e, .018) + .35 * abs(h.n.x));
  c += blade * after * after * line(e, .012) * .9;
  c += wake * step(d, 0.) * line(e, .010) * .10;
  return punch(c, 1.25, 1.45) + wake * kick * .12 * (h.big ? 3. : 1.);
}
