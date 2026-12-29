#define BEYOND
uniform float much, gust, slant, way;
uniform vec3 light;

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
vec3 storm_(vec2 p, float t) {
  float b = bank(p, t), f = fbm(vec3(p.x * .9 * way + p.y * slant * .9 - t * 1.6, p.y * .45, t * .2));
  float rain_ = sheet(p, t, .075, 1.) + .7 * sheet(p * 1.25 + 4., t, .07, 40.) + .5 * sheet(p * 1.7 + 9., t * 1.1, .08, 90.);
  return light * (rain_ * (.10 + 1.1 * b + .4 * snare) + .20 * b * smoothstep(.35, .8, f)) * (.4 + .6 * much);
}
vec3 beyond(vec2 p, float t) { return storm_(p, t) * .55; }

vec3 picture(Hit h, float t) {
  vec2 p = screen(h.now);
  float b = bank(p, t), rough = stone(h);
  float side_ = max(-h.n.x * way, 0.) + .35 * max(-h.n.y, 0.) + .5 * max(h.n.z, 0.);
  vec3 c = storm_(p, t) + light * rough * side_ * (.02 + .50 * b * much + .16 * snare * much);
  c += light * line(max(h.edge, 0.), .009) * (.012 + .40 * b * much);
  return pow(c, vec3(1.2));
}
