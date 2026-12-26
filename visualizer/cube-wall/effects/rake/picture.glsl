uniform vec2 at;
uniform float near, relief, reach, pulse;
uniform vec3 light;

vec3 picture(Hit h, float t) {
  vec3 from = vec3(at.x, -1.35 - relief - near, at.y);
  float l = lamp(h, from, reach) * (1. + pulse * kick);
  vec3 c = light * stone(h) * l * 1.5;
  c += light * line(max(h.edge, 0.), .009) * (l * .9 + .006);
  return pow(c, vec3(1.35));
}
