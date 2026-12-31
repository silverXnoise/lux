uniform vec3 one, two, three;

vec3 scrap(vec2 p, float kind, float n, vec3 tone, vec3 other, float t) { // p is -1 to 1 across the face
  if (kind < 1.) { // windows
    vec2 g = p * vec2(2.5, 3.5) + .5, i = floor(g), f = abs(fract(g) - .5);
    float on = step(.45, hash(i + n)) * (.35 + .65 * hash(i + n + 5.));
    return tone * on * smoothstep(.40, .32, f.x) * smoothstep(.34, .26, f.y) * 1.25 + other * .05;
  }
  if (kind < 2.) { // hatching
    float a = n * 2.4, d = abs(fract((p.x * cos(a) + p.y * sin(a)) * 3.2 + t * .12) - .5);
    return tone * smoothstep(.20, .13, d) * .8 + other * .06;
  }
  if (kind < 3.) { // bands, like the grain of something pressed
    float f = fbm(vec3(p * .9 + n * 3.1, t * .05)), d = abs(fract(f * 9. - t * .10) - .5);
    return tone * smoothstep(.10, .24, d) * smoothstep(.5, .3, d) * 1.0 + other * .08 * f;
  }
  if (kind < 4.) { // a bit of sky
    vec3 c = other * .10 * fbm(vec3(p * 1.4 + n, t * .05));
    for (int k = 0; k < 5; k++) {
      vec2 at = hash2(vec2(n, float(k))) * 1.6 - .8;
      float d = length(p - at);
      c += tone * (1.6 * exp(-d * d * 260.) + .16 * exp(-d * 7.)) * (.6 + .4 * sin(t * 2. + 9. * hash(n + float(k))));
    }
    return c;
  }
  if (kind < 5.) { // an ember
    float f = fbm(vec3(p * 1.3 + n * 2., t * .16));
    return tone * (pow(1. - abs(2. * f - 1.), 11.) * 1.25 + .10 * f);
  }
  if (kind < 6.) { // rain
    float lane = floor(p.x * 6. + n), r = hash(lane), y = fract(p.y * .4 + t * (.5 + r) + r * 7.);
    return tone * pow(y, 5.) * smoothstep(.5, .2, abs(fract(p.x * 6. + n) - .5)) * step(.3, r) * 1.2 + other * .05;
  }
  if (kind < 7.) { // print: dots that grow across the face
    vec2 g = p * 4.; float r = .12 + .30 * smoothstep(-1.1, 1.1, p.x * cos(n) + p.y * sin(n));
    return tone * smoothstep(r, r - .07, length(fract(g) - .5)) * .8 + other * .04;
  }
  return tone * (.30 + .55 * fbm(vec3(p * 2.6, n))); // bare plaster
}

vec3 picture(Hit h, float t) {
  int i = int(h.id - .5);
  vec4 d = row(i);
  vec3 half_ = texelFetch(boxes, ivec2(i, 2), 0).xyz, l = (h.at - RESTS[i]) / half_;
  vec3 far = abs(l);
  vec2 p = far.y > max(far.x, far.z) ? l.xz : far.x > far.z ? l.yz : l.xy;
  float s = stone(h), e = max(h.edge, 0.), n = hash(h.id * 3.71 + d.y * 1.37) * 50.;
  float side_ = .38 + .62 * abs(h.n.y);
  vec3 key = normalize(vec3(-.5, -.7, .5));
  vec3 bare = three * s * (.035 + .13 * max(dot(h.n, key), 0.)) + three * line(e, .009) * (.03 + .16 * kick);
  if (h.big) { // it is made of four by four smaller ones
    vec2 g = (l.xz * .5 + .5) * 4., c = min(floor(g), 3.);
    float turn_ = floor(hits * .5 + hash(c + 2.) * 2.), m = hash(vec3(c, turn_)) * 50.;
    if (hash(vec3(c, turn_ + 9.)) > .62) return bare;
    vec2 q = fract(g) * 2. - 1.;
    vec3 a = m < 17. ? one : m < 33. ? two : three, b = m < 17. ? two : one;
    float gap = 1. - max(abs(q.x), abs(q.y));
    return bare + scrap(q, floor(hash(m) * 8.), m, a, b, t) * (.6 + .6 * s) * smoothstep(0., .08, gap) * (.7 + .5 * kick);
  }
  if (d.x < .5) return bare;
  vec3 a = n < 19. ? one : n < 34. ? two : three, b = n < 19. ? two : one;
  vec3 c = scrap(p, floor(hash(n) * 8.), n, a, b, t) * (.55 + .65 * s) * side_ * smoothstep(-.002, .012, e);
  c += a * line(e, .010) * (.16 + .75 * d.z + .2 * kick);
  return punch(c * (.85 + .3 * kick), 1.15, 1.12) + bare * .4;
}
