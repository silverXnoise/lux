vec3 picture(Hit h, float t) {
  vec3 p = h.at * vec3(.55, .3, .55);
  vec3 q = vec3(fbm(p * 1.6 + vec3(0, t * .10, -t * .13)), fbm(p * 1.6 + vec3(5.2, 1.3, t * .11)), 0.);
  float f = fbm(p * 2.4 + 2.6 * q + vec3(t * .05, 0, -t * .16));
  float wisps = pow(smoothstep(.35, .85, fbm(p * 7. + 3. * q + vec3(0, 0, -t * .3))), 2.);
  // It pours in from both sides over the bare cubes.
  float reach = smoothstep(.0, .5, f + t * .22 - .95 + abs(h.at.x) * .16);
  vec3 c = mix(vec3(.004, .015, .16), vec3(.01, .32, .85), smoothstep(.3, .62, f));
  c = mix(c, vec3(.25, .95, 1.5), pow(smoothstep(.5, .85, f), 1.5)) + vec3(.5, 1.1, 1.4) * wisps * .8;
  c *= .55 + .45 * abs(h.n.y) + .35 * max(h.n.z, 0.);
  vec3 bare = cubes(h, normalize(vec3(-.6, -.7, .5)), .06) * .8;
  return mix(bare, c * 1.25, reach) + vec3(.4, .8, 1.) * grid(h) * .10;
}
