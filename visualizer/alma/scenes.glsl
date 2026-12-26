// Nine scenes to the track. render_page.js puts this after the master's
// scenes.glsl, so everything there can be used here.
uniform float kick, snare, hat, kicks, snares, hits, loud, impact, bars, gain, breath, note, notes;

// Something soft and dark that breathes around the big cube. It ignores the
// cubes on purpose: no faces, no edges.
vec3 fog(Hit h, float t, float air) {
  vec2 q = h.at.xz - vec2(RESTS[int(booth)].xz);
  float away = length(q * vec2(.8, 1.));
  vec2 p = q * (.62 - .14 * air); // it swells as it breathes in
  vec2 w = vec2(fbm(vec3(p * .9, t * .07)), fbm(vec3(p * .9 + 7.3, t * .06)));
  float f = fbm(vec3(p * 1.1 + 2.2 * w, t * .09));
  float body = smoothstep(.55, -.75, (away - mix(.7, 3.4, air)) * .55 + (f - .5) * 1.6);
  float heart = exp(-away * away / mix(.35, 1.9, air));
  vec3 c = mix(vec3(.010, .020, .085), vec3(.030, .150, .300), smoothstep(.35, .75, f)) * body * (.35 + 1.25 * air);
  return c + vec3(.05, .16, .34) * heart * air * (.4 + f) + vec3(.12, .05, .22) * pow(f, 4.) * body * 2.;
}

// Lumps in the fog: cubes with their edges rubbed out.
vec3 lumps(Hit h, float t) {
  vec3 c = fog(h, t, breath) * .8;
  float soft = smoothstep(.0, h.big ? .7 : .17, h.edge);
  float light_ = .35 + .65 * max(dot(h.n, normalize(vec3(-.5, -.6, .6))), 0.);
  c += vec3(.10, .20, .40) * soft * soft * light_ * (.35 + .9 * breath) * h.solid * (.6 + .5 * smoothstep(8., 12., bars));
  return c;
}

// Only the turning cubes are lit; motion.py makes the rest vanish. Hard light, bright edges.
vec3 drums(Hit h, float t) {
  float a = sin(hits * 2.4) * 1.1;
  vec3 sun = normalize(vec3(sin(a), -.6, .45 + .3 * cos(hits * 1.7)));
  vec3 c = cubes(h, sun, .05) * 1.5;
  c += vec3(.75, .9, 1.) * line(max(h.edge, 0.), .016) * (2.2 + 2. * max(kick, snare));
  return c * h.solid;
}

vec3 engine(Hit h, float t) {
  vec3 c = machine(h, t) * (.5 + .4 * hat + .9 * kick);
  float row = floor(h.at.z / cell), on = step(.62, hash(h.id * 1.9 + snares));
  c += vec3(.55, .75, 1.) * on * snare * (h.big ? .25 : .8); // the snare lights whole cubes
  c += vec3(.4, .65, 1.) * line(h.at.z - setHeight * (1. - kick), .10) * step(.02, kick) * 1.2;
  return c + vec3(.7, .88, 1.) * line(max(h.edge, 0.), .012) * (.35 + 2.6 * kick);
}

// Dark, but for windows that open on each hit and slowly close.
vec3 rooms(Hit h, float t) {
  float open = max(kick, snare);
  vec3 c = fog(h, t, breath) * .55 + vec3(1., .85, .6) * grid(h) * open * open * .9; // edges only show on a hit
  float on = step(.60, hash(h.id * 1.31 + hits)), was = step(.60, hash(h.id * 1.31 + hits - 1.));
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
  return c + vec3(1.7, 1.35, 1.) * line(max(h.edge, 0.), .013) * (.5 + 2.2 * kick + 2.2 * snare);
}

// The peak: every hit turns every cube over to a new colour. The side coming
// round carries the new one, so the colour sweeps the wall as real cubes roll.
vec3 paint(float n) {
  n = mod(n, 4.);
  return n < .5 ? vec3(.01, .20, 1.7) : n < 1.5 ? vec3(1.8, .27, .01) : n < 2.5 ? vec3(.42, .03, 1.7) : vec3(1.6, .02, .10);
}
vec3 flips(Hit h, float t) {
  int i = int(h.id - .5);
  vec3 local = turn(undo(texelFetch(boxes, ivec2(i, 1), 0)), h.n);
  vec4 box = texelFetch(boxes, ivec2(i, 0), 0);
  float turning = clamp((RESTS[i].y - box.y) / .4, 0., 1.);
  float still = step(.9999, abs(texelFetch(boxes, ivec2(i, 1), 0).w));
  float n = box.w > .99 ? hits : hits - max(still, step(.5, -local.y)); // the old front keeps the last colour
  float odd = step(.86, hash(h.id * 2.7 + n)); // a few cubes break ranks
  vec3 c = paint(n + odd);
  float sun = .25 + .95 * max(dot(h.n, normalize(vec3(sin(hits * 1.9) * .6, -.75, .45))), 0.);
  c *= sun * (.20 + 1.7 * turning + .3 * max(kick, snare)) * mix(.7, 1.25, hash(h.id * 5.3 + n));
  c *= mix(1.5, .55, smoothstep(0., h.big ? .8 : .19, h.edge)); // glows from the edges in
  return c + vec3(.9, .95, 1.) * line(max(h.edge, 0.), h.big ? .022 : .014) * (.6 + 4. * turning);
}

// The wall comes down. The light goes out of it as it falls.
vec3 falling(Hit h, float t) {
  float k = smoothstep(5., .3, t);
  vec3 c = cubes(h, normalize(vec3(-.7, -.6, .5)), .06) * (.25 + 1.1 * k);
  return c + vec3(.75, .9, 1.) * line(max(h.edge, 0.), .013) * (.15 + 1.6 * k * k);
}

// What is left: the same soft breathing, dimmer, with a glow for each note.
vec3 embers(Hit h, float t) {
  vec3 c = fog(h, t + 40., breath) * .62;
  for (int k = 0; k < 2; k++) {
    float n = notes - float(k), ago = k == 0 ? note : note + 1.2;
    if (n < .5) break;
    vec2 at = vec2((hash(n * 3.3) - .5) * 5.5, .7 + 2.6 * hash(n * 5.1));
    float d = length(h.at.xz - at);
    c += vec3(.16, .26, .42) * exp(-d * d / (.18 + .5 * ago)) * exp(-ago * 1.3) * smoothstep(0., .08, ago) * 1.6;
  }
  return c * smoothstep(0., 1.2, bars - 70.);
}

// Beam lifts the dark tones, so bright scenes need more colour and contrast than looks right here.
vec3 punch(vec3 c, float colour_, float contrast) {
  float l = dot(c, vec3(.3, .5, .2));
  return pow(max(mix(vec3(l), c, colour_), 0.), vec3(contrast));
}

vec3 play(Hit h) {
  int s = int(scene + .5);
  vec3 c;
  if (s == 1) c = fog(h, time, breath);
  else if (s == 2) c = lumps(h, time + 21.8);
  else if (s == 3) c = punch(drums(h, time), 1., 1.3) * 1.2;
  else if (s == 4) c = punch(engine(h, time) * 1.15, 1.2, 1.35);
  else if (s == 5) c = rooms(h, time);
  else if (s == 6) c = punch(blaze(h, time) * mix(.55, .7, smoothstep(44., 56., bars)), 1.5, 1.6); // room left for the peak
  else if (s == 7) c = punch(flips(h, time), 1.2, 1.3) * mix(1.1, 1.5, smoothstep(56., 67., bars));
  else if (s == 8) c = falling(h, time);
  else c = embers(h, time);
  // Each new section lands with a flash, brightest on the edges.
  return c * gain + (vec3(.75, .85, 1.) * (.4 + 2.4 * line(max(h.edge, 0.), .014))) * impact * h.solid;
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
