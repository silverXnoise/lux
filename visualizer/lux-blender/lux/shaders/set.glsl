// The set under three projectors, each with its own shadows.
vec3 from_projector(sampler2D film, sampler2D far, int n) {
  vec4 eye = texelFetch(eyes, ivec2(n, 0), 0), image = texelFetch(eyes, ivec2(3, 0), 0);
  vec3 ray = at - eye.xyz;
  float k = (image.z - eye.y) / ray.y;
  vec2 q = vec2((eye.x + ray.x * k) / image.x, (eye.z + ray.z * k - image.w) / image.y) + 0.5;
  if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) return vec3(0);
  float reach = 0.0;
  vec2 px = 0.6 / vec2(textureSize(far, 0));
  for (int i = 0; i < 4; i++) reach = max(reach, texture(far, q + px * (vec2(i & 1, i >> 1) * 2.0 - 1.0)).r);
  if (length(ray) > reach + 0.05) return vec3(0);
  float lit = max(-dot(normalize(face), normalize(ray)), 0.0);
  return pow(texture(film, q).rgb, vec3(2.2)) * pow(lit, 0.6);
}

void main() {
  vec3 c = level.x * from_projector(front, far_front, 0) + level.y * from_projector(left, far_left, 1) + level.z * from_projector(right, far_right, 2);
  c += level.w * vec3(0.5, 0.6, 0.8) * (0.4 + 0.6 * max(-normalize(face).y, 0.0) + 0.3 * max(normalize(face).z, 0.0));
  colour = vec4(pow(min(c * 1.25, vec3(1)), vec3(1.0 / 2.2)), 1);
}
