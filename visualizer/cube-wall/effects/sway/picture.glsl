uniform vec3 ground, air, call;

vec3 picture(Hit h, float t) {
  float s = stone(h), e = max(h.edge, 0.), up = h.at.z / setHeight;
  float lit = h.big ? 0. : row(int(clamp(h.at.x / cell + 9.5, 0., 18.))).x;
  float breathe = .75 + .25 * sin(6.2832 * t / (2. * bar) + h.at.x * .8);
  vec3 to = normalize(vec3(-.6, -.55, .55));
  float cold = max(dot(h.n, to), 0.);
  if (cold > 0.) cold *= shadow(h.now, h.n, to);
  vec3 c = air * s * (.04 + .85 * cold * smoothstep(.15, 1., up)); // moonlight on their heads
  c += ground * s * exp(-h.at.z * 1.5) * breathe * (.12 + .24 * low) * (.55 + .45 * abs(h.n.x)); // and the street at their feet
  c += call * s * lit * (.06 + .7 * up * up);
  c += mix(air * 4., call, lit) * line(e, .009) * (.05 + .55 * lit * up + .25 * kick * up);
  return c * (h.big ? .6 : 1.);
}
