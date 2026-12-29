uniform float heavy, speed, wet, slant;
uniform vec3 light, glint;

// Threads of rain in the air in front of the wall.
float threads(vec2 p, float t, float wide, float seed) {
  p.x += p.y * slant;
  float i = floor(p.x / wide), r = hash(i + seed), s = hash(i * 1.7 + seed + 4.);
  float tall = 2.2 + 2.6 * s, y = p.y / tall + t * (1.5 + 1.1 * s) / tall + r * 9., n = floor(y), at = fract(y) * tall;
  if (hash(n * 3.1 + i + seed) > heavy) return 0.;
  float x = (fract(p.x / wide) - .5 - .6 * (hash(n + i * 2.3) - .5)) * wide, long_ = .22 + .35 * s;
  return line(x, .0055) * smoothstep(0., .03, at) * smoothstep(long_, .05, at);
}

vec3 picture(Hit h, float t) {
  float s = t * speed;
  vec3 c0 = RESTS[int(h.id - .5)], p = h.at;
  float rough = stone(h), up = c0.z / setHeight;
  // Barely lit stone, so the wall is there before the rain finds it.
  float l = lamp(h, vec3(-3.4, -3.0, 5.4), 3.0);
  vec3 c = light * rough * (l * .34 + .018 + .03 * max(h.n.z, 0.)) * (1. + .35 * kick);
  // Drops go down the columns, and each stone they touch lights for a moment.
  float col = floor(c0.x / cell + 40.), hit_ = 0., head = 0.;
  for (int k = 0; k < 3; k++) {
    float r = hash(col * 1.3 + float(k) * 17.), way = s * (.17 + .10 * r) + r * 7., n = floor(way), f = fract(way);
    float on = step(hash(n * 2.7 + col + float(k) * 5.), heavy * .75);
    float z = setHeight * (1.15 - 1.35 * f), d = h.at.z - z; // metres above the drop
    hit_ += on * smoothstep(-.03, .02, d) * exp(-max(d, 0.) * 2.4) * (.5 + .5 * r);
    head += on * line(d, .035);
  }
  float face = .35 + .65 * smoothstep(.6, -.2, (p.z - c0.z) / cell); // it gathers at the foot of each stone
  c += light * rough * hit_ * .55 * face * (h.big ? .35 : 1.);
  c += glint * head * (.10 + .5 * line(max(h.edge, 0.), .03)) * (h.big ? .3 : 1.);
  // Water runs over the faces.
  vec2 q = abs(h.n.y) > .5 ? p.xz : p.yz;
  float ways = noise(vec3(q.x * 23. + 2. * noise(vec3(q * 3., h.id)), q.y * 1.5 + s * 1.3, h.id)), film_ = noise(vec3(q.x * 9., q.y * 2.2 + s * .8, 4.));
  float run = smoothstep(.62, .92, ways) * smoothstep(.35, .75, film_) * wet;
  c += glint * run * rough * (.10 + 1.0 * l + .7 * hit_) * step(h.n.z, .5);
  // It breaks on the ledges, in rings.
  if (h.n.z > .5) {
    vec2 g = p.xy * 7., i = floor(g), f = fract(g) - .5;
    float a = fract(s * 1.4 + hash(i + h.id)), d = length(f - (hash2(i) - .5) * .4);
    c += glint * line(d - a * .5, .06) * (1. - a) * heavy * .8;
  }
  float ledge = smoothstep(.05, .0, h.edge) * step(c0.z + cell * .35, p.z);
  c += glint * ledge * (.05 + .35 * hit_) * (.5 + .9 * noise(vec3(p.x * 40., s * 9., h.id))) * heavy;
  // And the rain itself.
  vec2 e = screen(h.now);
  c += glint * (.42 * threads(e, s, .16, 1.) + .28 * threads(e * 1.3 + 5., s * 1.2, .13, 30.)) * (.65 + .5 * snare);
  return pow(c, vec3(1.2));
}
