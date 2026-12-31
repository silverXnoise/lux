uniform vec3 one, two, cloth;

vec3 picture(Hit h, float t) {
  vec2 p = screen(h.at);
  float s = stone(h), e = max(h.edge, 0.);
  // Rough cloth: warp and weft, just seen.
  vec2 w = abs(fract(p * 17. + .25 * vec2(fbm(vec3(p * 3., 1.)), fbm(vec3(p * 3., 5.)))) - .5);
  float weave_ = .55 + .45 * smoothstep(.1, .42, mod(floor(p.x * 17.) + floor(p.y * 17.), 2.) > .5 ? w.x : w.y);
  vec3 key = normalize(vec3(.55, -.7, .45));
  vec3 c = cloth * s * weave_ * (.22 + .9 * max(dot(h.n, key), 0.)) * (.8 + .5 * kick);
  int many = int(rows) / 80;
  for (int k = 0; k < many; k++) {
    float best = 9., at = 0.;
    vec4 last = row(k * 80);
    for (int i = 1; i < 80; i++) {
      vec4 q = row(k * 80 + i);
      vec2 d = q.xy - last.xy;
      float u = clamp(dot(p - last.xy, d) / max(dot(d, d), 1e-6), 0., 1.), l = length(p - last.xy - d * u);
      if (l < best) { best = l; at = mix(last.z, q.z, u); }
      last = q;
    }
    float head = last.w, done_ = smoothstep(head + .01, head - .02, at);
    float dash = fract(at / .36), on = smoothstep(.0, .05, dash) * smoothstep(.64, .59, dash);
    vec3 tone = k == 1 ? two : one;
    float shine = .60 + .5 * kick + 1.5 * exp(-max(head - at, 0.) * 1.7);
    c += tone * done_ * on * (1.15 * line(best, .022) + .22 * exp(-best * 13.)) * shine;
    c += tone * done_ * (1. - on) * .10 * line(best, .03); // under the cloth
    float hole = min(abs(dash - .02), abs(dash - .62)) * .36; // where it goes in
    c *= 1. - .7 * done_ * smoothstep(.05, .02, length(vec2(hole, best)));
    float tip = length(vec2(at - head, best));
    c += tone * s * .55 * exp(-tip * 3.2) * step(head, row(k * 80 + 79).z - .02);
  }
  c += cloth * 3. * line(e, .009) * (.10 + .5 * snare);
  return c * (.45 + .55 * abs(h.n.y));
}
