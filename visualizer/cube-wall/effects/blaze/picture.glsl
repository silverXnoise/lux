vec3 picture(Hit h, float t) {
  float away = length(h.at.xz - texelFetch(boxes, ivec2(int(booth), 0), 0).xz);
  float wave = exp(-pow((away - (1. - kick) * 5.) * 1.6, 2.)) * smoothstep(0., .25, kick);
  vec3 c = flames(h, t * 1.25) * (.20 + .95 * kick + .15 * loud);
  c += vec3(2.2, 1.2, .5) * wave * .9;
  c += vec3(1.7, 1.35, 1.) * line(max(h.edge, 0.), .013) * (.5 + 2.2 * kick + 2.2 * snare);
  return punch(c * mix(.55, .7, smoothstep(0., 1., done)), 1.5, 1.6);
}
