uniform vec3 cloud, light;

vec3 picture(Hit h, float t) {
  vec2 q = screen(h.now);
  float e = max(h.edge, 0.), up = clamp(q.y / setHeight, 0., 1.);
  // Clouds, drawn on the cubes where they are now, so each cube shows a piece of the sky.
  vec2 p = q * vec2(.42, .95) + vec2(t * .10, 0);
  vec2 w = vec2(fbm(vec3(p, t * .06)), fbm(vec3(p + 5.2, t * .05)));
  float f = fbm(vec3(p * 1.5 + 1.8 * w, t * .07)), body = smoothstep(.36, .66, f);
  vec3 c = mix(light * .75, cloud * .22, smoothstep(.0, .75, up)) * (.18 + 1.0 * body * (1. - .55 * up));
  c += light * pow(body, 3.) * exp(-up * 2.6) * .8;
  // The sun is under the clouds: the undersides catch it.
  float under = max(-h.n.z, 0.), face = .45 + .55 * max(-h.n.y, 0.);
  c = c * face + light * under * .9;
  c += mix(light, cloud * 1.2 + .25, up) * line(e, .017) * (.55 + 1.1 * kick + .4 * snare);
  return punch(c, 1.60, 1.75);
}
