uniform vec3 one, two;
uniform float bands;

vec3 picture(Hit h, float t) {
  int i = int(h.id - .5);
  vec2 q = h.at.xz, local = abs(q - RESTS[i].xz) / texelFetch(boxes, ivec2(i, 2), 0).xz;
  float s = 0.;
  for (int k = 0; k < int(rows); k++) {
    vec4 w = row(k);
    vec2 d = q - w.xy;
    float r = length(d) + .16, c = abs(dot(d / r, vec2(sin(w.w), cos(w.w))));
    s += w.z * (.25 + .75 * c * c) / r;
  }
  // Every cube carries it a little differently, and it gathers in the corners.
  s *= (.72 + .56 * hash(h.id * 1.9)) * (1. + .5 * pow(local.x * local.y, 2.));
  float n = s * 3.6 * bands, blur = smoothstep(.30, .9, fwidth(n));
  float a = mix(.5 - .5 * cos(6.2832 * n), .45, blur), b = mix(.5 - .5 * cos(6.2832 * n * .5), .4, blur);
  float hot = smoothstep(1.4, 7., n), face = .35 + .65 * abs(h.n.y);
  vec3 c = one * pow(a, 2.4) * (.02 + 1.15 * hot) + two * pow(b, 3.) * (1. - .8 * a) * (.50 - .30 * hot) * smoothstep(.2, 2.2, n);
  c *= face * (.75 + .35 * noise(h.at * 8.));
  c += mix(two, one, hot) * line(max(h.edge, 0.), .009) * (.10 + .55 * hot) * (1. + kick);
  return punch(c, 1.25, 1.45) * .95;
}
