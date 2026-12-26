uniform vec3 paint_1, paint_2, paint_3, paint_4;

// Every hit turns every cube over to a new colour. The side coming
// round carries the new one, so the colour sweeps the wall as real cubes roll.
vec3 paint(float n) {
  n = mod(n, 4.);
  return n < .5 ? paint_1 : n < 1.5 ? paint_2 : n < 2.5 ? paint_3 : paint_4;
}
vec3 picture(Hit h, float t) {
  int i = int(h.id - .5);
  vec3 local = turn(undo(texelFetch(boxes, ivec2(i, 1), 0)), h.n);
  vec4 box = texelFetch(boxes, ivec2(i, 0), 0);
  float turning = clamp((RESTS[i].y - box.y) / .4, 0., 1.);
  float still = step(.9999, abs(texelFetch(boxes, ivec2(i, 1), 0).w));
  float n = box.w > .99 ? hits : hits - max(still, step(.5, -local.y)); // the old front keeps the last colour
  float odd = step(.86, hash(h.id * 2.7 + n)); // a few cubes break ranks
  vec3 c = paint(n + odd);
  float sun = .25 + .95 * max(dot(h.n, normalize(vec3(sin(hits * 1.9) * .6, -.75, .45))), 0.);
  c *= sun * (.20 + 1.7 * turning + .3 * max(kick, snare)) * mix(.7, 1.25, hash(h.id * 5.3 + n));
  c *= mix(1.5, .55, smoothstep(0., h.big ? .8 : .19, h.edge)); // glows from the edges in
  c += vec3(.9, .95, 1.) * line(max(h.edge, 0.), h.big ? .022 : .014) * (.6 + 4. * turning);
  return punch(c, 1.2, 1.3) * mix(1.1, 1.5, smoothstep(0., .917, done));
}
