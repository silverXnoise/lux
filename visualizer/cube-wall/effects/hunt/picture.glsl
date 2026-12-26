uniform float lights, wide;
uniform vec2 one, two, three;
uniform vec3 light;

vec3 picture(Hit h, float t) {
  vec3 c = light * .006 * stone(h);
  float e = max(h.edge, 0.);
  for (int k = 0; k < int(lights); k++) {
    vec2 at = k == 0 ? one : k == 1 ? two : three;
    vec3 from = vec3(1.6 * float(k == 1) - 1.6 * float(k == 2), -5.5, 6.8), aim = normalize(vec3(at.x, -.6, at.y) - from), d = h.now - from;
    float down_ = dot(d, aim), off = length(d - aim * down_);
    float pool = smoothstep(wide, wide * .82, off) * (.75 + .25 * smoothstep(0., wide, off)) + .05 * exp(-off * 1.3);
    float l = lamp(h, from, 30.) * pool * (.8 + .6 * kick);
    c += light * stone(h) * l * .62 + light * line(e, .010) * l * .5;
  }
  return pow(c, vec3(1.15));
}
