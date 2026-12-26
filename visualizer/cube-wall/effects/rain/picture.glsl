uniform float heavy;
uniform vec3 wet, behind;

// One layer of drops: how much water is here, and how much of it is the drop itself.
vec2 drops(vec2 p, float t, float wide, float seed) {
  float i = floor(p.x / wide), r = hash(i + seed), s = hash(i * 1.7 + seed + 4.);
  if (r > heavy) return vec2(0);
  float tall = 3. + 3. * s, way = t * (.35 + .8 * s) + .22 * sin(t * (1. + 2. * s) + r * 40.) + s * 19.; // it sticks, then slips
  float z = p.y / tall + way / tall, turn = floor(z), at = fract(z) * tall; // metres above the drop
  float x = (fract(p.x / wide) - .5) * wide - (hash(turn + i * 3.) - .5) * wide * .5 - .012 * sin(p.y * 9. + r * 30.);
  float drop = exp(-(x * x) / .00045 - pow(at - .05, 2.) / .0016);
  float tail = exp(-(x * x) / .00016) * smoothstep(.0, .08, at) * exp(-at * 1.3);
  return vec2(tail * .55 + drop, drop);
}

vec3 picture(Hit h, float t) {
  vec2 p = vec2(h.at.x + h.at.y * .4, h.at.z);
  vec2 w = drops(p, t, .115, 1.) + drops(p + 3.3, t * 1.25, .19, 30.) + .7 * drops(p * 1.6 + 8.1, t * 1.1, .15, 60.);
  // Blurred lights behind the glass. Each note swells one of them.
  vec3 far = vec3(0);
  for (int k = 0; k < 6; k++) {
    float a = notes - float(k), age = note + float(k) * bar * .42;
    vec2 at = vec2(hash(a * 3.1) * 7. - 3.5, .6 + 3. * hash(a * 7.7)) + vec2(age * .10 * (hash(a) - .5), 0);
    float size = .35 + .35 * hash(a + 2.) + .12 * age, d = length(h.at.xz - at);
    float level = exp(-age * .75) * smoothstep(0., .12, age);
    far += mix(behind, wet * .8, step(.62, hash(a * 5.3))) * (smoothstep(size, size * .72, d) * .55 + .25 * exp(-d * d * 1.2)) * level;
  }
  float mist = fbm(vec3(h.at.xz * .7, t * .08));
  vec3 c = wet * .10 * mist * mist * (.5 + breath) + far * (.30 + .5 * mist);
  c += (wet * .55 + far * 3.2) * w.x + (wet * .6 + far * 4. + .25) * w.y;
  c += (wet * .10 + far * .6) * line(max(h.edge, 0.), .010);
  return punch(c, 1.35, 1.35);
}
