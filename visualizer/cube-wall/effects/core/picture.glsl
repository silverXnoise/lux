uniform vec3 from, light, deep;
uniform float reach, power;

vec3 picture(Hit h, float t) {
  float l = lamp(h, from, reach), e = max(h.edge, 0.);
  vec3 c = light * stone(h) * l * power * 1.05 + light * line(e, .010) * (l * power * 1.5 + .010);
  c += deep * (1. - smoothstep(0., .12, l)) * (.10 + .30 * kick + .5 * line(e, .012)) * stone(h);
  return pow(c, vec3(1.6));
}
