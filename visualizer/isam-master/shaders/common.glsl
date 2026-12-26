in vec2 uv;
uniform sampler2D boxes;
uniform vec3 eye;
uniform vec4 image; // width, height, plane y, centre z
uniform float cell, backY, setHeight, booth;

vec3 turn(vec4 q, vec3 v) { return v + 2. * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
vec4 undo(vec4 q) { return vec4(-q.xyz, q.w); }

// Nearest cube along a ray: distance, cube number or -1, and its local normal.
float strike(vec3 from, vec3 dir, float limit, out int which, out vec3 normal) {
  float best = limit;
  which = -1;
  normal = vec3(0);
  for (int i = 0; i < N; i++) {
    vec4 a = texelFetch(boxes, ivec2(i, 0), 0);
    if (a.w < .01) continue;
    vec4 q = undo(texelFetch(boxes, ivec2(i, 1), 0));
    vec4 c = texelFetch(boxes, ivec2(i, 2), 0);
    vec3 o = turn(q, from - a.xyz), d = turn(q, dir);
    d += vec3(lessThan(abs(d), vec3(1e-7))) * 1e-7;
    vec3 hi = c.xyz, lo = -c.xyz;
    hi.y = mix(hi.y, max(hi.y, backY - a.y), c.w); // a resting cube has its body behind it
    vec3 t0 = (lo - o) / d, t1 = (hi - o) / d;
    vec3 near = min(t0, t1), far = max(t0, t1);
    float n = max(near.x, max(near.y, near.z)), f = min(far.x, min(far.y, far.z));
    if (n > f || n < 1e-4 || n >= best) continue;
    best = n;
    which = i;
    normal = -sign(d) * step(near.yzx, near.xyz) * step(near.zxy, near.xyz);
  }
  return best;
}

float hash(float n) { return fract(sin(n * 12.9898) * 43758.5453); }
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float hash(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
vec2 hash2(vec2 p) { return vec2(hash(p), hash(p + 19.7)); }
float noise(vec3 p) {
  vec3 i = floor(p), f = fract(p);
  f = f * f * f * (f * (f * 6. - 15.) + 10.);
  return mix(mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x), mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
             mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x), mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
const mat3 SPIN = mat3(0., .8, .6, -.8, .36, -.48, -.6, -.48, .64);
float fbm(vec3 p) {
  float v = 0., a = .5;
  for (int i = 0; i < 6; i++) { v += a * noise(p); p = SPIN * p * 2.03; a *= .5; }
  return v;
}
