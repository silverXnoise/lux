uniform float past, down, other;
uniform vec3 sky;

// Never draw what it is: no outline, no eyes, nothing to recognise. Only light that goes missing.
vec3 picture(Hit h, float t) {
  vec2 q = screen(h.now);
  float near = row(int(h.id - .5)).x; // how hard this cube is pushed
  t += other * 5.;
  float slow = fbm(vec3(q * vec2(.45, .55) + vec2(t * .06, 0), t * .05)), f = fbm(vec3(q * vec2(.6, 1.1) + vec2(t * .09, 1.7 * slow), t * .06));
  float mist = smoothstep(.28, .78, f);
  float lid = 3.5 + 1.1 * down - 1.5 * exp(-pow((q.x - past) / 2.6, 2.)) + 2.2 * (slow - .5); // the sky is gone above here
  float left = smoothstep(1.3, -1.3, q.y - lid); // very soft, so that there is no edge
  float behind = exp(-pow((q.y - 1.7) / 1.9, 2.)) * exp(-q.x * q.x * .035);
  float face = .5 + .35 * max(-h.n.y, 0.) + .5 * abs(h.n.x); // the sides of pushed cubes catch the light
  vec3 c = sky * (.10 + 1.0 * mist) * behind * left * left * face * (1. + .6 * kick);
  c += sky * line(max(h.edge, 0.), .008) * .10 * left;
  c += sky * line(max(h.edge, 0.), .012) * near * (.35 + .9 * kick); // moved cubes just catch the light
  // Dust shaken loose where it has just been.
  vec2 g = q * vec2(5., 2.2) + vec2(0, t * 1.5), i = floor(g), d = fract(g) - .5 - (hash2(i) - .5) * .6;
  c += sky * 1.6 * step(.86, hash(i + 2.3)) * exp(-dot(d, d) * 260.) * exp(-pow((q.x - past) / 1.7, 2.)) * smoothstep(4.6, 2., q.y);
  return c;
}
