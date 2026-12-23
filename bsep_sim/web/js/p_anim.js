// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* ============ Animations: only where motion shows something ============
   Every animation has Play/Pause, a scrubber, a speed and "Save video" (WebM, recorded in the browser from what is on screen).
   With the system setting "reduce motion" nothing plays by itself and Play is off: the scrubber still steps through it. */
const AN = {};
const RMQ = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
const animSpeeds = [.25, .5, 1, 2, 4];
function animBarHTML(id, o) {
  o = o || {};
  return '<div class="anim" data-anim="' + id + '"><button type="button" class="btn sm play" data-aplay="' + id + '" aria-label="Play"' + (RMQ.matches ? ' disabled title="Motion is off in the system settings"' : '') + '>Play</button>' +
    (o.noScrub ? '' : '<input type="range" min="0" max="1000" step="1" value="0" data-ascrub="' + id + '" aria-label="' + esc(o.scrubLabel || 'Position') + '">') + '<span class="tlab" id="atl-' + id + '" role="status"></span>' +
    '<select class="cmenu" data-aspeed="' + id + '" aria-label="Speed">' + animSpeeds.map(v => '<option value="' + v + '"' + (v === 1 ? ' selected' : '') + '>' + v + '×</option>').join('') + '</select>' +
    (o.noRec ? '' : '<button type="button" class="btn sm" data-arec="' + id + '" title="Save what is on screen as a WebM video, for slides">Save video</button>') + '</div>' + (RMQ.matches ? '<p class="cap animhint">Motion is off in your system settings: use the slider.</p>' : '')
}
/* a = { dur: seconds at 1x, draw(u) with u in 0..1, label(u) -> text, loop, rec() -> { els: [svg or canvas], w, h } } */
function animInit(id, a) { const p = AN[id]; AN[id] = Object.assign({ u: p ? p.u : 0, playing: false, speed: p ? p.speed : 1, last: 0, raf: 0, id }, a); if (p && p.raf) cancelAnimationFrame(p.raf); AN[id].playing = false; if (!a.noInit) animSet(id, AN[id].u, true) }
function animSet(id, u, noMove) {
  const a = AN[id]; if (!a) return; a.u = clamp(u, 0, 1); const sc = document.querySelector('[data-ascrub="' + id + '"]'); if (sc && document.activeElement !== sc) sc.value = Math.round(a.u * 1000);
  try { a.draw(a.u) } catch (e) { console.error('anim ' + id, e) } const tl = $('atl-' + id); if (tl && a.label) tl.textContent = a.label(a.u)
}
function animPlay(id) {
  const a = AN[id]; if (!a || RMQ.matches) return; if (a.playing) return animPause(id); if (a.u >= .999) animSet(id, 0); a.playing = true; a.last = performance.now(); const b = document.querySelector('[data-aplay="' + id + '"]'); b && (b.textContent = 'Pause', b.setAttribute('aria-label', 'Pause'));
  const step = now => { if (!a.playing) return; if (!document.body.contains(document.querySelector('[data-aplay="' + id + '"]') || document.body)) { a.playing = false; return } const dt = Math.min(.1, (now - a.last) / 1000); a.last = now; let u = a.u + dt * a.speed / a.dur; if (u >= 1) { if (a.loop) u -= 1; else { animSet(id, 1); animPause(id); return } } animSet(id, u); a.raf = requestAnimationFrame(step) };
  a.raf = requestAnimationFrame(step)
}
function animPause(id) { const a = AN[id]; if (!a) return; a.playing = false; cancelAnimationFrame(a.raf); const b = document.querySelector('[data-aplay="' + id + '"]'); b && (b.textContent = 'Play', b.setAttribute('aria-label', 'Play')) }
document.addEventListener('click', e => { const b = e.target.closest('[data-aplay]'); if (b) animPlay(b.dataset.aplay); const r = e.target.closest('[data-arec]'); if (r) animRecord(r.dataset.arec, r) });
document.addEventListener('input', e => { const s = e.target.dataset && e.target.dataset.ascrub; if (s) { animPause(s); animSet(s, +e.target.value / 1000) } });
document.addEventListener('change', e => { const s = e.target.dataset && e.target.dataset.aspeed; if (s && AN[s]) AN[s].speed = +e.target.value });
if (RMQ.addEventListener) RMQ.addEventListener('change', () => { for (const id in AN) animPause(id); const P = PAGES[S.page]; P && P.redraw && P.redraw() });
/* stop everything when the page changes */
{ const sp = setPage; window.setPage = function (id) { for (const k in AN) animPause(k); return sp.apply(this, arguments) } }

/* ---------- WebM recording of the figures on screen ---------- */
const SVGPROPS = ['fill', 'stroke', 'stroke-width', 'stroke-dasharray', 'opacity', 'font-size', 'font-family', 'font-weight', 'paint-order', 'stroke-linejoin', 'stroke-linecap'];
function svgImage(svg) {
  return new Promise((res, rej) => {
    const cl = svg.cloneNode(true), src = svg.querySelectorAll('*'), dst = cl.querySelectorAll('*');
    src.forEach((el, i) => { const cs = getComputedStyle(el); dst[i].setAttribute('style', SVGPROPS.map(p => p + ':' + cs.getPropertyValue(p)).join(';')) }); cl.querySelectorAll('.hit,.ptb').forEach(n => n.remove()); cl.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
    const img = new Image(); img.onload = () => res(img); img.onerror = rej; img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(new XMLSerializer().serializeToString(cl))
  })
}
async function animRecord(id, btn) {
  const a = AN[id]; if (!a || !a.rec) return; if (!window.MediaRecorder || !HTMLCanvasElement.prototype.captureStream) { log('err', 'This browser cannot record video'); return }
  if (a.recording) return; a.recording = true; animPause(id); const keep = a.u, fps = 20, n = Math.max(20, Math.round(a.dur / a.speed * fps)), orig = btn ? btn.textContent : '';
  try {
    const sc = 1.5, probe = a.rec(), W = Math.round(probe.w * sc / 2) * 2, H = Math.round(probe.h * sc / 2) * 2, cv = document.createElement('canvas'); cv.width = W; cv.height = H; const g = cv.getContext('2d'), bg = getComputedStyle(document.body).backgroundColor;
    const stream = cv.captureStream(0), track = stream.getVideoTracks()[0], mt = ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'].find(t => MediaRecorder.isTypeSupported(t)), rec = new MediaRecorder(stream, { mimeType: mt, videoBitsPerSecond: 4e6 }), chunks = [];
    rec.ondataavailable = e => e.data.size && chunks.push(e.data); const done = new Promise(r => rec.onstop = r); rec.start();
    for (let k = 0; k <= n; k++) {
      const t0 = performance.now(); animSet(id, k / n); const r = a.rec(); g.fillStyle = bg; g.fillRect(0, 0, W, H);
      for (const el of r.els) { const bb = el.getBoundingClientRect(), ox = (bb.left - probe.x0) * sc, oy = (bb.top - probe.y0) * sc; if (el.tagName === 'canvas' || el.tagName === 'CANVAS') g.drawImage(el, ox, oy, bb.width * sc, bb.height * sc); else { const img = await svgImage(el); g.drawImage(img, ox, oy, bb.width * sc, bb.height * sc) } }
      track.requestFrame && track.requestFrame(); if (btn) btn.textContent = 'Saving ' + Math.round(k / n * 100) + ' %'; await new Promise(r => setTimeout(r, Math.max(0, 1000 / fps - (performance.now() - t0))))
    }
    rec.stop(); await done; const blob = new Blob(chunks, { type: 'video/webm' }); if (blob.size < 1000) throw new Error('the recording is empty'); saveBlob(blob, designName() + '_' + id + '.webm'); log('ok', 'Saved ' + designName() + '_' + id + '.webm (' + Math.round(blob.size / 1024) + ' kB)'); a.lastVideo = blob.size
  } catch (e) { log('err', 'Could not save the video: ' + e.message) } finally { a.recording = false; if (btn) btn.textContent = orig; animSet(id, keep) }
}
/* the frame a recording uses: the chart svgs (and a canvas) inside one element, in page order */
const recOf = (root, extra) => () => { const els = [...root().querySelectorAll('.chart svg, canvas')].concat(extra ? extra() : []).filter(e => e.getBoundingClientRect().width > 4), bbs = els.map(e => e.getBoundingClientRect()), x0 = Math.min(...bbs.map(b => b.left)), y0 = Math.min(...bbs.map(b => b.top)); return { els, x0, y0, w: Math.max(...bbs.map(b => b.right)) - x0, h: Math.max(...bbs.map(b => b.bottom)) - y0 } };
const frameAt = (ts, u) => { const f = u * (ts.length - 1), i = Math.min(ts.length - 2, Math.floor(f)); return [i, f - i] };
const lerpRow = (A, i, f) => A[i].map((v, j) => v == null || A[i + 1][j] == null ? NaN : v + (A[i + 1][j] - v) * f);

/* ================= Start-up and shutdown: wall and coolant along x and through the wall, against time ================= */
figAdd({
  id: 'anim-startup', page: 'startup', title: 'Start-up and shutdown, frame by frame', wiki: 'fig-anim-startup', sigx: () => ((TK.transient || {}).dkey || '') + ((TK.transient || {}).busy ? 'b' : ''),
  draw(body, G) {
    const d = tkData('transient'), fr = d && d.frames; if (!fr) { body.innerHTML = '<div class="empty">' + IC.info + '<span>' + ((TK.transient || {}).busy ? 'The transient is being worked out.' : 'Run start-up and shutdown above, then play it here.') + '</span></div>'; return { sub: '' } }
    const ts = fr.t, x = fr.x_mm.map(figXc), all = [].concat(...fr.T_wg, ...fr.T_wc, ...fr.T_b, ...fr.T_co).filter(isNum), lo = Math.floor(Math.min(...all) / 50) * 50, hi = Math.ceil(Math.max(...all) / 50) * 50, tmax = ts[ts.length - 1], sec = T1().circuits[0].sections, nS = sec.x_mm.length;
    body.innerHTML = animBarHTML('su', { scrubLabel: 'Time' }) + '<div class="chart" id="fgan-su1"></div><div class="lgrid"><div class="chart" id="fgan-su2"></div><div class="chart" id="fgan-su3"></div></div>' + figLegHTML([{ cls: 'k1', name: 'Hot wall' }, { cls: 'k3', name: 'Coolant-side wall' }, { cls: 'k2', dash: 'd1', name: 'Coolant' }, { cls: 'k4', dash: 'd2', name: 'Closeout' }]);
    const stIdx = () => { const xm = S.station; return fr.x_mm.reduce((b, v, i) => Math.abs(v - xm) < Math.abs(fr.x_mm[b] - xm) ? i : b, 0) };
    const draw = u => {
      const [i, f] = frameAt(ts, u), tt = ts[i] + (ts[i + 1] - ts[i]) * f, row = A_ => lerpRow(A_, i, f).map(kT), ser = [['T_wg', 'k1', 'thick', '', 'Hot wall'], ['T_wc', 'k3', '', '', 'Coolant-side wall'], ['T_b', 'k2', '', 'd1', 'Coolant'], ['T_co', 'k4', '', 'd2', 'Closeout']].map(([k, cls, w, dash, name]) => ({ x, y: row(fr[k]), cls, w, dash, name, label: name })), k = stIdx();
      chartCore('fgan-su1', figBase(G, { aspect: .3, minH: 200, maxH: 300, series: ser, lo: kT(lo), hi: kT(hi), ylab: 'Temperature, ' + ut(), yfmt: v => fmt(v, 0), marks: [{ x: figXc(fr.x_mm[k]), y: ser[0].y[k], cls: 'k1', sel: 1 }], vlines: [{ x: 0, label: 'Throat', cls: 'kn' }], tip: figTip(G, ser, ut(), 0), csv: () => ({ head: ['t_s', 'x, ' + ul(), 'T_hot_wall_K', 'T_coolant_wall_K', 'T_coolant_K', 'T_closeout_K'], rows: ts.flatMap((t_, a_) => fr.x_mm.map((xx, j) => [t_, xx, fr.T_wg[a_][j], fr.T_wc[a_][j], fr.T_b[a_][j], fr.T_co[a_][j]])) }) }));
      const si = sec.x_mm.reduce((b, v, j) => Math.abs(v - fr.x_mm[k]) < Math.abs(sec.x_mm[b] - fr.x_mm[k]) ? j : b, 0), tw = KIND.Lmm.to(sec.wall_mm[si] * 1e-3), hh = KIND.Lmm.to(sec.height_mm[si] * 1e-3), v = n_ => ser[n_].y[k], dpts = [tw / 2 * 0, tw, tw + hh / 2, tw + hh];
      chartCore('fgan-su2', { aspect: .5, minH: 220, maxH: 300, xlo: 0, xhi: tw + hh, lo: kT(lo), hi: kT(hi), series: [{ x: [0, tw], y: [v(0), v(1)], cls: 'k1', w: 'thick', label: 'Through the liner' }, { x: [tw, tw + hh / 2], y: [v(1), v(2)], cls: 'k2', dash: 'd1', label: 'Coolant film' }], marks: [{ x: 0, y: v(0), cls: 'k1', label: LS(fr.T_wg[i][k]).split(' ')[0], dx: 8 }, { x: tw, y: v(1), cls: 'k3', label: '', dx: 8 }, { x: tw + hh / 2, y: v(2), cls: 'k2' }, { x: tw + hh, y: v(3), cls: 'k4' }], extra: c => '<rect class="band-ok" x="' + c.X(0) + '" y="' + c.mt + '" width="' + (c.X(tw) - c.X(0)) + '" height="' + (c.end - c.mt) + '"/><text class="hl" x="' + (c.X(tw / 2)) + '" y="' + (c.mt + 14) + '" text-anchor="middle">Liner</text><text class="hl" x="' + c.X(tw + hh / 2) + '" y="' + (c.mt + 14) + '" text-anchor="middle">Channel</text><text class="hl" x="' + c.X(0) + '" y="' + (c.end - 8) + '" text-anchor="start">Gas side</text>', xlab: 'Depth from the gas side, ' + ul(), ylab: 'Temperature, ' + ut(), xfmt: (q, dp) => fmt(q, 1), yfmt: q => fmt(q, 0), tip: null, csv: () => ({ head: ['depth_' + ul(), 'T_' + ut()], rows: [[0, v(0)], [tw, v(1)], [tw + hh / 2, v(2)], [tw + hh, v(3)]] }) });
      const pc = fr.pc_n, md = fr.mdot, mm = Math.max(...md);
      chartCore('fgan-su3', { aspect: .5, minH: 220, maxH: 300, xlo: 0, xhi: tmax, lo: 0, hi: Math.max(1.1, ...pc.filter(isNum)), series: [{ x: ts, y: pc, cls: 'k1', w: 'thick', label: 'Chamber pressure / design' }, { x: ts, y: md.map(q => q / mm), cls: 'k2', dash: 'd1', label: 'Coolant flow / peak' }], vlines: [{ x: tt, cls: 'kn', label: '' }], xlab: 'Time, s', ylab: 'Ratio', xfmt: q => fmt(q, 0), yfmt: q => fmt(q, 1), tip: null, csv: () => ({ head: ['t_s', 'pc_over_design', 'coolant_flow_over_peak'], rows: ts.map((t_, a_) => [t_, pc[a_], md[a_] / mm]) }) });
      A_lab = 't = ' + fmt(tt, 2) + ' s, Pc ' + fmt(lerpArr(ts, pc, tt) * 100, 0) + ' % of design'
    };
    let A_lab = ''; animInit('su', { dur: Math.min(30, Math.max(8, tmax)), draw, label: () => A_lab, rec: recOf(() => body) });
    return { sub: 'Wall temperatures from the transient solver along x. The section view is at the station on the chart (click the top chart to move it). Liner drawn as a straight line between its two faces.' }
  },
  onStation() { if (AN.su && $('fgan-su1')) animSet('su', AN.su.u) }
});

/* ================= Channel section sliding along x (Cooling) ================= */
{
  const P = PAGES.cooling, af = P.after;
  P.after = function () {
    const r = af && af.apply(this, arguments), row = document.querySelector('.stnrow'); if (row && !$('clPlay')) {
      row.insertAdjacentHTML('beforeend', '<button type="button" class="btn sm play" id="clPlay" data-aplay="cl" aria-label="Play"' + (RMQ.matches ? ' disabled title="Motion is off in the system settings"' : '') + '>Play</button><select class="cmenu" data-aspeed="cl" aria-label="Speed">' + animSpeeds.map(v => '<option value="' + v + '"' + (v === 1 ? ' selected' : '') + '>' + v + '×</option>').join('') + '</select><button type="button" class="btn sm" data-arec="cl" title="Save the sweep as a WebM video, for slides">Save video</button>');
      const t = T1(), g = t && t.geometry, x0 = g ? g.contour_x_mm[0] : -100, x1 = g ? g.contour_x_mm[g.contour_x_mm.length - 1] : 50;
      let last = 0; animInit('cl', { noInit: 1, dur: 16, u: 0, draw: u => { const now = performance.now(); if (now - last < 30 && AN.cl.playing) return; last = now; const [a, b] = xRange(); setStation(a + (b - a) * u) }, label: null, rec: recOf(() => document.querySelector('.clleft'), () => []) });
      AN.cl.u = (() => { const [a, b] = xRange(); return clamp((S.station - a) / (b - a), 0, 1) })()
    }
    return r
  }
}

/* ================= 3-D wall: coolant moving along the helical channels, coloured by bulk temperature ================= */
const FLOW3 = { on: false, n: 7, sp: 1 };
CHIP.w3dots = el => { FLOW3.on = !FLOW3.on; el.setAttribute('aria-pressed', FLOW3.on); PAGES.wall3d.render() };
{
  const P = PAGES.wall3d, af = P.after, rd = P.render;
  P.after = function () {
    const r = af && af.apply(this, arguments), t = $('w3Tools'); if (t && !$('w3Play')) { t.insertAdjacentHTML('beforeend', '<div class="anim" data-anim="w3"><button type="button" class="btn sm play" id="w3Play" data-aplay="w3" aria-label="Play coolant flow"' + (RMQ.matches ? ' disabled title="Motion is off in the system settings"' : '') + '>Play flow</button><input type="range" min="0" max="1000" step="1" value="0" data-ascrub="w3" aria-label="Flow position"><select class="cmenu" data-aspeed="w3" aria-label="Speed">' + animSpeeds.map(v => '<option value="' + v + '"' + (v === 1 ? ' selected' : '') + '>' + v + '×</option>').join('') + '</select><button type="button" class="btn sm" data-arec="w3" title="Save the flow as a WebM video, for slides">Save video</button><button type="button" class="chipb" data-chip="w3dots" aria-pressed="false">Dots</button><span class="cap" id="atl-w3"></span></div>');
      animInit('w3', { noInit: 1, dur: 6, loop: true, draw: u => { FLOW3.on = true; FLOW3.u = u; const b = document.querySelector('[data-chip=w3dots]'); b && b.setAttribute('aria-pressed', 'true'); P.render() }, label: u => 'Coolant, ' + (engine.cfg.cooling[0].direction === 'counter' ? 'exit to injector' : 'injector to exit'), rec: () => { const c = $('glc'), b = c.getBoundingClientRect(); return { els: [c], x0: b.left, y0: b.top, w: b.width, h: b.height } } })
    } return r
  };
  P.render = function () {
    rd.apply(this, arguments); if (!FLOW3.on || !W3.gl || !W3.mesh) return; const d = tkData('surface'), L = legsSorted()[0]; if (!d || !d.channel_paths || !L) return;
    const gl = W3.gl, pr = W3.prog, cx = (d.x_mm[0] + d.x_mm[d.x_mm.length - 1]) / 2, sc = 1 / Math.max(d.x_mm[d.x_mm.length - 1] - d.x_mm[0], 1), co = engine.cfg.cooling[0].direction === 'counter', Tlo = Math.min(...L.T_b), Thi = Math.max(...L.T_b);
    if (!W3.flowSig || W3.flowSig !== TK.surface.dkey) {
      const pts = []; for (const cp of d.channel_paths) { let seg = []; const flush = () => { if (seg.length > 3) pts.push(seg); seg = [] }; cp.x_mm.forEach((x, k) => { if (x == null) flush(); else seg.push([x, cp.y_mm[k], cp.z_mm[k]]) }); flush() } W3.flowPts = pts; W3.flowSig = TK.surface.dkey
    }
    const V = [], H = [], np = FLOW3.n, u = FLOW3.u || 0;
    for (const seg of W3.flowPts) { const n = seg.length; for (let k = 0; k < np; k++) { let s = (k / np + u) % 1; const idx = (co ? 1 - s : s) * (n - 1), i = Math.min(n - 2, Math.floor(idx)), f = idx - i, a = seg[i], b = seg[i + 1], x = a[0] + (b[0] - a[0]) * f, y = a[1] + (b[1] - a[1]) * f, z = a[2] + (b[2] - a[2]) * f, T_ = lerpArr(L.x, L.T_b, x), tc = clamp((T_ - Tlo) / ((Thi - Tlo) || 1), 0, 1), P3 = [(x - cx) * sc, y * sc, z * sc]; V.push(...P3, 0, 0, 1, tc); H.push(...P3, 0, 0, 1, 0) } }
    const mesh = new Float32Array(V), halo = new Float32Array(H), loc = n => gl.getAttribLocation(pr, n), buf = gl.createBuffer(), dpr = window.devicePixelRatio || 1;
    gl.useProgram(pr); gl.depthFunc(gl.LEQUAL); gl.uniform1f(gl.getUniformLocation(pr, 'ps'), 12 * dpr); gl.uniform1f(gl.getUniformLocation(pr, 'lines'), 1); gl.uniform3fv(gl.getUniformLocation(pr, 'lc'), new Float32Array(cssRGB('--ink'))); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    const bind = () => { for (const [n, sz, off] of [['p', 3, 0], ['n', 3, 12], ['t', 1, 24]]) { gl.enableVertexAttribArray(loc(n)); gl.vertexAttribPointer(loc(n), sz, gl.FLOAT, false, 28, off) } };
    gl.bufferData(gl.ARRAY_BUFFER, halo, gl.DYNAMIC_DRAW); bind(); gl.drawArrays(gl.POINTS, 0, halo.length / 7);
    gl.uniform1f(gl.getUniformLocation(pr, 'lines'), 2); gl.uniform1f(gl.getUniformLocation(pr, 'ps'), 8 * dpr); gl.bufferData(gl.ARRAY_BUFFER, mesh, gl.DYNAMIC_DRAW); bind(); gl.drawArrays(gl.POINTS, 0, mesh.length / 7); gl.deleteBuffer(buf); gl.depthFunc(gl.LESS);
    const lg = $('w3FlowLeg'); if (!lg) { $('w3Cap') && $('w3Cap').insertAdjacentHTML('afterend', '<p class="cap" id="w3FlowLeg"></p>') } $('w3FlowLeg') && ($('w3FlowLeg').textContent = 'Moving dots: coolant, colour = bulk temperature from ' + LS(Tlo) + ' (dark) to ' + LS(Thi) + ' (light), same ramp as the legend. Dot position and speed are schematic. Temperature along the path comes from the march.')
  }
}

/* ================= Nozzle: where the flow separates as the ambient pressure falls ================= */
const machFromEps = (eps, g, sup) => { const f = m => (1 / m) * Math.pow((2 / (g + 1)) * (1 + (g - 1) / 2 * m * m), (g + 1) / (2 * (g - 1))) - eps; let a = sup ? 1 : 1e-4, b = sup ? 30 : 1; for (let i = 0; i < 80; i++) { const m = (a + b) / 2; if ((f(m) > 0) === sup) b = m; else a = m } return (a + b) / 2 };
const SUMMERFIELD = 0.4;
figAdd({
  id: 'anim-separation', page: 'chamber', nocool: 1, title: 'Does the nozzle flow separate? Sweep the ambient pressure', wiki: 'fig-anim-separation',
  draw(body, G) {
    const t = T1(), g = t.geometry, pf = t.perf, gam = pf.gamma, rt = g.r_t, xs = g.contour_x_mm, rs = g.contour_r_mm, ix = xs.map((v, i) => i).filter(i => xs[i] >= 0), x = ix.map(i => figXc(xs[i])), pw = ix.map(i => { const eps = Math.max(1, Math.pow(rs[i] * 1e-3 / rt, 2)), m = machFromEps(eps, gam, true); return pf.pc * Math.pow(1 + (gam - 1) / 2 * m * m, -gam / (gam - 1)) * 1e-5 });
    const pe = pw[pw.length - 1], p0 = Math.max(pf.pe / pf.pe_over_pamb * 1e-5 || 1.01325, 1.01325), lg = v => Math.log10(v);
    body.innerHTML = animBarHTML('sep', { scrubLabel: 'Ambient pressure' }) + '<div class="chart" id="fgan-sep"></div>' + figLegHTML([{ cls: 'k3', name: 'Wall pressure, 1-D isentropic' }, { cls: 'k2', dash: 'd1', name: 'Ambient pressure' }, { cls: 'k1', dash: 'd2', name: 'Summerfield: separation at 0.4 x ambient' }]) + '<div id="sepKv" class="figkv"></div>';
    let lab = '';
    const draw = u => {
      const pa = p0 * Math.pow(10, -3 * u), xsep = (() => { for (let i = 0; i < x.length; i++) if (pw[i] < SUMMERFIELD * pa) return x[i]; return null })(), state = pe >= pa ? 'Underexpanded: exit pressure above ambient' : xsep == null ? 'Overexpanded, attached' : 'Separated from x = ' + fmt(xsep, 0) + ' ' + ul();
      chartCore('fgan-sep', { aspect: .38, minH: 230, maxH: 340, xlo: x[0], xhi: x[x.length - 1], lo: lg(Math.min(pe, p0 * .001 * SUMMERFIELD) * .6), hi: lg(pf.pc * 1e-5 * 1.2), series: [{ x, y: pw.map(lg), cls: 'k3', w: 'thick', label: 'Wall' }], hlines: [{ y: lg(pa), cls: 'k2', dash: 'd1', label: 'Ambient ' + (pa >= .1 ? fmt(kBar(pa), 2) : fmt(kBar(pa), 3)) + ' ' + upr() }, { y: lg(SUMMERFIELD * pa), cls: 'k1', dash: 'd2', label: '' }],
        extra: c => xsep == null ? '' : '<rect class="band-bad" x="' + c.X(xsep) + '" y="' + c.mt + '" width="' + (c.X(x[x.length - 1]) - c.X(xsep)) + '" height="' + (c.end - c.mt) + '"/><text class="hl t-err" x="' + (c.X(xsep) + 8) + '" y="' + (c.mt + 16) + '">Separated flow</text>', marks: xsep == null ? [] : [{ x: xsep, y: lg(SUMMERFIELD * pa), cls: 'k1', sel: 1 }],
        xlab: 'x past the throat, ' + ul(), ylab: 'Pressure, ' + upr() + ' (log scale)', xfmt: v => fmt(v, 0), yfmt: v => { const q = Math.pow(10, v); return fmt(kBar(q), q >= 10 ? 0 : q >= 1 ? 1 : q >= .1 ? 2 : 3) }, tip: xx => '<b>x = ' + fmt(xx, 1) + ' ' + ul() + '</b>' + tipRow('k3', 'Wall pressure', fmt(kBar(Math.pow(10, lerpArr(x, pw.map(lg), xx))), 2) + ' ' + upr()), csv: () => ({ head: ['x_mm', 'p_wall_bar', 'p_ambient_bar'], rows: ix.map((i, k) => [xs[i], pw[k], pa]) }) });
      $('sepKv').innerHTML = kvi('Ambient', fmt(kBar(pa), pa >= .1 ? 2 : 3), upr()) + kvi('Exit / ambient', fmt(pe / pa, 2), '') + kvi('Verdict', state, '');
      lab = 'Ambient ' + fmt(kBar(pa), pa >= .1 ? 2 : 3) + ' ' + upr() + (u > .999 ? ' (near vacuum)' : u < .001 ? ' (sea level)' : '')
    };
    animInit('sep', { dur: 10, draw, label: () => lab, rec: recOf(() => body) });
    return { sub: '1-D isentropic wall pressure at the chamber gamma. The separation point is where it falls to 0.4 x ambient (Summerfield). Early bound. The 2-D flow solver is on Heatmaps.' }
  }
});

/* ================= After the fire: playhead over the measured traces ================= */
const AFP = { t: null };
{
  const P = PAGES.after, tr = P.trace;
  P.trace = function (d) {
    const r = tr.apply(this, arguments), series = d && d.trace && d.trace.series; if (!series || !series.pc) return r; const ts = series.pc.t, t0 = ts[0], t1 = ts[ts.length - 1], ids = ['pc', 'thrust', 'T_jacket_out', 'p_fuel_delivery'].filter(k => series[k] && $('afT-' + k));
    if (!$('anim-af') && $('afTr')) $('afTr').insertAdjacentHTML('beforebegin', '<div id="anim-af">' + animBarHTML('af', { scrubLabel: 'Time in the fire' }) + '</div>');
    for (const k of ids) { const c = CHARTS['afT-' + k]; if (c) c.cfg.playhead = () => AFP.t }
    animInit('af', { dur: Math.min(24, Math.max(8, t1 - t0)), draw: u => { AFP.t = t0 + (t1 - t0) * u; ids.forEach(k => chartDyn('afT-' + k)) }, label: u => { const t = t0 + (t1 - t0) * u; return 't = ' + fmt(t, 2) + ' s, Pc ' + fmt(kBar(lerpArr(series.pc.t, series.pc.v, t) * 1e-5), 1) + ' ' + upr() }, rec: recOf(() => $('afTr')) }); return r
  }
}
figHook('startup'); figHook('chamber');
