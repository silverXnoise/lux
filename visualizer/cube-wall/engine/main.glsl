// Runs the picture, then the settings that every clip has.
vec3 shift(vec3 c) { // turn the colours round the wheel by `hue` degrees
  if (hue == 0.) return c;
  float a = radians(hue);
  vec3 k = vec3(.57735);
  return c * cos(a) + cross(k, c) * sin(a) + k * dot(k, c) * (1. - cos(a));
}

// The DJ is shown: the gauze in front goes dark so it can be seen through, the
// wall steps back, and light round the big cube points at it. This goes by where the
// real cubes are, whatever the picture has them do.
vec3 show_dj(vec4 seen, vec3 v) {
  int i = int(booth), k = int(seen.a - .5);
  vec3 at = seen.xyz + RESTS[k], size = texelFetch(boxes, ivec2(i, 2), 0).xyz;
  vec2 q = at.xz - RESTS[i].xz;
  vec3 c = film(reveal_colour);
  float t = revealed, punch_ = exp(-t * 5.), on_ = min(1., reveal * 1.4);
  float d = max(abs(q.x) - size.x, abs(q.y) - size.z); // metres from the big cube's sides
  if (k == i) return mix(v, at.y < RESTS[i].y - size.y + .02 ? c * 1.6 * line(d, .022) : vec3(0), on_);
  d = max(d, 0.);
  float rim = 1.8 * exp(-d / .035) + .5 * exp(-d / .14);
  vec3 light = c * rim;
  float keep = .07;
  if (reveal_style < .5) { // frames
    float gap = .62, run = t * 3.4;
    float n = abs(fract((d - run) / gap + .5) - .5) * gap;
    light += c * line(n, .035) * step(d, run + .05) * exp(-d * .75) * (.75 + 1.2 * punch_);
  } else if (reveal_style < 1.5) { // rays
    float a = atan(q.y, q.x) / 6.2832 * 28.;
    float on = step(.42, hash(floor(a) + 3.)), ray = smoothstep(.5, .30, abs(fract(a) - .5)) * on;
    float far = length(q), tip = .8 + t * 9.;
    light += c * ray * smoothstep(tip, tip - .7, far) * exp(-far * .28) * (.38 + 1.5 * punch_);
  } else if (reveal_style < 2.5) { // nothing but the outline
    keep = 0.;
    light = c * (1.8 * exp(-d / .03));
  } else { // a glow
    keep = .30;
    light += c * exp(-d * 1.5) * (.55 + .5 * punch_);
  }
  return mix(v, v * keep + light, on_);
}

// What the years have done to a cube: chipped edges, cracks, and stone that has turned to dust.
// Black where the stone is gone, and a little brighter along a fresh break.
vec2 plates(vec2 p) { // distance to the nearest border between uneven plates, and the plate's number
  vec2 i = floor(p), f = fract(p), near = vec2(0), cell_ = vec2(0);
  float best = 9., edge = 9.;
  for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) {
    vec2 g = vec2(x, y), r = g + hash2(i + g) - f;
    if (dot(r, r) < best) { best = dot(r, r); near = r; cell_ = i + g; }
  }
  for (int x = -2; x <= 2; x++) for (int y = -2; y <= 2; y++) {
    vec2 g = vec2(x, y), r = g + hash2(i + g) - f;
    if (dot(r - near, r - near) > 1e-5) edge = min(edge, dot(.5 * (r + near), normalize(r - near)));
  }
  return vec2(edge, .02 + .98 * hash(cell_ + 3.7));
}
vec3 weather(Hit h, vec3 v) {
  if (age <= 0. && h.solid > .999) return v;
  float weak = .35 + .9 * hash(h.id * 5.3), old = clamp(age * weak * 1.25, 0., 1.);
  vec3 p = h.at + h.id * 2.3;
  float rough = fbm(p * 5.), fine = noise(p * 31.);
  // The edges crumble first, unevenly.
  float bite = (h.big ? .16 : .115) * old * smoothstep(.30, .72, rough + .12 * fine) + .010 * old * fine;
  float left = smoothstep(0., .007, h.edge - bite);
  // Then the faces crack, and whole plates drop out.
  vec2 q = abs(h.n.y) > .5 ? p.xz : abs(h.n.x) > .5 ? p.yz : p.xy;
  q += .16 * (vec2(noise(p * 5.), noise(p * 5. + 4.)) - .5) + .05 * (vec2(noise(p * 17.), noise(p * 17. + 4.)) - .5);
  vec2 c = plates(q * (h.big ? 2.2 : 3.6));
  float far = smoothstep(.12, .75, old), open_ = far * (.016 + .040 * far) * smoothstep(.36, .66, fbm(p * 2.6 + 5.) + .16 * far);
  left *= mix(1., smoothstep(open_ * .4, open_ + .012, c.x), step(.001, open_));
  left *= 1. - .93 * step(c.y, .42 * smoothstep(.45, 1., old)); // a plate that is gone
  float lip = (1. - smoothstep(.0, .022, abs(h.edge - bite - .010))) * smoothstep(.02, .3, old);
  float grey = dot(v, vec3(.3, .5, .2));
  v = v * mix(.02, 1., left) * (1. - .25 * old * fine) + (v * .6 + grey * .4) * lip * left * .7;
  // A cube that is going to dust is eaten away in grains.
  if (h.solid < .999) {
    float grain = .62 * fbm(p * 6.) / .95 + .38 * noise(SPIN * (h.at - RESTS[int(h.id - .5)]) * 34. + 11.), d = h.solid * 1.05 - .02 - grain;
    v = v * smoothstep(-.02, .02, d) + (v * .9 + grey * .8) * line(d, .035);
  }
  return v;
}

void main() {
  ivec2 px = ivec2(gl_FragCoord.xy);
  vec4 a = texelFetch(home, px, 0), b = texelFetch(facing, px, 0), c = texelFetch(place, px, 0);
  if (a.a < .5) { // no cube here now
    vec4 seen = texelFetch(real, px, 0);
    vec3 v = vec3(0);
#ifdef BEYOND // the picture also draws what is behind the wall, seen where stones are gone
    if (side < .5 && seen.a > .5) {
      vec3 there = seen.xyz + RESTS[int(seen.a - .5)];
      vec2 flat_ = eye.xz + (there.xz - eye.xz) * (image.z - eye.y) / (there.y - eye.y); // screen(there): calling it here crashes the compiler
      vec3 light_ = beyond(flat_, time);
      v = film(max(shift(light_), 0.) * tint) * gain;
    }
#endif
    colour = vec4(clamp(reveal > 0. && seen.a > .5 ? show_dj(seen, v) : v, 0., 12.), 1);
    return;
  }
  int i = int(a.a - .5);
  if (side > .5) { // a side projector: only flanks, and only of cubes that are at home
    if (abs(b.x) < .5) { colour = vec4(0, 0, 0, 1); return; }
    c.w = texelFetch(boxes, ivec2(i, 0), 0).w * texelFetch(boxes, ivec2(i, 2), 0).w;
  }
  Hit h = Hit(a.xyz + RESTS[i], c.xyz, b.xyz, b.a, a.a, c.a, abs(a.a - 1. - booth) < .5);
  vec3 v = picture(h, time);
  if (seam > .5) v = mix(v, picture(h, time - span), smoothstep(span - 1.5, span, time)); // the end runs into the start
  v = weather(h, film(max(shift(v), 0.) * tint));
  // The noir palette comes with a rough surface, and shadows deep enough to stay dark in Beam.
  if (noir > 0.) v = mix(v, pow(min(v * (.6 + .8 * fbm(h.at * 3.1 + h.id * 1.3)), 1.05), vec3(1.75)), noir);
  v *= gain;
  v += vec3(.75, .85, 1.) * (.4 + 2.4 * line(max(h.edge, 0.), .014)) * flash * h.solid;
  if (reveal > 0.) v = show_dj(texelFetch(real, px, 0), v);
  if (side > .5) v *= smoothstep(.5, 1., c.w);
  colour = vec4(clamp(v, 0., 12.), 1);
}
