uniform vec3 gap_light, light;

vec3 picture(Hit h, float t) {
  float l = lamp(h, vec3(-3.2, -4.2, 6.2), 4.6), side_ = 1. - abs(h.n.y), e = max(h.edge, 0.), s = stone(h);
  float out_ = clamp(RESTS[int(h.id - .5)].y - h.now.y, 0., 2.), deep = exp(-max(out_ - .2, 0.) * 2.2);
  vec3 c = light * s * l * .95 + light * line(e, .009) * (l * .9 + .008);
  c += gap_light * side_ * deep * s * (.35 + 1.0 * kick + .5 * snare);
  return pow(c, vec3(1.3));
}
