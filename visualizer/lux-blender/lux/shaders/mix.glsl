// Joins two pictures, or changes one, for the node editor.
out vec4 colour;
uniform sampler2D one, two, home;
uniform float mode, factor;             // 0 mix, 1 add, 2 screen, 3 multiply, 4 difference, 5 by cube, 10 colour, 11 choose cubes
uniform float brightness, contrast, hue_, saturation, share, seed, pick_; // pick_: 0 random, 1 rows, 2 columns, 3 chequer, 4 big cube, 5 rings
uniform vec3 tint_;

vec3 around(vec3 c, float a) {
  vec3 k = vec3(.57735);
  return c * cos(a) + cross(k, c) * sin(a) + k * dot(k, c) * (1. - cos(a));
}

float chosen(int i) { // 0 or 1 for every cube
  vec3 p = RESTS[i];
  float r = pick_ < .5 ? hash(float(i) * 1.37 + seed * 7.1)
          : pick_ < 1.5 ? hash(floor(p.z / cell) * 3.1 + seed * 7.1)
          : pick_ < 2.5 ? hash(floor(p.x / cell + 40.) * 3.1 + seed * 7.1)
          : pick_ < 3.5 ? .5 * mod(floor(p.x / cell + 40.) + floor(p.z / cell) + seed, 2.)
          : pick_ < 4.5 ? (abs(float(i) - booth) < .5 ? 0. : 1.)
          : length(p.xz - RESTS[int(booth)].xz) / 5.;
  return step(r, share - 1e-4);
}

void main() {
  ivec2 px = ivec2(gl_FragCoord.xy);
  vec3 a = texelFetch(one, px, 0).rgb, b = texelFetch(two, px, 0).rgb, c = a;
  float id = texelFetch(home, px, 0).a;
  int i = max(0, int(id - .5));
  if (mode < .5) c = mix(a, b, factor);
  else if (mode < 1.5) c = a + b * factor;
  else if (mode < 2.5) c = mix(a, a + b - min(a, 1.) * min(b, 1.), factor);
  else if (mode < 3.5) c = mix(a, a * b, factor);
  else if (mode < 4.5) c = mix(a, abs(a - b), factor);
  else if (mode < 5.5) c = mix(a, b, step(hash(float(i) * 2.13 + 4.), factor - 1e-4));
  else if (mode < 10.5) {
    c = max(around(a, radians(hue_)), 0.);
    c = max(mix(vec3(dot(c, vec3(.3, .55, .15))), c, saturation), 0.);
    c = pow(c * 2., vec3(contrast)) * .5 * brightness * tint_;
  } else c = mix(b * factor, a, id < .5 ? 0. : chosen(i));
  colour = vec4(clamp(c, 0., 12.), 1);
}
