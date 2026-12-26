uniform vec3 glow;

// Soft and dark at first. The edges sharpen as it speeds up.
vec3 picture(Hit h, float t) {
  float k = done * done;
  vec3 sun = normalize(vec3(sin(t * 1.3), -.7, .5));
  float lit = max(dot(h.n, sun), 0.);
  vec3 c = fog(h, t, .35 + .65 * done) * (h.big ? 1.3 : .6) * (1. - .5 * k);
  c += glow * vec3(.5, .4, .45) * lit * smoothstep(0., .05, h.edge) * (.12 + .45 * done) * (h.big ? .2 : 1.);
  float w = mix(.045, .013, done);
  c += mix(glow, vec3(1.3), .22 * k) * line(max(h.edge, 0.), h.big ? w * 1.6 : w) * (.10 + .5 * done + 2.2 * k);
  return punch(c, 1.35, 1.5) * 1.1;
}
