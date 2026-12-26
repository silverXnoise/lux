uniform float heat;
uniform vec3 fire, light;

vec3 picture(Hit h, float t) {
  vec3 mid_ = RESTS[int(booth)] + vec3(0, -1.55, .1);
  float inside = lamp(h, mid_, 1.5), top = lamp(h, vec3(3.4, -5., 5.8), 5.), e = max(h.edge, 0.), s = stone(h);
  vec3 c = fire * s * inside * (.35 + 2.6 * heat) + light * s * top * .38;
  c += fire * line(e, .014) * inside * (1. + 2. * heat) + light * line(e, .010) * (.02 + .75 * top);
  if (h.big) c += fire * (.03 + .8 * heat) * pow(fbm(h.at * 2.6 - t * .7) * 1.7, 3.);
  return pow(c, vec3(1.25));
}
