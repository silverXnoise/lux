uniform float full_, round_, panels;
uniform vec3 fire, one, two, shade;

vec3 picture(Hit h, float t) {
  vec2 p = (h.at.xz - vec2(0., setHeight * .56)) / vec2(4.1, 2.75);
  float s = stone(h), e = max(h.edge, 0.);
  // Long panels, as they look on something round: narrow at the sides, and closing at the top.
  float wide = sqrt(max(1. - .82 * p.y * p.y, .06)), u = clamp(p.x / wide, -.995, .995);
  u = mix(u, asin(u) / 1.5708, clamp(full_, 0., 1.));
  float limp = 1. - clamp(full_, 0., 1.);
  u += limp * .10 * sin(p.y * 5. + t * 1.3 + 3. * p.x);
  float a = u * panels * .5 + round_, k = floor(a), f = abs(fract(a) - .5);
  vec3 cloth = mod(k, 2.) < .5 ? one : two;
  float seam_ = .5 - f;
  float fold = .75 + .5 * limp * sin(a * 9. + p.y * 4. + t) + .25 * fbm(vec3(h.at.xz * 1.3, t * .1));
  // The flame is under the open mouth, inside. It shines through.
  vec2 m = h.at.xz - vec2(0., -.15);
  float up = exp(-length(m * vec2(.42, .34)) * mix(1.7, 1.15, kick));
  float burn = .30 + 1.25 * kick + .16 * sin(t * 9.) * noise(vec3(t * 5., 1., 1.)) ;
  vec3 c = cloth * fire * s * fold * up * burn * 1.05;
  c += cloth * s * .055 * (.6 + .4 * breath);
  vec3 key = normalize(vec3(-.65, -.45, .62));
  c += (shade * 1.1 + cloth * .055) * s * pow(max(dot(h.n, key), 0.), 1.5); // the sky on its shoulder
  c += fire * line(seam_, .035) * up * (.12 + .5 * kick);
  c *= .5 + .5 * abs(h.n.y) + .1;
  c += mix(shade * 4., fire * .5, up) * line(e, .009) * (.12 + .5 * snare);
  return punch(c, 1.12, 1.12);
}
