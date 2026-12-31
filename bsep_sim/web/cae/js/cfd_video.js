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
    /* the frames of the start-up video in order. Those up to EARLY seconds are close together in time and each is held longer */
    EARLY: 0.8e-3,
    hold: t => (t <= P.EARLY ? 3 : 2),
    schedule: times => times.flatMap((t, i) => Array(P.hold(t)).fill(i)),
    /* seconds of flow that one second of video shows at frame i */
    rate: (times, i, fps) => (times[Math.max(i, 1)] - times[Math.max(i, 1) - 1]) * fps / P.hold(times[i]),
    /* how much of the field is left at (x, r): all of it in the nozzle, faded towards the edges of the picture and behind the back of the nozzle */
    fade: (m, x, r) => {
      const step = v => { const u = Math.max(0, Math.min(1, v)); return u * u * (3 - 2 * u); }, a = Math.abs(r), re = m.d_exit / 2;
      if (x <= m.x_exit) return 1;
      const back = a <= 1.1 * re ? 1 : 1 - step((a - 1.1 * re) / re) * (1 - step((x - m.x_exit) / (0.9 * m.d_exit)));
      return back * step((m.r1 - a) / (0.35 * m.r1)) * step((m.x1 - x) / (0.14 * (m.x1 - m.x0)));
    },
    /* how much of the gas behind the nozzle is drawn at Mach number M: none of the gas at rest, so that the outside air has no edge */
    still: M => { const u = Math.max(0, Math.min(1, (M - 0.03) / 0.3)); return u * u * (3 - 2 * u); },
    /* how far the manifold video is into its close-up at part p of its length: 0 the whole ring, 1 held on one passage */
    closeup: p => { const u = Math.max(0, Math.min(1, Math.min((p - 0.38) / 0.12, (1 - p) / 0.12))); return u * u * (3 - 2 * u); },
    /* colour of the glowing look from temperature T, Mach number and pressure in bar: [r, g, b, alpha]. A look, not a radiation model */
    glow: (T, mach, p, T0) => {
      const c = v => Math.max(0, Math.min(1, v)), I = Math.pow(c((T - 400) / (T0 - 400)), 1.2) * (0.35 + 0.65 * c(mach / 1.5)) * Math.max(0.8, Math.min(1.15, Math.pow(p / 1.013, 0.2)));
      return [255 * c(2 * I), 255 * c(1.7 * I - 0.3), 255 * c(2.4 * I - 1.15), c(2.2 * I)].map((v, i) => (i < 3 ? Math.round(v) : v));
    },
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
  const VIEWS = { time: 'Start-up over time', stream: 'Settled flow: streamlines', slice: 'Settled flow: moving slice', turn: 'Settled flow: turned cutaway', manifold: 'Fuel manifold: streamlines' };
  const LOOKS = { schlieren: 'Schlieren look', glow: 'Glowing plume (a look)' };
  const S = { src: 'demo', view: 'time', q: 'mach', frame: 0, movie: null, man: null, err: '', runs: [], playing: false, job: null, note: '' };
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
  const loadManifold = async () => {
    try { const d = await api('GET', '/api/cfd/movie?kind=manifold'); S.man = d; } catch (e) { S.err = e.message; }
    draw();
  };
  const runs = async () => { try { const d = await api('GET', '/api/cfd/jobs'); S.runs = d.jobs.filter(j => j.name === 'nozzle_startup' && (j.state === 'finished' || j.state === 'stopped')); } catch (e) { S.runs = []; } draw(); };

  /* ---- drawing on any canvas ---- */
  const canvas = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
  /* the field of one frame (-1: settled) as an image of the half plane, r upwards, or of both halves */
  const image = (m, key, f, both) => {
    const id = key + ':' + f + ':' + both; let c = m.cache.get(id); if (c) return c;
    const { nx, nr } = m, F = f < 0 ? m.S : m.F[f], a = F[key], h = both ? 2 * nr - 1 : nr; c = canvas(nx, h); const g = c.getContext('2d'), d = g.createImageData(nx, h);
    if (!m.alpha) m.alpha = Float32Array.from({ length: nx * nr }, (_, k) => P.fade(m, m.x0 + (m.x1 - m.x0) * (k % nx) / (nx - 1), m.r1 * Math.floor(k / nx) / (nr - 1)));
    for (let y = 0; y < h; y++) {
      const j = both ? Math.abs(nr - 1 - y) : nr - 1 - y;
      for (let i = 0; i < nx; i++) {
        const k = j * nx + i, o = 4 * (y * nx + i); if (!m.fluidB[k]) continue; let col, al = m.alpha[k];
        if (key === 'glow') { const q = m.quantities; col = P.glow(P.value(q.T, F.T[k]), P.value(q.mach, F.mach[k]), P.value(q.p, F.p[k]), m.gas.T0); al *= col[3]; }
        else if (key === 'schlieren') { const v = Math.round(12 + 243 * Math.pow(a[k] / 255, 0.7)); col = [v, v, Math.min(255, v + 8)]; }
        else col = LUT[a[k]];
        if ((key === 'mach' || key === 'T') && m.x0 + (m.x1 - m.x0) * i / (nx - 1) > m.x_exit) al *= P.still(P.value(m.quantities.mach, F.mach[k]));
        d.data[o] = col[0]; d.data[o + 1] = col[1]; d.data[o + 2] = col[2]; d.data[o + 3] = Math.round(255 * al);
      }
    }
    g.putImageData(d, 0, 0); if (m.cache.size > 300) m.cache.clear(); m.cache.set(id, c); return c;
  };
  const BG = '#0d1117', INK = '#e6edf3', DIM = '#8b949e';
  const text = (g, s, x, y, size, col, align) => { g.fillStyle = col || INK; g.font = size + 'px Verdana, sans-serif'; g.textAlign = align || 'left'; g.fillText(s, x, y); g.textAlign = 'left'; };
  const num3 = v => (v >= 100 ? Math.round(v).toLocaleString('en-GB') : String(+v.toPrecision(3)));
  const legend = (g, m, key, x, y, w, h) => {
    if (LOOKS[key]) return text(g, key === 'glow' ? 'A look for presentation: brightness from temperature, speed and pressure. Not a radiation model.' : 'Schlieren look: brightness from the size of the density gradient, clipped. No scale.', x, y + h, 22, INK);
    const Q = m.quantities[key]; for (let i = 0; i < w; i++) { const c = LUT[Math.round(i / (w - 1) * 255)]; g.fillStyle = 'rgb(' + c + ')'; g.fillRect(x + i, y, 1.5, h); }
    for (let k = 0; k <= 4; k++) text(g, num3(P.value(Q, k * 63.75)), x + k * w / 4, y + h + 24, 18, INK, k === 0 ? 'left' : k === 4 ? 'right' : 'center');
    text(g, Q.label + (Q.unit ? ', ' + Q.unit : '') + (Q.log ? ' (log scale)' : ''), x, y - 10, 20, INK);
  };
  const wallPath = (g, m, X, Y, sign) => { g.beginPath(); m.wall.x.forEach((x, i) => g[i ? 'lineTo' : 'moveTo'](X(x), Y(sign * m.wall.r[i]))); g.stroke(); };
  /* the picture blurred by 18 px. Safari has no canvas filter: there it is drawn small and stretched back over itself at 25 small offsets */
  const halo = (g, img, x, y, w, h) => {
    if ('filter' in g) { g.filter = 'blur(18px)'; return g.drawImage(img, x, y, w, h); }
    const pad = 60, t = canvas(Math.ceil((w + 2 * pad) / 10), Math.ceil((h + 2 * pad) / 10)), k = t.getContext('2d'), sx = t.width / (w + 2 * pad), sy = t.height / (h + 2 * pad);
    k.imageSmoothingQuality = 'high'; k.globalCompositeOperation = 'lighter'; k.globalAlpha = 1 / 25;
    for (const dx of [-28, -14, 0, 14, 28]) for (const dy of [-28, -14, 0, 14, 28]) k.drawImage(img, (pad + dx) * sx, (pad + dy) * sy, w * sx, h * sy);
    g.drawImage(t, x - pad, y - pad, w + 2 * pad, h + 2 * pad);
  };
  /* the flat section, both halves. Returns the maps from metres to pixels */
  const section = (g, m, key, f, box) => {
    const L = m.x1 - m.x0, s = Math.min(box.w / L, box.h / (2 * m.r1)), w = L * s, h = 2 * m.r1 * s, x0 = box.x + (box.w - w) / 2, y0 = box.y + (box.h - h) / 2;
    const X = x => x0 + (x - m.x0) * s, Y = r => y0 + h / 2 - r * s; g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high'; const img = image(m, key, f, true); g.drawImage(img, x0, y0, w, h);
    if (key === 'glow') { g.save(); g.globalCompositeOperation = 'lighter'; halo(g, img, x0, y0, w, h); g.restore(); }
    g.strokeStyle = INK; g.lineWidth = 3; wallPath(g, m, X, Y, 1); wallPath(g, m, X, Y, -1); 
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
  const W = 1920, TALL = 1080;
  const header = (g, title, note, m) => {
    text(g, title, 40, 58, 36); text(g, note, 40, 98, 22, DIM);
    text(g, 'UNVALIDATED. ' + m.cells.toLocaleString('en-GB') + ' cells' + (m.lines && m.kind === 'manifold' ? '.' : ', one gas, frictionless walls.'), W - 40, 58, 22, '#f0b429', 'right');
  };
  const paint = (cv, m, view, key, phase, f) => {
    const g = cv.getContext('2d'); g.setTransform(cv.width / W, 0, 0, cv.height / TALL, 0, 0); g.fillStyle = BG; g.fillRect(0, 0, W, TALL);
    if (view === 'manifold') return manifold(g, m, phase);
    const box = { x: 0, y: 120, w: W, h: 790 };
    body(g, m, view, key, phase, f, box);
    header(g, VIEWS[view], view === 'time' ? 'Time-resolved run. Inlet pressure ramp ' + (m.ramp * 1e3).toFixed(1) + ' ms. The ramp is a chosen one with no valve model. The first ' + P.EARLY * 1e3 + ' ms plays slower.'
      : 'One settled solution (mean of ' + (m.steady.t_from * 1e3).toFixed(2) + ' to ' + (m.steady.t_to * 1e3).toFixed(2) + ' ms, halves differ ' + (m.steady.change * 100).toFixed(1) + ' % in pressure). Motion here is not change in time.', m);
    legend(g, m, key, 40, 970, 760, 24);
    if (view === 'time') {
      text(g, (m.times[f] * 1e3).toFixed(2) + ' ms', 40, 190, 72);
      text(g, '1 s of video = ' + (P.rate(m.times, f, 20) * 1e3).toFixed(2) + ' ms of flow', 44, 228, 22, DIM);
      chamberHistory(g, m, m.times[f], 1340, 950, 540, 90);
    }
  };
  const body = (g, m, view, key, phase, f, box) => {
    if (view === 'time') { section(g, m, key, f, box); return; }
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
      const v = section(g, m, key, -1, { x: 0, y: 150, w: 1300, h: 760 }), x = m.x0 + (m.x1 - m.x0) * (0.47 - 0.45 * Math.cos(TAU * phase)), i = Math.round((x - m.x0) / (m.x1 - m.x0) * (m.nx - 1));
      g.strokeStyle = '#fff'; g.lineWidth = 3; g.beginPath(); g.moveTo(v.X(x), v.y0); g.lineTo(v.X(x), v.y0 + v.h); g.stroke();
      const cx = 1610, cy = 520, Rp = 280, ring = Rp / (m.nr - 1), img = image(m, key, -1, false);
      const px = img.getContext('2d').getImageData(i, 0, 1, m.nr).data, disc = g.createRadialGradient(cx, cy, 0, cx, cy, Rp);
      for (let j = 0; j < m.nr; j++) { const o = 4 * (m.nr - 1 - j); disc.addColorStop(j / (m.nr - 1), 'rgba(' + px[o] + ',' + px[o + 1] + ',' + px[o + 2] + ',' + px[o + 3] / 255 + ')'); }
      g.fillStyle = disc; g.beginPath(); g.arc(cx, cy, Rp, 0, TAU); g.fill();
      let jw = 0; while (jw < m.nr - 1 && m.fluidB[(jw + 1) * m.nx + i]) jw++;
      if (x <= m.x_exit) { g.strokeStyle = INK; g.lineWidth = 3; g.beginPath(); g.arc(cx, cy, ring * (jw + 0.5), 0, TAU); g.stroke(); }
      text(g, 'Cross-section ' + (x * 1e3).toFixed(0) + ' mm from the throat', cx, 190, 22, INK, 'center');
      if (!LOOKS[key]) text(g, 'On the axis: ' + num3(P.value(m.quantities[key], m.S[key][i])) + ' ' + m.quantities[key].unit, cx, 850, 22, INK, 'center');
      return;
    }
    turned(g, m, key, -1, phase);
  };
  /* a cutaway of the flow that swings about the upright axis: the two faces of a removed quarter carry the field, and the wall is a copper shell */
  const turned = (g, m, key, f, phase) => {
    const yaw = -0.45 + 0.6 * Math.sin(TAU * phase), pitch = 0.36, xm = (m.x0 + m.x1) / 2, s = 1650 / (m.x1 - m.x0), cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch), th = 0.07 * m.d_exit;
    /* x along the engine axis, y up, z towards the viewer at yaw 0 */
    const turn = (x, y, z) => { const X = x * cy + z * sy, Z = -x * sy + z * cy; return [X, y * cp - Z * sp, Z * cp + y * sp]; };
    const at = (x, y, z) => { const p = turn(x - xm, y, z); return [960 + p[0] * s, 540 - p[1] * s, p[2]]; };
    const face = (ay, az) => {                                                       /* the half plane along (ay, az) from the axis, as the image under an affine map */
      const img = image(m, key, f, false), o = at(m.x0, m.r1 * ay, m.r1 * az), ex = at(m.x1, m.r1 * ay, m.r1 * az), ey = at(m.x0, 0, 0);
      g.save(); g.imageSmoothingQuality = 'high'; g.transform((ex[0] - o[0]) / img.width, (ex[1] - o[1]) / img.width, (ey[0] - o[0]) / img.height, (ey[1] - o[1]) / img.height, o[0], o[1]); g.drawImage(img, 0, 0); g.restore();
    };
    /* lit copper: diffuse light from the upper left front and a narrow highlight */
    const L = [-0.35, 0.62, 0.70], H2 = [-0.19, 0.34, 0.92], metal = (n, base) => { const v = turn(...n), k = Math.hypot(...v), d = Math.max(0, (v[0] * L[0] + v[1] * L[1] + v[2] * L[2]) / k), h = Math.pow(Math.max(0, (v[0] * H2[0] + v[1] * H2[1] + v[2] * H2[2]) / k), 28); return 'rgb(' + base.map(c => Math.min(255, Math.round(c * (0.28 + 0.85 * d) + 200 * h))).join(',') + ')'; };
    const poly = (pts, fill) => { g.fillStyle = g.strokeStyle = fill; g.lineWidth = 1; g.beginPath(); pts.forEach((p, i) => g[i ? 'lineTo' : 'moveTo'](p[0], p[1])); g.closePath(); g.fill(); g.stroke(); };
    const X = m.wall.x, R = m.wall.r, n = 90, ang = k => Math.PI / 2 + 1.5 * Math.PI * k / n, pt = (i, a, t) => at(X[i], (R[i] + t) * Math.cos(a), (R[i] + t) * Math.sin(a));
    const inner = [], outer = [];
    for (let i = 0; i + 2 < X.length; i += 2) {
      const slope = (R[i + 2] - R[i]) / (X[i + 2] - X[i]);
      for (let k = 0; k < n; k++) {
        const a = ang(k + 0.5), nrm = [-slope, Math.cos(a), Math.sin(a)], seen = turn(...nrm)[2] > 0, t = seen ? th : 0;
        const q = { pts: [pt(i, ang(k), t), pt(i + 2, ang(k), t), pt(i + 2, ang(k + 1), t), pt(i, ang(k + 1), t)] }; q.z = (q.pts[0][2] + q.pts[2][2]) / 2;
        const front = turn(0, Math.cos(a), Math.sin(a))[2] > -0.35;      /* a cone can show its outer side from behind the flow, and is then drawn before it */
        const c = seen ? metal(nrm, [176, 108, 70]) : metal(nrm.map(v => -v), [128, 74, 48]);
        (seen && front ? outer : inner).push(Object.assign(q, { c }));
      }
    }
    for (const list of [inner, outer]) list.sort((a, b) => a.z - b.z);
    const ring = (i, sign) => { if (turn(sign, 0, 0)[2] <= 0) return; for (let k = 0; k < n; k++) poly([pt(i, ang(k), 0), pt(i, ang(k), th), pt(i, ang(k + 1), th), pt(i, ang(k + 1), 0)], metal([sign, 0, 0], [196, 126, 84])); };
    const lip = a => { for (let i = 0; i + 2 < X.length; i += 2) poly([pt(i, a, 0), pt(i + 2, a, 0), pt(i + 2, a, th), pt(i, a, th)], metal([0, -Math.sin(a), Math.cos(a)].map(v => (a > Math.PI ? v : -v)), [214, 142, 96])); };
    inner.forEach(q => poly(q.pts, q.c));
    [[1, 0], [0, 1], [-1, 0]].map(d => ({ d, z: at(m.x_exit, m.r1 / 3 * d[0], m.r1 / 3 * d[1])[2] })).sort((a, b) => a.z - b.z).forEach(o => face(o.d[0], o.d[1]));
    outer.forEach(q => poly(q.pts, q.c)); lip(TAU); lip(Math.PI / 2); ring(0, -1); ring(X.length - 1 - ((X.length - 1) % 2), 1);
  };

  /* the built-in fuel manifold: the ring as glass, streamlines of the settled flow coloured by speed, marks that run along them, and a held close-up */
  const manifold = (g, m, phase) => {
    const V = m.surface.positions, F = m.surface.triangles;
    if (!m.paths) {
      m.paths = m.lines.map(l => { let t = 0; return l.map((p, i) => { if (i) t += Math.hypot(p[0] - l[i - 1][0], p[1] - l[i - 1][1], p[2] - l[i - 1][2]) / 1000 / Math.max(p[3], 0.05 * m.v_top); return [p[0], p[1], p[2], p[3], t]; }); });
      let R = 0, x0 = 1e9, x1 = -1e9; for (let i = 0; i < V.length; i += 3) { R = Math.max(R, Math.hypot(V[i + 1], V[i + 2])); x0 = Math.min(x0, V[i]); x1 = Math.max(x1, V[i]); } m.R = R; m.xc = (x0 + x1) / 2;
      const times = m.paths.map(l => l[l.length - 1][4]).sort((a, b) => a - b); m.period = times[times.length >> 1];
      m.normals = new Float32Array(V.length);                                        /* one normal per corner, so that the shading is smooth */
      for (let i = 0; i < F.length; i += 3) {
        const [a, b, c] = [3 * F[i], 3 * F[i + 1], 3 * F[i + 2]], u = [0, 1, 2].map(k => V[b + k] - V[a + k]), w = [0, 1, 2].map(k => V[c + k] - V[a + k]);
        const n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]; for (const o of [a, b, c]) for (let k = 0; k < 3; k++) m.normals[o + k] += n[k];
      }
      m.skin = canvas(W, TALL);
    }
    const z = P.closeup(phase), mix = (a, b) => a + (b - a) * z, wide = TAU * phase * 1.6 + 0.3, th = Math.atan2(m.focus[2], m.focus[1]);
    let turnTo = -Math.PI / 2 - th - wide; turnTo -= TAU * Math.round(turnTo / TAU);     /* the passage comes to the front by the shorter way round */
    const spin = wide + turnTo * z, tilt = mix(0.82, 0.62), c = Math.cos(spin), sn = Math.sin(spin), ct = Math.cos(tilt), st = Math.sin(tilt), s = 510 / m.R * mix(1, 3.4);
    const flat = (x, y, w) => { const u = y * c - w * sn, v = y * sn + w * c, a = x - m.xc; return [u, v * ct + a * st, a * ct - v * st]; };     /* right, up, towards the viewer */
    const f = flat(...m.focus), cx = -f[0] * s * z, cy = f[1] * s * z, at = (x, y, w) => { const q = flat(x, y, w); return [960 + q[0] * s + cx, mix(560, 540) - q[1] * s + cy]; };
    const pts = [], lit = [], N = m.normals;
    for (let i = 0; i < V.length; i += 3) {
      const q = flat(V[i] + 0, V[i + 1], V[i + 2]), u = N[i + 1] * c - N[i + 2] * sn, v = N[i + 1] * sn + N[i + 2] * c, d = (N[i] * ct - v * st) / Math.hypot(N[i], u, v);
      pts.push([960 + q[0] * s + cx, mix(560, 540) - q[1] * s + cy, q[2]]); lit.push(Math.pow(1 - Math.min(1, Math.abs(d)), 1.6));      /* brightest where seen edge-on, like glass */
    }
    const tris = []; for (let i = 0; i < F.length; i += 3) tris.push([F[i], F[i + 1], F[i + 2], pts[F[i]][2] + pts[F[i + 1]][2] + pts[F[i + 2]][2]]);
    tris.sort((a, b) => a[3] - b[3]);
    const k = m.skin.getContext('2d'); k.clearRect(0, 0, W, TALL); k.lineWidth = 1;
    for (const t of tris) {
      const l = (lit[t[0]] + lit[t[1]] + lit[t[2]]) / 3; k.fillStyle = k.strokeStyle = 'rgb(' + Math.round(40 + 140 * l) + ',' + Math.round(52 + 160 * l) + ',' + Math.round(72 + 183 * l) + ')';
      k.beginPath(); k.moveTo(pts[t[0]][0], pts[t[0]][1]); k.lineTo(pts[t[1]][0], pts[t[1]][1]); k.lineTo(pts[t[2]][0], pts[t[2]][1]); k.closePath(); k.fill(); k.stroke();
    }
    g.globalAlpha = 0.5; g.drawImage(m.skin, 0, 0, W, TALL); g.globalAlpha = 1;
    const col = v => LUT[Math.min(255, Math.round(255 * v / m.v_top))], draw = (seg, width, alpha) => seg.forEach((list, b) => { if (!list.length) return; g.strokeStyle = 'rgba(' + col((b + 0.5) / 24 * m.v_top) + ',' + alpha + ')'; g.lineWidth = width * mix(1, 1.6); g.beginPath(); for (const [a, q] of list) { g.moveTo(...a); g.lineTo(...q); } g.stroke(); });
    const thin = Array.from({ length: 24 }, () => []), marks = Array.from({ length: 24 }, () => []), bin = v => Math.min(23, Math.floor(24 * v / m.v_top));
    const gap = m.period / 4;
    m.paths.forEach((l, n0) => {
      const P2 = l.map(p => at(p[0], p[1], p[2])); for (let i = 1; i < l.length; i++) thin[bin(l[i][3])].push([P2[i - 1], P2[i]]);
      let i = 1; for (let t = ((phase * 13 + n0 * 0.618) % 1) * gap; t < l[l.length - 1][4]; t += gap) { while (l[i][4] < t) i++; for (let j = Math.max(1, i - 3); j <= i; j++) marks[bin(l[j][3])].push([P2[j - 1], P2[j]]); }
    });
    g.lineCap = 'round'; draw(thin, 2.2, 0.6); g.globalCompositeOperation = 'lighter'; draw(marks, 17, 0.12); g.globalCompositeOperation = 'source-over'; draw(marks, 7, 1); g.lineCap = 'butt';
    const band = g.createLinearGradient(0, 0, 0, 210); band.addColorStop(0.7, BG); band.addColorStop(1, 'rgba(13,17,23,0)'); g.fillStyle = band; g.fillRect(0, 0, W, 210);    /* the close-up runs under the title */
    if (z > 0.9) text(g, 'Close-up: jacket channels into the ring, and one passage out', 40, 150, 30);
    header(g, VIEWS.manifold, 'One settled solution (time average). Motion here is not change in time. Fuel from the ' + m.channels + ' jacket channels into the ring and out through ' + m.passages + ' passages.', m);
    legend(g, { quantities: { v: { label: 'Speed', unit: 'm/s', lo: 0, hi: m.v_top } } }, 'v', 40, 970, 760, 24);
    text(g, 'Pressure drop ' + m.dp_bar.toFixed(2) + ' bar, channel flows within ' + (100 * m.spread).toFixed(1) + ' % of each other.' + (m.settled ? '' : ' Not settled.'), W - 40, 1000, 22, DIM, 'right');
  };

  /* ---- the page ---- */
  const data = () => (S.view === 'manifold' ? S.man : S.movie), frames = m => (S.view === 'time' ? m.play.length : S.view === 'manifold' ? 390 : 240), fps = () => (S.view === 'time' ? 20 : 30);
  const at = (cv, m, i) => paint(cv, m, S.view, S.q, i / frames(m), S.view === 'time' ? m.play[i] : -1);
  const preview = () => { const cv = q('#cvCanvas'), m = data(); if (cv && m) { at(cv, m, Math.min(S.frame, frames(m) - 1)); const s = q('#cvSlider'); if (s) s.value = S.frame; } };
  let timer = 0;
  const play = v => {
    S.playing = v; clearInterval(timer); if (v) timer = setInterval(() => { if (!on() || !data() || S.job) return play(false); S.frame = (S.frame + 1) % frames(data()); preview(); }, 1000 / fps());
    const b = q('#cvPlay'); if (b) b.textContent = v ? 'Pause' : 'Play';
  };
  const opt = (v, t, now) => '<option value="' + H(v) + '"' + (v === now ? ' selected' : '') + '>' + H(t) + '</option>';
  const html = () => {
    const m = data(), man = S.view === 'manifold', sel = (k, label, items) => '<label class="v3r"><span>' + label + '</span><select class="v3sel" data-cv="' + k + '">' + items.map(o => opt(o[0], o[1], S[k])).join('') + '</select></label>';
    const controls = '<div style="display:flex;flex-wrap:wrap;gap:6px 18px;margin-bottom:8px">' + sel('view', 'View', Object.entries(VIEWS))
      + (man ? '' : sel('src', 'Run', [['demo', 'Demo engine, stored run']].concat(S.runs.map(j => [j.id, 'Your run ' + new Date(j.created * 1000).toLocaleString('en-GB') + (j.state === 'stopped' ? ', stopped early' : '')])))
        + sel('q', 'Colour', (m ? Object.entries(m.quantities).filter(e => e[0] !== 'schlieren').map(([k, v]) => [k, v.label]) : [['mach', 'Mach number']]).concat(Object.entries(LOOKS)))) + '</div>';
    const body = !m ? '<div class="empty">' + (S.err ? GL.fail + ' ' + H(S.err) : 'Reading the run') + '</div>'
      : '<canvas id="cvCanvas" width="1280" height="720" style="width:100%;border-radius:6px" role="img" aria-label="' + H(VIEWS[S.view]) + '"></canvas>'
        + '<div class="act"><button class="bt sm def" id="cvPlay">' + (S.playing ? 'Pause' : 'Play') + '</button><input id="cvSlider" type="range" min="0" max="' + (frames(m) - 1) + '" value="' + S.frame + '" aria-label="Frame" style="flex:1"><button class="bt sm" data-cvx="png"' + (S.job ? ' disabled' : '') + '>Save picture</button><button class="bt sm" data-cvx="video"' + (S.job || !C.view3d.looks.videoType() ? ' disabled' : '') + '>Save video</button>' + (S.job ? '<button class="bt sm" data-cvx="stop">Cancel</button>' : '') + '</div>'
        + '<div class="hint" id="cvNote" role="status">' + H(S.note || (C.view3d.looks.videoType() ? 'Video is 1080p, ' + (frames(m) / fps()).toFixed(0) + ' s. Keep this window in front while it records.' : 'This browser cannot record video.')) + '</div>';
    return '<div class="natpage" style="--mod:var(--a-neutral)"><div class="xyt">' + cap('cfd-videos', 'CFD videos', 'the nozzle and plume starting up, and the settled flow') + '<div class="cbd">' + controls + body
      + '<div class="hint">A run for the open engine: Results, Solver runs, Start-up of the nozzle and plume. It needs OpenFOAM and takes about an hour on 4 cores. The manifold view and the stored run are of the demo engine. The walls have no friction, one gas fills the domain including the still air, and the inlet pressure rises on a straight line.</div></div></div></div>';
  };
  const draw = () => { if (!on()) return; const nat = q('#nat'); if (!nat) return; C.keepFocus(nat, () => { nat.innerHTML = html(); }); preview(); };
  const save = async kind => {
    const m = data(), L = C.view3d.looks; if (!m || S.job) return; play(false); const job = S.job = { stop: false }, out = canvas(1920, 1080);
    const name = ((S.src === 'demo' ? m.name : (engine.cfg && engine.cfg.name) || m.name) || 'run').replace(/[^\w.-]+/g, '_') + '_' + S.view + (S.view === 'manifold' ? '' : '_' + S.q);
    job.on = (i, n, _, what) => { const e = q('#cvNote'); if (e) e.textContent = what + ' ' + i + ' of ' + n; };
    draw();
    try {
      let blob, ext;
      if (kind === 'png') { at(out, m, Math.min(S.frame, frames(m) - 1)); blob = await new Promise(r => out.toBlob(r, 'image/png')); ext = 'png'; }
      else { blob = await L.record(out, frames(m), fps(), i => at(out, m, i), job); ext = /mp4/.test(blob.type) ? 'mp4' : 'webm'; }
      saveBlob(blob, name + '.' + ext); S.note = 'Saved ' + name + '.' + ext + ', ' + (blob.size / 1e6).toFixed(1) + ' MB' + L.slow(job);
    } catch (e) { S.note = job.stop ? 'Cancelled. Nothing was saved.' : 'Not saved: ' + e.message; }
    S.job = null; draw();
  };
  document.addEventListener('change', e => { const k = e.target.dataset && e.target.dataset.cv; if (!k) return; S[k] = e.target.value; S.note = ''; S.frame = 0; play(false); e.target.blur(); if (k === 'src') load(); else { if (k === 'view' && S.view === 'manifold' && !S.man) loadManifold(); draw(); } });
  document.addEventListener('input', e => { if (e.target.id === 'cvSlider') { play(false); S.frame = +e.target.value; preview(); } });
  document.addEventListener('click', e => {
    if (e.target.closest('#cvPlay')) return void play(!S.playing);
    const b = e.target.closest('[data-cvx]'); if (!b) return; if (b.dataset.cvx === 'stop') { if (S.job) S.job.stop = true; } else save(b.dataset.cvx);
  });
  C.natPages[PAGE] = { title: 'Results: CFD videos', stage: 'nozzle', mount: () => { runs(); if (!S.movie) load(); else draw(); }, after: () => draw() };
  const after = C.STATE.RESULTS.findIndex(x => x.id === 'R.2d'); C.STATE.RESULTS.splice(after + 1, 0, { id: 'R.2e', label: 'CFD videos', emb: PAGE });
  C.cfdVideo = { S, load, save };
})(typeof window !== 'undefined' ? window : globalThis);
