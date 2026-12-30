// The city is found by its own rays, from its own camera (see effect.py, which casts the same ones for the real cubes).
uniform vec3 cam, fwd, right_, up_;
uniform vec2 lean_;
uniform float drive_, wake_, traffic;
uniform vec3 sodium, night, head, tail;
const float TOP = 7.5, UNIT = .25;

float lot(ivec2 c) { c = c & 31; int i = c.x * 32 + c.y; return row(i >> 2)[i & 3]; }

float slab(vec3 o, vec3 d, vec3 c, vec3 size, out vec3 n) {
  vec3 a = (c - size - o) / d, b = (c + size - o) / d, lo = min(a, b), hi = max(a, b);
  float near = max(lo.x, max(lo.y, lo.z)), far = min(hi.x, min(hi.y, hi.z));
  n = -sign(d) * step(lo.yzx, lo.xyz) * step(lo.zxy, lo.xyz);
  return near < far && near > .01 ? near : 1e4;
}

// The nearest tower: distance, its normal, its lot, its size and its own random number.
float city(vec3 o, vec3 d, float limit, out vec3 n, out ivec2 where, out vec4 size) {
  float best = limit, t = o.z > TOP ? (d.z < 0. ? (TOP - o.z) / d.z : 1e4) : 0.;
  ivec2 c = ivec2(floor(o.xy + d.xy * min(t, 900.)));
  n = vec3(0, 0, 1); where = ivec2(0); size = vec4(0);
  for (int i = 0; i < 72 && t < best; i++) {
    float v = lot(c);
    if (v > 0.) {
      float whole = floor(v / UNIT) * UNIT, own = (v - whole) / (.2 * UNIT), wide = .44 - .10 * own;
      float up = whole > 1.9 ? floor(whole * (.45 + .3 * own) / UNIT) * UNIT : whole;
      vec3 m, q = vec3(vec2(c) + .5, 0);
      float a = slab(o, d, q + vec3(0, 0, up * .5), vec3(wide, wide, up * .5), m);
      if (a < best) { best = a; n = m; where = c; size = vec4(wide, up, own, whole); }
      if (whole > up) {
        a = slab(o, d, q + vec3(0, 0, (whole + up) * .5), vec3(wide * .66, wide * .66, (whole - up) * .5), m);
        if (a < best) { best = a; n = m; where = c; size = vec4(wide * .66, whole, own, whole); }
      }
      if (o.z + d.z * t > TOP && d.z > 0.) break;
    }
    vec2 e = (vec2(c) + step(0., d.xy) - o.xy) / d.xy;
    if (e.x < e.y) { t = e.x; c.x += d.x > 0. ? 1 : -1; } else { t = e.y; c.y += d.y > 0. ? 1 : -1; }
  }
  return best;
}

// Cars in one lane, at a place `y` along it: a bright front with a long tail. `way` is where they go.
float cars(float y, float way, float n) {
  float quick = 1.6 + .9 * fract(n * .377), gap_ = 1.55;
  float x = (y * way - drive_ * quick * gap_ + n * .41) / gap_, k = floor(x), f = fract(x);
  float on = step(fract(k * .6180339 + n * .2763), traffic);
  return on * (smoothstep(1., .985, f) * pow(f, 5.) + .22 * pow(f, 1.6) * smoothstep(1., .97, f));
}
vec3 paint(float way, float facing_) { return mix(head, tail, smoothstep(-.35, .35, way * facing_)); }

// Traffic drawn flat on a road, for a view from high up. `x` is across the road, `y` along it.
vec3 below(float x, float y, float half_, float n, float facing_, float px) {
  float lane = half_ > .6 ? .21 : .20, k = floor(x / lane), way = k < 0. ? -1. : 1.;
  if (abs(x) > half_ - .08) return vec3(0);
  float d = (fract(x / lane) - .5) * lane, w = max(.028, px);
  return paint(way, facing_) * line(d, w) * cars(y, way, k + n) * min(1., .06 / px + .25) * 1.9;
}
// How bright a wall is in the light of the cars that pass it: broad patches that sweep along the street.
float swept(float y, float way, float n) {
  float x = (y * way - drive_ * (1.6 + .9 * fract(n * .377)) * 1.55 + n * .41) / 1.55, k = floor(x + .5), f = x + .5 - k - .48;
  return step(fract((k) * .6180339 + n * .2763), traffic) * exp(-f * f * 34.);
}
// The same cars as lines of light in the air, for a view from the street.
vec3 beside(vec3 o, vec3 d, float limit, float middle, float half_, float n, float facing_) { // the road runs along y
  vec3 c = vec3(0);
  float lane = half_ > .6 ? .21 : .20;
  int many = half_ > .6 ? 4 : 2;
  for (int i = -many; i < many; i++) {
    float way = i < 0 ? -1. : 1.;
    vec2 p = vec2(o.x - middle - (float(i) + .5) * lane, o.z - .045), e = d.xz;
    float s = -dot(p, e) / max(dot(e, e), 1e-6);
    if (s < .03) continue;
    s = min(s, limit);
    float far = length(p + e * s), y = o.y + d.y * s, on = cars(y, way, float(i) + n), w = max(.011, .0016 * s);
    c += paint(way, facing_) * (on * 2.6 * exp(-far * far / (w * w)) + .12 * swept(y, way, float(i) + n) * exp(-far / (.05 + .012 * s))) * exp(-s * .035);
  }
  return c;
}

vec3 sky(vec3 d, float t) {
  float up = max(d.z, 0.);
  float cloud = fbm(vec3(d.xy / (up + .22) * 1.1, t * .03));
  vec3 c = sodium * .018 * exp(-up * 12.) * (.4 + cloud) * wake_ + night * .9 * cloud * cloud * cloud * exp(-up * 1.2);
  vec2 g = d.xy / (up + .4) * 26.;
  vec2 i = floor(g), f = fract(g) - .5 - (hash2(i) - .5) * .7;
  c *= smoothstep(-.30, .02, d.z);
  return c + vec3(.8, .9, 1.2) * step(.93, hash(i + 3.)) * exp(-dot(f, f) * 160.) * smoothstep(.12, .5, up) * (1. - smoothstep(.45, .6, cloud));
}

const vec3 MOON = vec3(-.62, .44, .40); // low, so that every tower throws a long shadow
float moon_(vec3 p, vec3 n) { // the hard cold light, 0 to 1
  float lit = max(dot(n, normalize(MOON)), 0.);
  if (lit <= 0.) return 0.;
  vec3 m; ivec2 c; vec4 s;
  lit *= smoothstep(.40, .62, fbm(vec3(p.xy * .085 - time * vec2(.05, .02), 4.))); // clouds pass over the town
  if (lit < .004) return 0.;
  return city(p + n * .004, MOON, 30., m, c, s) < 30. ? 0. : lit;
}
vec3 picture(Hit h, float t) {
  vec2 q = (screen(h.now) - vec2(0., 2.2352)) / 2.5;
  vec3 d = normalize(fwd * 1.6 + right_ * q.x + up_ * q.y), see = d, o = cam;
  o.xy -= lean_ * o.z; d.xy -= lean_ * d.z; // the towers lean: the same as bending the rays
  d += vec3(lessThan(abs(d), vec3(1e-6))) * 1e-6;
  float ground = d.z < 0. ? -o.z / d.z : 1e4, e = max(h.edge, 0.);
  vec3 n; ivec2 c; vec4 size;
  float far = city(o, d, min(ground, 200.), n, c, size);
  bool tower = size.x > 0.;
  float px = far * .00062, above = smoothstep(2., 8., cam.z);
  vec3 v;
  if (tower) {
    vec3 p = o + d * far, l = p - vec3(vec2(c) + .5, 0);
    float own = hash(vec2(c)), awake = smoothstep(0., .08, wake_ * 1.08 - own);
    float unit = size.x * 2. / 3.; // three cubes across
    vec2 u = n.z > .5 ? (l.xy + size.x) / unit : vec2((abs(n.x) > .5 ? l.y : l.x) + size.x, 0) / unit + vec2(0, p.z / UNIT);
    vec2 k = floor(u), f = abs(fract(u) - .5);
    vec3 id = vec3(k, dot(vec2(c), vec2(3.1, 7.7)) + dot(n, vec3(5, 9, 0)));
    float r = hash(id), seam_ = (.5 - max(f.x, f.y)) * unit;
    float grain = (.45 + .9 * fbm(p * 5.)) * (.55 + .9 * hash(id + 4.)) * smoothstep(0., max(.012, px * 1.6), seam_);
    float cold = moon_(p, n);
    v = night * grain * (.05 + (.9 + 1.1 * above) * cold);
    v += sodium * grain * awake * exp(-p.z * 3.2) * (n.z > .5 ? .02 : .10); // a little light from the street
    if (n.z < .5) {
      float along_ = abs(n.x) > .5 ? p.y : p.x, side_ = abs(n.x) > .5 ? 0. : 9.;
      vec3 car = head * swept(along_, -1., -1. + side_) + tail * .7 * swept(along_, 1., 1. + side_) * (1. - min(1., cold * 1.6));
      v += car * grain * exp(-p.z * 1.35) * .20 * min(1., wake_ * 1.5) * (1. - .6 * above);
      // a few cubes have a light in them, low and uneven
      float new_ = step(.965, hash(id + snares * 1.7)) * snare, on = step(.90, r) * (.2 + .8 * hash(id + 9.));
      float slot = smoothstep(.42, .36, f.x) * smoothstep(.16, .08, f.y);
      v += mix(sodium, head * .7, step(.975, r)) * slot * (on * .8 + new_ * 1.3) * awake;
    }
    // the tower's own outline
    float rim = n.z > .5 ? size.x - max(abs(l.x), abs(l.y)) : min(size.x - abs(abs(n.x) > .5 ? l.y : l.x), size.y - p.z);
    v += mix(night * 5., sodium * .8, .45 * awake * (1. - above)) * line(rim, max(.007, px * 1.3)) * (.12 + .9 * kick * step(.7, hash(own + kicks))) / (1. + max(cam.z - 6., 0.) * .06);
  } else if (ground < 200.) {
    vec3 p = o + d * ground;
    px = ground * .0006 / max(abs(d.z), .08);
    vec2 m = mod(p.xy + vec2(7., 8.), 32.) - vec2(7., 8.);
    v = night * (.5 + .7 * noise(p * 6.)) * (.03 + (.35 + .4 * above) * moon_(p, vec3(0, 0, 1)));
    float high = above * .8 + .2;
    vec3 cars_ = below(m.x - 1., p.y, 1., 0., see.y, px) + below(m.y + 5., p.x, 1., 20., see.x, px);
    float glow = line(m.x - 1., .9) + line(m.y + 5., .9);
    for (int i = 0; i < 3; i++) {
      float a = i == 0 ? 9.5 : i == 1 ? 17.5 : 24.5, b = i == 0 ? .5 : i == 1 ? 10.5 : 20.5;
      cars_ += below(m.x - a, p.y, .5, 5. + float(i), see.y, px) + below(m.y - b, p.x, .5, 11. + float(i), see.x, px);
      glow += .5 * (line(m.x - a, .40) + line(m.y - b, .40));
    }
    float wet = .4 + 1.1 * fbm(vec3(p.xy * 2.3, 1.));
    v += sodium * .11 * glow * wet * wake_ * (.6 + .8 * above) + cars_ * high * min(1., wake_ * 1.5);
  } else v = sky(see, t);
  if (far < 200.) { // it goes dark with distance, not pale
    float from_ = max(cam.z - TOP, 0.) / max(-see.z, .15);
    v = mix(night * .10 + sodium * .012 * wake_, v, exp(-max(far - from_, 0.) * .030) * exp(-from_ * .004));
  }
  if (cam.z < 8.) { // the nearest roads each way
    float low = 1. - smoothstep(3., 8., cam.z), at_x = floor((cam.x + 14.) / 32.) * 32., at_y = floor((cam.y + 3.) / 32.) * 32.;
    vec3 on = beside(o, d, far, at_x + 1., 1., 0., see.y);
    float road = abs(cam.x - at_x - 9.5) < 4. ? 9.5 : 17.5;
    on += beside(o, d, far, at_x + road, .5, road < 10. ? 5. : 6., see.y);
    float y = cam.y - at_y;
    on += y > 20.8 ? beside(o.yxz, d.yxz, far, at_y + 27., 1., 20., see.x) : beside(o.yxz, d.yxz, far, at_y + (y < 1. ? .5 : y < 11. ? 10.5 : 20.5), .5, y < 1. ? 11. : y < 11. ? 12. : 13., see.x);
    v += on * low * min(1., wake_ * 1.5);
  }
  float flank = .45 + .55 * abs(h.n.y);
  v *= flank * smoothstep(-.002, .010, e);
  return punch(v, 1.12, 1.15) + night * line(e, .010) * (.08 + .45 * kick) * flank;
}
