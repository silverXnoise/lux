// The DJ and the equipment, lit only by the four small spotlights inside the big cube.
void main() {
  vec3 n = normalize(face), c = vec3(0), to_eye = normalize(eye.xyz - at);
  if (dot(n, to_eye) < 0.0) n = -n;
  for (int i = 0; i < 4; i++) {
    vec4 from = texelFetch(spots, ivec2(i, 0), 0), way = texelFetch(spots, ivec2(i, 1), 0), light = texelFetch(spots, ivec2(i, 2), 0);
    vec3 d = from.xyz - at;
    float far = length(d);
    d /= far;
    float cone = smoothstep(way.w, mix(way.w, 1.0, 0.25), dot(-d, way.xyz));
    float shine = pow(max(dot(n, normalize(d + to_eye)), 0.0), 24.0);
    c += light.rgb * cone * (tint * (0.06 + max(dot(n, d), 0.0)) * 4.2 + shine * 0.14) / (0.25 + far * far);
  }
  c += tint * level.x * (0.5 + 0.5 * max(dot(n, to_eye), 0.0));
  c = c / (1.0 + 0.35 * c);
  colour = vec4(pow(min(c, vec3(1)), vec3(1.0 / 2.2)), 1);
}
