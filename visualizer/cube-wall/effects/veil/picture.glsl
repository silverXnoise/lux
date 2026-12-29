#define BEYOND
uniform float speed, narrow, sway, other;
uniform vec3 light, under;

float fold(float x, float z, float t) {
  x += sway * (1. - z / 4.47) * sin(.7 * t + .5 * x);
  return .55 * sin(narrow * 2.3 * x + .8 * t + 1.1 * sin(narrow * .9 * x - .5 * t)) + .45 * sin(narrow * 4.1 * x - .6 * t + .35 * z);
}
vec3 cloth(vec2 p, float t, float seed) {
  float s = t * speed + other + seed, f = fold(p.x, p.y, s), g = (fold(p.x + .02, p.y, s) - f) / .02;
  float edge_ = pow(1. / (1. + g * g * .22), 1.6);                      // thin cloth is brightest where it turns
  float weave = .8 + .2 * sin(p.x * 210. + f * 9.) * (.5 + .5 * noise(vec3(p * vec2(3., 40.), 1.)));
  float hem = smoothstep(.02, .55, p.y + .30 * fold(p.x * .6, 1., s * .7) - .1), fall = .35 + .65 * smoothstep(4.6, .8, p.y);
  float lit = smoothstep(-.2, .9, f) * edge_;
  return (light * lit * lit * .85 + under * (.5 - .5 * f) * .30) * weave * hem * fall;
}
vec3 beyond(vec2 p, float t) { return cloth(p * 1.15, t * .8, 9.) * .30; }

vec3 picture(Hit h, float t) {
  vec2 p = screen(h.now);
  vec3 c = cloth(p, t, 0.) + .35 * cloth(p * 1.2 + 3., t * .7, 20.);
  c *= (.55 + .5 * max(-h.n.y, 0.)) * (.6 + .5 * breath + .35 * kick) * (.7 + .4 * stone(h));
  c += light * line(max(h.edge, 0.), .008) * .05;
  return pow(c, vec3(1.2));
}
