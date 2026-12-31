uniform vec3 red, blue, gold;
uniform float base, slide, made, across, way, seed;

float knot(vec2 c) { // the same as in effect.py
  float x = abs(c.x - 9.), y = c.y + seed * 3.;
  if (mod(y, 8.) < .5 && mod(x, 2.) < .5) return 3.;
  float d = abs(mod(x + y, 8.) - 4.) + abs(mod(x - y, 8.) - 4.);
  if (abs(d - 4.) < .5) return 3.;
  if (mod(x + y, 4.) < .5) return 1.;
  return abs(mod(x - y, 4.) - 2.) < .5 ? 2. : 0.;
}
vec3 picture(Hit h, float t) {
  float s = stone(h), e = max(h.edge, 0.);
  vec2 g = vec2(h.at.x / cell + 9.5, h.at.z / cell);
  g.y += base - (1. - slide);
  vec2 c = floor(g), f = fract(g);
  float x = (h.at.x / (19. * cell) + .5), run = way > 0. ? x : 1. - x;
  float there = c.y < made - .5 ? 1. : c.y < made + .5 ? step(run, across) : 0.;
  float kind = knot(c);
  vec3 tone = kind > 2.5 ? gold * .62 : kind > 1.5 ? blue : kind > .5 ? red : blue * .22;
  // Wool: short slanted tufts, a little uneven.
  vec2 w = f * 9.; w.x += .5 * mod(floor(w.y), 2.);
  float tuft = .55 + .45 * smoothstep(.5, .15, length(fract(w) - .5)) * (.6 + .8 * hash(floor(w) + c * 9.));
  float edge_ = min(min(f.x, 1. - f.x), min(f.y, 1. - f.y));
  float age_ = max(made - c.y, 0.), fresh = exp(-age_ * .55);
  float face = .35 + .65 * abs(h.n.y);
  vec3 v = tone * there * tuft * (.45 + .6 * s) * (.30 + .62 * fresh + (kind > 2.5 ? .55 * kick : .12 * snare)) * smoothstep(0., .05, edge_);
  // Bare warp threads above it.
  v += gold * .10 * (1. - there) * line(abs(fract(h.at.x / cell * 6.) - .5), .10) * (.4 + .6 * breath);
  float here = (run - across) * 7.72, row_ = exp(-pow((g.y - made - .5) / .55, 2.));
  v += gold * row_ * (1.6 * line(here, .05) + .55 * exp(-abs(here) * 3.2) * s);
  v *= face;
  v += tone * line(e, .008) * (.05 + .22 * kick) * there;
  return punch(v, 1.18, 1.15);
}
