uniform vec3 one, two, three;

// The picture the stones make when all of them are in place: broad folds of colour, like marbled paper.
vec3 whole(vec2 p, float t) {
  vec2 w = vec2(fbm(vec3(p * .55, t * .05)), fbm(vec3(p * .55 + 6.1, t * .045)));
  float a = p.x * .55 + p.y * .85 + 3.4 * w.x + 1.2 * w.y, f = fract(a), k = mod(floor(a), 3.);
  vec3 now_ = k < .5 ? one : k < 1.5 ? two : three * .75, next = k < .5 ? two : k < 1.5 ? three * .75 : one;
  float vein = line(f - .5, .03) + line(f - .62, .018) * .6;
  vec3 c = now_ * (.10 + .62 * pow(1. - f, 2.2)) + next * .22 * smoothstep(.75, 1., f);
  return c * (.55 + .7 * w.y) + three * vein * .55;
}
vec3 picture(Hit h, float t) {
  vec4 d = row(int(h.id - .5));
  float s = stone(h), e = max(h.edge, 0.);
  float face = .30 + .70 * abs(h.n.y) + .15 * max(h.n.z, 0.);
  vec3 c = whole(screen(h.at), t) * face * (.5 + .75 * s); // each stone carries its own piece with it
  float right = max(d.x, h.big ? 1. : 0.);
  c *= mix(.34, 1., right) * (.85 + .3 * kick);
  c += mix(two, three, d.y) * line(e, .010) * (.05 + 1.1 * d.y + .10 * (1. - right));
  return punch(c * smoothstep(-.003, .008, e + .004), 1.2, 1.18);
}
