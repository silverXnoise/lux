// Shrink, add glow, and keep light off everything but the cubes.
out vec4 colour;
uniform sampler2D light, real;
uniform float ss, side;

void main() {
  float base = log2(ss);
  vec3 c = textureLod(light, uv, base).rgb;
  vec3 glow = textureLod(light, uv, base + 2.).rgb * .10 + textureLod(light, uv, base + 3.).rgb * .08
            + textureLod(light, uv, base + 4.).rgb * .05;
  if (side < .5) c += glow;
  c = c * c / (c + .025); // deep blacks: a projector's own black is grey enough
  c = 1. - exp(-c * 1.35);
  vec2 d = .5 / vec2(textureSize(real, 0));
  float on = 0.;
  for (int k = 0; k < 4; k++) on += step(.5, texture(real, uv + d * vec2(k & 1, k >> 1) * 2. - d).a) * .25;
  c = pow(c, vec3(1. / 2.2)) * on;
  colour = vec4(c + (hash(uv * 999.) - .5) / 255. * on, 1);
}
