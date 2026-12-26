float segment(vec2 p, vec2 a, vec2 b) {
  vec2 e = b - a, d = p - a;
  return length(d - e * clamp(dot(d, e) / dot(e, e), 0., 1.));
}
vec2 node(vec2 i, float t) { return i + .5 + .38 * sin(6.2832 * hash2(i) + t * (.5 + hash2(i + 5.))); }

vec3 picture(Hit h, float t) {
  vec2 q = (h.at.xz + h.at.y * .35) / cell * 1.05, i = floor(q);
  float web = 0., knots = 0.;
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    vec2 a = i + vec2(x, y), at = node(a, t);
    knots += exp(-dot(q - at, q - at) * 220.);
    for (int k = 0; k < 4; k++) {
      vec2 b = a + (k == 0 ? vec2(1, 0) : k == 1 ? vec2(0, 1) : k == 2 ? vec2(1, 1) : vec2(-1, 1));
      float on = step(.42, hash(a * 1.7 + b * 3.1)) * (.35 + .65 * pow(.5 + .5 * sin(t * 1.6 + 30. * hash(a + b)), 2.));
      web += on * line(segment(q, at, node(b, t)), .030);
    }
  }
  float net = smoothstep(0., 1.5, t) * smoothstep(span * .58, span * .45, t);
  float sky = smoothstep(span * .42, span * .58, t) * smoothstep(span, span - 1.5, t);
  vec3 c = vec3(.003, .005, .014) + vec3(.55, .68, 1.) * (web * .9 + knots * 1.6) * net;
  c += sparks(h.at.xz * 1.3 + h.at.y, t * .8, .012, .75) * mix(vec3(.75, .95, 1.), vec3(.45, 1., .75), hash(floor(h.at.xz * 14.))) * 2.6 * (sky + .12 * net);
  if (h.big) c += vec3(.008, .02, .05) * (.6 + noise(h.at * 4. + t));
  return c;
}
