uniform vec3 one, no;
uniform float reach, answer;

vec3 picture(Hit h, float t) {
  float e = max(h.edge, 0.), s = stone(h);
  vec4 me = row(4 + int(h.id - .5));
  vec3 c = no * (.010 * s + .035 * line(e, .010));
  for (int k = 0; k < 4; k++) {
    vec4 w = row(k);
    float far = length(h.now - w.xyz), near_ = smoothstep(reach * 4., reach * 1.6, far);
    if (w.w * near_ > .01) c += one * w.w * near_ * lamp(h, w.xyz, reach) * (s * .95 + .6 * line(e, .010));
  }
  c += one * me.x * (.18 * s + .85 * exp(-e * 22.));
  c += no * me.y * (.30 + 1.1 * exp(-e * 18.));
  if (h.big) c += no * answer * (.30 * s + 1.3 * exp(-e * 9.));  // the big cube says no
  return pow(c, vec3(1.2));
}
