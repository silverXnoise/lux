uniform float height, copies;
uniform vec3 one, two;

float wave_(float x, int which) {
  float u = clamp((x / 7.8 + .5), 0., 1.) * (rows - 1.);
  int i = int(min(floor(u), rows - 2.));
  return mix(row(i)[which], row(i + 1)[which], u - float(i));
}
float trace_(vec2 q, int which, float w) { // distance to the curve, so steep parts stay as thin as flat ones
  float gap = 7.8 / (rows - 1.), x = (floor(q.x / gap) - 3.) * gap, d = 9.;
  vec2 was = vec2(x, wave_(x, which) * height);
  for (int k = 1; k < 8; k++) {
    vec2 to = vec2(x + float(k) * gap, wave_(x + float(k) * gap, which) * height);
    d = min(d, along(q, was, to));
    was = to;
  }
  return line(d, w) + .16 * line(d, w * 4.);
}

vec3 picture(Hit h, float t) {
  vec2 q = screen(h.now) - vec2(0, mid().y);
  float b = floor(h.at.z / cell), torn = noisy * loud;
  q.x += (hash(b + floor(t * 15.) * 3.3) - .5) * 1.4 * torn * step(.5, hash(b * 2.1 + floor(t * 15.)));
  float w = .022 + .02 * loud;
  vec3 c = (one * .5 + .6) * trace_(q, 0, w) + one * trace_(q, 1, w * 1.4) + two * trace_(q, 2, w * 1.4);
  for (int k = 1; k <= int(copies); k++) {
    float up = 1.15 * float(k) * (.6 + .5 * voice);
    c += (one * trace_(q - vec2(0, up), 1, w) + two * trace_(q + vec2(0, up), 2, w)) * .45 / float(k);
  }
  float cell_ = hash(vec2(h.id, floor(t * 12.)));
  c += mix(one, two, hash(h.id)) * step(1. - .55 * torn, cell_) * (.35 + 1.3 * line(max(h.edge, 0.), .015)) * (h.big ? .3 : 1.);
  c += one * .05 * voice * exp(-q.y * q.y * 2.);
  return punch(c, 1.45, 1.6) * (.35 + .7 * max(voice, loud));
}
