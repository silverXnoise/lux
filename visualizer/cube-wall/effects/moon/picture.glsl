#define BEYOND
uniform vec3 at, light, sky;
uniform float cover, drift, other, blocky;

float murk(vec2 p, float t) {
  vec2 w = vec2(fbm(vec3(p * .55, t * .11)), fbm(vec3(p * .55 + 4.7, t * .10)));
  return fbm(vec3(p * vec2(.55, 1.0) + 2.1 * w - vec2(t * .22, 0), t * .06));
}
vec3 night(vec2 p, float t, float solid_) {
  float s = t * drift + other, f = murk(p, s), d = length(p - at.xy);
  float veil = smoothstep(.62 - .42 * cover, .80 - .30 * cover, f + .10 * cover);   // cloud in front of it
  float disc = smoothstep(at.z * 1.12, at.z * .80, d);                               // no edge to speak of
  vec3 c = light * disc * (.70 + .35 * f) * mix(1., .05, veil);
  float near = exp(-max(d - at.z, 0.) * 1.15), body = smoothstep(.34, .72, f);
  c += mix(sky, light * .42, near * .7) * body * near * (.55 + .5 * veil) * (1. - .5 * disc); // cloud that catches it
  c += light * .10 * exp(-max(d - at.z, 0.) * 5.) * (1. - disc) * (1. - .6 * veil);
  c += sky * body * .20 * (.6 + .5 * breath);
  return c * solid_;
}
vec2 blocks(vec2 p) { return vec2(floor(p.x / cell + .5) * cell, (floor(p.y / cell) + .5) * cell); }
vec3 beyond(vec2 p, float t) { vec2 b = blocks(p); return night(mix(p, b, blocky), t, .55) * (.65 + .6 * hash(b)); }

vec3 picture(Hit h, float t) {
  vec2 whole = RESTS[int(h.id - .5)].xz, p = mix(h.at.xz, h.big ? blocks(h.at.xz) : whole, blocky);
  float face = .30 + .70 * max(-h.n.y, 0.) + .25 * max(h.n.z, 0.);
  vec3 c = night(p, t, 1.) * face * (.45 + .85 * stone(h)) * (.8 + .4 * hash(h.id * 3.7));
  float d = length(h.at.xz - at.xy);
  c += light * line(max(h.edge, 0.), .008) * .10 * exp(-max(d - at.z, 0.) * 1.3) * (.6 + .8 * kick);
  return pow(c * 1.15, vec3(1.18));
}
