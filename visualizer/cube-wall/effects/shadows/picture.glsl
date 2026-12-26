vec3 ember(Hit h, float t) { // a small fire inside the big cube
  if (!h.big || h.n.y > -.5) return vec3(0);
  vec2 p = h.at.xz - vec2(texelFetch(boxes, ivec2(int(booth), 0), 0).xz) + vec2(0, .22);
  float n = fbm(vec3(p.x * 6., p.y * 5. - t * 2.2, t * .8));
  float f = smoothstep(.55, 1.1, n + .75 - length(p * vec2(3.2, 1.9 - p.y * 1.2)) * 1.5);
  return f * vec3(3., .95, .18) + f * f * vec3(1.5, 1.4, .8);
}

vec3 picture(Hit h, float t) {
  float a = 6.2832 * t / span;
  vec3 sun = normalize(vec3(1.5 * sin(a), -.55, .35 + .5 * cos(a * 2.)));
  vec3 c = cubes(h, sun, .05);
  c += ember(h, t);
  c += vec3(.12, .25, 1.) * sparks(h.at.xz, t, .006, .4) * smoothstep(.75, .1, h.at.z / setHeight * 1.8) * 1.6;
  return c;
}
