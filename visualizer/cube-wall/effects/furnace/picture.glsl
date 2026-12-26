uniform vec3 ember, white;

vec3 picture(Hit h, float t) {
  vec4 own = row(int(h.id - .5));
  float e = max(h.edge, 0.), s = stone(h);
  vec3 half_ = texelFetch(boxes, ivec2(int(h.id - .5), 2), 0).xyz;
  vec3 c = ember * s * own.y * (.11 + .50 * (1. - abs(h.n.y))) * (.75 + .5 * kick); // the light of the fires next to it
  c += ember * line(e, .010) * own.y * .5;
  if (own.x > .01 && h.n.y < -.5) { // look in through the front
    vec2 q = (h.at.xz - RESTS[int(h.id - .5)].xz) / half_.x;
    vec3 see = normalize(h.now - eye);
    float seed = h.id * 3.7, frame = smoothstep(.98, .90, max(abs(q.x), abs(q.y)));
    vec3 fire_ = vec3(0);
    for (int k = 0; k < 6; k++) { // six sheets of flame, one behind the other
      float deep = .2 + .32 * float(k);
      vec2 p = q + see.xz / see.y * deep;
      float in_ = smoothstep(1., .85, abs(p.x)), n = fbm(vec3(p.x * 1.6 + seed, p.y * 1.0 - t * (.55 + .1 * float(k)), t * .35 + deep * 2.));
      float tongue = smoothstep(.42, .85, n + .30 - .36 * (p.y + 1.) * .5 - .25 * p.x * p.x);
      fire_ += (ember * tongue * .55 + white * tongue * tongue * .30) * in_ * exp(-deep * .5);
    }
    fire_ += ember * .35 * exp(-(q.y + 1.) * 1.8); // the bed of coals
    c = mix(c, fire_ * (.7 + .6 * kick) * frame + ember * .5 * (1. - frame), own.x);
  }
  return c + vec3(.9, .97, 1.08) * s * .03 * max(h.n.z + .3, 0.);
}
