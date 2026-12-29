#define BEYOND
uniform float much, wind, fall;
uniform vec3 light, shade;

float motes(vec2 p, float t) {
  float c = 0.;
  for (int k = 0; k < 4; k++) {
    float s = 11. + 8. * float(k), slow = 1. - .15 * float(k);
    vec2 q = p + vec2(-wind, fall) * t * slow;
    q += .16 * vec2(noise(vec3(q * 1.3, t * .15 + float(k))) - .5, noise(vec3(q * 1.3 + 7., t * .15)) - .5) * 2.;
    q *= s;
    vec2 i = floor(q), f = fract(q) - .5 - (hash2(i + float(k) * 9.) - .5) * .7;
    f = vec2(dot(f, normalize(vec2(fall, wind))), dot(f, normalize(vec2(-wind, fall))) * .28); // a grain is a short streak
    float on = step(1. - much * .30 * smoothstep(.30, .70, fbm(vec3(i / s * 1.1, t * .06))), hash(i + 3.1 + float(k)));
    c += on * exp(-dot(f, f) / .0026) * (.35 + .65 * hash(i + 8.)) * (.6 + .4 * sin(t * (1. + 2. * hash(i)) + 40. * hash(i + 2.)));
  }
  return c;
}
float haze(vec2 p, float t) { return fbm(vec3(p * vec2(.8, 1.1) + vec2(-wind, fall) * t * .7, t * .05)); }
vec3 air(vec2 p, float t) {
  float low_ = exp(-pow((p.y - .5) / 2.2, 2.)), f = haze(p, t);
  return light * motes(p, t) * (.30 + .9 * f) * (.12 + .88 * low_) * 1.1 + mix(shade, light * .25, .35) * smoothstep(.4, .8, f) * much * .30 * low_;
}
vec3 beyond(vec2 p, float t) { return air(p, t); }

vec3 picture(Hit h, float t) {
  float l = lamp(h, vec3(-3.6, -3.4, 2.4), 3.0), rough = stone(h);
  vec3 c = light * rough * l * .55 + shade * rough * .25;
  c += light * line(max(h.edge, 0.), .008) * l * .25;
  return pow(c + air(screen(h.now), t) * .8, vec3(1.18));
}
