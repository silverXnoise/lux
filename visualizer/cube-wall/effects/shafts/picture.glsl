#define BEYOND
uniform vec3 sun, light, shade;
uniform float open, speed, other;

// How much sky is open on the way from here to the light.
float gap(vec3 p, float t) {
  vec3 u = normalize(cross(sun, vec3(0, 1, 0))), v = cross(sun, u);
  vec2 q = vec2(dot(p, u), dot(p, v) * .35);
  float s = t * speed + other;
  float f = fbm(vec3(q * 1.15 + vec2(s * .13, 0), s * .07)) + .35 * (noise(vec3(q.x * 4.2 + s * .2, 1., s * .1)) - .5);
  return smoothstep(.70 - .32 * open, .78 - .26 * open, f);
}
vec3 beyond(vec2 p, float t) { return light * gap(vec3(p.x, .6, p.y), t) * .022 * smoothstep(0., 4., p.y) * (.4 + 1.2 * fbm(vec3(p * 1.3, t * .1))); }

vec3 picture(Hit h, float t) {
  float lit = max(dot(h.n, sun), 0.), g = gap(h.now, t), rough = stone(h);
  if (lit > 0. && g > .01) lit *= shadow(h.now, h.n, sun);
  vec3 c = light * rough * lit * g * (1.25 + .3 * kick);
  c += shade * rough * (.22 + .25 * breath) * (.5 + .5 * max(h.n.z, 0.) + .3 * max(-h.n.y, 0.));
  c += light * gap(vec3(screen(h.now).x, -1.5, screen(h.now).y), t) * .035; // the shaft itself, in the air
  c += light * line(max(h.edge, 0.), .008) * (.01 + .5 * lit * g);
  return pow(c, vec3(1.25));
}
