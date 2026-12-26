uniform float heat;
uniform vec3 metal, spark;

vec3 picture(Hit h, float t) {
  float e = max(h.edge, 0.), tick = row(int(h.id - .5)).x;
  float f = fbm(h.at * vec3(.8, .5, .8) + vec3(0, 0, -t * .05)), d = length((h.at.xz - RESTS[int(booth)].xz) * vec2(.8, 1.));
  float hot = clamp(heat * 1.5 - d * .30 - (1. - f) * .55, 0., 1.);
  // The big cube, where the engine is, stays warm the longest.
  vec3 c = mix(metal * vec3(.35, .05, .1), mix(metal, vec3(2.1, 1.3, .5), smoothstep(.55, 1., hot)), smoothstep(.0, .6, hot)) * hot * (.35 + .5 * f);
  c += metal * line(e, .013) * (hot * .9 + .06 * heat);
  // The lights stutter as it dies.
  float jump = step(.45, hash(floor(t * 22.) + floor(h.at.z / cell) * .37)) * kick;
  c += spark * jump * step(.5, hash(h.id + kicks * 3.1)) * (.30 + 1.2 * line(e, .018));
  c += spark * tick * (.10 + 1.9 * line(e, .020) + .25 * line(e, .08));
  return punch(c, 1.3, 1.35);
}
