uniform vec3 light, line_;
uniform float breathing;

vec3 picture(Hit h, float t) {
  float e = max(h.edge, 0.), s = stone(h);
  vec4 r = row(int(h.id - .5));
  float l = lamp(h, vec3(1.6 * sin(t * .19), -3.6, 2.6 + .7 * sin(t * .13)), 2.7) * (1. - breathing + breathing * (.35 + .9 * breath));
  vec3 c = (light * s * l * 1.15 + light * line(e, .010) * (l * .7 + .015)) * pow(1. - r.x, 2.);
  c += line_ * r.y * (1.1 * line(e, .014) + .10 * s);
  return punch(c, 1.15, 1.75);
}
