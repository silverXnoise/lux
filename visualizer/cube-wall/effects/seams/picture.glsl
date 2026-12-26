uniform float open;
uniform vec3 light;

vec3 picture(Hit h, float t) {
  vec2 q = h.now.xz - RESTS[int(booth)].xz;
  float d = length(q * vec2(.7, .9)), pool = exp(-d * d * .22) * (.6 + .8 * fbm(vec3(q * .9, t * .35)));
  float side_ = 1. - abs(h.n.y), deep = smoothstep(-.35, .5, h.now.y - (RESTS[int(h.id - .5)].y - .3));
  // The light is behind: only the flanks catch it, and the rims of the faces glow.
  vec3 c = light * pool * open * side_ * (.35 + 1.5 * deep) * stone(h);
  float e = max(h.edge, 0.);
  c += light * pool * open * (1. - side_) * (.95 * line(e, .010) + .16 * line(e, .045));
  c += light * .010 * stone(h) * (1. - side_);
  return c * 1.5;
}
