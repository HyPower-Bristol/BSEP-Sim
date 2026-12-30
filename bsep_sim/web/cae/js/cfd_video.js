// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: Results > CFD videos. A nozzle and plume start-up run of OpenFOAM (bsep_sim/cfd/movie.py) played over time, and views of the settled flow at its
   end: streamlines, a moving cross-section and a turned cutaway. A settled view moves, but nothing in it changes with time, and each frame says so.
   Export as PNG or video (looks.js). */
(function (root) {
  /* ---- pure part, tested in node (tests/test_cfd_video.py) ---- */
  const bytes = s => (typeof atob === 'function' ? Uint8Array.from(atob(s), c => c.charCodeAt(0)) : new Uint8Array(Buffer.from(s, 'base64')));
  const STOPS = [[48, 18, 59], [70, 107, 227], [40, 187, 236], [49, 242, 153], [162, 252, 60], [237, 208, 58], [251, 128, 34], [210, 49, 5], [122, 4, 3]];   /* close to "turbo" */
  const LUT = Array.from({ length: 256 }, (_, i) => { const t = i / 255 * (STOPS.length - 1), k = Math.min(STOPS.length - 2, t | 0), f = t - k; return STOPS[k].map((v, c) => Math.round(v + (STOPS[k + 1][c] - v) * f)); });
  const P = {
    bytes, LUT,
    /* the frames of the start-up video in order: those before SLOW seconds are shown three times as long */
    SLOW: 1.5e-3,
    schedule: times => times.flatMap((t, i) => (t <= P.SLOW ? [i, i, i] : [i])),
    /* the value of byte b of a quantity */
    value: (q, b) => (q.log ? Math.exp(Math.log(q.lo) + b / 255 * Math.log(q.hi / q.lo)) : q.lo + b / 255 * (q.hi - q.lo)),
    /* velocity of the settled flow at (x, r) in m/s, or null outside the fluid */
    velocity: (m, s, x, r) => {
      const fx = (x - m.x0) / (m.x1 - m.x0) * (m.nx - 1), fr = Math.abs(r) / m.r1 * (m.nr - 1), i = Math.round(fx), j = Math.round(fr);
      if (i < 0 || i >= m.nx || j >= m.nr || !s.fluid[j * m.nx + i]) return null;
      const k = j * m.nx + i, at = b => (b / 255 * 2 - 1) * s.umax; return [at(s.u[k]), at(s.v[k])];
    },
    /* a streamline of the settled flow from (x, r), points [x, r, time of flight s]. It ends at the edge, on a wall, or where the gas all but stands */
    stream: (m, s, x, r, ds, max = 2000) => {
      const out = [[x, r, 0]]; let t = 0;
      for (let n = 0; n < max; n++) {
        const a = P.velocity(m, s, x, r); if (!a) break; const sa = Math.hypot(a[0], a[1]); if (sa < 0.02 * s.umax) break;
        const b = P.velocity(m, s, x + 0.5 * ds * a[0] / sa, r + 0.5 * ds * a[1] / sa) || a, sb = Math.hypot(b[0], b[1]); if (sb < 0.02 * s.umax) break;
        x += ds * b[0] / sb; r = Math.abs(r + ds * b[1] / sb); t += ds / sb; if (!P.velocity(m, s, x, r)) break; out.push([x, r, t]);
      }
      return out;
    }
  };
  if (typeof module !== 'undefined' && module.exports) { module.exports = P; return; }

  const C = root.CAE, { q, H, GL, A, cap } = C, PAGE = 'r:video', TAU = 2 * Math.PI;
  const VIEWS = { time: 'Start-up over time', stream: 'Settled flow: streamlines', slice: 'Settled flow: moving slice', turn: 'Settled flow: turned cutaway' };
  const S = { src: 'demo', view: 'time', q: 'mach', frame: 0, movie: null, err: '', runs: [], playing: false, job: null, note: '' };
  const on = () => A.emb && A.emb.page === PAGE && A.tab === 'results' && A.mode === 'design';

  /* ---- data ---- */
  const load = async () => {
    const src = S.src; S.movie = null; S.err = ''; S.frame = 0; draw();
    try {
      const m = await api('GET', src === 'demo' ? '/api/cfd/movie' : '/api/cfd/jobs/' + encodeURIComponent(src) + '/movie'); if (src !== S.src) return;
      const fluid = bytes(m.fluid), dec = o => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, bytes(v)]));
      m.F = m.frames.map(dec); m.S = dec(m.steady.fields); m.flow = { u: bytes(m.steady.u), v: bytes(m.steady.v), umax: m.steady.umax, fluid }; m.fluidB = fluid; m.play = P.schedule(m.times); m.cache = new Map(); m.lines = null; S.movie = m;
    } catch (e) { if (src === S.src) S.err = e.message; }
    draw();
  };
  const runs = async () => { try { const d = await api('GET', '/api/cfd/jobs'); S.runs = d.jobs.filter(j => j.name === 'nozzle_startup' && (j.state === 'finished' || j.state === 'stopped')); } catch (e) { S.runs = []; } draw(); };

  /* ---- drawing on any canvas ---- */
  const canvas = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
  /* the field of one frame (-1: settled) as an image of the half plane, r upwards, or of both halves */
  const image = (m, key, f, both) => {
    const id = key + ':' + f + ':' + both; let c = m.cache.get(id); if (c) return c;
    const { nx, nr } = m, a = (f < 0 ? m.S : m.F[f])[key], h = both ? 2 * nr - 1 : nr; c = canvas(nx, h); const g = c.getContext('2d'), d = g.createImageData(nx, h);
    for (let y = 0; y < h; y++) { const j = both ? Math.abs(nr - 1 - y) : nr - 1 - y; for (let i = 0; i < nx; i++) { const k = j * nx + i, o = 4 * (y * nx + i); if (!m.fluidB[k]) continue; const col = LUT[a[k]]; d.data[o] = col[0]; d.data[o + 1] = col[1]; d.data[o + 2] = col[2]; d.data[o + 3] = 255; } }
    g.putImageData(d, 0, 0); if (m.cache.size > 300) m.cache.clear(); m.cache.set(id, c); return c;
  };
  const BG = '#0d1117', INK = '#e6edf3', DIM = '#8b949e';
  const text = (g, s, x, y, size, col, align) => { g.fillStyle = col || INK; g.font = size + 'px Verdana, sans-serif'; g.textAlign = align || 'left'; g.fillText(s, x, y); g.textAlign = 'left'; };
  const num3 = v => (v >= 100 ? Math.round(v).toLocaleString('en-GB') : String(+v.toPrecision(3)));
  const legend = (g, m, key, x, y, w, h) => {
    const Q = m.quantities[key]; for (let i = 0; i < w; i++) { const c = LUT[Math.round(i / (w - 1) * 255)]; g.fillStyle = 'rgb(' + c + ')'; g.fillRect(x + i, y, 1.5, h); }
    for (let k = 0; k <= 4; k++) text(g, num3(P.value(Q, k * 63.75)), x + k * w / 4, y + h + 24, 18, INK, k === 0 ? 'left' : k === 4 ? 'right' : 'center');
    text(g, Q.label + (Q.unit ? ', ' + Q.unit : '') + (Q.log ? ' (log scale)' : ''), x, y - 10, 20, INK);
  };
  const wallPath = (g, m, X, Y, sign) => { g.beginPath(); m.wall.x.forEach((x, i) => g[i ? 'lineTo' : 'moveTo'](X(x), Y(sign * m.wall.r[i]))); g.stroke(); };
  /* the flat section, both halves. Returns the maps from metres to pixels */
  const section = (g, m, key, f, box) => {
    const L = m.x1 - m.x0, s = Math.min(box.w / L, box.h / (2 * m.r1)), w = L * s, h = 2 * m.r1 * s, x0 = box.x + (box.w - w) / 2, y0 = box.y + (box.h - h) / 2;
    const X = x => x0 + (x - m.x0) * s, Y = r => y0 + h / 2 - r * s; g.imageSmoothingEnabled = true; g.drawImage(image(m, key, f, true), x0, y0, w, h);
    g.strokeStyle = INK; g.lineWidth = 3; wallPath(g, m, X, Y, 1); wallPath(g, m, X, Y, -1); g.setLineDash([10, 8]); g.lineWidth = 1; g.beginPath(); g.moveTo(x0, Y(0)); g.lineTo(x0 + w, Y(0)); g.stroke(); g.setLineDash([]);
    return { X, Y, x0, y0, w, h, s };
  };
  const chamberHistory = (g, m, t, x, y, w, h) => {
    const T = m.times[m.times.length - 1], p = v => m.gas.p_amb + (m.gas.p0 - m.gas.p_amb) * Math.min(1, v / m.ramp);
    g.strokeStyle = DIM; g.lineWidth = 1; g.strokeRect(x, y, w, h); g.strokeStyle = INK; g.lineWidth = 2; g.beginPath();
    for (let i = 0; i <= 100; i++) { const u = i / 100 * T; g[i ? 'lineTo' : 'moveTo'](x + w * i / 100, y + h - h * p(u) / m.gas.p0); } g.stroke();
    g.fillStyle = '#f0b429'; g.beginPath(); g.arc(x + w * t / T, y + h - h * p(t) / m.gas.p0, 6, 0, TAU); g.fill();
    text(g, 'Total pressure behind the inlet, ' + (p(t) / 1e5).toFixed(1) + ' of ' + (m.gas.p0 / 1e5).toFixed(1) + ' bar', x, y - 8, 18);
  };
  /* streamlines, from seeds across the chamber and in the still gas, once */
  const lines = m => {
    if (m.lines) return m.lines; const ds = (m.x1 - m.x0) / m.nx * 0.7, out = [], xa = m.x0 + ds, ra = m.wall.r[0];
    for (let k = 0; k < 8; k++) out.push(P.stream(m, m.flow, xa, ra * (k + 0.6) / 8.6, ds));
    for (let k = 0; k < 5; k++) out.push(P.stream(m, m.flow, m.x_exit + ds, m.d_exit * (0.65 + 0.18 * k), ds));
    return (m.lines = out.filter(l => l.length > 5));
  };
  /* one frame of a video: phase runs from 0 to 1 over the clip. f is the run frame for the time view */
  const paint = (cv, m, view, key, phase, f) => {
    const g = cv.getContext('2d'), W = 1920, Hh = 1080; g.setTransform(cv.width / W, 0, 0, cv.height / Hh, 0, 0); g.fillStyle = BG; g.fillRect(0, 0, W, Hh);
    const box = { x: 40, y: 150, w: 1840, h: 720 };
    /* the words go on last, over the drawing */
    const words = () => {
      text(g, VIEWS[view], 40, 58, 36);
      text(g, view === 'time' ? 'Time-resolved run. ' + (m.times[f] * 1e3).toFixed(2) + ' ms after the inlet pressure starts to rise. Ramp ' + (m.ramp * 1e3).toFixed(1) + ' ms, chosen, not a valve model. The first ' + P.SLOW * 1e3 + ' ms run 3 times slower.'
        : 'One settled solution (mean of ' + (m.steady.t_from * 1e3).toFixed(2) + ' to ' + (m.steady.t_to * 1e3).toFixed(2) + ' ms, halves differ ' + (m.steady.change * 100).toFixed(1) + ' % in pressure). Motion here is not change in time.', 40, 98, 22, DIM);
      text(g, 'UNVALIDATED. ' + m.cells.toLocaleString('en-GB') + ' cells, one gas, frictionless walls.', W - 40, 58, 22, '#f0b429', 'right');
      legend(g, m, key, 40, 940, 760, 24);
    };
    body(g, m, view, key, phase, f, box); words();
  };
  const body = (g, m, view, key, phase, f, box) => {
    if (view === 'time') { section(g, m, key, f, box); chamberHistory(g, m, m.times[f], 1340, 930, 540, 90); return; }
    if (view === 'stream') {
      const v = section(g, m, key, -1, box), all = lines(m), period = Math.max(...all.slice(0, 8).map(l => l[l.length - 1][2])) || 1;
      for (const sign of [1, -1]) for (const [n0, l] of all.entries()) {
        g.strokeStyle = 'rgba(255,255,255,0.35)'; g.lineWidth = 1.2; g.beginPath(); l.forEach((p, i) => g[i ? 'lineTo' : 'moveTo'](v.X(p[0]), v.Y(sign * p[1]))); g.stroke();
        /* marks spaced equally in time of flight, so they run fast where the gas is fast */
        const T = l[l.length - 1][2], gap = period / 14, slide = ((phase * 4 + n0 * 0.618) % 1) * gap; let i = 1, last = -1e9; g.strokeStyle = '#fff'; g.lineWidth = 3.5; g.beginPath();
        for (let t = slide; t < T; t += gap) { while (l[i][2] < t) i++; const a = l[i - 1], b = l[i], dx = v.X(b[0]) - v.X(a[0]), dy = v.Y(sign * b[1]) - v.Y(sign * a[1]), n = Math.hypot(dx, dy) || 1; if (v.X(a[0]) - last < 55) continue; last = v.X(a[0]); g.moveTo(v.X(a[0]), v.Y(sign * a[1])); g.lineTo(v.X(a[0]) + dx / n * 14, v.Y(sign * a[1]) + dy / n * 14); }
        g.stroke();
      }
      return;
    }
    if (view === 'slice') {
      const v = section(g, m, key, -1, { x: 40, y: 150, w: 1180, h: 720 }), x = m.x0 + (m.x1 - m.x0) * (0.5 - 0.48 * Math.cos(TAU * phase)), i = Math.round((x - m.x0) / (m.x1 - m.x0) * (m.nx - 1)), a = m.S[key];
      g.strokeStyle = '#fff'; g.lineWidth = 3; g.beginPath(); g.moveTo(v.X(x), v.y0 - 10); g.lineTo(v.X(x), v.y0 + v.h + 10); g.stroke();
      const cx = 1590, cy = 505, Rp = 290, ring = Rp / (m.nr - 1);
      for (let j = m.nr - 1; j >= 0; j--) { const k = j * m.nx + i; g.fillStyle = m.fluidB[k] ? 'rgb(' + LUT[a[k]] + ')' : BG; g.beginPath(); g.arc(cx, cy, ring * (j + 0.5), 0, TAU); g.fill(); }
      let jw = 0; while (jw < m.nr - 1 && m.fluidB[(jw + 1) * m.nx + i]) jw++;
      if (x <= m.x_exit) { g.strokeStyle = INK; g.lineWidth = 3; g.beginPath(); g.arc(cx, cy, ring * (jw + 0.5), 0, TAU); g.stroke(); }
      text(g, 'Cross-section at x = ' + (x * 1e3).toFixed(0) + ' mm from the throat', cx, 175, 22, INK, 'center');
      text(g, 'On the axis: ' + num3(P.value(m.quantities[key], a[i])) + ' ' + m.quantities[key].unit, cx, 840, 22, INK, 'center');
      return;
    }
    turned(g, m, key, -1, phase);
  };
  /* a cutaway of the flow turned about the upright axis: the two faces of a removed quarter carry the field, and the wall of the nozzle is a shaded shell */
  const turned = (g, m, key, f, phase) => {
    const yaw = -0.6 + TAU * phase, pitch = 0.38, xm = m.x0 + (m.x1 - m.x0) * 0.42, s = 1200 / (m.x1 - m.x0), cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
    /* x along the engine axis, y up, z towards the viewer at yaw 0 */
    const at = (x, y, z) => { const X = (x - xm) * cy + z * sy, Z = -(x - xm) * sy + z * cy; return [960 + X * s, 520 - (y * cp - Z * sp) * s, Z * cp + y * sp]; };
    const face = (ay, az) => {                                                       /* the half plane along (ay, az) from the axis, as the image under an affine map */
      const img = image(m, key, f, false), o = at(m.x0, m.r1 * ay, m.r1 * az), ex = at(m.x1, m.r1 * ay, m.r1 * az), ey = at(m.x0, 0, 0);
      g.save(); g.transform((ex[0] - o[0]) / img.width, (ex[1] - o[1]) / img.width, (ey[0] - o[0]) / img.height, (ey[1] - o[1]) / img.height, o[0], o[1]); g.drawImage(img, 0, 0); g.restore();
      g.strokeStyle = INK; g.lineWidth = 2; g.beginPath(); m.wall.x.forEach((x, i) => { const p = at(x, m.wall.r[i] * ay, m.wall.r[i] * az); g[i ? 'lineTo' : 'moveTo'](p[0], p[1]); }); g.stroke();
    };
    const quads = [], n = 36, step = 4;
    for (let i = 0; i + step < m.wall.x.length; i += step) for (let k = 0; k < n; k++) {       /* the quarter between +y and +z is removed, the rest of the wall stays */
      const t = v => Math.PI / 2 + 1.5 * Math.PI * v / n, pt = (ii, kk) => at(m.wall.x[ii], m.wall.r[ii] * Math.cos(t(kk)), m.wall.r[ii] * Math.sin(t(kk)));
      const pts = [pt(i, k), pt(i + step, k), pt(i + step, k + 1), pt(i, k + 1)], mid = t(k + 0.5), towards = Math.cos(mid) * sp + Math.sin(mid) * cy * cp, lit = Math.abs(towards);
      quads.push({ pts, front: towards > 0, z: pts.reduce((a, p) => a + p[2], 0) / 4, c: Math.round(55 + 120 * lit) });
    }
    quads.sort((a, b) => a.z - b.z);
    const faces = [[1, 0], [0, 1], [-1, 0]].map(d => ({ d, z: at((m.x0 + m.x1) / 2, m.r1 / 2 * d[0], m.r1 / 2 * d[1])[2] })).sort((a, b) => a.z - b.z);
    const shell = list => list.forEach(o => { g.fillStyle = 'rgb(' + o.c + ',' + (o.c + 6) + ',' + (o.c + 14) + ')'; g.strokeStyle = g.fillStyle; g.lineWidth = 1; g.beginPath(); o.pts.forEach((p, i) => g[i ? 'lineTo' : 'moveTo'](p[0], p[1])); g.closePath(); g.fill(); g.stroke(); });
    shell(quads.filter(o => !o.front)); faces.forEach(o => face(o.d[0], o.d[1])); shell(quads.filter(o => o.front));    /* the flow lies inside the wall */
  };

  /* ---- the page ---- */
  const frames = m => (S.view === 'time' ? m.play.length : 240), fps = () => (S.view === 'time' ? 20 : 30);
  const at = (cv, m, i) => paint(cv, m, S.view, S.q, i / frames(m), S.view === 'time' ? m.play[i] : -1);
  const preview = () => { const cv = q('#cvCanvas'), m = S.movie; if (cv && m) { at(cv, m, Math.min(S.frame, frames(m) - 1)); const s = q('#cvSlider'); if (s) s.value = S.frame; } };
  let timer = 0;
  const play = v => {
    S.playing = v; clearInterval(timer); if (v) timer = setInterval(() => { if (!on() || !S.movie || S.job) return play(false); S.frame = (S.frame + 1) % frames(S.movie); preview(); }, 1000 / fps());
    const b = q('#cvPlay'); if (b) b.textContent = v ? 'Pause' : 'Play';
  };
  const opt = (v, t, now) => '<option value="' + H(v) + '"' + (v === now ? ' selected' : '') + '>' + H(t) + '</option>';
  const html = () => {
    const m = S.movie, sel = (k, label, items) => '<label class="v3r"><span>' + label + '</span><select class="v3sel" data-cv="' + k + '">' + items.map(o => opt(o[0], o[1], S[k])).join('') + '</select></label>';
    const controls = '<div style="display:flex;flex-wrap:wrap;gap:6px 18px;margin-bottom:8px">' + sel('src', 'Run', [['demo', 'Demo engine, stored run']].concat(S.runs.map(j => [j.id, 'Your run ' + new Date(j.created * 1000).toLocaleString('en-GB') + (j.state === 'stopped' ? ', stopped early' : '')])))
      + sel('view', 'View', Object.entries(VIEWS)) + sel('q', 'Colour', m ? Object.entries(m.quantities).map(([k, v]) => [k, v.label]) : [['mach', 'Mach number']]) + '</div>';
    const body = !m ? '<div class="empty">' + (S.err ? GL.fail + ' ' + H(S.err) : 'Reading the run') + '</div>'
      : '<canvas id="cvCanvas" width="1280" height="720" style="width:100%;border-radius:6px" role="img" aria-label="' + H(VIEWS[S.view]) + '"></canvas>'
        + '<div class="act"><button class="bt sm def" id="cvPlay">' + (S.playing ? 'Pause' : 'Play') + '</button><input id="cvSlider" type="range" min="0" max="' + (frames(m) - 1) + '" value="' + S.frame + '" aria-label="Frame" style="flex:1"><button class="bt sm" data-cvx="png"' + (S.job ? ' disabled' : '') + '>Save picture</button><button class="bt sm" data-cvx="video"' + (S.job || !C.view3d.looks.videoType() ? ' disabled' : '') + '>Save video</button>' + (S.job ? '<button class="bt sm" data-cvx="stop">Cancel</button>' : '') + '</div>'
        + '<div class="hint" id="cvNote" role="status">' + H(S.note || (C.view3d.looks.videoType() ? 'Video is 1080p, ' + (frames(m) / fps()).toFixed(0) + ' s. Keep this window in front while it records.' : 'This browser cannot record video.')) + '</div>';
    return '<div class="natpage" style="--mod:var(--a-neutral)"><div class="xyt">' + cap('cfd-videos', 'CFD videos', 'the nozzle and plume starting up, and the settled flow') + '<div class="cbd">' + controls + body
      + '<div class="hint">A run for the open engine: Results, Solver runs, Start-up of the nozzle and plume. It needs OpenFOAM and takes about an hour on 4 cores. The walls have no friction, one gas fills the domain including the still air, and the inlet pressure rises on a straight line.</div></div></div></div>';
  };
  const draw = () => { if (!on()) return; const nat = q('#nat'); if (!nat) return; C.keepFocus(nat, () => { nat.innerHTML = html(); }); preview(); };
  const save = async kind => {
    const m = S.movie, L = C.view3d.looks; if (!m || S.job) return; play(false); const job = S.job = { stop: false }, out = canvas(1920, 1080);
    const name = ((S.src === 'demo' ? m.name : (engine.cfg && engine.cfg.name) || m.name) || 'run').replace(/[^\w.-]+/g, '_') + '_' + S.view + '_' + S.q;
    job.on = (i, n, _, what) => { const e = q('#cvNote'); if (e) e.textContent = what + ' ' + i + ' of ' + n; };
    draw();
    try {
      let blob, ext;
      if (kind === 'png') { at(out, m, Math.min(S.frame, frames(m) - 1)); blob = await new Promise(r => out.toBlob(r, 'image/png')); ext = 'png'; }
      else { blob = await L.record(out, frames(m), fps(), i => at(out, m, i), job); ext = /mp4/.test(blob.type) ? 'mp4' : 'webm'; }
      saveBlob(blob, name + '.' + ext); S.note = 'Saved ' + name + '.' + ext + ', ' + (blob.size / 1e6).toFixed(1) + ' MB';
    } catch (e) { S.note = job.stop ? 'Cancelled. Nothing was saved.' : 'Not saved: ' + e.message; }
    S.job = null; draw();
  };
  document.addEventListener('change', e => { const k = e.target.dataset && e.target.dataset.cv; if (!k) return; S[k] = e.target.value; S.note = ''; S.frame = 0; play(false); e.target.blur(); if (k === 'src') load(); else draw(); });
  document.addEventListener('input', e => { if (e.target.id === 'cvSlider') { play(false); S.frame = +e.target.value; preview(); } });
  document.addEventListener('click', e => {
    if (e.target.closest('#cvPlay')) return void play(!S.playing);
    const b = e.target.closest('[data-cvx]'); if (!b) return; if (b.dataset.cvx === 'stop') { if (S.job) S.job.stop = true; } else save(b.dataset.cvx);
  });
  C.natPages[PAGE] = { title: 'Results: CFD videos', stage: 'nozzle', mount: () => { runs(); if (!S.movie) load(); else draw(); }, after: () => draw() };
  const after = C.STATE.RESULTS.findIndex(x => x.id === 'R.2d'); C.STATE.RESULTS.splice(after + 1, 0, { id: 'R.2e', label: 'CFD videos', emb: PAGE });
  C.cfdVideo = { S, load, save };
})(typeof window !== 'undefined' ? window : globalThis);
