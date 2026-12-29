#define BEYOND
uniform float sag;
uniform vec3 light, runs;

float thread(float x, vec4 w) {
  float u = x / 7.7216 + .5;
  return w.x - sag * 4. * u * (1. - u) + w.y * (.6 * sin(9.42478 * u) * sin(w.z) + .4 * sin(21.99115 * u) * sin(1.7 * w.z));
}
vec3 all_(vec2 p, float t, float rough) {
  vec3 c = vec3(0);
  for (int k = 0; k < int(rows); k++) {
    vec4 w = row(k);
    float d = p.y - thread(p.x, w), below = max(-d, 0.);
    c += light * w.w * (1.15 * line(d, .010 + .012 * w.y) + .16 * line(d, .07));
    float run = smoothstep(.45, .85, noise(vec3(p.x * 11., p.y * .7 + t * .35 + float(k) * 5., float(k)))); // it runs down the stone
    c += runs * w.w * step(d, 0.) * exp(-below * 2.0) * (.30 + .9 * run) * rough * .8;
  }
  return c;
}
vec3 beyond(vec2 p, float t) { return all_(p, t, .4) * .8; }

vec3 picture(Hit h, float t) {
  vec3 c = all_(screen(h.now), t, .4 + .8 * stone(h)) * (.7 + .3 * max(-h.n.y, 0.));
  c += runs * line(max(h.edge, 0.), .008) * .07 * (.5 + breath);
  return pow(c, vec3(1.15));
}
