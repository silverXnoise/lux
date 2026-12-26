// The wall comes down. The light goes out of it as it falls.
vec3 picture(Hit h, float t) {
  float k = smoothstep(5., .3, t);
  vec3 c = cubes(h, normalize(vec3(-.7, -.6, .5)), .06) * (.25 + 1.1 * k);
  return c + vec3(.75, .9, 1.) * line(max(h.edge, 0.), .013) * (.15 + 1.6 * k * k);
}
