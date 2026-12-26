uniform vec3 light;

vec3 picture(Hit h, float t) {
  vec3 from = vec3(2.6 * sin(t * .35), -5.5, 5.2), to = normalize(from - h.now), see = normalize(eye - h.now);
  float lit = max(dot(h.n, to), 0.), glint = pow(max(dot(h.n, normalize(to + see)), 0.), 55.);
  if (lit > 0.) { float s = shadow(h.now, h.n, to); lit *= s; glint *= s; }
  float brushed = .75 + .5 * noise(h.at * vec3(5., 5., 60.));
  vec3 c = light * (glint * 1.15 * brushed + lit * .045) * (1. + .5 * kick);
  c += light * line(max(h.edge, 0.), .011) * (.05 + .55 * lit * lit + .8 * glint);
  return c * (h.big ? .8 : 1.);
}
