uniform vec3 at, lamp_, sky;
uniform float swing, crosses;

vec3 picture(Hit h, float t) {
  float s = stone(h), e = max(h.edge, 0.);
  // Where the light that lands here came through the screen: it spreads from the lamp.
  vec2 p = h.now.xz - at.xy;
  p *= 1. + .16 * (h.now.y + .3); // stones that stand out catch it earlier
  float far = length(p);
  vec2 q = spin(swing) * p / at.z + at.xy * .42 / at.z, c = floor(q + .5), l = abs(q - c);
  // Eight-pointed stars that touch, with crosses between them.
  const float A = .335;
  float d = min(max(l.x, l.y) - A, (l.x + l.y) * .70711 - A), soft = .012 + .010 * far;
  float star = smoothstep(soft, -soft, d + .030) * (.55 + .9 * exp(-length(l) * 3.2)), cross_ = smoothstep(-soft, soft, d - .030);
  float inner = smoothstep(soft, -soft, length(l) - .11), ring = line(length(l) - .16, .018 + soft * .4); // a small boss in each star
  float called = 0.;
  for (int i = 0; i < int(rows); i++) { vec4 m = row(i); if (distance(m.xy, c) < .1) called = max(called, m.z); }
  float fall = 1. / (1. + far * far * .16), face = .30 + .70 * abs(h.n.y);
  float flick = .88 + .12 * noise(vec3(t * 3.1, 2., 5.)) + .25 * kick;
  vec3 v = lamp_ * s * star * (1. - .75 * inner) * fall * flick * (.42 + 1.25 * called);
  v += lamp_ * s * ring * star * .3 * fall;
  v += sky * s * cross_ * (.25 + 1.5 * crosses * fall) * smoothstep(-.05, .30, d) * (.8 + .5 * breath);
  v += lamp_ * line(d, .016) * .20 * fall * (1. + 2. * called + 1. * snare);
  v *= face;
  v += mix(sky * 2., lamp_ * .5, star * fall) * line(e, .008) * (.08 + .35 * snare);
  return punch(v, 1.15, 1.15);
}
