uniform vec3 one, two;
uniform float reach;

vec3 picture(Hit h, float t) {
  float e = max(h.edge, 0.);
  vec3 c = two * .012 * line(e, .012);
  for (int k = 0; k < int(rows); k += 2) {
    vec4 m = row(k);
    if (m.y < .01) continue;
    vec3 col = m.z > .5 ? two : one;
    if (abs(m.x + 1. - h.id) < .5) c += col * m.y * (.55 + .6 * exp(-e * 16.)) * (.6 + .4 * abs(h.n.y));
    else {
      vec3 from = row(k + 1).xyz;
      float near_ = smoothstep(reach * 3.6, reach * 1.6, length(h.now - from));
      if (near_ > 0.)
        c += col * m.y * near_ * (k < 4 ? lamp(h, from, reach) : .45 * exp(-length(h.now - from) * 2.6)) * (stone(h) * 1.0 + .7 * line(e, .010));
    }
  }
  return pow(c, vec3(1.2));
}
