// What the projector sees: the cube at each pixel, and where on it.
layout(location = 0) out vec4 home;   // the point as if its cube were at rest; cube number + 1
layout(location = 1) out vec4 facing; // normal; distance to the nearest cube edge
layout(location = 2) out vec4 place;  // the point where it is now; how solid the cube is

void main() {
  vec2 p = uv - .5;
  vec3 dir = normalize(vec3(p.x * image.x, image.z, image.w + p.y * image.y) - eye);
  int i; vec3 n;
  float t = strike(eye, dir, 1e4, i, n);
  if (i < 0) { home = facing = place = vec4(0); return; }
  vec4 a = texelFetch(boxes, ivec2(i, 0), 0), q = texelFetch(boxes, ivec2(i, 1), 0);
  vec3 half_ = texelFetch(boxes, ivec2(i, 2), 0).xyz;
  vec3 at = eye + dir * t, local = turn(undo(q), at - a.xyz);
  vec3 fold = local;
  fold.y = mod(local.y + half_.y, 2. * half_.y) - half_.y;
  vec3 gap = half_ - abs(fold) + abs(n) * 9.;
  home = vec4(local, float(i + 1));
  facing = vec4(turn(q, n), min(gap.x, min(gap.y, gap.z)));
  place = vec4(at, a.w);
}
