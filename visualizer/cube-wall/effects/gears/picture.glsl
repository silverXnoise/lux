uniform float moving;
uniform vec3 one, two;

vec3 picture(Hit h, float t) {
  float k = row(int(h.id - .5)).x, e = max(h.edge, 0.), odd = mod(k, 2.);
  vec3 own = odd > .5 ? one : two;
  vec3 c = own * (.16 + .30 * max(h.n.z, 0.) + .75 * moving * (odd > .5 ? 1. : .6)) * (.75 + .4 * noise(h.at * 7.));
  c += (own * .8 + .35) * line(e, .017) * (.6 + 1.2 * moving);
  if (h.big) {
    float r = length(h.at.xz - RESTS[int(booth)].xz);
    c = mix(two, one, moving) * (.12 + .9 * line(r - .5, .05) + .7 * line(r - .28, .03) + .5 * kick * exp(-r * r * 5.)) + vec3(1.5) * line(e, .02);
  }
  return punch(c, 1.55, 1.75);
}
