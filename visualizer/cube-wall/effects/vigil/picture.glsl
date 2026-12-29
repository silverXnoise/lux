uniform vec3 flame, dim;

vec3 picture(Hit h, float t) {
  float rough = stone(h), f = fbm(vec3(h.at.xz * .7, t * .07));
  vec3 c = dim * rough * f * f * (.35 + .6 * breath) * smoothstep(4.6, .4, h.at.z);
  for (int k = 0; k < int(rows); k++) {
    vec4 w = row(k);
    if (w.w < .01) continue;
    vec3 d = w.xyz - vec3(0, 0, .09) - h.now;
    float far = length(d), l = max(dot(h.n, d / far), 0.);
    c += flame * rough * w.w * l * .035 / (.02 + far * far) * smoothstep(1.7, .2, far);
    vec2 q = (screen(h.now) - screen(w.xyz + vec3(0, 0, -.09))) * vec2(1., .62);
    float r = length(q + vec2(.012 * sin(t * 3.1 + float(k)) * q.y * 20., 0));
    c += flame * w.w * (1.1 * exp(-r * r / .0016) + .18 * exp(-r * 11.));
  }
  return pow(c, vec3(1.12));
}
