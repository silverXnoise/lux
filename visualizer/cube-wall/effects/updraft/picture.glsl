uniform vec3 warm, cold;
uniform float wander, speed;
uniform float clock_;

vec3 picture(Hit h, float t) {
  float s = stone(h), e = max(h.edge, 0.), z = h.at.z, up = z / setHeight, T = clock_;
  float inside = 0., thread = 0.;
  for (int i = 0; i < int(rows); i++) {
    vec4 m = row(i);
    float x = m.x + wander * (sin(z * 1.15 - T * .8 + m.y) + .4 * sin(z * 2.3 - T * 1.3 + 2. * m.y)) * (.25 + .75 * up);
    float d = (h.at.x - x) / m.z, body = exp(-d * d);
    inside = max(inside, body);
    float a = d * 4.5 + .8 * noise(vec3(z * 1.2 - T * 1.4, d * 2., m.w)), k = floor(a);
    float run = fract(up * .8 - t / bar * speed * (.55 + .5 * hash(k + m.w)) + hash(k * 3.1 + m.w));
    thread += body * smoothstep(.20, .04, abs(fract(a) - .5)) * pow(run, 3.) * smoothstep(1., .96, run);
  }
  float haze = fbm(vec3(h.at.x * .9, z * .6 - T * .7, T * .12));
  vec3 tone = mix(warm, warm * .35 + cold * 1.8, smoothstep(.15, 1.05, up + .25 * haze)); // it cools as it climbs
  float face = .45 + .55 * abs(h.n.y) + .2 * max(-h.n.z, 0.);
  vec3 c = tone * s * inside * (.05 + .42 * haze * haze) * (.75 + .5 * kick + .6 * snare);
  c += tone * thread * (.75 + .7 * snare) * (.4 + .6 * s);
  c += warm * s * .30 * exp(-z * 1.7) * (.35 + .8 * low) * (.55 + .45 * abs(h.n.x)); // warm ground
  c += cold * s * (.10 + .30 * max(dot(h.n, normalize(vec3(.5, -.6, .6))), 0.));
  c += tone * line(e, .009) * (.04 + .55 * inside * (.4 + .6 * snare));
  return punch(c * face, 1.15, 1.12);
}
