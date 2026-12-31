uniform float alt, pitch, gone, head_, high_, cloud;
uniform vec3 sun, air, land;
const float R = 420., DECK = 5.; // km: a small world, and where its clouds are
const vec3 SUN = vec3(-.52, .83, .20);

// Fields: a quilt of strips, each lot turned its own way. `px` is how much of the ground one spot covers.
float quilt(vec2 p, float px) {
  vec2 w = p + .22 * vec2(noise(vec3(p * 1.3, 2.)), noise(vec3(p * 1.3, 8.)));
  vec2 i = floor(w), f = fract(w);
  float a = hash(i) > .5 ? f.x : f.y, n = 1. + floor(hash(i + 4.) * 4.), k = floor(a * n);
  float tone_ = .25 + .75 * hash(vec3(i, k)), edge_ = min(min(f.x, 1. - f.x), min(f.y, 1. - f.y));
  float rows_ = .5 + .5 * sin((hash(i) > .5 ? f.y : f.x) * 70.);
  tone_ *= 1. - .35 * rows_ * smoothstep(.02, .004, px);
  return mix(tone_, .55, smoothstep(.25, 1.6, px)) * mix(smoothstep(0., .035 + px, edge_), .85, smoothstep(.1, .6, px));
}
vec3 ground(vec2 p, float px) {
  float big = fbm(vec3(p * .045, 3.)), hill = fbm(vec3(p * .30, 7.));
  float river = abs(fbm(vec3(p * .085 + 3., 1.)) - .47), wet = smoothstep(.012 + px * .012, .004, river);
  float sea = smoothstep(.60, .635, big), q = quilt(p * 2.6, px * 2.6);
  vec3 c = land * mix(.35, 1.5, q) * (.45 + 1.1 * hill);
  c = mix(c, vec3(land.g * .35, land.g * .62, land.b * 1.1), smoothstep(.50, .62, hill) * .8); // woods
  c = mix(c, air * .10, sea);
  return c + sun * wet * .75 + sun * sea * .10 * pow(noise(vec3(p * 2.2, time * .3)), 3.);
}
float deck(vec2 p, float t) {
  vec2 w = vec2(fbm(vec3(p * .07, t * .02)), fbm(vec3(p * .07 + 5., t * .02)));
  return fbm(vec3(p * .16 + 2.2 * w, t * .03));
}

vec3 picture(Hit h, float t) {
  vec2 q = (screen(h.at) - vec2(0., 2.2352)) / 2.5;
  vec3 d = normalize(vec3(q.x, 1.5, q.y));
  float a = pitch; d.yz = vec2(d.y * cos(a) - d.z * sin(a), d.y * sin(a) + d.z * cos(a));
  d.xy = spin(head_) * d.xy;
  vec3 o = vec3(0, 0, R + alt), v;
  float b = dot(o, d), c0 = dot(o, o) - R * R, disc = b * b - c0;
  float low_ = sqrt(max(dot(o, o) - b * b, 0.)) - R; // how high over the ground this ray passes
  vec3 L = normalize(SUN);
  float toward = max(dot(d, L), 0.);
  if (disc > 0. && b < 0.) {
    float far = -b - sqrt(disc);
    vec3 p = o + d * far, n = p / R;
    vec2 g = p.xy + vec2(31., gone * 3.2 + 12.);
    float px = far * .0011 / max(-dot(d, n), .06);
    v = ground(g, px) * (.55 + .8 * max(dot(n, L), 0.) + .25);
    // cloud, thrown on the ground as shadow and seen from above
    if (alt > DECK * .55) {
      float s = R + min(DECK, alt * .8), dc = b * b - dot(o, o) + s * s, fc = -b - sqrt(max(dc, 0.));
      vec2 gc = (o + d * fc).xy + vec2(31., gone * 3.2 + 12.);
      float f = deck(gc, t), th = .62 - .26 * cloud, body = smoothstep(th, th + .16, f);
      float lit = clamp((deck(gc + L.xy * 2.2, t) - f) * -3.2 + .55, 0., 1.);
      v = mix(v * (1. - .5 * smoothstep(th - .1, th + .1, deck(g + L.xy * 3., t))), mix(air * .20, sun * .62 + .18, lit), body * smoothstep(DECK * .55, DECK * 1.2, alt));
    }
    float haze = 1. - exp(-far * .010 / (1. + alt * .05));
    v = mix(v, mix(air * .30, sun * .62, pow(toward, 3.)), haze * .85);
    v = mix(v, air * .55 + sun * .5 * pow(toward, 4.), pow(1. - max(-dot(d, n), 0.), 9.) * .8); // the air at the edge
  } else { // sky
    float thin = 1.2 + 4.5 * smoothstep(4., 60., alt), band = exp(-max(low_, 0.) / (2.2 + thin)), day = exp(-alt * .055);
    v = air * band * (.75 + .5 * day) + air * .30 * day * exp(-max(d.z, 0.) * 2.);
    v += sun * band * band * (.25 + 1.6 * pow(toward, 6.)) + sun * 1.5 * pow(toward, 260.) + sun * .35 * pow(toward, 14.) * (.3 + .7 * day);
    vec2 s = d.xz / max(d.y, .2) * 22., i = floor(s), f = fract(s) - .5 - (hash2(i) - .5) * .7;
    v += vec3(.8, .9, 1.15) * step(.86, hash(i + 3.)) * exp(-dot(f, f) * 120.) * (1. - day) * (1. - band) * (.5 + .5 * sin(t * 2. + 40. * hash(i)));
  }
  float in_ = exp(-pow((alt - DECK) / (DECK * .30), 2.)) * smoothstep(.1, .5, cloud); // passing through the cloud
  vec2 wq = q * 1.1 - vec2(0., gone * 5.);
  float wisps = fbm(vec3(wq + 1.6 * vec2(fbm(vec3(wq, t * .1)), fbm(vec3(wq + 7., t * .1))), t * .12)), thick = smoothstep(.34, .66, wisps);
  v = mix(v, mix(air * .13, sun * .55 + .10, thick * thick), in_ * smoothstep(.22, .42, wisps + .25 * in_));
  float face = .42 + .58 * abs(h.n.y) + .20 * max(h.n.z, 0.);
  v *= face * (.72 + .45 * stone(h)) * smoothstep(-.002, .010, max(h.edge, 0.));
  v += mix(air, sun, .5) * line(max(h.edge, 0.), .008) * .16 * kick;
  return punch(v, 1.22, 1.25);
}
