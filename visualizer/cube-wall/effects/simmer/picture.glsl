uniform float heat, from_floor, drifting;
uniform vec3 ember, white;

vec3 picture(Hit h, float t) {
  float own = row(int(h.id - .5)).x, e = max(h.edge, 0.), away = length(h.at.xz - RESTS[int(booth)].xz);
  float w = heat * mix(exp(-away * away * .17), exp(-h.at.z * h.at.z * .15), from_floor); // smooth over the wall
  w = mix(w, own, .45);
  // Embers under a crust: slow heat below, dark plates over it.
  vec3 p = h.at * vec3(1.5, 1.1, 1.5);
  float bend = fbm(p * 1.2 + vec3(0, t * .05, -t * .10)), slow = fbm(p * 1.7 + 1.6 * bend + vec3(0, 0, -t * .16));
  float crust = 1. - abs(2. * fbm(p * 2.3 + 1.1 * bend + vec3(0, t * .03, 0)) - 1.); // thin where the plates meet
  float vein = pow(crust, 9.), hot = clamp(w * (.30 + 1.1 * slow) + w * vein * .9 - .24, 0., 1.4);
  vec3 c = ember * hot * hot * 1.35 + white * pow(max(hot - .68, 0.), 2.) * 1.4;
  c += ember * vein * w * (.35 + .8 * slow);
  // The gaps between the cubes look right into it.
  float side_ = 1. - abs(h.n.y);
  c += (ember * 1.3 + white * .25 * slow) * side_ * w * (.5 + slow) + ember * line(e, .016) * w * (.30 + .5 * slow);
  // Embers that drift up and die.
  if (drifting > 0.) {
    vec2 q = screen(h.now);
    for (int k = 0; k < 2; k++) {
      vec2 g = q * (3.2 + 1.7 * float(k)) + vec2(.35 * sin(q.y * 2.1 + t * .8 + float(k) * 2.), -t * (.75 + .4 * float(k)));
      vec2 i = floor(g), f = fract(g) - .5 - (hash2(i) - .5) * .7;
      float life = .5 + .5 * sin(t * (2. + 4. * hash(i + 3.)) + 30. * hash(i));
      c += white * step(1. - drifting * .30, hash(i + 5.7)) * life * exp(-dot(f, f) * 520.) * clamp(heat, 0., 1.) * smoothstep(1.1, .1, q.y / setHeight) * 1.6;
    }
  }
  return c + vec3(.9, .97, 1.08) * stone(h) * .035 * max(h.n.z + .3, 0.);
}
