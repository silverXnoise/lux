#define BEYOND
uniform vec3 at, light, far;
uniform float gone, reach;

vec3 rim(vec2 p, float t) {
  vec2 q = (p - at.xy) / at.z;
  float d = length(q), a = atan(q.y, q.x);
  vec2 cover_ = vec2(1., .28) * (1. - gone) * 2.05;                    // what slides in front of it
  float shade = smoothstep(1.06, .94, length(q - cover_)), disc = smoothstep(1.04, .92, d);
  vec3 c = light * disc * (1. - shade) * .8;
  // Streamers, only once it is nearly covered.
  float all_ = smoothstep(.80, 1., gone), out_ = max(d - 1., 0.);
  vec2 ring_ = vec2(cos(a), sin(a));
  float s = fbm(vec3(ring_ * 2.3, t * .05 - out_ * .35)), fine = fbm(vec3(ring_ * 7., t * .09 - out_ * .5));
  float ray = pow(smoothstep(.28, .72, .62 * s + .38 * fine), 1.7), long_ = reach * (.45 + 1.1 * s) * (.8 + .7 * kick);
  c += all_ * step(1., d) * (light * exp(-out_ * 9.) * 1.1 + mix(light, far, smoothstep(0., 1.1, out_)) * ray * exp(-out_ / long_ * 1.5) * (.75 + .6 * kick));
  c += all_ * light * line(d - 1., .016) * (1.3 + .8 * kick);
  c += light * exp(-dot(q - vec2(-.94, -.26), q - vec2(-.94, -.26)) * 60.) * smoothstep(.86, .97, gone) * smoothstep(1.02, .97, gone) * 3.; // the last bead of light
  c += far * .10 * exp(-out_ * .8) * (1. - disc) * (.4 + fine);
  return c;
}
vec3 beyond(vec2 p, float t) { return rim(p, t) * .6; }

vec3 picture(Hit h, float t) {
  vec2 p = mix(screen(h.now), h.big ? h.at.xz : RESTS[int(h.id - .5)].xz, .45); // each stone keeps a piece of it
  vec3 c = rim(p, t) * (.40 + .60 * max(-h.n.y, 0.) + .3 * abs(h.n.x)) * (.70 + .45 * stone(h));
  float d = length(h.now.xz - at.xy);
  c += light * line(max(h.edge, 0.), .009) * (.015 + .25 * smoothstep(.8, 1., gone) * exp(-abs(d - at.z) * 1.6) * (.4 + kick));
  return pow(c, vec3(1.2));
}
