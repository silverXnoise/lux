vec3 picture(Hit h, float t) {
  vec3 c = vec3(.010, .012, .022) + vec3(.4, .65, 1.) * grid(h) * (.10 + .8 * smoothstep(1.6, .2, length(h.at.xz - vec2(.4, 1.6))));
  float step_ = floor(t / beat() * .5), f = fract(t / beat() * .5);
  float now = step(.52, hash(h.id * 1.31 + step_)), was = step(.52, hash(h.id * 1.31 + step_ - 1.));
  float on = mix(was, now, smoothstep(0., .25, f)) * (.75 + .25 * noise(vec3(t * 9., h.id, 0)));
  if (h.big) on = .55 + .25 * sin(6.2832 * t / bar);
  vec3 across = abs(h.n.y) > .5 ? h.at.xzy : abs(h.n.x) > .5 ? h.at.yzx : h.at.xyz;
  vec2 q = fract(across.xy / cell * vec2(2., 1.) + vec2(.0, .0)) - .5;
  if (h.big) q = fract(across.xy / cell * vec2(.5, .25) + vec2(.25, 0.)) - .5;
  vec2 b = abs(q) - vec2(.27, .30);
  float pane = smoothstep(.09, -.10, max(b.x, b.y)), core = smoothstep(.3, .0, length(q * vec2(1.4, 1.)));
  vec3 amber = pane * (vec3(1.1, .27, .025) + core * vec3(1.6, .95, .22));
  c += amber * on * (.6 + .4 * noise(h.at * 14. + vec3(0, 0, t)));
  c += vec3(1.4, 1.2, 1.) * sparks(h.at.xz * 1.6, t * 1.4, .004, .22) * smoothstep(.5, .8, noise(h.at * .8 + t * .15));
  return c;
}
