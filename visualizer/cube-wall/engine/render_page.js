// The master's render_page.js, changed to draw any run of effects as one video.
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const { once } = require('events');
const { ipcRenderer } = require('electron');

const VERTEX = `#version 300 es
in vec2 p; out vec2 uv; void main() { uv = p * .5 + .5; gl_Position = vec4(p, 0, 1); }`;

module.exports = async function render(jobFile) {
  try {
    await run(JSON.parse(fs.readFileSync(jobFile, 'utf8')));
    ipcRenderer.send('done', 0);
  } catch (e) {
    console.log(`error: ${e.stack || e}`);
    ipcRenderer.send('done', 1);
  }
};

async function run(job) {
  const [W, H] = job.size;
  const SS = job.supersample;
  const { stage } = job;
  const n = stage.centres.length;
  const canvas = document.createElement('canvas');
  canvas.width = W; canvas.height = H;
  const gl = canvas.getContext('webgl2', { powerPreference: 'high-performance', antialias: false });
  if (!gl.getExtension('EXT_color_buffer_float')) throw new Error('This GPU cannot draw to float textures');
  gl.getExtension('OES_texture_float_linear');

  const source = (f) => fs.readFileSync(path.join(job.master, 'shaders', f), 'utf8');
  const vec = (c) => `vec3(${c.map((v) => v.toFixed(5)).join(',')})`;
  const rests = `const vec3 RESTS[N] = vec3[N](${stage.centres.map(vec).join(',')});\n`;
  const common = `#version 300 es\nprecision highp float;\nprecision highp sampler2D;\n#define N ${n}\n${rests}${source('common.glsl')}`;
  const program = (fragment) => {
    const p = gl.createProgram();
    [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, fragment]].forEach(([type, text]) => {
      const s = gl.createShader(type);
      gl.shaderSource(s, text); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    });
    gl.bindAttribLocation(p, 0, 'p');
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    return p;
  };
  const trace = program(common + source('trace.glsl'));
  const own = (f) => fs.readFileSync(path.join(__dirname, f), 'utf8');
  const pictures = job.pictures.map((f) => { // one program for each effect the show uses
    try {
      return program(common + own('shared.glsl') + fs.readFileSync(f, 'utf8') + own('main.glsl'));
    } catch (e) {
      throw new Error(`${f}: ${e.message}`);
    }
  });
  const over = program(common + own('shared.glsl') + own('over.glsl'));
  const finish = program(common + source('finish.glsl'));

  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);

  const texture = (w, h, internal, format, type, filter, data = null) => {
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, internal, w, h, 0, format, type, data);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, filter);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, filter === gl.NEAREST ? gl.NEAREST : gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return t;
  };
  const target = (textures) => {
    const f = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, f);
    textures.forEach((t, i) => gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0 + i, gl.TEXTURE_2D, t, 0));
    gl.drawBuffers(textures.map((_, i) => gl.COLOR_ATTACHMENT0 + i));
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error('framebuffer');
    return f;
  };
  const w = W * SS, h = H * SS;
  const gbuffer = () => [0, 1, 2].map(() => texture(w, h, gl.RGBA32F, gl.RGBA, gl.FLOAT, gl.NEAREST));
  const live = gbuffer(), rest = gbuffer();
  const liveTarget = target(live), restTarget = target(rest);
  const light = texture(w, h, gl.RGBA16F, gl.RGBA, gl.HALF_FLOAT, gl.LINEAR_MIPMAP_LINEAR);
  const lightTarget = target([light]);
  const [from, to] = [0, 1].map(() => texture(w, h, gl.RGBA16F, gl.RGBA, gl.HALF_FLOAT, gl.NEAREST)); // both sides of a transition
  const fromTarget = target([from]), toTarget = target([to]);
  const out = texture(W, H, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, gl.NEAREST);
  const outTarget = target([out]);
  const boxes = texture(n, 3, gl.RGBA32F, gl.RGBA, gl.FLOAT, gl.NEAREST);

  const extraRows = 512; // ALL_DATA in build.py
  const extra = texture(extraRows, 1, gl.RGBA32F, gl.RGBA, gl.FLOAT, gl.NEAREST);
  const gone = texture(n, 1, gl.RGBA32F, gl.RGBA, gl.FLOAT, gl.NEAREST);
  const rawExtra = fs.readFileSync(job.extra);
  const extras = new Float32Array(rawExtra.buffer, rawExtra.byteOffset, rawExtra.byteLength / 4);

  const S = job.footage_size, footage = texture(S, S, gl.R8, gl.RED, gl.UNSIGNED_BYTE, gl.LINEAR);
  const reel = job.footage ? fs.openSync(job.footage, 'r') : null, still = Buffer.alloc(S * S);
  let showing = -1;
  const setFootage = (k) => { // one picture of old film, see footage.py
    if (k < 0 || k === showing) return;
    fs.readSync(reel, still, 0, S * S, k * S * S);
    gl.bindTexture(gl.TEXTURE_2D, footage);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, S, S, gl.RED, gl.UNSIGNED_BYTE, still);
    showing = k;
  };

  const setBoxes = (pose) => { // pose: x y z solid, quaternion, half, settled per cube
    gl.bindTexture(gl.TEXTURE_2D, boxes);
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, n, 3, gl.RGBA, gl.FLOAT, pose);
  };
  const use = (p, fbo, vw, vh, textures, values) => {
    gl.useProgram(p);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.viewport(0, 0, vw, vh);
    Object.entries(textures).forEach(([name, t], i) => {
      gl.activeTexture(gl.TEXTURE0 + i);
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.uniform1i(gl.getUniformLocation(p, name), i);
    });
    Object.entries({
      eye: stage.projector, image: [stage.imageW, stage.imageH, stage.imageY, stage.imageZ],
      cell: stage.cell, backY: stage.back, setHeight: stage.height, booth: stage.booth, ...values,
    }).forEach(([name, v]) => {
      const at = gl.getUniformLocation(p, name);
      if (at === null) return;
      if (Array.isArray(v)) gl[`uniform${v.length}f`](at, ...v); else gl.uniform1f(at, v);
    });
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };

  const raw = fs.readFileSync(job.poses);
  const poses = new Float32Array(raw.buffer, raw.byteOffset, raw.byteLength / 4);
  const stride = n * 12;
  setBoxes(poses.subarray(0, stride)); // the first pose is the set at rest
  use(trace, restTarget, w, h, { boxes }, {});

  let encoder = null;
  let ended = null;
  if (!job.stills) {
    encoder = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', `${W}x${H}`,
      '-r', String(job.fps), '-i', '-', '-vf', 'vflip,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
      '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
      ...job.codec, '-movflags', '+faststart', job.out], { stdio: ['pipe', 'inherit', 'pipe'] });
    encoder.stderr.on('data', (d) => console.log(String(d)));
    ended = once(encoder, 'close');
  }
  const pixels = new Uint8Array(W * H * 4);
  const started = performance.now();
  let shown = 0;
  for (let i = 0; i < job.frames.length; i += 1) {
    const { pose, to: next, over: way, film, ...first } = job.frames[i];
    setFootage(film);
    if (pose !== shown) {
      shown = pose;
      const at = pose * stride;
      setBoxes(poses.subarray(at, at + stride));
      if (!job.side && pose) use(trace, liveTarget, w, h, { boxes }, {});
    }
    const g = pose && !job.side ? live : rest;
    const draw = ({ picture, extra: at, ...values }, where) => {
      if (at >= 0) {
        gl.bindTexture(gl.TEXTURE_2D, extra);
        gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, extraRows, 1, gl.RGBA, gl.FLOAT, extras.subarray(at * extraRows * 4, (at + 1) * extraRows * 4));
      }
      use(pictures[picture], where, w, h, { boxes, home: g[0], facing: g[1], place: g[2], real: rest[0], extra, footage },
        { ...values, side: job.side ? 1 : 0 });
    };
    if (next) {
      draw(first, fromTarget);
      draw(next, toTarget);
      const row = new Float32Array(n * 4);
      for (let k = 0; k < n; k += 1) row[k * 4] = way[k];
      gl.bindTexture(gl.TEXTURE_2D, gone);
      gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, n, 1, gl.RGBA, gl.FLOAT, row);
      use(over, lightTarget, w, h, { boxes, home: g[0], facing: g[1], place: g[2], from, to, gone },
        { time: first.time, colour_: way.slice(n), noir: first.noir, side: job.side ? 1 : 0 });
    } else draw(first, lightTarget);
    gl.bindTexture(gl.TEXTURE_2D, light);
    gl.generateMipmap(gl.TEXTURE_2D);
    use(finish, outTarget, W, H, { light, real: rest[0] }, { ss: SS, side: job.side ? 1 : 0 });
    gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
    if (gl.getError()) throw new Error(`GPU error in ${job.pictures[first.picture]}`);
    if (job.stills) fs.writeFileSync(job.stills[i], pixels);
    else if (!encoder.stdin.write(Buffer.from(pixels))) await once(encoder.stdin, 'drain');
    if (i % 60 === 0) await new Promise((r) => { setTimeout(r, 0); });
  }
  if (encoder) {
    encoder.stdin.end();
    const [code] = await ended;
    if (code) throw new Error(`ffmpeg failed (${code})`);
  }
  const s = (performance.now() - started) / 1000;
  console.log(`${path.basename(job.out)}: ${job.frames.length} frames in ${s.toFixed(1)} s`);
}
