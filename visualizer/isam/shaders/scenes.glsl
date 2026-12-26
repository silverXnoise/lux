// The eight scenes. Light is linear; finish.glsl adds glow and encodes it.
out vec4 colour;
uniform sampler2D home, facing, place, real;
uniform float scene, time, span, bar, side;

struct Hit { vec3 at, now, n; float edge, id, solid; bool big; };

float beat() { return bar / 4.; }
float hit(float t, float decay) { return exp(-fract(t / beat()) * decay); } // a kick on every beat
float line(float d, float w) { return exp(-pow(d / w, 2.)); }
float grid(Hit h) { return line(max(h.edge, 0.), .010) + .18 * line(max(h.edge, 0.), .035); }

float shadow(vec3 at, vec3 n, vec3 to) {
  int i; vec3 m;
  strike(at + n * .004, to, 30., i, m);
  return i < 0 ? 1. : 0.;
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

vec3 ember(Hit h, float t) { // a small fire inside the big cube
  if (!h.big || h.n.y > -.5) return vec3(0);
  vec2 p = h.at.xz - vec2(texelFetch(boxes, ivec2(int(booth), 0), 0).xz) + vec2(0, .22);
  float n = fbm(vec3(p.x * 6., p.y * 5. - t * 2.2, t * .8));
  float f = smoothstep(.55, 1.1, n + .75 - length(p * vec2(3.2, 1.9 - p.y * 1.2)) * 1.5);
  return f * vec3(3., .95, .18) + f * f * vec3(1.5, 1.4, .8);
}

vec3 assemble(Hit h, float t) {
  float a = .25 + .5 * sin(6.2832 * t / span);
  vec3 sun = normalize(vec3(-.75 * cos(a * 2.), -.75, .55));
  float still = smoothstep(.12, 0., length(h.now - h.at));
  vec3 c = cubes(h, sun, .10 + .05 * still);
  if (h.big) c = vec3(.006, .014, .034) * (.5 + 2. * noise(h.at * 3.)) + vec3(.9, .96, 1.) * grid(h) * 1.2;
  // Each cube flashes as it locks.
  c += vec3(.5, .7, 1.) * still * exp(-pow((t - (7.4 + 4.2 * h.at.z / setHeight)) * 2.2, 2.)) * (h.big ? .1 : .9);
  c += vec3(.12, .25, 1.) * sparks(h.at.xz, t, .006, .35) * smoothstep(.9, .1, h.at.z / setHeight * 2.) * still;
  return c * h.solid;
}

vec3 shadows(Hit h, float t) {
  float a = 6.2832 * t / span;
  vec3 sun = normalize(vec3(1.5 * sin(a), -.55, .35 + .5 * cos(a * 2.)));
  vec3 c = cubes(h, sun, .05);
  c += ember(h, t);
  c += vec3(.12, .25, 1.) * sparks(h.at.xz, t, .006, .4) * smoothstep(.75, .1, h.at.z / setHeight * 1.8) * 1.6;
  return c;
}

vec3 smoke(Hit h, float t) {
  vec3 p = h.at * vec3(.55, .3, .55);
  vec3 q = vec3(fbm(p * 1.6 + vec3(0, t * .10, -t * .13)), fbm(p * 1.6 + vec3(5.2, 1.3, t * .11)), 0.);
  float f = fbm(p * 2.4 + 2.6 * q + vec3(t * .05, 0, -t * .16));
  float wisps = pow(smoothstep(.35, .85, fbm(p * 7. + 3. * q + vec3(0, 0, -t * .3))), 2.);
  // It pours in from both sides over the bare cubes.
  float reach = smoothstep(.0, .5, f + t * .22 - .95 + abs(h.at.x) * .16);
  vec3 c = mix(vec3(.004, .015, .16), vec3(.01, .32, .85), smoothstep(.3, .62, f));
  c = mix(c, vec3(.25, .95, 1.5), pow(smoothstep(.5, .85, f), 1.5)) + vec3(.5, 1.1, 1.4) * wisps * .8;
  c *= .55 + .45 * abs(h.n.y) + .35 * max(h.n.z, 0.);
  vec3 bare = cubes(h, normalize(vec3(-.6, -.7, .5)), .06) * .8;
  return mix(bare, c * 1.25, reach) + vec3(.4, .8, 1.) * grid(h) * .10;
}

vec3 fire(Hit h, float t) {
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

vec3 machine(Hit h, float t) {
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

vec3 windows(Hit h, float t) {
  vec3 c = vec3(.010, .012, .022) + vec3(.4, .65, 1.) * grid(h) * (.10 + .8 * smoothstep(1.6, .2, length(h.at.xz - vec2(.4, 1.6))));
  float step_ = floor(t / beat() * .5), f = fract(t / beat() * .5);
  float now = step(.52, hash(h.id * 1.31 + step_)), was = step(.52, hash(h.id * 1.31 + step_ - 1.));
  float on = mix(was, now, smoothstep(0., .25, f)) * (.75 + .25 * noise(vec3(t * 9., h.id, 0)));
  if (h.big) on = .55 + .25 * sin(6.2832 * t / bar);
  vec3 across = abs(h.n.y) > .5 ? h.at.xzy : abs(h.n.x) > .5 ? h.at.yzx : h.at.xyz;
  vec2 q = fract(across.xy / cell * vec2(2., 1.) + vec2(.0, .0)) - .5;
  if (h.big) q = fract(across.xy / cell * vec2(.5, .25) + vec2(.25, 0.)) - .5;
  vec2 b = abs(q) - vec2(.27, .30);
  float pane = smoothstep(.09, -.10, max(b.x, b.y)), core = smoothstep(.3, .0, length(q * vec2(1.4, 1.)));
  vec3 amber = pane * (vec3(1.1, .27, .025) + core * vec3(1.6, .95, .22));
  c += amber * on * (.6 + .4 * noise(h.at * 14. + vec3(0, 0, t)));
  c += vec3(1.4, 1.2, 1.) * sparks(h.at.xz * 1.6, t * 1.4, .004, .22) * smoothstep(.5, .8, noise(h.at * .8 + t * .15));
  return c;
}

vec3 circuit(Hit h, float t) {
  float p = t / span, z = h.at.z / setHeight;
  float col = floor(h.at.x / cell * 2. + 80.), id = hash(col);
  // Columns of light grow from the floor, drop, and grow again.
  float grow = fract(p * 4. + id) , top = pow(sin(3.1416 * grow), 1.5) * (.35 + .75 * hash(col + floor(p * 4. + id)));
  float block = hash(vec2(col, floor(h.at.z / cell * 3.)) + floor(t / beat()));
  float fill = step(z, top) * step(.42, block) * (.35 + .65 * block) + .8 * line(z - top, .012);
  vec3 c = vec3(.04, .95, .18) * fill * .9;
  c += vec3(.15, 1., .3) * grid(h) * (.10 + .8 * step(z, top) + .7 * hit(t, 4.) * step(.85, hash(h.id + floor(t / beat()))));
  // Small dots on the upper cubes.
  vec2 d = fract(h.at.xz / cell * 8.) - .5;
  c += vec3(.25, .8, .15) * exp(-dot(d, d) * 30.) * step(.45, noise(vec3(h.at.xz * 1.7, floor(p * 8.)))) * .55;
  // Moss creeps up from the floor.
  float n = fbm(h.at * 3.2 + vec3(0, 0, -t * .06)), stem = pow(1. - abs(2. * fbm(h.at * vec3(5., 5., 3.) + n) - 1.), 7.);
  c += vec3(.22, .75, .04) * stem * smoothstep(.62, .05, z + .35 * n - .1) * 1.1;
  // A white line scans the set and wraps over every cube.
  float level = .5 - .48 * cos(6.2832 * p * 2.);
  c += vec3(.8, .92, 1.) * (2.2 * line(z - level, .006) + .35 * line(z - level, .03));
  return c;
}

float segment(vec2 p, vec2 a, vec2 b) {
  vec2 e = b - a, d = p - a;
  return length(d - e * clamp(dot(d, e) / dot(e, e), 0., 1.));
}
vec2 node(vec2 i, float t) { return i + .5 + .38 * sin(6.2832 * hash2(i) + t * (.5 + hash2(i + 5.))); }

vec3 stars(Hit h, float t) {
  vec2 q = (h.at.xz + h.at.y * .35) / cell * 1.05, i = floor(q);
  float web = 0., knots = 0.;
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    vec2 a = i + vec2(x, y), at = node(a, t);
    knots += exp(-dot(q - at, q - at) * 220.);
    for (int k = 0; k < 4; k++) {
      vec2 b = a + (k == 0 ? vec2(1, 0) : k == 1 ? vec2(0, 1) : k == 2 ? vec2(1, 1) : vec2(-1, 1));
      float on = step(.42, hash(a * 1.7 + b * 3.1)) * (.35 + .65 * pow(.5 + .5 * sin(t * 1.6 + 30. * hash(a + b)), 2.));
      web += on * line(segment(q, at, node(b, t)), .030);
    }
  }
  float net = smoothstep(0., 1.5, t) * smoothstep(span * .58, span * .45, t);
  float sky = smoothstep(span * .42, span * .58, t) * smoothstep(span, span - 1.5, t);
  vec3 c = vec3(.003, .005, .014) + vec3(.55, .68, 1.) * (web * .9 + knots * 1.6) * net;
  c += sparks(h.at.xz * 1.3 + h.at.y, t * .8, .012, .75) * mix(vec3(.75, .95, 1.), vec3(.45, 1., .75), hash(floor(h.at.xz * 14.))) * 2.6 * (sky + .12 * net);
  if (h.big) c += vec3(.008, .02, .05) * (.6 + noise(h.at * 4. + t));
  return c;
}

vec3 pick(Hit h, float t) {
  int s = int(scene + .5);
  if (s == 1) return assemble(h, t);
  if (s == 2) return shadows(h, t);
  if (s == 3) return smoke(h, t);
  if (s == 4) return fire(h, t);
  if (s == 5) return machine(h, t);
  if (s == 6) return windows(h, t);
  if (s == 7) return circuit(h, t);
  return stars(h, t);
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
  vec3 v = pick(h, time);
  float seam = smoothstep(span - 1.5, span, time); // blend the end into the start
  if (seam > 0. && scene > 2.5 && scene < 7.5) v = mix(v, pick(h, time - span), seam);
  if (side > .5) v *= smoothstep(.5, 1., c.w);
  colour = vec4(clamp(v, 0., 12.), 1);
}
