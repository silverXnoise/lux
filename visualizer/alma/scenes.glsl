// Nine scenes to the track. render_page.js puts this after the master's
// scenes.glsl, so everything there can be used here.
uniform float kick, snare, hat, kicks, snares, hits, loud, impact, bars, gain;
uniform float bands[32];

float column(vec3 at) { // the spectrum, low notes in the middle of the set
  float x = abs(at.x) / (cell * 9.5) * 31.;
  int i = int(clamp(x, 0., 30.));
  return .04 + .92 * pow(mix(bands[i], bands[i + 1], clamp(x - float(i), 0., 1.)), 1.8);
}

// Stars that wake with the drone, then a net that spreads from the big cube.
vec3 night(Hit h, float t) {
  vec2 q = (h.at.xz + h.at.y * .35) / cell * 1.05, i = floor(q);
  float web = 0., knots = 0.;
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    vec2 a = i + vec2(x, y), at = node(a, t * .7);
    knots += exp(-dot(q - at, q - at) * 220.);
    for (int k = 0; k < 4; k++) {
      vec2 b = a + (k == 0 ? vec2(1, 0) : k == 1 ? vec2(0, 1) : k == 2 ? vec2(1, 1) : vec2(-1, 1));
      web += step(.42, hash(a * 1.7 + b * 3.1)) * (.35 + .65 * pow(.5 + .5 * sin(t * 1.1 + 30. * hash(a + b)), 2.))
             * line(segment(q, at, node(b, t * .7)), .030);
    }
  }
  float away = length(h.at.xz - texelFetch(boxes, ivec2(int(booth), 0), 0).xz);
  float net = smoothstep(.8, 0., away - (bars - 2.) * 1.0) * smoothstep(8., 7.2, bars);
  float pulse = exp(-pow((fract(bars) * 7. - away) * 1.3, 2.)); // one slow ring a bar
  vec3 c = vec3(.003, .006, .018) * (1. + 3. * loud) + vec3(.55, .68, 1.) * (web * .8 + knots * 1.6) * net * (.45 + .8 * pulse);
  c += sparks(h.at.xz * 1.3 + h.at.y, t * .8, .012, .6) * vec3(.65, .9, 1.) * (.5 + 1.8 * loud) * smoothstep(0., 1.5, bars);
  c += vec3(.5, .7, 1.) * grid(h) * pulse * .12;
  if (h.big) c += vec3(.008, .02, .05) * (.6 + noise(h.at * 4. + t)) * smoothstep(0., 3., bars);
  return c;
}

// The light jumps to a new side on every snare; edges jump on the kick.
vec3 drums(Hit h, float t) {
  float n = snares, ease = 1. - snare * snare;
  float a = mix(sin((n - 1.) * 2.4), sin(n * 2.4), ease) * 1.1;
  vec3 sun = normalize(vec3(sin(a), -.6, .45 + .3 * cos(n * 1.7)));
  vec3 c = cubes(h, sun, .05) * (.42 + .75 * snare + .55 * kick);
  c += vec3(.7, .88, 1.) * grid(h) * kick * 1.3;
  c += ember(h, t) * (.6 + 1.4 * kick);
  c += vec3(.12, .25, 1.) * sparks(h.at.xz, t, .006, .4) * smoothstep(.75, .1, h.at.z / setHeight * 1.8) * (.6 + 2. * hat);
  return c;
}

vec3 engine(Hit h, float t) {
  vec3 c = machine(h, t) * (.5 + .4 * hat + .9 * kick);
  float row = floor(h.at.z / cell), on = step(.62, hash(h.id * 1.9 + snares));
  c += vec3(.55, .75, 1.) * on * snare * (h.big ? .25 : .8); // the snare lights whole cubes
  c += vec3(.4, .65, 1.) * line(h.at.z - setHeight * (1. - kick), .10) * step(.02, kick) * 1.2;
  return c;
}

// Dark, but for windows that open on each hit and slowly close.
vec3 rooms(Hit h, float t) {
  vec3 c = vec3(.006, .008, .016) + vec3(.4, .65, 1.) * grid(h) * .10;
  float open = max(kick, snare), on = step(.60, hash(h.id * 1.31 + hits)), was = step(.60, hash(h.id * 1.31 + hits - 1.));
  float k = on * open + was * .12 * (1. - open);
  if (h.big) k = .25 + .75 * snare;
  vec3 across = abs(h.n.y) > .5 ? h.at.xzy : abs(h.n.x) > .5 ? h.at.yzx : h.at.xyz;
  vec2 q = fract(across.xy / cell * vec2(2., 1.)) - .5;
  if (h.big) q = fract(across.xy / cell * vec2(.5, .25) + vec2(.25, 0.)) - .5;
  vec2 b = abs(q) - vec2(.27, .30);
  float pane = smoothstep(.09, -.10, max(b.x, b.y)), core = smoothstep(.3, .0, length(q * vec2(1.4, 1.)));
  c += pane * (vec3(1.1, .27, .025) + core * vec3(1.6, .95, .22)) * k * 1.5;
  c += vec3(1.4, 1.2, 1.) * sparks(h.at.xz * 1.6, t * 1.4, .004, .22) * (.15 + .9 * hat);
  return c;
}

vec3 blaze(Hit h, float t) {
  float away = length(h.at.xz - texelFetch(boxes, ivec2(int(booth), 0), 0).xz);
  float wave = exp(-pow((away - (1. - kick) * 5.) * 1.6, 2.)) * smoothstep(0., .25, kick);
  vec3 c = fire(h, t * 1.25) * (.20 + .95 * kick + .15 * loud);
  c += vec3(2.2, 1.2, .5) * wave * .9;
  c += vec3(1.6, 1.3, 1.) * grid(h) * snare * 1.4;
  return c;
}

// The wall as a level meter, over the moss and dots of the master's circuit.
vec3 levels(Hit h, float t) {
  float z = h.at.z / setHeight, col = floor(h.at.x / cell * 2. + 80.);
  float top = column(vec3((col + .5 - 80.) * cell / 2., 0, 0)) * (.82 + .3 * hash(col));
  float block = hash(vec2(col, floor(h.at.z / cell * 3.)) + hits);
  float fill = smoothstep(.01, -.01, z - top) * (.35 + .65 * block);
  vec3 c = mix(vec3(.04, .95, .18), vec3(.65, 1., .25), smoothstep(.4, 1., z)) * fill * (.7 + .5 * kick);
  c += vec3(.8, 1., .85) * line(z - top, .012) * 1.4;
  c += vec3(.15, 1., .3) * grid(h) * (.10 + .5 * hat * step(.7, hash(h.id + kicks)) + .9 * snare);
  vec2 d = fract(h.at.xz / cell * 8.) - .5;
  c += vec3(.25, .8, .15) * exp(-dot(d, d) * 30.) * step(top, z) * step(.45, noise(vec3(h.at.xz * 1.7, floor(bars * 2.)))) * .45;
  float n = fbm(h.at * 3.2 + vec3(0, 0, -t * .06)), stem = pow(1. - abs(2. * fbm(h.at * vec3(5., 5., 3.) + n) - 1.), 7.);
  return c + vec3(.22, .75, .04) * stem * smoothstep(.62, .05, z + .35 * n - .1) * (.5 + .6 * loud);
}

vec3 play(Hit h) {
  int s = int(scene + .5);
  vec3 c;
  if (s == 1) c = night(h, time);
  else if (s == 2) c = assemble(h, time);
  else if (s == 3) c = drums(h, time);
  else if (s == 4) c = engine(h, time);
  else if (s == 5) c = rooms(h, time);
  else if (s == 6) c = blaze(h, time);
  else if (s == 7) c = levels(h, time);
  else if (s == 8) c = assemble(h, time) * (1. + .5 * hat);
  else c = smoke(h, time + 12.) * (.35 + .75 * loud) * smoothstep(0., 1.5, bars - 70.);
  // Each new section lands with a flash that empties from the edges last.
  return c * gain + (vec3(.75, .85, 1.) * (.5 + 1.8 * grid(h))) * impact * h.solid;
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
  vec3 v = play(Hit(a.xyz + RESTS[i], c.xyz, b.xyz, b.a, a.a, c.a, abs(a.a - 1. - booth) < .5));
  if (side > .5) v *= smoothstep(.5, 1., c.w);
  colour = vec4(clamp(v, 0., 12.), 1);
}
