uniform vec3 edges;

// Only the turning cubes are lit; motion.py makes the rest vanish. Hard light, bright edges.
vec3 picture(Hit h, float t) {
  float a = sin(hits * 2.4) * 1.1;
  vec3 sun = normalize(vec3(sin(a), -.6, .45 + .3 * cos(hits * 1.7)));
  vec3 c = cubes(h, sun, .05) * 1.5;
  c += edges * line(max(h.edge, 0.), .016) * (2.2 + 2. * max(kick, snare));
  return punch(c * h.solid, 1., 1.3) * 1.2;
}
