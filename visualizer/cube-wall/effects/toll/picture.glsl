uniform float last;
uniform vec3 light, low_light;

vec3 picture(Hit h, float t) {
  float ago = kick > 0. ? -log(max(kick, 1e-6)) / 4.5 : 9.;
  float ring_ = exp(-ago * 2.2 / last) * smoothstep(0., .07, ago), up = h.at.z / setHeight;
  // The hum: a broad glow that sinks, with fine beating in it.
  float sink_ = up - (1.05 - .42 * ago);
  float col = floor(h.at.x / cell + 40.), hears = .25 + .75 * pow(.5 + .5 * sin(col * 2.4 + hits * 1.7), 1.5); // some columns ring more than others
  float glow = (exp(-sink_ * sink_ * 9.) + .35 * smoothstep(.9, 0., up)) * (h.big ? .45 : hears);
  float beat_ = .72 + .28 * sin(h.at.z * 34. + 3. * sin(h.at.x * .8 + t * .4)) * cos(h.at.z * 31. - t * 1.6);
  float l = lamp(h, vec3(3.2 * sin(t * .35), -3.2, 6.0), 3.4);
  vec3 c = mix(low_light, light, smoothstep(.0, .9, ring_ * glow * 1.4)) * stone(h) * beat_ * ring_ * glow * .85;
  c += light * stone(h) * l * (.07 + .42 * ring_);
  c += low_light * stone(h) * smoothstep(.55, 0., up) * .16 * (.5 + .7 * breath);
  c += light * line(max(h.edge, 0.), .009) * (.02 + .35 * ring_ * glow + .25 * l);
  return pow(c, vec3(1.35));
}
