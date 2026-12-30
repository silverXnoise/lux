uniform vec3 stripe, pale, corner, star;
uniform float whole;

vec3 picture(Hit h, float t) {
  float a = side > .5 ? whole : row(int(h.id - .5)).x, e = max(h.edge, 0.), s = stone(h);
  vec2 q = h.at.xz - vec2(0., 2.24);
  q = vec2(q.x * cos(a) - q.y * sin(a), q.x * sin(a) + q.y * cos(a)); // where this spot is on the flag
  float n = (q.y + 2.2352) / .3439, f = fract(n), id = floor(n);
  float red = step(.5, abs(mod(id, 2.)));
  float seam_ = smoothstep(0., .10, min(f, 1. - f)); // dark thread between the stripes
  float cloth = .55 + .45 * sin(1.25 * q.x + .35 * q.y - 1.5 * t + 1.2);
  // It is worn. Threads run along it, stones have lost their part of it, and the light comes and goes over the rest.
  float thread_ = .45 + .55 * noise(vec3(q.x * 1.1, q.y * 46., 3.)), worn = smoothstep(.34, .62, fbm(vec3(q * .75, t * .05)));
  float lost = hash(h.id * 9.1 + 2.), part_ = lost < .16 ? .05 : .55 + .45 * lost;
  vec3 c = mix(pale, stripe, red) * seam_ * (.12 + 1.0 * cloth) * s * thread_ * (.30 + .85 * worn) * part_;
  c *= smoothstep(4.9, 3.4, abs(q.x)) * .75 + .25; // it runs on past its own ends, fainter
  if (q.x < -.72 && q.y > -.36 && q.x > -4.4 && q.y < 2.7) {
    vec2 g = vec2((q.x + 3.86) / .52, (q.y + .30) / .47), k = floor(g), m = fract(g) - .5;
    float r = hash(k.x * 7.3 + k.y * 3.1), on = .35 + .65 * pow(.5 + .5 * sin(t * (.6 + r) + 40. * r), 2.) + .8 * kick * step(.6, hash(r * 9. + kicks));
    float d = max(abs(m.x) * .52, abs(m.y) * .47); // square stars
    c = corner * s * (.4 + .8 * cloth) * part_ * (.5 + .6 * worn) + star * on * (smoothstep(.045, .030, d) + .10 * exp(-d * 14.));
  }
  c *= .30 + .70 * abs(h.n.y);
  return c + mix(pale, corner * 3., .6) * line(e, .008) * (.10 + .30 * kick);
}
