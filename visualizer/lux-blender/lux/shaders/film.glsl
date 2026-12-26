// A user's video, laid on the set. mapping.py picks the way and the numbers.
uniform sampler2D film_;
uniform float way;                      // 0 flat, 1 wrapped, 2 the big cube, 3 every cube, 4 three pictures side by side
uniform vec4 crop;                      // the part of the video to use: left, bottom, width, height, 0 to 1
uniform vec2 middle, extent;            // where it lands on the set, in metres (x, z)
uniform float turn_;                    // degrees
uniform float rest_, vary;              // light on cubes the picture doesn't reach; 0 to 1: how much every cube differs

// finish.glsl bends the tones for our own effects. This undoes that, so a video keeps its look.
vec3 unfinish(vec3 v) {
  v = min(pow(v, vec3(2.2)), vec3(.985));
  vec3 a = -log(1. - v) / 1.35;
  return .5 * (a + sqrt(a * a + .1 * a));
}

vec3 picture(Hit h, float t) {
  vec2 q = way < .5 ? screen(h.at) : h.at.xz;
  // Round a corner the picture runs on, instead of smearing its last column.
  if (way > .5 && way < 1.5 && abs(h.n.x) > .5) q.x += h.n.x * (h.at.y + 1.35) * .5;
  if (way > .5 && way < 1.5 && abs(h.n.z) > .5) q.y += h.n.z * (h.at.y + 1.35) * .5;
  if (way > 3.5) q = h.at.xz; // left, front and right each show their own third
  vec2 p = (spin(radians(turn_)) * (q - middle)) / extent + .5;
  if (way > 1.5 && way < 2.5) {
    vec4 c = texelFetch(boxes, ivec2(int(booth), 2), 0);
    if (!h.big) return vec3(rest_) * grid(h);
    vec3 l = (h.at - RESTS[int(booth)]) / c.xyz * .5;
    p = (spin(radians(turn_)) * (abs(h.n.x) > .5 ? vec2(l.y * h.n.x, l.z) : abs(h.n.z) > .5 ? vec2(l.x, l.y) : l.xz)) / extent + .5 - middle;
  }
  if (way > 2.5 && way < 3.5) {
    int i = int(h.id - .5);
    vec3 l = (h.at - RESTS[i]) / texelFetch(boxes, ivec2(i, 2), 0).xyz * .5;
    p = abs(h.n.x) > .5 ? vec2(l.y * h.n.x, l.z) : abs(h.n.z) > .5 ? vec2(l.x, l.y) : l.xz;
    if (vary > 0. && hash(h.id * 3.7) < vary) p.x = -p.x;
    p = (spin(radians(turn_)) * p) / extent + .5 - middle;
  }
  if (way > 3.5) p.x = (p.x + (side < .5 ? 1. : eye.x < 0. ? 0. : 2.)) / 3.;
  if (min(p.x, p.y) < 0. || max(p.x, p.y) > 1.) return vec3(0);
  vec3 c = unfinish(texture(film_, crop.xy + p * crop.zw).rgb);
  return c / max(gain, 1e-3) * h.solid;
}
