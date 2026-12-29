#define BEYOND
uniform vec3 back, carried;

vec3 line_(vec2 p, float t, float rough) {
  float f = fbm(vec3(p * vec2(.7, .5) - vec2(t * .05, 0), t * .06));
  float glow = smoothstep(4.2, .2, p.y) * (.35 + 1.1 * f);
  float dark = 0.;
  vec3 c = vec3(0);
  for (int k = 0; k < int(rows); k++) {
    vec4 w = row(k);
    float wide = .34 + .10 * sin(p.y * 1.7 + float(k) * 2.) + .22 * (f - .5), top = w.y + w.z;
    float body = exp(-pow(abs(p.x - w.x) / wide, 2.6)) * smoothstep(top + .15, top - .55, p.y);
    dark = max(dark, body);
    vec2 d = p - vec2(w.x + .16, top * .56 + w.z);
    float r = length(d * vec2(1., .8));
    c += carried * w.w * (.85 * exp(-r * r / .012) + .22 * exp(-r * 3.2) + .05 * exp(-r * 1.1)) * rough;
  }
  return back * glow * mix(.62, .03, dark) * rough + c;
}
vec3 beyond(vec2 p, float t) { return line_(p, t, .35); }

vec3 picture(Hit h, float t) {
  vec3 c = line_(screen(h.now), t, .45 + .7 * stone(h)) * (.55 + .45 * max(-h.n.y, 0.) + .3 * max(h.n.z, 0.)) * (.85 + .35 * kick);
  c += back * line(max(h.edge, 0.), .008) * .30;
  return pow(c, vec3(1.15));
}
