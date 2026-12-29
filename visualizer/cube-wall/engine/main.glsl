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

void main() {
  ivec2 px = ivec2(gl_FragCoord.xy);
  vec4 a = texelFetch(home, px, 0), b = texelFetch(facing, px, 0), c = texelFetch(place, px, 0);
  if (a.a < .5) { // no cube here now
    vec4 seen = texelFetch(real, px, 0);
    colour = vec4(reveal > 0. && seen.a > .5 ? show_dj(seen, vec3(0)) : vec3(0), 1);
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
  v = film(max(shift(v), 0.) * tint);
  // The noir palette comes with a rough surface, and shadows deep enough to stay dark in Beam.
  if (noir > 0.) v = mix(v, pow(min(v * (.6 + .8 * fbm(h.at * 3.1 + h.id * 1.3)), 1.05), vec3(1.75)), noir);
  v *= gain;
  v += vec3(.75, .85, 1.) * (.4 + 2.4 * line(max(h.edge, 0.), .014)) * flash * h.solid;
  if (reveal > 0.) v = show_dj(texelFetch(real, px, 0), v);
  if (side > .5) v *= smoothstep(.5, 1., c.w);
  colour = vec4(clamp(v, 0., 12.), 1);
}
