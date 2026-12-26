uniform vec2 at;
uniform float other, zap, hang, speed, shape, size, forks;
uniform vec3 flare, glow;

float cloud(vec2 p, float t) {
  vec2 w = vec2(fbm(vec3(p * .8, t * .10)), fbm(vec3(p * .8 + 4.1, t * .09)));
  return fbm(vec3(p * vec2(.75, 1.25) + 1.9 * w + vec2(-t * .22, 0), t * .07));
}
// How much light gets through. Something is in the way, but it has no edge and no form.
float through(vec2 p, float t) {
  vec2 w = vec2(fbm(vec3(p * .5, t * .08)), fbm(vec3(p * .5 + 7.3, t * .07))) - .5;
  p = (p + 2.4 * w - vec2(1.6 * sin(t * .13), 4.0)) / size;
  return 1. - exp(-dot(p * vec2(.34, .62), p * vec2(.34, .62)) * 1.3);
}
float bolt(vec2 q, vec2 from, float seed) {
  float z = from.y - q.y, x = from.x, a = 1.;
  for (int k = 0; k < 5; k++) { x += a * .55 * (noise(vec3(z * (1.6 + 2.6 * float(k)), seed, float(k))) - .5) * smoothstep(0., .5, z); a *= .62; }
  return z < 0. ? 9. : abs(q.x - x);
}

vec3 picture(Hit h, float t) {
  vec2 q = screen(h.now);
  float s = t * speed + other * 5., f = cloud(q, s), up = q.y / setHeight;
  float roof = smoothstep(.62 - hang * .8, 1.05 - hang * .75, up + (f - .5) * .9); // where the sky is
  float body = smoothstep(.10, .55, f) * roof, lumps = smoothstep(.36, .70, f);
  float face = .55 + .45 * max(-h.n.y, 0.) + .35 * max(-h.n.z, 0.);
  // The light goes off behind the clouds; something in front of it keeps part of it dark.
  float far = length((q - at) * vec2(.62, .85)), lightning = zap * exp(-far * far * .55);
  float back = through(q, t + other * 5.);
  float sheet = zap * .30 * roof;
  vec3 c = glow * body * lumps * (.55 + .5 * breath);
  c += flare * (lightning * (.22 + 1.1 * lumps) * (.25 + .75 * roof) + sheet * lumps) * mix(1., back, shape);
  c *= mix(1., .25 + .75 * back, shape * .8);
  c *= face;
  // What reaches the stone below, from above.
  float l = max(h.n.z, 0.) + .22 * max(-h.n.y, 0.);
  c += flare * stone(h) * l * zap * .55 * exp(-abs(q.x - at.x) * .35) * smoothstep(1.1, .1, up);
  if (forks > 0.) {
    float d = min(bolt(q, at, hits * 7.1), bolt(q, at + vec2(.2, -.7), hits * 3.3 + 20.) + .02);
    c += flare * forks * zap * (2.2 * line(d, .022) + .35 * line(d, .14));
  }
  c += flare * line(max(h.edge, 0.), .009) * (.012 + .30 * lightning);
  return c;
}
