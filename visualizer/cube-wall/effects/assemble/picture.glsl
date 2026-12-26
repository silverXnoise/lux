vec3 picture(Hit h, float t) {
  t *= 24. / span; // the script in effect.py is 24 seconds long
  float a = .25 + .5 * sin(6.2832 * t / 24.);
  vec3 sun = normalize(vec3(-.75 * cos(a * 2.), -.75, .55));
  float still = smoothstep(.12, 0., length(h.now - h.at));
  vec3 c = cubes(h, sun, .10 + .05 * still);
  if (h.big) c = vec3(.006, .014, .034) * (.5 + 2. * noise(h.at * 3.)) + vec3(.9, .96, 1.) * grid(h) * 1.2;
  // Each cube flashes as it locks.
  c += vec3(.5, .7, 1.) * still * exp(-pow((t - (7.4 + 4.2 * h.at.z / setHeight)) * 2.2, 2.)) * (h.big ? .1 : .9);
  c += vec3(.12, .25, 1.) * sparks(h.at.xz, t, .006, .35) * smoothstep(.9, .1, h.at.z / setHeight * 2.) * still;
  return c * h.solid;
}
