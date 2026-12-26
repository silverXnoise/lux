uniform float reach, wide;
uniform vec3 burn, light;

// Distance to the nearest crack: the borders between uneven plates.
float crack(vec2 p) {
  p += .16 * (vec2(noise(vec3(p * 3.1, 1.)), noise(vec3(p * 3.1, 9.))) - .5) + .05 * (vec2(noise(vec3(p * 11., 2.)), noise(vec3(p * 11., 5.))) - .5);
  vec2 i = floor(p), f = fract(p), near = vec2(0);
  float best = 9.;
  for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) {
    vec2 g = vec2(x, y), r = g + hash2(i + g) - f;
    float d = dot(r, r);
    if (d < best) { best = d; near = r; }
  }
  float edge = 9.;
  for (int x = -2; x <= 2; x++) for (int y = -2; y <= 2; y++) {
    vec2 g = vec2(x, y), r = g + hash2(i + g) - f;
    if (dot(r - near, r - near) > 1e-5) edge = min(edge, dot(.5 * (r + near), normalize(r - near)));
  }
  return edge;
}

vec3 picture(Hit h, float t) {
  vec2 q = h.at.xz + h.at.y * vec2(.45, .3);
  float d = crack(q * .95) / .95, away = length(h.at.xz - RESTS[int(booth)].xz);
  float in_ = smoothstep(reach, reach - .9, away + .8 * (fbm(vec3(q * 2., 3.)) - .5));
  float w = wide * (.35 + .65 * in_) * (1. + .9 * kick), boil = .5 + fbm(vec3(q * 3., t * .8));
  float l = lamp(h, vec3(-4.2, -2.6, 4.6), 3.2);
  vec3 c = light * stone(h) * (l * .55 + .010) * smoothstep(0., .05, d + .05 * (1. - in_));
  c += light * line(max(h.edge, 0.), .008) * l * .35;
  c += burn * in_ * boil * (1.5 * smoothstep(w, w * .3, d) + .30 * exp(-d * 9.) * (.35 + kick));
  if (h.big) c += burn * boil * (.08 + .7 * kick) * smoothstep(.1, .8, .8 - max(h.edge, 0.));
  return pow(c, vec3(1.25));
}
