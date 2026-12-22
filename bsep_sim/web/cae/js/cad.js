// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: Make > CAD parts. The printable parts built from the open design with PicoGK (server tasks cad_tree, cad_part and cad_surfaces, server/cad_tasks.py):
   the part list, build one or all with progress and cancel, the built mesh in 3-D with two cuts, its check rows, the STL, and the mesh folder.
   Opened through C.natPages (studies.js). The WebGL helpers come from view3d.js (C.view3d.gl). */
(function (C) {
  const { q, qa, H, GL, A, cap, cv } = C;
  const S = C.cad = { voxel: '', sel: null, res: {}, key: null, queue: [], now: null, msg: '', view: null, cut: true, ang: 0, zc: 1, marks: true, over: false, surf: null, surfBusy: false };
  const TID = 'cad-tree', TASK = 'cad_part';
  const open = () => A.emb && A.emb.page === 'cad' && q('#cadList');
  const prm = () => (S.voxel ? { voxel: +S.voxel } : {});
  const info = () => { const t = A.tk[TID]; return t && t.d && t.key === engine.key() + JSON.stringify(prm()) ? t.d : null; };
  const nodes = () => (info() ? info().nodes : []);
  const nodeOf = n => nodes().find(x => x.name === n) || null;
  const mb = b => (b >= 1e9 ? fmt(b / 1e9, 2) + ' GB' : fmt(b / 1e6, 1) + ' MB');
  const off = n => (n.group === 'injector' && info().injector_note ? info().injector_note : null);      // why this part cannot be built, or null

  /* results belong to one design and one resolution: anything else is dropped */
  const sync = () => {
    const k = engine.key() + JSON.stringify(prm()); if (S.key !== k) { S.key = k; S.res = {}; S.surf = null; S.msg = S.now ? S.msg : ''; }
    const d = info(); if (d) { for (const n in d.held) if (!S.res[n]) S.res[n] = d.held[n]; if (!S.cache) S.cache = d.cache; if (!nodeOf(S.sel)) S.sel = (d.nodes.find(n => S.res[n.name]) || d.nodes[0]).name; }
  };
  const ready = () => { const d = info(); return !!d && d.toolchain.ok && !d.problems.length; };

  /* ---------------- build queue: one part at a time, each result shown as it lands ---------------- */
  const run = async names => {
    if (S.now || !ready()) return; const key = engine.key(); S.queue = names.slice(); S.msg = '';
    while (S.queue.length) {
      const n = S.now = S.queue.shift(), lab = nodeOf(n) ? nodeOf(n).label : n; S.sel = n; render();
      const job = C.jobStart('CAD: ' + lab, 'make', () => engine.cancel(TASK), TASK);
      try {
        const r = await engine.run(TASK, Object.assign({ part: n }, prm()));
        if (engine.key() === key) S.res[n] = r; S.cache = r.cache; C.jobEnd(job, 'Completed');
        C.log('CAD: ' + lab + (r.cached ? ' was already built' : ' built in ' + fmt(r.seconds, 0) + ' s') + (r.ok ? ', every check passes.' : r.checks.some(c => c.state === 'fail') ? ', a check fails.' : ', some checks could not be made.'), r.ok ? 'k' : 'w');
        if (engine.key() !== key && S.queue.length) { S.queue = []; S.msg = 'The design changed, so the remaining parts were not built.'; }
      } catch (e) {
        const stop = e && e.superseded; S.queue = []; S.msg = stop ? lab + ' was cancelled.' : lab + ' was not built. ' + e.message; S.bad = !stop; C.jobEnd(job, 'Aborted', stop ? '' : e.message); C.log('CAD: ' + S.msg, stop ? 'w' : 'e');
      }
      S.now = null;
    }
    render();
  };

  /* ---------------- page parts ---------------- */
  const top = () => {
    const t = A.tk[TID], d = info(); if (t && t.err) return '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; if (!d) return C.waitBox(GL.running + ' Reading the parts of this design', 'lines');
    let h = d.toolchain.missing.map(m => '<div class="banner bad">' + GL.need + '<span><b>' + H(m.what) + ' is missing.</b> ' + H(m.fix) + '</span></div>').join('');
    if (d.problems.length) h += '<div class="banner bad">' + GL.need + '<span>The parts of this design cannot be drawn: ' + H(d.problems.join('; ')) + '.</span></div>';
    if (d.toolchain.note && d.toolchain.ok) h += '<div class="banner">' + GL.need + '<span>' + H(d.toolchain.note) + '</span></div>';
    if (S.msg) h += '<div class="banner' + (S.bad ? ' bad' : '') + '">' + (S.bad ? GL.fail : GL.warn) + '<span>' + H(S.msg) + '</span></div>';
    return h;
  };
  const state = n => {
    const r = S.res[n.name], o = off(n); if (S.now === n.name) return GL.running + ' Building'; if (S.queue.includes(n.name)) return GL.idle + ' Waiting'; if (o) return '<span title="' + H(o) + '">' + GL.off + ' Not available</span>';
    if (!r) return GL.idle + ' Not built'; const f = r.checks.filter(c => c.state === 'fail').length, u = r.checks.filter(c => c.state === 'not checked').length; return f ? GL.fail + ' ' + f + ' of ' + r.checks.length + ' fail' : u ? GL.warn + ' ' + u + ' of ' + r.checks.length + ' not checked' : GL.pass + ' Checks pass';
  };
  const list = () => {
    const d = info(); if (!d) return ''; const no = S.now || !ready() ? ' disabled' : '';
    const vx = [['', 'Default for each part'], ['0.3', C.mmT(0.3, 1)], ['0.4', C.mmT(0.4, 1) + ', quick look']];
    let h = '<div class="act"><button class="bt sm def" data-cad="all"' + no + '>Build all</button><button class="bt sm" data-cad="one"' + no + '>Build selected</button><label class="cad-vx">Voxel size <select id="cadVx"' + (S.now ? ' disabled' : '') + '>' + vx.map(v => '<option value="' + v[0] + '"' + (v[0] === S.voxel ? ' selected' : '') + '>' + v[1] + '</option>').join('') + '</select></label></div>';
    if (S.now) h += C.progBox(TASK, (nodeOf(S.now) || {}).label + (S.queue.length ? ', then ' + S.queue.length + ' more' : ''));
    h += '<table class="q cad-t">';
    d.groups.forEach(g => {
      h += '<tr class="gh"><th>' + H(g.label) + '</th><th>Voxel</th><th>State</th></tr>';
      d.nodes.filter(n => n.group === g.name).forEach(n => { h += '<tr data-cadsel="' + n.name + '" tabindex="0" class="' + (n.name === S.sel ? 'on' : '') + '"' + (n.name === S.sel ? ' aria-current="true"' : '') + ' title="' + H(n.what) + '"><td class="sy">' + H(n.label) + '</td><td class="v">' + C.mmT(S.voxel ? +S.voxel : n.voxel_mm, 2) + '<u></u></td><td class="cad-st">' + state(n) + '</td></tr>'; });
    });
    return h + '</table>';
  };
  const val = v => (v === true ? 'Yes' : v === false ? 'No' : v == null ? '' : typeof v === 'number' ? String(+v.toFixed(3)) : H(v));
  const checks = () => {
    const n = nodeOf(S.sel), r = S.res[S.sel]; if (!n) return ''; if (off(n)) return '<div class="empty">' + H(off(n)) + '</div>'; if (!r) return '<div class="empty">Build the part to check it</div>';
    return '<table class="q cad-c"><tr class="gh"><th>Check</th><th>Value</th><th>Limit</th><th></th></tr>' + r.checks.map(c => '<tr class="' + (c.ok ? '' : 'bad') + '"><td class="sy">' + C.wk('cad-parts', H(c.name[0].toUpperCase() + c.name.slice(1))) + '<div class="hint">' + H(c.note || '') + '</div></td><td class="v"><b>' + val(c.value) + '</b></td><td class="v">' + val(c.limit) + '</td><td class="cad-st">' + (c.state === 'not checked' ? GL.warn + ' Not checked' : !c.ok ? GL.fail + ' Fail' : c.limit == null ? GL.idle + ' For information' : GL.pass + ' Pass') + '</td></tr>').join('') + '</table>';
  };
  const facts = () => {
    const r = S.res[S.sel]; if (!r) return ''; const b = r.bbox, d = [0, 1, 2].map(i => kd('Lmm', (b[1][i] - b[0][i]) * 1e-3, U.l === 'in' ? 2 : 1));
    return '<div class="ro"><span>Size, x by y by z</span><b>' + d.join(' x ') + '</b><u>' + ku('Lmm') + '</u></div><div class="ro"><span>Metal volume</span><b>' + fmt(r.volume_mm3 / 1000, 2) + '</b><u>cm³</u></div><div class="ro"><span>Voxel size</span><b>' + kd('Lmm', r.voxel_mm * 1e-3, 3) + '</b><u>' + ku('Lmm') + '</u></div>'
      + '<div class="act"><a class="bt sm" href="' + H(r.urls.stl) + '" download>Download STL</a><a class="bt sm" href="' + H(r.urls.result) + '" download="' + H(r.config + '_' + r.node) + '_checks.json">Checks JSON</a><a class="bt sm" href="' + H(r.urls.params) + '" download="' + H(r.config) + '_picogk.json">Parameters JSON</a></div>';
  };
  const store = () => {
    const c = S.cache; if (!c) return ''; return '<div class="ro"><span>Folder</span><b class="cad-p">' + H(c.folder) + '</b></div><div class="ro"><span>Built meshes</span><b>' + c.builds + '</b><u>builds</u></div><div class="ro"><span>Size on disk</span><b>' + mb(c.bytes) + '</b></div><div class="ro"><span>Limit</span><b>' + mb(c.limit_bytes) + '</b></div>'
      + (c.other_bytes ? '<div class="ro"><span>Other files there, never removed</span><b>' + mb(c.other_bytes) + '</b></div>' : '') + '<div class="hint">Over the limit, the builds used longest ago are removed after each build. ' + H(c.setting) + ' sets the limit in GB and BSEP_CAD_OUT sets the folder. Both are read when the app starts.</div>';
  };
  const surf = () => {
    const f = S.surf; return (f && f.files ? f.files.map(x => '<div class="ro"><span><a href="' + H(x.url) + '" download>' + H(x.file) + '</a><div class="hint">' + H(x.what) + '</div></span><b>' + fmt(x.volume_mm3 / 1000, 2) + '</b><u>cm³</u></div>').join('') : '')
      + (f && f.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(f.err) + '</span></div>' : '') + '<div class="act"><button class="bt sm" data-cadsurf' + (S.surfBusy ? ' disabled' : '') + '>' + (S.surfBusy ? 'Writing' : 'Write STL files') + '</button></div>';
  };
  const writeSurf = async () => {
    if (S.surfBusy) return; const key = engine.key(); S.surfBusy = true; render(); let out;
    try { out = await engine.run('cad_surfaces', {}); S.cache = out.cache; C.log('CAD: gas, liner and channel surfaces written.', 'k'); } catch (e) { out = { err: 'The files were not written. ' + e.message }; }
    S.surfBusy = false; if (engine.key() === key) S.surf = out; render();
  };
  const render = () => {
    if (!open()) return; sync(); const set = (id, h) => { const e = q(id); if (e && e._h !== h) { e._h = h; e.innerHTML = h; } };
    set('#cadTop', top()); set('#cadList', list()); set('#cadFacts', facts()); set('#cadChecks', checks()); set('#cadStore', store()); set('#cadSurf', surf());
    const n = nodeOf(S.sel); q('#cadName').textContent = n ? n.label : ''; show();
  };

  /* ---------------- mesh viewer ---------------- */
  const VS = 'attribute vec3 aP;attribute vec3 aN;uniform mat4 uMVP;varying vec3 vN;varying vec3 vP;void main(){vN=aN;vP=aP;gl_Position=uMVP*vec4(aP,1.0);}';
  /* the mesh is closed, so where a cut opens it the back faces are the inside of the metal: they are drawn in one flat colour and read as the cut face */
  const FS = 'precision highp float;varying vec3 vN;varying vec3 vP;uniform vec3 uCol;uniform vec3 uCut;uniform vec3 uEye;uniform vec3 uUp;uniform vec3 uRight;uniform vec2 uAx;uniform float uOn;uniform float uZ;uniform float uOv;uniform float uBed;'
    + 'void main(){if(uOn>0.5&&dot(vP.xy,uAx)>0.0)discard;if(vP.z>uZ)discard;if(!gl_FrontFacing){gl_FragColor=vec4(uCut,1.0);return;}'
    + 'vec3 n=normalize(vN),c=uCol;if(uOv>0.5&&n.z<-0.02&&vP.z>uBed){float t=clamp((90.0-degrees(acos(clamp(-n.z,-1.0,1.0))))/45.0,0.0,1.0);c=t<0.5?mix(vec3(0.20,0.42,0.78),vec3(0.95,0.80,0.25),t*2.0):mix(vec3(0.95,0.80,0.25),vec3(0.80,0.12,0.10),t*2.0-1.0);}if(dot(n,uEye)<0.0)n=-n;vec3 k=normalize(uEye+0.55*uUp-0.5*uRight);float d=max(dot(n,k),0.0),s=pow(max(dot(n,normalize(k+uEye)),0.0),40.0);gl_FragColor=vec4(c*(0.34+0.72*d)+0.14*s,1.0);}';
  const hexRGB = h => { const m = /^#([0-9a-f]{6})$/i.exec(h); return m ? [0, 2, 4].map(i => parseInt(m[1].slice(i, i + 2), 16) / 255) : null; };
  class Mesh {
    constructor(host) {
      const G = C.view3d.gl; this.G = G; this.host = host; this.cam = { yaw: -0.7, pitch: 0.32, z: 1, px: 0, py: 0 };
      host.innerHTML = '<canvas class="cad-cv" tabindex="0" aria-label="Built part in 3-D. Drag to turn, shift and drag to move, scroll to zoom."></canvas><div class="cad-mk"></div><div class="cad-msg"></div>';
      this.cv = q('canvas', host); this.mk = q('.cad-mk', host); this.gl = G.makeGL(this.cv); if (!this.gl) { this.say('WebGL is not available in this browser, so the 3-D view cannot start.'); return; }
      this.P = G.program(this.gl, VS, FS, ['aP', 'aN']); let last = null; const c = this.cv, cm = this.cam;
      c.addEventListener('pointerdown', e => { last = [e.clientX, e.clientY, e.shiftKey || e.button === 1 || e.button === 2]; c.setPointerCapture(e.pointerId); });
      c.addEventListener('pointermove', e => { if (!last) return; const dx = e.clientX - last[0], dy = e.clientY - last[1]; last[0] = e.clientX; last[1] = e.clientY; if (last[2]) { const k = 2 * this.half() / c.clientHeight; cm.px -= dx * k; cm.py += dy * k; } else { cm.yaw -= dx * 0.008; cm.pitch = Math.max(-1.55, Math.min(1.55, cm.pitch + dy * 0.008)); } this.draw(); });
      ['pointerup', 'pointercancel'].forEach(n => c.addEventListener(n, () => { last = null; })); c.addEventListener('contextmenu', e => e.preventDefault());
      c.addEventListener('wheel', e => { e.preventDefault(); cm.z = Math.max(0.3, Math.min(60, cm.z * Math.exp(-e.deltaY * 0.0015))); this.draw(); }, { passive: false }); c.addEventListener('dblclick', () => this.fit());
      c.addEventListener('keydown', e => { const k = { ArrowLeft: ['yaw', 0.1], ArrowRight: ['yaw', -0.1], ArrowUp: ['pitch', 0.1], ArrowDown: ['pitch', -0.1] }[e.key]; if (k) { e.preventDefault(); cm[k[0]] = k[0] === 'pitch' ? Math.max(-1.55, Math.min(1.55, cm.pitch + k[1])) : cm.yaw + k[1]; this.draw(); } else if (e.key === '+' || e.key === '-') { cm.z *= e.key === '+' ? 1.2 : 1 / 1.2; this.draw(); } });
      this.ro = new ResizeObserver(() => this.draw()); this.ro.observe(host);
    }
    say(t) { q('.cad-msg', this.host).textContent = t; }
    half() { return (this.R || 1) * 1.05 / this.cam.z; }
    fit() { Object.assign(this.cam, { z: 1, px: 0, py: 0 }); this.draw(); }
    look(n) { const v = { iso: [-0.7, 0.32], side: [-Math.PI / 2, 0], top: [-Math.PI / 2, 1.55], below: [-Math.PI / 2, -1.55] }[n]; [this.cam.yaw, this.cam.pitch] = v; this.fit(); }
    free() { const gl = this.gl; if (gl && this.b) { Object.values(this.b).forEach(x => this.G.delBuf(gl, x)); this.b = null; } this.url = null; }
    async load(url, res) {
      if (!this.gl || this.url === url) { this.res = res; return this.draw(); } this.free(); this.url = url; this.res = res; this.draw(); if (!url) return this.say(res ? 'No viewport mesh was written for this build' : 'Not built'); this.say('Loading the mesh');
      try {
        const r = await fetch(url); if (!r.ok) throw new Error((await r.json()).error.message); const a = await r.arrayBuffer(); if (this.url !== url) return;
        const [nv, nt] = new Uint32Array(a, 8, 2), gl = this.gl, B = (t, d) => this.G.buf(gl, t, d), P = new Float32Array(a, 16, nv * 3), lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
        for (let i = 0; i < P.length; i++) { const k = i % 3; if (P[i] < lo[k]) lo[k] = P[i]; if (P[i] > hi[k]) hi[k] = P[i]; }
        const on = 16 + 12 * nv; this.b = { p: B(gl.ARRAY_BUFFER, P), n: B(gl.ARRAY_BUFFER, new Int16Array(a, on, nv * 3)), i: B(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(a, on + 6 * nv + (nv % 2 ? 2 : 0), nt * 3)) };
        this.nt = nt; this.lo = lo; this.hi = hi; this.c = lo.map((v, i) => (v + hi[i]) / 2); this.R = Math.hypot(...lo.map((v, i) => hi[i] - v)) / 2; this.say(''); this.fit();
      } catch (e) { if (this.url === url) { this.url = null; this.say(e.message); } }
    }
    draw() {
      const gl = this.gl; if (!gl || !this.cv.isConnected) return; const W = this.host.clientWidth, Hh = this.host.clientHeight, dpr = Math.min(2, window.devicePixelRatio || 1); if (!W || !Hh) return;
      if (this.cv.width !== Math.round(W * dpr) || this.cv.height !== Math.round(Hh * dpr)) { this.cv.width = Math.round(W * dpr); this.cv.height = Math.round(Hh * dpr); }
      gl.viewport(0, 0, this.cv.width, this.cv.height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); this.mk.innerHTML = ''; if (!this.b) return;
      const { yaw, pitch, px, py } = this.cam, cp = Math.cos(pitch), eye = [cp * Math.cos(yaw), cp * Math.sin(yaw), Math.sin(pitch)], right = [-Math.sin(yaw), Math.cos(yaw), 0], up = [eye[1] * right[2] - eye[2] * right[1], eye[2] * right[0] - eye[0] * right[2], eye[0] * right[1] - eye[1] * right[0]];
      const t = this.c.map((v, i) => v + right[i] * px + up[i] * py), D = 4 * this.R, h = this.half(), M = this.G.mul(this.G.ortho(h * W / Hh, h, 0.01 * this.R, 8 * this.R), this.G.lookAt(t.map((v, i) => v + eye[i] * D), t, up)), u = this.P.u;
      gl.useProgram(this.P.p); gl.enable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE); gl.disable(gl.BLEND); gl.uniformMatrix4fv(u.uMVP, false, M); gl.uniform3fv(u.uCol, hexRGB(cv('--mat')) || [0.7, 0.73, 0.78]); gl.uniform3fv(u.uCut, hexRGB(cv('--a-make')) || [0.75, 0.42, 0.2]);
      gl.uniform3fv(u.uEye, eye); gl.uniform3fv(u.uUp, up); gl.uniform3fv(u.uRight, right); const a = S.ang * Math.PI / 180, ax = [Math.cos(a), Math.sin(a)], z = S.zc >= 1 ? 1e9 : this.lo[2] + S.zc * (this.hi[2] - this.lo[2]); gl.uniform2fv(u.uAx, ax); gl.uniform1f(u.uOn, S.cut ? 1 : 0); gl.uniform1f(u.uZ, z); gl.uniform1f(u.uOv, S.over ? 1 : 0); gl.uniform1f(u.uBed, this.lo[2] + 0.3);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.b.p); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0); gl.bindBuffer(gl.ARRAY_BUFFER, this.b.n); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.SHORT, true, 0, 0);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.b.i); gl.drawElements(gl.TRIANGLES, this.nt * 3, gl.UNSIGNED_INT, 0);
      if (S.marks) ((this.res && this.res.overhang && this.res.overhang.patches) || []).forEach(p => { const v = p.at_xyz; if ((S.cut && v[0] * ax[0] + v[1] * ax[1] > 0.5) || v[2] > z) return; const e = document.createElement('i'), X = M[0] * v[0] + M[4] * v[1] + M[8] * v[2] + M[12], Y = M[1] * v[0] + M[5] * v[1] + M[9] * v[2] + M[13]; e.style.left = (X + 1) * W / 2 + 'px'; e.style.top = (1 - Y) * Hh / 2 + 'px'; e.title = 'Overhang patch, ' + fmt(p.area_mm2, 1) + ' mm² at ' + fmt(p.min_angle_deg, 0) + '°'; this.mk.appendChild(e); });
    }
  }
  const show = () => {
    const h = q('#cadView'); if (!h) return; if (!S.view || S.view.host !== h) { if (S.view) { S.view.free(); if (S.view.ro) S.view.ro.disconnect(); const x = S.view.gl && S.view.gl.getExtension('WEBGL_lose_context'); if (x) x.loseContext(); } S.view = new Mesh(h); }
    const r = S.res[S.sel]; S.view.load(r && r.urls ? r.urls.preview : null, r);
    const o = q('#cadZo'), v = S.view; if (o) o.textContent = S.zc >= 1 || !v.b ? 'Off' : C.mmT(v.lo[2] + S.zc * (v.hi[2] - v.lo[2]), 1); const ao = q('#cadAo'); if (ao) ao.textContent = S.ang + '°';
  };

  const load = () => { C.task(TID, 'cad_tree', prm(), { run: true, label: 'CAD parts list', stage: 'make', done: render }); };
  C.natPages.cad = {
    title: 'CAD parts',
    mount() {
      const card = (id, t, sub, body) => C.card(id, 'cad-parts', t, sub, body), b = (k, t) => '<button class="bt sm" data-cadv="' + k + '">' + t + '</button>';
      q('#nat').innerHTML = '<div id="cadTop"></div><div class="cad-g"><div>' + card('sec-cad-list', 'Parts', 'built from the open design', '<div id="cadList"></div>') + card('sec-cad-surf', 'Design surfaces', 'STL without PicoGK', '<div id="cadSurf"></div>') + card('sec-cad-store', 'Mesh folder', '', '<div id="cadStore"></div>') + '</div><div>'
        + card('sec-cad-view', '<span id="cadName"></span>', 'print direction up', '<div id="cadView" class="cad-v"></div><div class="act">' + b('iso', 'Iso') + b('side', 'Side') + b('top', 'Top') + b('below', 'Below') + '<label><input type="checkbox" id="cadCut"' + (S.cut ? ' checked' : '') + '> Cut through the axis</label><input type="range" id="cadAng" aria-label="Cut angle" min="0" max="355" step="5" value="' + S.ang + '"><b id="cadAo"></b><label>Cut at height <input type="range" id="cadZ" min="0.01" max="1" step="0.01" value="' + S.zc + '"></label><b id="cadZo"></b><label><input type="checkbox" id="cadMk"' + (S.marks ? ' checked' : '') + '> Overhang patches</label><label title="Down-facing surfaces by angle from horizontal: 90 is blue, 45 and under is red"><input type="checkbox" id="cadOv"' + (S.over ? ' checked' : '') + '> Overhang angle colours</label></div><div id="cadFacts"></div>')
        + card('sec-cad-checks', 'Checks', 'measured on the full mesh unless the row says otherwise', '<div id="cadChecks"></div>') + '</div></div>';
      load(); render();
    },
    after() { render(); }
  };
  engine.on('tier1', () => { if (open()) { load(); render(); } });

  document.addEventListener('click', e => {
    const b = e.target.closest('[data-cad]'), r = e.target.closest('[data-cadsel]'), v = e.target.closest('[data-cadv]');
    if (e.target.closest('[data-cadsurf]')) return void writeSurf();
    if (b) { S.bad = false; run(b.dataset.cad === 'all' ? nodes().filter(n => !off(n)).map(n => n.name) : [S.sel].filter(n => nodeOf(n) && !off(nodeOf(n)))); } else if (r) { S.sel = r.dataset.cadsel; render(); } else if (v && S.view) S.view.look(v.dataset.cadv);
  });
  document.addEventListener('keydown', e => { const r = e.target.closest && e.target.closest('[data-cadsel]'); if (r && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); S.sel = r.dataset.cadsel; render(); const n = q('[data-cadsel="' + S.sel + '"]'); if (n) n.focus(); } });
  document.addEventListener('change', e => { if (e.target.id === 'cadVx') { S.voxel = e.target.value; load(); render(); } });
  document.addEventListener('input', e => { const i = e.target.id; if (i === 'cadCut') S.cut = e.target.checked; else if (i === 'cadAng') S.ang = +e.target.value; else if (i === 'cadZ') S.zc = +e.target.value; else if (i === 'cadMk') S.marks = e.target.checked; else if (i === 'cadOv') S.over = e.target.checked; else return; show(); });
})(CAE);
