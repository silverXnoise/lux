uniform vec3 star, thread;

vec3 picture(Hit h, float t) {
  vec2 q = screen(h.now);
  vec3 c = vec3(0);
  for (int k = 0; k < 74; k++) {
    vec4 s = row(k);
    if (s.z <= 0.) continue;
    vec2 d = q - s.xy; float r = dot(d, d) / (s.w * s.w);
    float twinkle = .8 + .2 * sin(t * (2. + 3. * hash(float(k))) + float(k));
    c += star * s.z * twinkle * (1.9 * exp(-r * 1700.) + .22 * exp(-r * 130.));
    c += star * s.z * .5 * (exp(-abs(d.x) * 60.) * exp(-abs(d.y) * 9.) + exp(-abs(d.y) * 60.) * exp(-abs(d.x) * 9.)) * step(1.2, s.z);
  }
  for (int k = 74; k < int(rows); k += 2) {
    vec4 s = row(k);
    c += thread * row(k + 1).x * (line(along(q, s.xy, s.zw), .012) + .10 * line(along(q, s.xy, s.zw), .05));
  }
  vec2 p = q * .35;
  float gas = fbm(vec3(p + .9 * fbm(vec3(p * 1.3, t * .03)), t * .02));
  c += mix(vec3(.02, .03, .14), vec3(.12, .02, .16), smoothstep(.4, .7, gas)) * smoothstep(.38, .75, gas) * (.5 + 1.1 * breath);
  c += sparks(q * .8, t * .15, .006, .5) * star * .20;
  return c;
}
