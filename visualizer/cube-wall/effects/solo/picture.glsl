uniform vec3 light, rim;

vec3 picture(Hit h, float t) {
  vec3 from = vec3(-2.6, -4.6, 5.4);
  float l = lamp(h, from, 6.), b = max(dot(h.n, normalize(vec3(.9, .1, -.25))), 0.), e = max(h.edge, 0.);
  if (!h.big) return light * stone(h) * l * .035 + rim * .02 * b;
  vec3 c = light * stone(h) * l * (1.0 + .6 * kick) + rim * b * .8 * stone(h);
  c += light * line(e, .014) * (.10 + .9 * l + .5 * kick) + rim * line(e, .03) * .25;
  return pow(c, vec3(1.2));
}
