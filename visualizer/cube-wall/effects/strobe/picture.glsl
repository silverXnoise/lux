uniform vec3 from, light, snare_light;
uniform float level, back;

vec3 picture(Hit h, float t) {
  vec3 own = mix(light, snare_light, back);
  float l = lamp(h, from, 3.6) * (.05 + level);
  vec3 c = own * stone(h) * l * 1.9 + own * line(max(h.edge, 0.), .010) * (l * 1.4 + .012);
  return pow(c, vec3(1.3));
}
