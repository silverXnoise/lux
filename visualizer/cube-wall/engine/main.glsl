// Runs the picture, then the settings that every clip has.
vec3 shift(vec3 c) { // turn the colours round the wheel by `hue` degrees
  if (hue == 0.) return c;
  float a = radians(hue);
  vec3 k = vec3(.57735);
  return c * cos(a) + cross(k, c) * sin(a) + k * dot(k, c) * (1. - cos(a));
}

void main() {
  ivec2 px = ivec2(gl_FragCoord.xy);
  vec4 a = texelFetch(home, px, 0), b = texelFetch(facing, px, 0), c = texelFetch(place, px, 0);
  if (a.a < .5) { colour = vec4(0, 0, 0, 1); return; }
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
  if (side > .5) v *= smoothstep(.5, 1., c.w);
  colour = vec4(clamp(v, 0., 12.), 1);
}
