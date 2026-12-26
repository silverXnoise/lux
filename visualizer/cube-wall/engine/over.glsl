// A transition: each cube shows the old picture until it has gone halfway, then the new one.
uniform sampler2D from, to, gone;
uniform vec3 colour_;

void main() {
  ivec2 px = ivec2(gl_FragCoord.xy);
  vec4 a = texelFetch(home, px, 0);
  if (a.a < .5) { colour = vec4(0, 0, 0, 1); return; }
  float w = texelFetch(gone, ivec2(int(a.a - .5), 0), 0).x;
  float hot = line(w - .5, .22) * step(.001, w) * step(w, .999);
  vec3 one = texelFetch(from, px, 0).rgb, two = texelFetch(to, px, 0).rgb, c = mix(one, two, step(.5, w));
  vec3 rim = film(colour_);
  float e = max(texelFetch(facing, px, 0).a, 0.);
  c = c * (1. - .35 * hot) + rim * hot * (1.4 * line(e, .014) + .035 + .10 * line(e, .06));
  if (side > .5) c *= step(.5, texelFetch(boxes, ivec2(int(a.a - .5), 2), 0).w);
  colour = vec4(c, 1);
}
