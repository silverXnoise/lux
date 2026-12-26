uniform vec3 cold, hot;
uniform float travel;

vec3 picture(Hit h, float t) {
  int i = int(h.id - .5);
  float out_ = clamp((RESTS[i].y - texelFetch(boxes, ivec2(i, 0), 0).y) / travel, 0., 1.2);
  if (h.big) out_ *= 1.6;
  float hitting = max(kick, snare);
  vec3 sun = normalize(vec3(-.55, -.6, .6));
  float lit = .25 + .9 * max(dot(h.n, sun), 0.) * shadow(h.now, h.n, sun);
  vec3 c = cold * lit * (.35 + .5 * hitting);
  float face = mix(1.3, .8, smoothstep(0., .10, h.edge));
  c = mix(c, hot * lit * face * (.7 + 1.1 * hitting), smoothstep(.12, .75, out_));
  vec3 rim = mix(vec3(.35, .6, 1.2), vec3(1.5, 1.15, .8), smoothstep(.1, .7, out_));
  c += rim * line(max(h.edge, 0.), h.big ? .020 : .013) * (.25 + 1.6 * out_ + 1.2 * hitting);
  return punch(c, 1.2, 1.3) * 1.25;
}
