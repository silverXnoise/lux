uniform vec3 light, heat;

vec3 picture(Hit h, float t) {
  float e = max(h.edge, 0.), hot = row(int(h.id - .5)).x, s = stone(h);
  float l = lamp(h, vec3(-1.4 + 1.2 * sin(t * .4), -3.3, 7.4), 4.4);
  vec3 c = light * s * l * 1.15 + light * line(e, .010) * (l * .8 + .012);
  // The seams open where it bends most, and the strain glows in them.
  c += heat * hot * (exp(-e * 22.) * .95 + .10 * s) * (.45 + .55 * abs(h.n.z) + .35 * abs(h.n.y));
  return punch(c, 1.15, 1.75);
}
