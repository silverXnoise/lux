uniform vec3 glow;

// The Breath fog, dimmer, with a glow for each note.
vec3 picture(Hit h, float t) {
  vec3 c = fog(h, t + 40., breath) * .62;
  for (int k = 0; k < 2; k++) {
    float n = notes - float(k), ago = k == 0 ? note : note + 1.2;
    if (n < .5) break;
    vec2 at = vec2((hash(n * 3.3) - .5) * 5.5, .7 + 2.6 * hash(n * 5.1));
    float d = length(h.at.xz - at);
    c += glow * exp(-d * d / (.18 + .5 * ago)) * exp(-ago * 1.3) * smoothstep(0., .08, ago) * 1.6;
  }
  return c * smoothstep(0., 1.2, t / bar);
}
