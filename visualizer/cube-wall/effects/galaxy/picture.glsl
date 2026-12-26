uniform float zoom, fast;

// One spiral galaxy, about 1 across.
vec3 spiral(vec2 p, float seed, float t) {
  p = spin(hash(seed) * 6.28) * p;
  p.y /= mix(.42, .85, hash(seed + 3.));
  float r = length(p), a = atan(p.y, p.x), l = log(r + .02);
  float dust = fbm(vec3(p * 5., seed * 3.1));
  float wind = 2. * a - (4.2 + 1.5 * hash(seed + 5.)) * l - t * .5 + 1.6 * (dust - .5);
  float arm = pow(.5 + .5 * cos(wind), 2.6), lane = pow(.5 + .5 * cos(wind + 1.1), 6.);
  float disc = exp(-r * 3.4) * smoothstep(1.25, .5, r);
  vec3 blue = mix(vec3(.12, .30, 1.5), vec3(.65, .10, 1.2), hash(seed + 9.)), warm = vec3(1.9, .95, .35);
  vec3 c = mix(blue, warm, smoothstep(.40, .05, r)) * disc * (arm * (.5 + 1.6 * dust) + .10) * 3.;
  c *= 1. - .6 * lane * smoothstep(.05, .2, r);
  c += vec3(1.7, .15, .5) * pow(dust, 5.) * arm * disc * 9.; // clouds where stars are born
  c += vec3(2.1, 1.25, .55) * (exp(-r * r * 260.) * 1.5 + .5 * exp(-r * 13.));
  vec2 g = p * 42., i = floor(g), f = fract(g) - .5 - (hash2(i + seed) - .5) * .7;
  c += vec3(1.2, 1.3, 1.7) * step(.72, hash(i + seed * 3.)) * exp(-dot(f, f) * 40.) * (arm + .2) * smoothstep(1.2, .3, r) * .9;
  return c;
}

vec3 picture(Hit h, float t) {
  vec2 q = screen(h.now) - mid();
  float away = length(q);
  vec3 c = vec3(.004, .005, .018);
  for (int k = 0; k < 3; k++) {
    float z = zoom + float(k) / 3., n = floor(z) * 3. + float(k), f = fract(z);
    float size = .10 * pow(95., f), near = smoothstep(.0, .22, f) * smoothstep(1., .74, f);
    vec2 off = (hash2(vec2(n, 4.7)) - .5) * vec2(4.6, 2.2) * pow(1. - f, 1.4);
    c += spiral((q - off) / size, n, t) * near;
  }
  // Stars streak outward while it moves fast.
  float a = atan(q.y, q.x) / 6.2832, l = log(away + .05);
  for (int k = 0; k < 2; k++) {
    float n = 60. + 50. * float(k), i = floor(a * n), u = fract(a * n) - .5;
    float run = l * .8 - (zoom * 3. + float(k) * .5) * (.8 + .5 * hash(i)) + hash(i + 7.) * 9.;
    float j = floor(run), v = fract(run) - .5, long_ = mix(160., 5., clamp(fast * .7, 0., 1.));
    c += vec3(.45, .7, 1.7) * step(.45, hash(vec2(i, j))) * exp(-v * v * long_ - u * u * 24. * min(away + .3, 2.)) * smoothstep(.1, .9, away) * (.35 + .9 * min(fast, 1.4));
  }
  c += vec3(.25, .4, 1.) * line(max(h.edge, 0.), .012) * (.06 + .7 * kick);
  return punch(c, 1.5, 1.7) * .85;
}
