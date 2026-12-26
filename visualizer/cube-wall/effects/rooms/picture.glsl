uniform float share;
uniform vec3 glass, heart;

// Dark, but for windows that open on each hit and slowly close.
vec3 picture(Hit h, float t) {
  float open = max(kick, snare);
  vec3 c = fog(h, t, breath) * .55 + vec3(1., .85, .6) * grid(h) * open * open * .9; // edges only show on a hit
  float on = step(1. - share, hash(h.id * 1.31 + hits)), was = step(1. - share, hash(h.id * 1.31 + hits - 1.));
  float k = on * open + was * .12 * (1. - open);
  if (h.big) k = .25 + .75 * snare;
  vec3 across = abs(h.n.y) > .5 ? h.at.xzy : abs(h.n.x) > .5 ? h.at.yzx : h.at.xyz;
  vec2 q = fract(across.xy / cell * vec2(2., 1.)) - .5;
  if (h.big) q = fract(across.xy / cell * vec2(.5, .25) + vec2(.25, 0.)) - .5;
  vec2 b = abs(q) - vec2(.27, .30);
  float pane = smoothstep(.09, -.10, max(b.x, b.y)), core = smoothstep(.3, .0, length(q * vec2(1.4, 1.)));
  c += pane * (glass + core * heart) * k * 1.5;
  c += vec3(1.4, 1.2, 1.) * sparks(h.at.xz * 1.6, t * 1.4, .004, .22) * (.15 + .9 * hat);
  return c;
}
