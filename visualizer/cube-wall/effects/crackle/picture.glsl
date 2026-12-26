uniform vec3 spark;

// The fog has no edges. Only the cubes that spark show their shape, for a moment.
vec3 picture(Hit h, float t) {
  vec3 c = fog(h, t, breath) * .75;
  int i = int(h.id - .5);
  float out_ = clamp((RESTS[i].y - texelFetch(boxes, ivec2(i, 0), 0).y) / .30, 0., 1.);
  float rim = line(max(h.edge, 0.), .016) + .35 * line(max(h.edge, 0.), .06);
  c *= 1. - .6 * out_;
  c += spark * out_ * (rim * 2.4 + .16);
  return c;
}
