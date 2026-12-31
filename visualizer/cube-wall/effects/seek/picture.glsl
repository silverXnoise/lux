uniform vec3 lantern, other, stone_;
uniform float reach;

vec3 picture(Hit h, float t) {
  vec4 a = row(0), b = row(1), m = row(2);
  float s = stone(h), e = max(h.edge, 0.);
  float flick = .86 + .14 * noise(vec3(t * 5., 1., 3.)) + .10 * noise(vec3(t * 13., 4., 1.)) + .22 * kick;
  float l = lamp(h, a.xyz, reach), away = length(h.now - a.xyz);
  vec3 c = stone_ * s * (.10 + .35 * max(dot(h.n, normalize(vec3(.3, -.5, .8))), 0.)) * (.7 + .5 * breath);
  c += lantern * flick * l * (.95 * s + .5 * line(e, .010));
  c += lantern * .05 * s * exp(-away * 1.1); // the air round it
  bool own = abs(m.x + 1. - h.id) < .5;
  float far = length(h.now - b.xyz), pulse = .8 + .2 * sin(t * 6.);
  if (own) c += other * b.w * pulse * (.30 + .85 * exp(-e * (h.big ? 3. : 9.))) * (.5 + .5 * abs(h.n.y)) * (.6 + .5 * s);
  else c += other * b.w * pulse * (.75 * s + .8 * line(e, .010)) * .5 * exp(-far * 1.9);
  c += other * .05 * line(e, .008) * snare;
  return pow(max(c, 0.), vec3(1.16));
}
