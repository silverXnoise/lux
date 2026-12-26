uniform vec3 heat, skin;
uniform float wide, upright;

vec3 picture(Hit h, float t) {
  float d = row(int(h.id - .5)).x, near = exp(-abs(d) * 1.7), e = max(h.edge, 0.);
  float inner = max(-sign(d) * mix(h.n.z, h.n.x, step(.5, upright)), 0.);
  float boil = .6 + .8 * fbm(h.at * 3. - t * .6);
  vec3 c = skin * (.35 + .5 * wide) + skin * 2.5 * line(e, .014) * (.4 + wide);
  c += heat * boil * wide * (inner * 2.2 * near + near * near * .9);
  c += (heat * .8 + .3) * line(e, .02) * wide * near * 2.;
  if (h.big) c = heat * boil * (.12 + 1.6 * wide) + heat * line(e, .03) * (.3 + 1.5 * wide);
  return punch(c, 1.25, 1.35);
}
