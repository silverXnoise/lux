uniform vec3 swell;
uniform float last;

// Soft all over: the cubes lean out of the dark with their edges rubbed out.
vec3 picture(Hit h, float t) {
  int i = int(h.id - .5);
  float push = clamp((RESTS[i].y - texelFetch(boxes, ivec2(i, 0), 0).y) / .7, 0., 1.);
  float soft = smoothstep(0., .07, h.edge);
  float lit = .3 + .7 * max(dot(h.n, normalize(vec3(-.4, -.7, .5))), 0.);
  vec3 c = fog(h, t, breath) * .55;
  c += swell * push * lit * (.35 + .5 * soft) * (.5 + fbm(h.now * 2.2)) * 1.1;
  return c * h.solid;
}
