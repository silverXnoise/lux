// The Machine tracks, driven by the drums.
vec3 picture(Hit h, float t) {
  vec3 c = tracks(h, t) * (.5 + .4 * hat + .9 * kick);
  float row = floor(h.at.z / cell), on = step(.62, hash(h.id * 1.9 + snares));
  c += vec3(.55, .75, 1.) * on * snare * (h.big ? .25 : .8); // the snare lights whole cubes
  c += vec3(.4, .65, 1.) * line(h.at.z - setHeight * (1. - kick), .10) * step(.02, kick) * 1.2;
  c += vec3(.7, .88, 1.) * line(max(h.edge, 0.), .012) * (.35 + 2.6 * kick);
  return punch(c * 1.15, 1.2, 1.35);
}
