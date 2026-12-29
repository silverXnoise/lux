#define BEYOND
uniform float much, gust, slant, way, drawn;
uniform vec3 light, aim;

float sheet(vec2 p, float t, float wide, float seed) {
  p.x = p.x * way + p.y * slant;
  float i = floor(p.x / wide), r = hash(i + seed), tall = 1.2 + 1.4 * r;
  float y = p.y / tall + t * (3.2 + 1.6 * r) / tall + r * 9., n = floor(y), at = fract(y) * tall;
  if (hash(n * 3.1 + i + seed) > much) return 0.;
  float x = (fract(p.x / wide) - .5) * wide;
  return line(x, .006) * smoothstep(0., .04, at) * smoothstep(.65, .05, at);
}
// The bank of rain that crosses the wall.
float bank(vec2 p, float t) {
  float x = p.x * way / 7.7 + .5, f = fract(gust - .75 * x - .15 * p.y / setHeight + .22 * (fbm(vec3(p * .8, t * .3)) - .5));
  return exp(-f * 3.2) * smoothstep(0., .07, f);
}
// Once the wind turns in: rain that runs to one place, and a ring of light that closes round it.
vec3 inward(vec2 p, float t) {
  vec2 q = p - aim.xy;
  float d = length(q), g = drawn * drawn, wide = mix(5., aim.z, sqrt(drawn)), a = atan(q.y, q.x) / 6.2832 * 150. + d * 2. * way;
  float i = floor(a), r = hash(i + 7.), y = d / (.9 + r) + t * (1.6 + 1.8 * r) + r * 9., at = fract(y);
  float run = step(hash(floor(y) * 3.1 + i), .75 * drawn) * line((fract(a) - .5) * d * .042, .007) * smoothstep(0., .05, at) * smoothstep(.6, .05, at);
  float haze = .5 + .25 * sin(a * .126 + t * 1.3) + .25 * sin(a * .293 - t * 2.1 + d * 2.);
  float ring_ = exp(-abs(d - wide) * mix(1.3, 3.2, drawn)) * smoothstep(.25, .75, haze + .25 * drawn);
  return light * smoothstep(aim.z * .9, aim.z * 1.05, d) * (run * (.35 + 1.3 * g) * exp(-max(d - wide, 0.) * .5) + drawn * .55 * ring_ + .7 * g * g * line(d - aim.z, .05));
}
vec3 storm_(vec2 p, float t) {
  float b = bank(p, t), f = fbm(vec3(p.x * .9 * way + p.y * slant * .9 - t * 1.6, p.y * .45, t * .2));
  float rain_ = sheet(p, t, .075, 1.) + .7 * sheet(p * 1.25 + 4., t, .07, 40.) + .5 * sheet(p * 1.7 + 9., t * 1.1, .08, 90.);
  vec3 c = light * (rain_ * (.10 + 1.1 * b + .4 * snare) + .20 * b * smoothstep(.35, .8, f)) * (.4 + .6 * much);
  return c * (1. - .8 * drawn * drawn) + inward(p, t);
}
vec3 beyond(vec2 p, float t) { return storm_(p, t) * .55; }

vec3 picture(Hit h, float t) {
  vec2 p = screen(h.now);
  float b = bank(p, t), rough = stone(h);
  float side_ = max(-h.n.x * way, 0.) + .35 * max(-h.n.y, 0.) + .5 * max(h.n.z, 0.);
  vec3 c = storm_(p, t) + light * rough * side_ * (.02 + .50 * b * much + .16 * snare * much) * (1. - .6 * drawn * drawn);
  float near_ = length(p - aim.xy) - aim.z;
  c += light * rough * .30 * drawn * drawn * exp(-max(near_, 0.) * 1.4) * smoothstep(-.15, .1, near_);
  c += light * line(max(h.edge, 0.), .009) * (.012 + .40 * b * much);
  return pow(c, vec3(1.2));
}
