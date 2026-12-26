uniform vec3 light, under;

vec3 picture(Hit h, float t) {
  float top = lamp(h, vec3(1.2 * sin(t * .5), -4.6, 7.4), 4.5), low = lamp(h, vec3(0, -2.6, -.6), 2.6), e = max(h.edge, 0.), s = stone(h);
  float over = smoothstep(.15, .9, RESTS[int(h.id - .5)].y - h.now.y) * (h.big ? 0. : 1.);
  vec3 c = light * s * top * 1.05 + light * line(e, .009) * (top + .008);
  c += under * s * low * over * (.55 + 1.1 * kick) * 1.5 + under * line(e, .014) * over * low * (.7 + kick);
  return pow(c, vec3(1.25));
}
