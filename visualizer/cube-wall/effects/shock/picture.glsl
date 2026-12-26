uniform vec3 cold, hot;

vec3 picture(Hit h, float t) {
  int i = int(h.id - .5);
  float push = clamp((RESTS[i].y - texelFetch(boxes, ivec2(i, 0), 0).y) / .8, 0., 1.);
  vec3 sun = normalize(vec3(sin(kicks * 1.7) * .7, -.6, .5));
  float lit = .3 + .9 * max(dot(h.n, sun), 0.);
  float glow = mix(1.35, .75, smoothstep(0., .10, h.edge));
  float grain = .5 + fbm(h.at * 1.4 + vec3(0, 0, -t * .4));
  vec3 c = cold * lit * glow * grain * (.30 + .35 * kick + .25 * loud);
  c += hot * lit * glow * push * 1.7;
  float on = step(.70, hash(h.id * 1.9 + snares)) * (h.big ? .35 : 1.);
  c += mix(hot, vec3(1.2), .5) * on * snare * glow * .9;
  c += mix(hot, vec3(1.5), .55) * line(max(h.edge, 0.), h.big ? .022 : .014) * (.40 + 1.2 * kick + 1.0 * snare + 2.6 * push);
  return punch(c, 1.25, 1.35) * 1.3;
}
