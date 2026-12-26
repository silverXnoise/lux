uniform float wide, lean, roll, speed;
uniform vec3 disc;

// Follows light backward from the eye, bent by the hole's gravity. Lengths are in
// Schwarzschild radii. The dark middle looks 2.6 of them across, from far away.
vec3 bent(vec2 q, float t) {
  float far = 24.;
  vec3 at = vec3(q.x, q.y * cos(lean) + far * sin(lean), -far * cos(lean) + q.y * sin(lean));
  vec3 dir = normalize(vec3(0, -sin(lean), cos(lean)));
  vec3 cross_ = cross(at, dir);
  float h2 = dot(cross_, cross_);
  vec3 c = vec3(0);
  float clear_ = 1., shut = 0.;
  for (int k = 0; k < 150; k++) {
    float r = length(at);
    if (r < 1.) { shut = 1.; break; }
    if (r > 30.) break;
    float dt = max(.03, .10 * r * smoothstep(.6, 6., r) + .02 * r);
    vec3 was = at;
    dir += -1.5 * h2 * at / pow(r, 5.) * dt;
    at += dir * dt;
    if (was.y * at.y < 0.) { // through the disc
      vec3 p = mix(was, at, was.y / (was.y - at.y));
      float d = length(p.xz);
      if (d > 2.7 && d < 11.) {
        float a = atan(p.z, p.x), w = speed * t * 5.5 / pow(d, 1.5) * 2.2;
        vec2 e = vec2(cos(a + w), sin(a + w));
        float f = fbm(vec3(e * d * .55, d * 2.2)), rope = .5 + .5 * sin(d * 7. + 5. * f);
        float body = smoothstep(2.7, 3.3, d) * smoothstep(11., 4.5, d) * (.25 + 1.5 * f * f + .5 * rope * f);
        float toward = 1. + .62 * sin(-a) * 0. - .55 * p.x / d; // the side that comes toward you is brighter
        float heat = clamp(3.6 / d, 0., 1.2);
        vec3 tone = mix(disc * vec3(.75, .28, .18), disc, smoothstep(.3, .75, heat));
        tone = mix(tone, vec3(2.2, 1.6, 1.0), smoothstep(.75, 1.25, heat * toward));
        c += clear_ * tone * body * toward * toward * heat * 2.2;
        clear_ *= 1. - .55 * clamp(body, 0., 1.);
      }
    }
  }
  if (shut < .5) { // the sky behind it, bent
    vec3 d = normalize(dir);
    vec2 s = vec2(atan(d.x, d.z), asin(clamp(d.y, -1., 1.))) * 9.;
    for (int k = 0; k < 2; k++) {
      vec2 g = s * (1.6 + 1.9 * float(k)), i = floor(g), f = fract(g) - .5 - (hash2(i) - .5) * .7;
      c += clear_ * vec3(.7, .85, 1.5) * step(.72, hash(i + 5.)) * exp(-dot(f, f) * 260.) * 1.1;
    }
    c += clear_ * vec3(.03, .012, .10) * pow(fbm(vec3(s * .25, 2.)), 2.);
  }
  return c;
}

vec3 picture(Hit h, float t) {
  vec2 q = spin(-roll) * (screen(h.now) - mid());
  vec3 c = bent(q / wide * 2.6, t) * (.75 + .5 * loud);
  float loose = side > .5 ? 0. : smoothstep(.03, .5, length(h.now - h.at)), r = length(q);
  float near = exp(-max(r - wide, 0.) * .9);
  vec3 to = normalize(vec3(RESTS[int(booth)] + vec3(0, -1., 0)) - h.now);
  c = mix(c, c * .35 + disc * (max(dot(h.n, to), 0.) * .55 * near + .05), loose);
  c += mix(disc, vec3(1.6), .35) * line(max(h.edge, 0.), .018) * loose * (.55 + 1.1 * near);
  c = punch(c, 1.4, 1.6);
  c += disc * .05 * line(max(h.edge, 0.), .010) * near * (1. - loose);
  return c * smoothstep(0., .4, h.solid);
}
