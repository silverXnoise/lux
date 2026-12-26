uniform float run, quick;
uniform vec3 cold, hot;

vec3 picture(Hit h, float t) {
  vec2 q = screen(h.now) - mid();
  float r = length(q), a = atan(q.y, q.x) / 6.2832 + .5, l = log(r + .04);
  vec3 c = vec3(0);
  for (int k = 0; k < 4; k++) {
    float n = 34. + 26. * float(k), i = mod(floor(a * n), n), u = fract(a * n) - .5, s = hash(i + float(k) * 31.);
    float x = l * .55 - run * (.55 + .7 * s) + s * 17.;
    float j = floor(x), v = fract(x);
    float on = step(.52, hash(vec2(i + 90. * float(k), j)));
    float tail = pow(v, mix(9., 1.6, quick)) * smoothstep(1., .985, v);
    vec3 tone = mix(mix(cold, hot, step(.6, hash(vec2(j, i)))), vec3(1.5), .08 + .22 * quick);
    c += tone * on * tail * exp(-u * u * (18. + 14. * r)) * smoothstep(.0, .7, r) * (1. + .3 * r);
  }
  float core = exp(-r * r / mix(.05, .9, quick));
  c += mix(cold, vec3(2.), .25) * core * (.2 + 1.6 * quick);
  c += mix(cold, hot, .4) * line(max(h.edge, 0.), .014) * (.05 + 1.1 * quick) * (.4 + .6 * fract(run * 1.5 - r * .35));
  return punch(c, 1.45, 1.6) * (.6 + .5 * done);
}
