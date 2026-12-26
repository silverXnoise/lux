vec3 picture(Hit h, float t) {
  float p = t / span, z = h.at.z / setHeight;
  float col = floor(h.at.x / cell * 2. + 80.), id = hash(col);
  // Columns of light grow from the floor, drop, and grow again.
  float grow = fract(p * 4. + id) , top = pow(sin(3.1416 * grow), 1.5) * (.35 + .75 * hash(col + floor(p * 4. + id)));
  float block = hash(vec2(col, floor(h.at.z / cell * 3.)) + floor(t / beat()));
  float fill = step(z, top) * step(.42, block) * (.35 + .65 * block) + .8 * line(z - top, .012);
  vec3 c = vec3(.04, .95, .18) * fill * .9;
  c += vec3(.15, 1., .3) * grid(h) * (.10 + .8 * step(z, top) + .7 * hit(t, 4.) * step(.85, hash(h.id + floor(t / beat()))));
  // Small dots on the upper cubes.
  vec2 d = fract(h.at.xz / cell * 8.) - .5;
  c += vec3(.25, .8, .15) * exp(-dot(d, d) * 30.) * step(.45, noise(vec3(h.at.xz * 1.7, floor(p * 8.)))) * .55;
  // Moss creeps up from the floor.
  float n = fbm(h.at * 3.2 + vec3(0, 0, -t * .06)), stem = pow(1. - abs(2. * fbm(h.at * vec3(5., 5., 3.) + n) - 1.), 7.);
  c += vec3(.22, .75, .04) * stem * smoothstep(.62, .05, z + .35 * n - .1) * 1.1;
  // A white line scans the set and wraps over every cube.
  float level = .5 - .48 * cos(6.2832 * p * 2.);
  c += vec3(.8, .92, 1.) * (2.2 * line(z - level, .006) + .35 * line(z - level, .03));
  return c;
}
