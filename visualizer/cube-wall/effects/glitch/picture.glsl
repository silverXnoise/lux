uniform vec3 one, two;

vec3 picture(Hit h, float t) {
  int i = int(h.id - .5);
  float moved = texelFetch(boxes, ivec2(i, 0), 0).x - RESTS[i].x;
  float k = exp(-note * 5.), off = smoothstep(.02, .3, abs(moved));
  vec3 paint = moved > 0. ? one : two;
  float scan = .55 + .45 * step(.5, fract(h.now.z * 22. + t * 3.));
  float block = step(.80, hash(floor(h.now.x * 5.) + floor(h.now.z * 9.) * 7.1 + notes * 1.3));
  vec3 c = vec3(.012, .016, .05) * (1. + 2. * breath);
  c += mix(one, two, step(.5, hash(h.id * 1.7 + notes))) * block * k * scan * .55;
  c += paint * off * (.28 + .8 * k) * scan * mix(1.2, .5, smoothstep(0., .2, h.edge));
  // The edges come apart into the two colours.
  float w = h.big ? .022 : .014, e = max(h.edge, 0.);
  c += one * line(e - .035 * k, w) * (.20 + .9 * k + 1.1 * off) + two * line(e, w) * (.35 + 1.2 * k + 1.1 * off);
  return punch(c, 1.15, 1.2) * 1.25;
}
