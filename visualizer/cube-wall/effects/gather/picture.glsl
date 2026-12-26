// Lumps in the fog: cubes with their edges rubbed out.
vec3 picture(Hit h, float t) {
  vec3 c = fog(h, t + 21.8, breath) * .8;
  float soft = smoothstep(.0, h.big ? .7 : .17, h.edge);
  float light_ = .35 + .65 * max(dot(h.n, normalize(vec3(-.5, -.6, .6))), 0.);
  c += vec3(.10, .20, .40) * soft * soft * light_ * (.35 + .9 * breath) * h.solid * (.6 + .5 * smoothstep(0., 1., done));
  return c;
}
