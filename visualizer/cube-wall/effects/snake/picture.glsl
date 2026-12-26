uniform vec3 one, two;

vec3 picture(Hit h, float t) {
  float d = row(int(h.id - .5)).x, e = max(h.edge, 0.), on = step(d, 1.);
  vec3 tone = mix(one, two, clamp(d, 0., 1.));
  float head = exp(-d * 9.);
  vec3 c = tone * on * (1. - .7 * d) * (.35 + 1.9 * line(e, .02) + .3 * max(dot(h.n, normalize(vec3(-.4, -.6, .7))), 0.));
  c += vec3(1.4) * head * (.4 + line(e, .025));
  c += two * line(e, .010) * (.05 + .35 * kick) * (1. - on);
  return punch(c, 1.3, 1.5) * .9;
}
