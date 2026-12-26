uniform float share, tear;
uniform vec3 cold, warm;

float shape(vec2 q, float t) {
  float f = fbm(vec3(q * .8 + vec2(t * .06, 0), t * .12));
  return smoothstep(.5, .72, f) * (.4 + .9 * breath) + .10 * smoothstep(.2, .6, f);
}

vec3 picture(Hit h, float t) {
  vec2 q = h.at.xz;
  float hold = exp(-note * 5.), b = floor(q.y / cell * 2.);
  float slip = (hash(b + notes * 7.3) - .5) * step(.62, hash(b * 1.9 + notes * 3.1)) * tear * hold * 2.;
  slip += (hash(b * 3.7 + floor(t * 2.3)) - .5) * .12 * step(.86, hash(b + floor(t * 2.3) * 5.1)); // it never quite holds still
  q.x += slip;
  float split = .02 + .16 * hold;
  vec3 c = cold * shape(q - vec2(split, 0), t) + warm * shape(q + vec2(split, 0), t) * .8;
  c *= .72 + .28 * sin(q.y * 190.);
  float roll = fract(q.y / setHeight * .8 - t * .11);
  c *= .75 + .9 * exp(-pow((roll - .5) * 14., 2.));
  float turn = floor(t * 7.), pick_ = step(1. - share, hash(h.id * 3.1 + floor(t * 1.7) * 11.3)) * step(.35, hash(h.id + turn * 2.7));
  float snow = hash(floor(h.at * vec3(40., 40., 60.)) + turn * 1.3 + floor(t * 24.));
  c += mix(cold, vec3(.7, .85, 1.), .5) * pick_ * (h.big ? .15 : .35 * step(.55, snow) + .35 * line(max(h.edge, 0.), .012));
  c += abs(slip) * step(.05, abs(slip)) * mix(cold, warm, hash(b)) * line(fract(q.y / cell * 2.) - .5, .10) * 5.;
  return punch(c, 1.2, 1.5) * .62;
}
