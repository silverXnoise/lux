// Tools for every picture. build.py puts this in front of each picture.glsl.
//
// A picture is `vec3 picture(Hit h, float t)`: the light on one spot of the set.
//   h.at     the spot, as if its cube were at rest (metres: x across, y away, z up)
//   h.now    where the spot is this moment, while its cube moves
//   h.n      which way it faces          h.edge   distance to the nearest cube edge
//   h.id     the cube's number           h.solid  0 to 1, how solid the cube is
//   h.big    true on the big cube
out vec4 colour;
uniform sampler2D home, facing, place, real;
uniform float time, span, done;         // seconds into the clip, its length, and 0 to 1 through it
uniform float bar;                      // seconds in a bar
uniform float kick, snare, hat;         // 1 on each hit, fading to 0
uniform float kicks, snares, hits;      // how many so far
uniform float notes, note;              // how many notes so far, and seconds since the last
uniform float breath, loud;             // 0 to 1
uniform float low, voice, hiss, noisy;  // the track right now, 0 to 1: bass, the voice's range, hiss, and noise rather than notes
uniform sampler2D extra;                // what the effect's data() returned: up to 256 rows, read with row(i). jolts.py has the next ones
uniform float rows;                     // how many rows it returned
uniform float side, gain, flash, seam, hue;
uniform vec3 tint;
uniform float reveal, revealed;         // 0 to 1 while the DJ is shown, and seconds since that began
uniform float reveal_style;             // which way: 0 frame, 1 burst, 2 black, 3 halo
uniform vec3 reveal_colour;
uniform float age;                      // 0 a new wall, 1 dust: chips, cracks and holes in the stone
uniform float jolted;                   // above 0: thumps and clicks go through the wall, see jolts.py
uniform vec3 crest_light, break_light;
uniform sampler2D footage;              // one picture of old film, see footage.py
uniform vec4 foot;                      // how bright it is, how far it leaks, on the big cube (0) or the wall (1), and seconds since the cut
uniform float foot_run;                 // a number for each cut
uniform float noir;                     // 0 to 1: how far colours are pulled to cold white and deep red

struct Hit { vec3 at, now, n; float edge, id, solid; bool big; };

vec4 row(int i) { return texelFetch(extra, ivec2(i, 0), 0); }
float along(vec2 p, vec2 a, vec2 b) { // distance from p to the line from a to b
  vec2 e = b - a, d = p - a;
  return length(d - e * clamp(dot(d, e) / max(dot(e, e), 1e-9), 0., 1.));
}
// Flat pictures: where a spot is on the projector's own picture, so a drawing keeps
// its shape over near and far cubes. MID is the middle of the big cube.
vec2 screen(vec3 p) {
  if (side > .5) return p.xz;
  float k = (image.z - eye.y) / (p.y - eye.y);
  return eye.xz + (p.xz - eye.xz) * k;
}
vec2 mid() { int i = int(booth); return screen(RESTS[i] - vec3(0, texelFetch(boxes, ivec2(i, 2), 0).y, 0)); }
mat2 spin(float a) { float c = cos(a), s = sin(a); return mat2(c, s, -s, c); }
float beat() { return bar / 4.; }
float hit(float t, float decay) { return exp(-fract(t / beat()) * decay); } // a kick on every beat
float line(float d, float w) { return exp(-pow(d / w, 2.)); }
float grid(Hit h) { return line(max(h.edge, 0.), .010) + .18 * line(max(h.edge, 0.), .035); }

float shadow(vec3 at, vec3 n, vec3 to) {
  int i; vec3 m;
  strike(at + n * .004, to, 30., i, m);
  return i < 0 ? 1. : 0.;
}

// How much light from a lamp at `from` lands here, with hard shadows. At `reach` metres it is down to half.
float lamp(Hit h, vec3 from, float reach) {
  vec3 d = from - h.now;
  float far = length(d), lit = max(dot(h.n, d / far), 0.);
  if (lit > .002) {
    int i; vec3 m;
    if (strike(h.now + h.n * .004, d / far, far, i, m) < far) lit = 0.;
  }
  return lit / (1. + far * far / (reach * reach));
}
// Rough, dark stone: how much of the light it gives back.
float stone(Hit h) {
  float n = noise(h.at * 13. + h.id * 3.1), f = fbm(h.at * 3.5 + h.id * 1.7);
  return (.45 + .75 * f + .18 * n) * (.8 + .35 * hash(h.id * 2.3));
}

// Pale cubes with white edges under one hard, moving light.
vec3 cubes(Hit h, vec3 sun, float ambient) {
  float lit = max(dot(h.n, sun), 0.);
  if (lit > 0.) lit *= shadow(h.now, h.n, sun);
  float grain = .9 + .2 * noise(h.at * 9. + h.id);
  vec3 face = vec3(.30, .37, .45) * grain * (h.big ? .75 : 1.);
  vec3 c = face * (ambient * (.6 + .4 * h.n.z) * vec3(.55, .75, 1.2) + lit * vec3(1.15, 1.12, 1.05));
  return c + vec3(.8, .92, 1.) * grid(h) * (.35 + .75 * lit + ambient);
}

vec3 sparks(vec2 p, float t, float size, float amount) {
  vec3 c = vec3(0);
  for (int k = 0; k < 3; k++) {
    vec2 q = p * (9. + 5. * float(k)) + vec2(float(k) * 7.3, -t * (.35 + .2 * float(k)));
    vec2 i = floor(q), f = fract(q) - .5 - (hash2(i) - .5) * .7;
    float on = step(1. - amount, hash(i + 3.1));
    float tw = pow(.5 + .5 * sin(t * (3. + 5. * hash(i + 8.)) + 40. * hash(i)), 3.);
    c += on * tw * exp(-dot(f, f) / size);
  }
  return c;
}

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

vec3 flames(Hit h, float t) {
  vec3 p = h.at * vec3(.6, .35, .55);
  vec3 q = vec3(fbm(p * 2. + vec3(0, t * .17, -t * .2)), fbm(p * 2. + vec3(3.1, 7.7, t * .14)), fbm(p * 2.2 - t * .1));
  float f = fbm(p * 1.3 + 1.5 * q + vec3(0, 0, -t * .25));
  float vein = pow(1. - abs(2. * fbm(p * 2.6 + 1.2 * q + vec3(0, t * .2, -t * .3)) - 1.), 14.);
  float swell = .06 * sin(6.2832 * t / (2. * bar) + h.at.x);
  vec3 c = mix(vec3(.35, .012, .01), vec3(1.0, .20, .13), smoothstep(.30, .47, f + swell));
  c = mix(c, vec3(1.35, .52, .30), smoothstep(.44, .58, f + swell));
  c = mix(c, vec3(2.1, 1.75, 1.35), smoothstep(.55, .74, f + swell));
  c += vec3(1.8, 1.0, .5) * vein * .8;
  return c * (.5 + .4 * abs(h.n.y) + .3 * max(h.n.z, 0.)) * 1.05;
}

vec3 tracks(Hit h, float t) {
  float col = floor(h.at.x / cell + 40.), third = floor(h.at.x / cell * 6.);
  // Light bars fall down the columns.
  float speed = .6 + 1.6 * hash(col * 3.7);
  float fall = fract(h.at.z / setHeight * .7 + t * speed / span * 8. + hash(col));
  float bars = pow(fall, 5.) * step(.35, hash(third + floor(t / beat()) * .37)) * step(.25, abs(h.n.y) + .3);
  // Straight tracks run over the faces and turn corners at 45 degrees.
  vec2 q = h.at.xz + vec2(h.at.y, h.at.y * .5);
  float bend = abs(fract(q.x * .42) - .5) * 1.6, lane = (q.y + bend) * 11.;
  float id = floor(lane), run = fract(q.x * .3 + hash(id) * 9. + t * (hash(id + 4.) > .5 ? .25 : -.25));
  float track = line(fract(lane) - .5, .10) * smoothstep(.55, .95, run) * step(.45, hash(id + 1.7));
  // A flat slab of light climbs on each bar.
  float slab = line(h.at.z - setHeight * fract(t / bar), .05) + .3 * line(h.at.z - setHeight * fract(t / bar), .25);
  float part = smoothstep(.0, .1, sin(6.2832 * t / span)); // tracks first, bars after
  vec3 c = vec3(.45, .75, 1.) * (bars * 2.2 * (1. - .55 * part) + track * 2.4 * (.35 + .65 * part) + slab * .9);
  c += vec3(.02, .035, .06) + vec3(.35, .6, 1.) * grid(h) * (.12 + .5 * hit(t, 5.) * step(.8, hash(h.id + floor(t / beat()))));
  return c;
}

// One palette for a whole show: colours go to cold white, and only the warm ones stay, as deep red.
vec3 film(vec3 c) {
  if (noir == 0.) return c;
  float most = max(c.r, max(c.g, c.b)), warm = smoothstep(.45, .85, (c.r - max(c.g * .9, c.b)) / max(most, 1e-4));
  float l = dot(c, vec3(.34, .46, .20));
  return mix(c, mix(l * vec3(.90, .97, 1.08), vec3(max(c.r, l) * .72, c.g * .30, c.b * .10), warm), noir);
}

// Beam lifts the dark tones, so bright scenes need more colour and contrast than looks right here.
vec3 punch(vec3 c, float colour_, float contrast) {
  float l = dot(c, vec3(.3, .5, .2));
  return pow(max(mix(vec3(l), c, colour_), 0.), vec3(contrast));
}
