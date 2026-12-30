uniform vec3 head, tail, stone_;
uniform float roads, upright;

vec3 picture(Hit h, float t) {
  vec2 q = h.at.xz;
  float s = stone(h), e = max(h.edge, 0.), front = abs(h.n.y);
  vec3 c = stone_ * s * (.10 + .25 * kick * step(.8, hash(h.id + kicks))) * (.4 + .6 * front);
  float calm = 7. / max(7., roads + upright); // on a full wall each light throws less on the stone, or it all goes pale
  for (int i = 0; i < int(rows); i++) {
    vec4 l = row(i);
    float across = abs((l.x > .5 ? q.x : q.y) - l.y), behind = (l.w - (l.x > .5 ? q.y : q.x)) * l.z;
    if (across > .9 || behind < -.8 || behind > 1.9) continue;
    vec3 tone = l.z < 0. ? head : tail;
    float run = smoothstep(-.012, .012, behind) * exp(-max(behind, 0.) * 2.6);
    c += tone * run * (1.7 * line(across, .020) + .35 * line(across, .055));
    float pool = calm * exp(-across * 6.5) * smoothstep(-.34, -.02, behind) * exp(-max(behind, 0.) * 2.2); // what it throws on the stone beside it
    c += tone * s * pool * (.26 + .35 * (1. - front));
  }
  c += stone_ * 2.5 * line(e, .009) * (.05 + .4 * snare);
  return c * (h.big ? .85 : 1.);
}
