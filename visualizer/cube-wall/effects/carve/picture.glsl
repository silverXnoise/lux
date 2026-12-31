uniform vec3 glow, rock;

vec3 picture(Hit h, float t) {
  int i = int(h.id - .5);
  vec4 d = row(i);
  float s = stone(h), e = max(h.edge, 0.), done_ = d.w;
  vec2 q = h.at.xz - RESTS[int(booth)].xz;
  // Hard moonlight skims the rock from one side. Tool marks run across it.
  vec3 key = vec3(-3.6, -3.2, 5.4);
  float marks_ = .72 + .28 * sin(dot(h.at.xz, vec2(34., 21.)) + 5. * noise(h.at * 4. + h.id));
  vec3 c = rock * s * marks_ * (.05 + 1.35 * lamp(h, key, 4.4));
  // The light inside: it is behind the last course, and grows as it is reached.
  float in_ = smoothstep(0., 1., done_), away = length(q * vec2(1., .8));
  float side_ = 1. - abs(h.n.y);
  float deep_ = clamp(d.x / 3., 0., 1.);
  c += glow * s * in_ * (.16 + .95 * side_ + .30 * deep_) * exp(-away * mix(1.7, .85, in_)) * (deep_ > .01 || h.big ? 1. : .55) * (.8 + .35 * kick);
  if (h.big) c += glow * in_ * in_ * (.25 + .55 * exp(-length(q) * 1.6)) * (.6 + .5 * s) * (.8 + .3 * breath);
  // Fresh cuts are bright, and throw sparks of stone.
  c += glow * d.y * (.55 * s + 1.4 * line(e, .012));
  vec2 g = h.at.xz * 11. + vec2(0., hit(t, 0.) + note * 0.);
  vec2 f = g + vec2(0., t * 9.), k = floor(f), r = fract(f) - .5 - (hash2(k) - .5) * .7;
  c += glow * step(.94, hash(k + snares)) * exp(-dot(r, r) * 90.) * (.7 * kick + .7 * snare) * exp(-away * .6) * .8;
  c += mix(rock * 2.5, glow * .6, in_ * deep_) * line(e, .009) * (.08 + .28 * snare);
  return pow(c, vec3(1.18));
}
