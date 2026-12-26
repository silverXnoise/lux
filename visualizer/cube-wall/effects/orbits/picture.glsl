uniform vec3 sun, world;
uniform float swallow;

vec3 picture(Hit h, float t) {
  int i = int(h.id - .5);
  vec3 heart = RESTS[int(booth)] + vec3(0, -.9, 0);
  vec2 q = screen(h.now) - mid();
  float r = length(q);
  if (h.big) { // boiling
    vec3 p = h.at * 2.2;
    float f = fbm(p + 1.4 * fbm(p + t * .35) - t * .2), vein = pow(1. - abs(2. * f - 1.), 9.);
    vec3 c = mix(sun * vec3(.35, .10, .10), sun, smoothstep(.3, .6, f)) + vec3(1.6, 1.1, .5) * vein;
    return punch(c * (.6 + .6 * kick), 1.4, 1.6) * .8 + sun * 1.2 * line(max(h.edge, 0.), .025);
  }
  vec3 to = heart - h.now;
  float far = length(to);
  if (row(i).x > .5) {
    float lit = max(dot(h.n, to / far), 0.), rim = line(max(h.edge, 0.), .018);
    vec3 own = mix(world, vec3(1.5, .35, .25), step(.72, hash(h.id * 2.3)));
    own = mix(own, vec3(.6, .3, 1.5), step(.8, hash(h.id * 5.1)));
    float bands = .65 + .5 * noise(vec3(h.at.z * 14., h.id, h.at.x * 3.));
    return punch(own * bands * (.12 + .95 * lit) + sun * lit * .22 + (own * .9 + .1) * rim * (.45 + lit + .8 * kick), 1.6, 1.9) * .85;
  }
  vec3 c = sun * (.016 + .03 * kick) * exp(-r * .9) * (.5 + max(dot(h.n, to / far), 0.));
  c += sparks(h.at.xz * .8, t * .2, .006, .45) * vec3(.5, .7, 1.4) * .16;
  return c * (1. - .8 * swallow);
}
