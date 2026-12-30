uniform vec3 light, work;

vec3 picture(Hit h, float t) {
  vec4 g = row(int(h.id - .5));
  float s = stone(h), e = max(h.edge, 0.);
  vec3 to = normalize(vec3(-.75, -.45, .5));
  float lit = max(dot(h.n, to), 0.);
  if (lit > 0.) lit *= shadow(h.now, h.n, to);
  vec3 c = light * s * (.03 + .38 * lit * g.x);
  c += work * s * (g.y * .38 + .07 * g.x * exp(-h.at.z * 1.4));
  c += mix(light * 1.6, work, g.y) * line(e, .010) * (.10 * g.x + .9 * g.y + .5 * kick * g.x);
  return c;
}
