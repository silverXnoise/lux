uniform vec3 light, heat;

vec3 picture(Hit h, float t) {
  int i = int(h.id - .5);
  vec4 r = row(i);
  float e = max(h.edge, 0.), s = stone(h), z = (h.at.z - RESTS[i].z) / texelFetch(boxes, ivec2(i, 2), 0).z;
  float l = lamp(h, vec3(3.6 * sign(sin(hits * 1.7 + .3)), -4.6, 5.6), 4.2);
  vec3 c = light * s * l * 1.05 + light * line(e, .010) * (l * .9 + .012);
  if (!h.big) {
    float low_ = exp(-(1. + z) * 7.) * r.x, high = exp(-(1. - z) * 7.) * r.y;
    float grit = .5 + .9 * noise(vec3(h.now.x * 26., h.now.z * 5., floor(t * 20.)));
    c += heat * (low_ + high) * grit * 1.25;
  }
  return punch(c, 1.15, 1.75);
}
