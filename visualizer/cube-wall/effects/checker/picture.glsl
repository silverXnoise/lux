uniform vec3 one, two;

vec3 picture(Hit h, float t) {
  float odd = row(int(h.id - .5)).x, on = 1. - abs(odd - mod(hits, 2.));
  float punch_ = max(kick, snare);
  vec3 tone = mix(one, two, mod(hits, 2.));
  float e = max(h.edge, 0.);
  vec3 c = tone * on * (.16 + .50 * punch_ + .25 * abs(h.n.x) + (1.0 + 1.6 * punch_) * line(e, .018));
  c += mix(two, one, mod(hits, 2.)) * (1. - on) * line(e, .012) * .07;
  if (h.big) c = tone * (.10 + .5 * punch_) * (1. + 2. * line(e, .03));
  return punch(c, 1.25, 1.5) * .9 + vec3(.9) * on * line(e, .010) * punch_;
}
