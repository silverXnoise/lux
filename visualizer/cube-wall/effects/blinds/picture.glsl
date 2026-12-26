uniform float bars_wide, open, lean, run;
uniform vec3 light;

vec3 picture(Hit h, float t) {
  vec3 sun = normalize(vec3(.95 * sign(lean + .001), -1., .75));
  float lit = max(dot(h.n, sun), 0.);
  if (lit > 0.) lit *= shadow(h.now, h.n, sun);
  vec3 p = h.now - sun * (h.now.y / sun.y); // where this light came through the blind
  float x = (p.z * cos(lean) + p.x * sin(lean)) / bars_wide - run, d = abs(fract(x) - .5) * 2.;
  float slat = smoothstep(open + .05, open - .05, d);
  float pool = exp(-dot(h.now.xz - vec2(0, 2.), h.now.xz - vec2(0, 2.)) * .13);
  float l = lit * slat * pool * (.55 + .8 * kick);
  vec3 c = light * stone(h) * l * .95 + light * line(max(h.edge, 0.), .009) * (l + .012);
  return pow(c, vec3(1.6));
}
