// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* The look of the 3-D view (config `look`: simple, metal or full), its full-render light, and the export of pictures and turntable videos.
   view3d.js calls before(), idle(), stop() and paint(). A frame for export is the mean of several renders with a jittered camera and key light,
   which gives smooth edges, soft shadows and focus blur. Result colours are never lit by any of this and never blurred. */
(function (C) {
  const { H, A, q } = C, V = C.view3d, { program, buf, mul, ortho, lookAt, CLIP } = V.gl;
  const L = V.looks = {}, TAU = Math.PI * 2;
  const NAMES = [['simple', 'Simple view'], ['metal', 'Metal'], ['full', 'Full render']];
  const look = L.look = () => (engine.cfg && engine.cfg.look) || 'metal';
  const full = () => look() === 'full';
  const viewers = () => [V.stageView(), V.resView()].filter(S => S && S.alive);
  L.set = v => { if (v === look()) return; engine.display('look', v === 'metal' ? null : v); refresh(); };
  const refresh = () => {
    viewers().forEach(S => { S.root.classList.toggle('v3full', full()); for (const s of S.root.querySelectorAll('[data-look]')) s.value = look(); S.invalidate(); });
    const box = q('#mediaLook'); if (box) box.value = look(); if (C.renderTree) C.renderTree();
  };
  L.select = id => '<select class="v3sel" aria-label="Look of the 3-D view, pictures and videos" data-look="1"' + (id ? ' id="' + id + '"' : '') + '>' + NAMES.map(n => '<option value="' + n[0] + '"' + (n[0] === look() ? ' selected' : '') + '>' + n[1] + '</option>').join('') + '</select>';

  /* ---- light and floor of the full render ---- */
  const VS = 'attribute vec3 aP;uniform mat4 uMVP;uniform vec3 uShift;varying vec3 vW;void main(){vW=aP+uShift;gl_Position=uMVP*vec4(vW,1.0);}';
  const PACK = 'vec4 pack(float z){vec4 e=fract(z*vec4(1.0,255.0,65025.0,16581375.0));return e-e.yzww*vec4(1.0/255.0,1.0/255.0,1.0/255.0,0.0);}';
  const FSZ = 'precision highp float;varying vec3 vW;' + CLIP + PACK + 'void main(){if(clipped(vW))discard;gl_FragColor=pack(gl_FragCoord.z);}';
  const FSF = 'precision highp float;varying vec3 vW;uniform mat4 uLMVP;uniform sampler2D uSM;uniform vec2 uC;uniform float uR;uniform float uStr;'
    + 'void main(){vec3 p=(uLMVP*vec4(vW,1.0)).xyz*0.5+0.5;float lit=1.0;if(p.x>0.0&&p.x<1.0&&p.y>0.0&&p.y<1.0){float s=0.0;for(int i=0;i<4;i++){vec2 o=(vec2(mod(float(i),2.0),floor(float(i)/2.0))-0.5)/256.0;'
    + 's+=step(p.z-0.003,dot(texture2D(uSM,p.xy+o),vec4(1.0,1.0/255.0,1.0/65025.0,1.0/16581375.0)));}lit=s/4.0;}'
    + 'float d=length((vW.xz-uC)/uR),pool=smoothstep(1.0,0.1,d);gl_FragColor=vec4(vec3(0.12,0.145,0.195)*(0.55+0.45*lit),pool*(0.75+0.1*(1.0-lit))*uStr);}';
  const SIZE = 2048;
  const init = S => {
    const gl = S.gl; if (S.lk && S.lk.gl === gl) return S.lk;
    const tex = gl.createTexture(), fbo = gl.createFramebuffer(), rb = gl.createRenderbuffer(); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, SIZE, SIZE, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.bindRenderbuffer(gl.RENDERBUFFER, rb); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, SIZE, SIZE);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, rb); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.activeTexture(gl.TEXTURE0);
    return S.lk = { gl, tex, fbo, depth: program(gl, VS, FSZ, ['aP']), floor: program(gl, VS, FSF, ['aP']), quad: buf(gl, gl.ARRAY_BUFFER, new Float32Array(12), gl.DYNAMIC_DRAW) };
  };
  /* key light: fixed to the camera's bearing, so it turns with a turntable while the floor shadow stays under the engine. Returned in world axes. */
  const keyDir = S => {
    const az = S.cam.yaw - 0.6 + (S.lj ? S.lj[0] : 0), el = 0.9 + (S.lj ? S.lj[1] : 0);
    return [Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)];
  };
  /* uniforms of the main program, and in the full look the shadow map and the floor. Runs before the solids are drawn. */
  L.before = (S, m, list) => {
    const gl = S.gl, P = S.P.main, on = full() && S.kind !== 'views'; S.root.classList.toggle('v3full', on || !!(S.bu && S.bu.dark)); let key = [-0.45, 0.62, 0.64], lm = null;
    if (on) {
      const k = init(S), g = S.g, R = Math.max(g.rmax, ...Object.values(S.fitCache || {}).map(e => e.reach)), c = [(g.x0 + g.x1) / 2, 0, 0], W = keyDir(S);
      const r = 1.15 * Math.hypot((g.x1 - g.x0) / 2 + 30, 1.6 * R);
      lm = mul(ortho(r, r, 0, 4 * r), lookAt([c[0] + W[0] * 2 * r, W[1] * 2 * r, W[2] * 2 * r], c, [0, 1, 0]));
      const M = m.V; key = [0, 1, 2].map(i => M[i] * W[0] + M[4 + i] * W[1] + M[8 + i] * W[2]);
      gl.bindFramebuffer(gl.FRAMEBUFFER, k.fbo); gl.viewport(0, 0, SIZE, SIZE); gl.disable(gl.BLEND); gl.clearColor(1, 1, 1, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.useProgram(k.depth.p); S.setUniforms(k.depth, { MVP: lm }); S.drawSet(k.depth, list.filter(d => !d.tr), m, true);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight); gl.enable(gl.BLEND); gl.clearColor(0, 0, 0, 0);
      gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, k.tex); gl.activeTexture(gl.TEXTURE0);
      if (S.cam.pitch > 0) {
        const y = -1.3 * R, h = 2.2 * (g.x1 - g.x0);
        gl.useProgram(k.floor.p); gl.disableVertexAttribArray(1); gl.disableVertexAttribArray(2);
        gl.bindBuffer(gl.ARRAY_BUFFER, k.quad); gl.bufferSubData(gl.ARRAY_BUFFER, 0, new Float32Array([c[0] - h, y, -h, c[0] + h, y, -h, c[0] - h, y, h, c[0] + h, y, h]));
        gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
        gl.uniformMatrix4fv(k.floor.u.uMVP, false, m.MVP); gl.uniformMatrix4fv(k.floor.u.uLMVP, false, lm); gl.uniform1i(k.floor.u.uSM, 1); gl.uniform2f(k.floor.u.uC, c[0], 0); gl.uniform1f(k.floor.u.uR, 0.75 * (g.x1 - g.x0) + 2 * R); gl.uniform1f(k.floor.u.uStr, Math.max(0, Math.min(1, (S.cam.pitch - 0.08) / 0.3)));      // seen nearly edge on, the floor would be a dark bar
        gl.depthMask(false); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.depthMask(true);
      }
    }
    gl.useProgram(P.p); gl.uniform3fv(P.u.uKey, key); gl.uniform1f(P.u.uFull, on ? 1 : 0); gl.uniform1i(P.u.uSM, 1); if (lm) gl.uniformMatrix4fv(P.u.uLMVP, false, lm);
  };
  L.paint = (x, w, h) => {
    const g = x.createRadialGradient(w / 2, h * 0.42, 0, w / 2, h * 0.42, Math.hypot(w, h) * 0.6); g.addColorStop(0, '#1b222d'); g.addColorStop(0.5, '#090c12'); g.addColorStop(1, '#020304');
    x.fillStyle = g; x.fillRect(0, 0, w, h);
  };

  /* ---- many renders into one picture ---- */
  const halton = (i, b) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
  const BLUR = { off: 0, soft: 0.012, strong: 0.03 };
  L.opt = { focus: 'soft', framing: 'fit', whole: true };
  const jitter = (S, i) => {
    const r = Math.sqrt(halton(i, 2)), a = TAU * halton(i, 3), ap = i && full() && S.shiny() && !S.cam.ortho ? BLUR[L.opt.focus] * S.cam.dist * r : 0, dx = ap * Math.cos(a), dy = ap * Math.sin(a);
    const jx = i ? halton(i, 5) - 0.5 : 0, jy = i ? halton(i, 7) - 0.5 : 0;
    S.lj = i ? [(halton(i, 11) - 0.5) * 0.22, (halton(i, 13) - 0.5) * 0.22] : null;
    S.tweak = m => {      // the eye moves over the aperture and the frustum is sheared so that the plane through the target stays put
      const Vm = Float32Array.from(m.V), P = Float32Array.from(m.P), W = S.canvas.width, Hh = S.canvas.height;
      Vm[12] -= dx; Vm[13] -= dy;
      if (S.cam.ortho) { P[12] += 2 * jx / W; P[13] += 2 * jy / Hh; } else { P[8] += -dx * P[0] / S.cam.dist - 2 * jx / W; P[9] += -dy * P[5] / S.cam.dist - 2 * jy / Hh; }
      return { V: Vm, P, MVP: mul(P, Vm), eye: m.eye };
    };
  };
  /* render sample i of n and fold it into the running mean on the 2-D canvas `to` */
  const sample = (S, to, i, bg) => {
    jitter(S, i); try { S.draw(); } finally { S.tweak = null; S.lj = null; }
    const x = to.getContext('2d'); if (!S.tmp) S.tmp = document.createElement('canvas'); const t = S.tmp; if (t.width !== to.width || t.height !== to.height) { t.width = to.width; t.height = to.height; }
    const tx = t.getContext('2d'); tx.clearRect(0, 0, t.width, t.height); bg(tx, t.width, t.height); tx.drawImage(S.canvas, 0, 0, t.width, t.height);
    x.globalAlpha = 1 / (i + 1); x.drawImage(t, 0, 0); x.globalAlpha = 1;
  };
  const backdrop = (x, w, h) => {
    if (full() || L.dark) return L.paint(x, w, h);
    const g = x.createLinearGradient(0, 0, 0, h); g.addColorStop(0, C.cv('--body-top')); g.addColorStop(0.45, C.cv('--body-mid')); g.addColorStop(0.82, '#9fb2cc'); g.addColorStop(1, C.cv('--body-bot')); x.fillStyle = g; x.fillRect(0, 0, w, h);
  };

  /* ---- the full look on screen: once the view is still, it sharpens into the finished picture ---- */
  L.stop = S => { clearTimeout(S.still); cancelAnimationFrame(S.accRaf); if (S.acc) S.acc.hidden = true; };
  L.idle = S => {
    L.stop(S); if (!full() || S.st.turn || S.st.flow || S.rec) return;
    S.still = setTimeout(() => {
      if (!S.alive || !S.root.isConnected || S.shot) return;
      const a = S.acc || (S.acc = document.createElement('canvas')); if (!a.isConnected) { a.className = 'v3acc'; S.canvas.after(a); }
      a.width = S.canvas.width; a.height = S.canvas.height; let i = 0; const lod = S.lodUntil; if (lod > performance.now()) return L.idle(S);
      const step = () => { if (!S.alive || !S.root.isConnected || S.shot) return; sample(S, a, i, backdrop); a.hidden = false; if (++i < 16) S.accRaf = requestAnimationFrame(step); };
      step();
    }, 250);
  };

  /* ---- export ---- */
  const tick = () => new Promise(r => setTimeout(r, 0));
  class Stopped extends Error { }
  /* hold the viewer at w x h for an export, with the camera framed for it; returns the function that puts everything back */
  const hold = (S, w, h, turn) => {
    const cam = Object.assign({}, S.cam, { target: [...S.cam.target] }), cut = [S.st.axial, S.st.cross], cur = A.cursor, asp = S.size()[0] / S.size()[1];
    L.stop(S); S.shot = [w, h]; S.canvas.style.pointerEvents = 'none'; S.lodUntil = 0; A.cursor = null; if (L.opt.whole) { S.st.axial = false; S.st.cross = false; }
    if (L.opt.framing === 'fit') {
      let d = 0; const yaw = S.cam.yaw;
      for (let i = 0; i < (turn ? 24 : 1); i++) { S.cam.yaw = yaw + TAU * i / 24; S.fit(); d = Math.max(d, S.cam.dist); }
      S.cam.yaw = yaw; S.fit(); S.cam.dist = d;
    } else if (asp > w / h) S.cam.dist *= asp * h / w;
    return () => { S.canvas.style.pointerEvents = ''; S.shot = null; S.cam = cam; [S.st.axial, S.st.cross] = cut; A.cursor = cur; S.capKey = null; S.invalidate(); };
  };
  const still = async (S, out, n, job) => { for (let i = 0; i < n; i++) { if (job.stop) throw new Stopped(); sample(S, out, i, backdrop); job.on && job.on(i + 1, n, out); await tick(); } };
  const legend = (S, out) => {      // a field needs its scale in the picture
    const F = S.F; if (!F) return; const x = out.getContext('2d'), k = out.height / 720, nb = C.NB(), pn = C.fieldCols(F.id), bx = 24 * k, by = 24 * k;
    x.fillStyle = '#fff'; x.fillRect(bx, by, 130 * k, 224 * k); x.fillStyle = '#000'; x.font = (13 * k) + 'px Verdana,sans-serif'; x.fillText(F.name, bx + 8 * k, by + 18 * k); x.font = (11 * k) + 'px Verdana,sans-serif';
    for (let i = 0; i < nb; i++) { x.fillStyle = pn[nb - 1 - i]; x.fillRect(bx + 8 * k, by + (28 + i * 168 / nb) * k, 16 * k, 168 / nb * k + 0.6 * k); }
    x.fillStyle = '#000'; for (let i = 0; i <= 12; i++) x.fillText(S.fmtField(F.lo + (F.hi - F.lo) * (12 - i) / 12), bx + 32 * k, by + (32 + i * 14) * k); x.fillText(F.unit || '', bx + 8 * k, by + 214 * k);
  };
  const newCanvas = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
  const png = c => new Promise((r, j) => c.toBlob(b => (b ? r(b) : j(new Error('This browser could not write a picture of this size.'))), 'image/png'));
  /* a PNG, 3840 x 2160 by default */
  L.picture = async (S, job = {}, o = {}) => {
    const w = o.w || 3840, h = o.h || 2160, out = newCanvas(w, h), back = hold(S, w, h, false);
    try {
      await still(S, out, o.samples || (full() ? 32 : 8), job);
      if (S.canvas.width !== S.gl.drawingBufferWidth || S.canvas.height !== S.gl.drawingBufferHeight) throw new Error('This graphics card cannot draw ' + w + ' x ' + h + '.');
      legend(S, out); return await png(out);
    } finally { back(); }
  };
  let empty = [];      // formats the browser says it records and then writes nothing in (WebKit with H.264 High)
  const types = () => videoTypes().filter(t => !empty.includes(t));
  L.videoType = () => types()[0] || null;
  /* frames held as pictures, played into the recorder at the true frame rate */
  const play = async (out, frames, fps, job) => {
    for (let type; (type = L.videoType());) { const b = await playAs(type, out, frames, fps, job); if (b.size > 1000) return b; empty.push(type); }
    empty = []; throw new Error('the recording is empty. The 4K picture still works.');
  };
  const playAs = async (type, out, frames, fps, job) => {
    const x = out.getContext('2d'), n = frames.length, load = f => (f < n ? createImageBitmap(frames[f]) : null); let next = load(0);
    const draw = async f => { const b = await next; x.drawImage(b, 0, 0); b.close(); next = load(f + 1); };      // the next frame is decoded during the wait
    x.drawImage(await next, 0, 0);
    const mr = new MediaRecorder(out.captureStream(2 * fps), { mimeType: type, videoBitsPerSecond: 16e6 }), chunks = [], done = new Promise(r => { mr.onstop = r; });
    mr.ondataavailable = e => e.data.size && chunks.push(e.data); mr.start();
    const t0 = performance.now(); next = load(0);
    try {
      for (let f = 0; f < n; f++) {      // the stream takes twice our rate: at our own rate Firefox drops a third of the frames, and with none given WebKit falls behind
        if (job.stop) throw new Stopped(); await draw(f); job.on && job.on(f + 1, n, out, 'Recording frame');
        await new Promise(r => setTimeout(r, Math.max(0, t0 + (f + 1) * 1000 / fps - performance.now())));
      }
      job.speed = n * 1000 / fps / (performance.now() - t0);
    } finally { mr.stop(); await done; }
    return new Blob(chunks, { type: type.split(';')[0] });
  };
  /* a computer that cannot draw the frames in time stretches the video, and any time scale written on it is then wrong */
  L.slow = job => (job.speed < 0.95 ? '. This computer could not keep up, so it plays at ' + Math.round(100 * job.speed) + ' % of its proper speed' : '');
  /* a video of n frames that `render(i)` draws on `out`: all drawn first, however long that takes, then recorded */
  L.record = async (out, n, fps, render, job = {}) => {
    if (!L.videoType()) throw new Error('This browser cannot record video.');
    const frames = [];
    for (let f = 0; f < n; f++) { if (job.stop) throw new Stopped(); render(f); frames.push(await new Promise(r => out.toBlob(r, 'image/jpeg', 0.95))); job.on && job.on(f + 1, n, out, 'Rendering frame'); }
    return play(out, frames, fps, job);
  };
  /* one full turn. Every frame is rendered first, however long that takes, then played into the recorder at the true frame rate. */
  L.video = async (S, job = {}, o = {}) => {
    const type = L.videoType(); if (!type) throw new Error('This browser cannot record video. The 4K picture still works.');
    const w = o.w || 1920, h = o.h || 1080, fps = o.fps || 30, n = o.frames || 240, ns = o.samples || (full() ? 12 : 4), out = newCanvas(w, h), frames = [], back = hold(S, w, h, true);
    try {      // the view stays held while recording: a redraw on screen would stall the recorder
      const yaw = S.cam.yaw;
      for (let f = 0; f < n; f++) {
        if (o.frame) o.frame(f, yaw); else S.cam.yaw = yaw - TAU * f / n; out.getContext('2d').clearRect(0, 0, w, h); await still(S, out, ns, { get stop() { return job.stop; } }); legend(S, out); if (o.overlay) o.overlay(out);
        frames.push(await new Promise(r => out.toBlob(r, 'image/jpeg', 0.95))); job.on && job.on(f + 1, n, out, 'Rendering frame');
      }
      return await play(out, frames, fps, job);
    } finally { back(); }
  };

  /* ---- the export panel in the view ---- */
  const fileName = ext => ((engine.cfg && engine.cfg.name) || 'engine').replace(/[^\w.-]+/g, '_') + '_' + look() + '.' + ext;
  L.panel = (S, open) => {
    let p = S.exp; if (!p) { p = S.exp = document.createElement('div'); p.className = 'v3panel v3exp'; p.hidden = true; S.root.appendChild(p); }
    if (open === undefined) open = p.hidden; if (!open) { if (S.job) S.job.stop = true; p.hidden = true; return; }
    if (S.st.panel) S.act('panel');
    const type = L.videoType(), sel = (k, label, list) => '<label class="v3r"><span>' + label + '</span><select class="v3sel" data-exo="' + k + '">' + list.map(o => '<option value="' + o[0] + '"' + (L.opt[k] === o[0] ? ' selected' : '') + '>' + o[1] + '</option>').join('') + '</select></label>';
    p.hidden = false;
    p.innerHTML = '<div class="v3h">Picture and video</div><label class="v3r"><span>Look</span>' + L.select() + '</label>'
      + sel('focus', 'Focus blur', [['off', 'Off'], ['soft', 'Soft'], ['strong', 'Strong']]) + sel('framing', 'Framing', [['fit', 'Whole engine'], ['screen', 'As on screen']])
      + '<label class="v3l"><input type="checkbox" data-exo="whole"' + (L.opt.whole ? ' checked' : '') + '> Without the cuts</label>'
      + '<div class="v3g"><button class="v3b" data-ex="png">4K picture</button><button class="v3b" data-ex="video"' + (type ? '' : ' disabled') + '>1080p turntable</button><button class="v3b" data-ex="build"' + (type && V.build ? '' : ' disabled') + '>Build-up video</button><button class="v3b" data-ex="stop" hidden>Cancel</button></div>'
      + '<div class="v3g"><button class="v3b" data-bu="open">Play the build-up</button></div>'
      + '<canvas class="v3prev" width="320" height="180" hidden></canvas><progress class="v3prog" max="1" value="0" hidden></progress>'
      + '<div class="v3note" role="status">' + (type ? 'Video is ' + (/mp4/.test(type) ? 'MP4' : 'WebM, the format this browser can write') + ', 8 s for the turntable and 30 s for the build-up. Keep this window in front while it records.' : 'This browser cannot record video.') + ' Focus blur is used in the full render of the Plain view only.</div>';
  };
  /* a picture of the plain view shows the finished engine, so it waits until that is drawn */
  const finished = async (S, job, note) => {
    const whole = S.whole; S.whole = L.opt.whole;
    try { while (C.HERO && S.hero() && !C.HERO.settled()) { if (job.stop) throw new Stopped(); C.HERO.meshes(() => S.invalidate()); note.textContent = C.HERO.caption() + '. The export starts when it is ready.'; await new Promise(r => setTimeout(r, 250)); } }
    finally { S.whole = whole; }
  };
  const run = async (S, kind) => {
    if (S.job || !S.g) return; const p = S.exp, note = q('.v3note', p), bar = q('.v3prog', p), prev = q('.v3prev', p), job = S.job = { stop: false };
    const busy = v => { p.querySelectorAll('button,select,input').forEach(e => { e.disabled = e.dataset.ex !== 'stop' && v; }); q('[data-ex="stop"]', p).hidden = !v; bar.hidden = !v; };
    busy(true); prev.hidden = false; let last = 0;
    job.on = (i, n, canvas, what) => {
      const phase = what || 'Rendering pass', part = what === 'Recording frame' ? 0.75 + 0.25 * i / n : what ? 0.75 * i / n : i / n; bar.value = part; note.textContent = phase + ' ' + i + ' of ' + n;
      if (performance.now() - last > 100 || i === n) { last = performance.now(); prev.getContext('2d').drawImage(canvas, 0, 0, 320, 180); }
    };
    try {
      if (kind !== 'build') await finished(S, job, note);
      const blob = await (kind === 'png' ? L.picture(S, job) : kind === 'build' ? V.build.video(S, job) : L.video(S, job)), name = fileName(kind === 'png' ? 'png' : /mp4/.test(blob.type) ? 'mp4' : 'webm').replace(/(?=\.\w+$)/, kind === 'build' ? '_buildup' : '');
      saveBlob(blob, name); L.last = blob; note.textContent = 'Saved ' + name + ', ' + (blob.size / 1e6).toFixed(1) + ' MB' + L.slow(job);
    } catch (e) { note.textContent = e instanceof Stopped ? 'Cancelled. Nothing was saved.' : 'Not saved: ' + e.message; }
    S.job = null; busy(false); const v = q('[data-ex="video"]', p); if (v && !L.videoType()) v.disabled = true;
  };
  /* from the Make stage: bring up the 3-D view with the panel open */
  const openPanel = () => { if (A.view !== '3d') C.setView('3d'); else C.drawView(); const S = V.stageView(); if (S) L.panel(S, true); return S; };
  C.MEDIA = { html: () => C.card('sec-media', 'make-media', 'Pictures and video', 'the look of the 3-D view, and export', '<label class="v3r"><span>Look</span>' + L.select('mediaLook') + '</label><div class="act"><button class="bt sm def" id="mediaOpen">Export a picture or video</button><button class="bt sm" id="mediaBuild">Play the build-up</button></div><div class="hint">One 4K picture or a 1080p turntable of the open design, as the Plain view shows it or coloured by the field chosen there. The build-up shows the engine appearing piece by piece with the coolant flowing through it, and saves as a 30 s video from its own bar. The look is saved with the design.</div>' + (C.HERO ? C.HERO.html() : '')) };
  C.branch('9.12', { act: { label: 'Export a picture or video', run: openPanel }, key: () => NAMES.find(n => n[0] === look())[1].toLowerCase(), st: () => ['idle', ''] });
  document.addEventListener('click', e => {
    if (e.target.closest('#mediaOpen')) return void openPanel();
    const b = e.target.closest('[data-ex]'); if (!b) return; const S = viewers().find(v => v.root.contains(b)); if (!S) return;
    if (b.dataset.ex === 'stop') { if (S.job) S.job.stop = true; } else run(S, b.dataset.ex);
  });
  document.addEventListener('change', e => {
    const d = e.target.dataset; if (!d) return; if (d.look) L.set(e.target.value);
    if (d.exo) L.opt[d.exo] = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
  });
  engine.on('edit', () => setTimeout(refresh, 0)); engine.on('load', () => setTimeout(refresh, 0));
})(CAE);
