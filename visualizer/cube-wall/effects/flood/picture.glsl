#define BEYOND
uniform float top, wave;
uniform vec3 light, deep;

float height(float x, float t) { return top + wave * (.6 * sin(1.3 * x + .9 * t) + .4 * sin(2.9 * x - 1.3 * t + 1.)); }
// Light bent by the surface: thin bright nets that move.
float net(vec2 p, float t) {
  vec2 q = p * 2.1;
  float c = 0.;
  for (int k = 0; k < 3; k++) {
    float a = t * (.5 + .13 * float(k));
    q += vec2(cos(a - q.x) + sin(a * .8 + q.y), sin(a - q.y) + cos(a * .7 + q.x)) * .55;
    c += 1. / (1. + 60. * pow(sin(q.x + a) * cos(q.y - a * .6), 2.));
  }
  return pow(c / 3., 2.);
}
vec3 water(vec2 p, float t, float rough) {
  float d = height(p.x, t) - p.y; // metres under
  vec3 c = vec3(0);
  if (d > 0.) {
    c = deep * (.35 + .9 * exp(-d * .7)) * rough;
    c += light * net(p + vec2(0, d * .2), t) * exp(-d * .85) * .75 * rough;
    float path = exp(-pow((p.x + .5 * sin(p.y * 3. + t * .6)) / 1.0, 2.));
    c += light * path * exp(-d * .55) * .22 * smoothstep(.55, .9, noise(vec3(p.x * 2.5, p.y * 19. + t * 1.4, t * .5)));
  }
  c += light * (.55 * line(d, .016) + .16 * line(d, .12)) * (.55 + .6 * noise(vec3(p.x * 2., t * .7, 3.)) + .4 * kick);
  return c;
}
vec3 beyond(vec2 p, float t) { return water(p, t, .4); }

vec3 picture(Hit h, float t) {
  vec2 p = screen(h.now);
  float rough = .5 + .65 * stone(h), d = p.y - height(p.x, t);
  vec3 c = water(p, t, rough) * (.6 + .4 * max(-h.n.y, 0.));
  float l = lamp(h, vec3(2.8, -3., 5.6), 2.6);
  c += light * stone(h) * smoothstep(0., .1, d) * (l * .30 + .05 * exp(-d * 2.) * (1. + kick)); // the stone still above it
  c += light * line(max(h.edge, 0.), .008) * .05 * smoothstep(-1.2, 0., d);
  return pow(c, vec3(1.2));
}
