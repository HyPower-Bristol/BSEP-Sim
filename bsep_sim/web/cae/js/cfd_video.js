// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: Results > CFD videos. A nozzle and plume start-up run of OpenFOAM (bsep_sim/cfd/movie.py) played over time, and views of the settled flow at its
   end: streamlines, a moving cross-section and a turned cutaway. A settled view moves, but nothing in it changes with time, and each frame says so.
   Export as PNG or video (looks.js). */
(function (root) {
  /* ---- pure part, tested in node (tests/test_cfd_video.py) ---- */
  const bytes = s => (typeof atob === 'function' ? Uint8Array.from(atob(s), c => c.charCodeAt(0)) : new Uint8Array(Buffer.from(s, 'base64')));
  const P = {
    bytes,
    UP: 3,
    /* a field of bytes (nr rows from the axis outwards, nx columns) on a grid UP times finer, as floats: a smooth curve through the stored points (Catmull-Rom), first
       along the rows and then across them. The axis is a mirror. wall[i]: the last row in the gas at column i. Rows above it repeat it, so that no colour of the
       metal side runs into the gas */
    finer: (a, nx, nr, wall) => {
      const U = P.UP, W = (nx - 1) * U + 1, H = (nr - 1) * U + 1, mid = new Float32Array(W * nr), out = new Float32Array(W * H), w = Array.from({ length: U }, (_, k) => { const t = k / U; return [(-t + 2 * t * t - t * t * t) / 2, (2 - 5 * t * t + 3 * t * t * t) / 2, (t + 4 * t * t - 3 * t * t * t) / 2, (t * t * t - t * t) / 2]; });
      const at = (j, i) => a[Math.min(j, wall ? wall[i] : j) * nx + i];
      for (let j = 0; j < nr; j++) for (let i = 0; i < nx; i++) { const b = at(j, i), o = j * W + i * U; if (i === nx - 1) { mid[o] = b; break; } let b1 = b, p = at(j, Math.max(0, i - 1)); const c = at(j, i + 1), d = at(j, Math.min(nx - 1, i + 2)), metal = n => wall && j > wall[n]; if (metal(i) && !metal(i + 1)) b1 = p = c; else if (i && metal(i - 1) && !metal(i)) p = b;      /* the gas behind the lip takes nothing from the metal beside it */
        for (let k = 0; k < U; k++) mid[o + k] = w[k][0] * p + w[k][1] * b1 + w[k][2] * c + w[k][3] * d; }
      for (let j = 0; j < nr; j++) {
        const q0 = (j ? j - 1 : 1) * W, q1 = j * W, q2 = Math.min(nr - 1, j + 1) * W, q3 = Math.min(nr - 1, j + 2) * W;
        for (let k = 0; k < (j === nr - 1 ? 1 : U); k++) { const [e, f, g, h] = w[k], o = (j * U + k) * W; for (let i = 0; i < W; i++) { const v = e * mid[q0 + i] + f * mid[q1 + i] + g * mid[q2 + i] + h * mid[q3 + i]; out[o + i] = v < 0 ? 0 : v > 255 ? 255 : v; } }
      }
      return { a: out, nx: W, nr: H };
    },
    /* round values for a scale of quantity q, as [value, place from 0 to 1] */
    ticks: (q, n = 6) => {
      const out = []; if (q.log) { for (let e = Math.floor(Math.log10(q.lo)); e <= Math.log10(q.hi); e++) for (const k of [1, 2, 5]) { const v = k * 10 ** e; if (v >= q.lo * 0.999 && v <= q.hi * 1.001) out.push([+v.toPrecision(3), Math.log(v / q.lo) / Math.log(q.hi / q.lo)]); } return out; }
      const raw = (q.hi - q.lo) / n, e = 10 ** Math.floor(Math.log10(raw)), st = [1, 2, 2.5, 5, 10].find(k => k * e >= raw * 0.999) * e; for (let v = Math.ceil(q.lo / st - 1e-9) * st; v <= q.hi + 1e-9 * st; v += st) out.push([+v.toPrecision(6), (v - q.lo) / (q.hi - q.lo)]); return out;
    },
    /* the bytes of a field from the text that movie.py `_diff` wrote: the change along x of the change along r, moved by 80 */
    undiff: (s, nx) => { const a = new Uint8Array(s.length); for (let k = 0, sum = 0; k < a.length; k++) { if (k % nx === 0) sum = 0; sum += s.charCodeAt(k) - 80; a[k] = sum + (k >= nx ? a[k - nx] : 0); } return a; },
    /* the frames of the start-up video in order. Up to EARLY seconds (as in movie.py) the video is slow: a picture of the screen for each 4 microseconds, up to three for a frame */
    EARLY: 1.05e-3,
    hold: (times, i) => (times[i] > P.EARLY ? 1 : Math.max(1, Math.min(3, Math.round((times[Math.max(i, 1)] - times[Math.max(i, 1) - 1]) / 4e-6)))),
    schedule: times => times.flatMap((t, i) => Array(P.hold(times, i)).fill(i)),
    /* seconds of flow that one second of video shows at frame i */
    rate: (times, i, fps) => (times[Math.max(i, 1)] - times[Math.max(i, 1) - 1]) * fps / P.hold(times, i),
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
    /* radius of the wall at x */
    radius: (w, x) => { let i = 1; while (i < w.x.length - 1 && w.x[i] < x) i++; const t = Math.max(0, Math.min(1, (x - w.x[i - 1]) / (w.x[i] - w.x[i - 1]))); return w.r[i - 1] + t * (w.r[i] - w.r[i - 1]); },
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
  const kept = {}, once = (k, f) => kept[k] || (kept[k] = f().catch(e => { delete kept[k]; throw e; }));      /* read once, for this page and for the videos in the others */
  const movie = src => once(src, async () => {
    const m = await api('GET', src === 'demo' ? '/api/cfd/movie' : '/api/cfd/jobs/' + encodeURIComponent(src) + '/movie'), fluid = bytes(m.fluid), read = m.version > 1 ? s => P.undiff(s, m.nx) : bytes, dec = o => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, read(v)]));
    m.F = m.frames.map(dec); m.S = dec(m.steady.fields); m.frames = null; m.flow = { u: bytes(m.steady.u), v: bytes(m.steady.v), umax: m.steady.umax, fluid }; m.fluidB = fluid; m.play = P.schedule(m.times); m.cache = new Map(); m.lines = null; return m;
  }), ringData = () => once('manifold', () => api('GET', '/api/cfd/movie?kind=manifold'));
  const load = async () => {
    const src = S.src; S.movie = null; S.err = ''; S.frame = 0; draw();
    try {
      const m = await movie(src); if (src !== S.src) return;
      S.movie = m;
    } catch (e) { if (src === S.src) S.err = e.message; }
    draw();
  };
  const loadManifold = async () => {
    try { S.man = await ringData(); } catch (e) { S.err = e.message; }
    draw();
  };
  const runs = async () => { try { const d = await api('GET', '/api/cfd/jobs'); S.runs = d.jobs.filter(j => j.name === 'nozzle_startup' && (j.state === 'finished' || j.state === 'stopped')); } catch (e) { S.runs = []; } draw(); };

  /* ---- drawing on any canvas ---- */
  const canvas = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
  /* 256 colours of a quantity: inferno for the temperature and viridis for the rest, or the rainbow (field_plot.js) */
  /* 'lines': thin lines on the dark background, so without the dark end of the colours */
  const tables = {}, table = key => { const k = A.cmap + (key === 'T' || (/^(lines|warm)$/.test(key) ? key : '')); return tables[k] || (tables[k] = (key === 'lines' ? C.fieldPal('field', 366).slice(110) : key === 'warm' ? C.fieldPal('heat', 366).slice(110) : C.fieldPal(key === 'T' ? 'heat' : 'field', 256)).map(h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)))); };
  const field = (m, key, f) => (f < 0 ? m.S : m.F[f])[key], isLook = key => !!LOOKS[key];
  /* the last row in the gas at each column */
  const wallRow = m => m.wr || (m.wr = Int32Array.from({ length: m.nx }, (_, i) => { let j = 0; while (j < m.nr - 1 && m.fluidB[(j + 1) * m.nx + i]) j++; return j; }));
  /* the field of one frame (-1: settled) as a picture of the half plane, r upwards, or of both halves. soft: faded to nothing at the edges and where the gas outside is at rest */
  const image = (m, key, f, both, soft) => {
    const id = A.cmap + key + ':' + f + ':' + both + ':' + soft; let c = m.cache.get(id); if (c) return c;
    const up = k => P.finer(field(m, k, f), m.nx, m.nr, wallRow(m)), glow = key === 'glow', A0 = glow ? null : up(key), M = soft && !(key === 'schlieren') && key !== 'p' || glow ? (key === 'mach' ? A0 : up('mach')) : null, T = glow ? up('T') : null, pr = glow ? up('p') : null, { nx, nr } = A0 || M;
    const h = both ? 2 * nr - 1 : nr, Q = m.quantities, tab = isLook(key) ? null : table(key); c = canvas(nx, h); const g = c.getContext('2d'), d = g.createImageData(nx, h), D = d.data, xs = i => m.x0 + (m.x1 - m.x0) * i / (nx - 1);
    if (soft && !m.alpha) m.alpha = Float32Array.from({ length: nx * nr }, (_, k) => P.fade(m, xs(k % nx), m.r1 * Math.floor(k / nx) / (nr - 1)));
    const out = Array.from({ length: nx }, (_, i) => xs(i) > m.x_exit), stop = Array.from({ length: nx }, (_, i) => (out[i] ? nr : (wallRow(m)[Math.floor(i / P.UP)] + 3) * P.UP));
    for (let j = 0; j < nr; j++) for (let i = 0; i < nx; i++) {
      if (j > stop[i]) continue; const k = j * nx + i, o = 4 * ((nr - 1 - j) * nx + i); let r, gg, b, al = soft ? m.alpha[k] : 1;
      if (glow) { const q = P.glow(P.value(Q.T, T.a[k]), P.value(Q.mach, M.a[k]), P.value(Q.p, pr.a[k]), m.gas.T0); r = q[0]; gg = q[1]; b = q[2]; al *= q[3]; }
      else if (key === 'schlieren') { r = gg = 12 + 243 * Math.pow(A0.a[k] / 255, 0.7); b = Math.min(255, r + 8); }
      else { const v = A0.a[k], n = Math.min(254, v | 0), t = v - n, u = tab[n], w = tab[n + 1]; r = u[0] + (w[0] - u[0]) * t; gg = u[1] + (w[1] - u[1]) * t; b = u[2] + (w[2] - u[2]) * t; if (M && out[i]) al *= P.still(P.value(Q.mach, M.a[k])); }
      D[o] = r; D[o + 1] = gg; D[o + 2] = b; D[o + 3] = 255 * al;
    }
    if (both) for (let j = 1; j < nr; j++) D.copyWithin(4 * (nr - 1 + j) * nx, 4 * (nr - 1 - j) * nx, 4 * (nr - j) * nx);
    g.putImageData(d, 0, 0); if (m.cache.size > 11) m.cache.delete(m.cache.keys().next().value); m.cache.set(id, c); return c;
  };
  const BG = '#0d1117', INK = '#e6edf3', DIM = '#9aa4b0', LINE = '#6b7684';
  const text = (g, s, x, y, size, col, align) => { g.fillStyle = col || INK; g.font = size + 'px Arial, Helvetica, sans-serif'; g.textAlign = align || 'left'; g.fillText(s, x, y); g.textAlign = 'left'; };
  const num3 = v => (Math.abs(v) >= 1000 ? Math.round(v).toLocaleString('en-GB') : String(+v.toPrecision(3)));
  const name = Q => Q.label + (Q.unit ? ' [' + Q.unit + ']' : '');
  const seg = (g, x0, y0, x1, y1) => { g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke(); };
  /* the colour scale: upright and as tall as the field, or lying under a 3-D view */
  const scale = (g, key, Q, x, y, w, h) => {
    const up = h > w, tab = table(key), L = up ? g.createLinearGradient(0, y + h, 0, y) : g.createLinearGradient(x, 0, x + w, 0); for (let i = 0; i < 256; i++) L.addColorStop(i / 255, 'rgb(' + tab[i] + ')'); g.fillStyle = L; g.fillRect(x, y, w, h); g.strokeStyle = LINE; g.lineWidth = 1.5;
    for (const [v, t] of P.ticks(Q, up ? 7 : 6)) if (up) { seg(g, x + w, y + h - t * h, x + w + 8, y + h - t * h); text(g, num3(v), x + w + 14, y + h - t * h + 7, 21); } else { seg(g, x + t * w, y + h, x + t * w, y + h + 8); text(g, num3(v), x + t * w, y + h + 30, 21, INK, 'center'); }
    if (!up) return text(g, name(Q), x, y - 12, 22); g.save(); g.translate(x - 12, y + h / 2); g.rotate(-Math.PI / 2); text(g, name(Q) + (Q.log ? ', log scale' : ''), 0, 0, 21, INK, 'center'); g.restore();
  };
  /* left and bottom axes in mm, with round steps */
  const steps = (lo, hi, n) => P.ticks({ lo, hi }, n).map(t => t[0]);
  const axes = (g, X, Y, xr, yr, b, labels) => {
    g.strokeStyle = LINE; g.lineWidth = 1.5; seg(g, b.x, b.y, b.x, b.y + b.h); seg(g, b.x, b.y + b.h, b.x + b.w, b.y + b.h);
    if (xr) for (const v of steps(xr[0], xr[1], 9)) { seg(g, X(v), b.y + b.h, X(v), b.y + b.h + 8); if (labels[0] != null) text(g, String(v).replace('-', '\u2212'), X(v), b.y + b.h + 32, 21, INK, 'center'); }
    for (const v of yr) { seg(g, b.x - 8, Y(v), b.x, Y(v)); text(g, num3(v).replace('-', '\u2212'), b.x - 14, Y(v) + 7, 21, INK, 'right'); }
    if (labels[0]) text(g, labels[0], b.x + b.w / 2, b.y + b.h + 64, 21, INK, 'center'); if (labels[1]) { g.save(); g.translate(b.x - 76, b.y + b.h / 2); g.rotate(-Math.PI / 2); text(g, labels[1], 0, 0, 21, INK, 'center'); g.restore(); }
  };
  /* the picture blurred by 18 px. Safari has no canvas filter: there it is drawn small and stretched back over itself at 25 small offsets */
  const halo = (g, img, x, y, w, h) => {
    if ('filter' in g) { g.filter = 'blur(18px)'; return g.drawImage(img, x, y, w, h); }
    const pad = 60, t = canvas(Math.ceil((w + 2 * pad) / 10), Math.ceil((h + 2 * pad) / 10)), k = t.getContext('2d'), sx = t.width / (w + 2 * pad), sy = t.height / (h + 2 * pad);
    k.imageSmoothingQuality = 'high'; k.globalCompositeOperation = 'lighter'; k.globalAlpha = 1 / 25;
    for (const dx of [-28, -14, 0, 14, 28]) for (const dy of [-28, -14, 0, 14, 28]) k.drawImage(img, (pad + dx) * sx, (pad + dy) * sy, w * sx, h * sy);
    g.drawImage(t, x - pad, y - pad, w + 2 * pad, h + 2 * pad);
  };
  /* the flat section, both halves, its left edge at box.x and its middle in the box. The gas is cut along the wall itself. Returns the maps from metres to pixels */
  const section = (g, m, key, f, box) => {
    const L = m.x1 - m.x0, s = Math.min(box.w / L, box.h / (2 * m.r1)), w = L * s, h = 2 * m.r1 * s, x0 = box.x + (box.w - w) / 2, y0 = box.y + (box.h - h) / 2, soft = isLook(key), X = x => x0 + (x - m.x0) * s, Y = r => y0 + h / 2 - r * s, wx = m.wall.x, wr = m.wall.r, n = wx.length, th = 0.045 * m.d_exit;
    const img = image(m, key, f, true, soft), put = () => { g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high'; g.drawImage(img, x0 - w / (img.width - 1) / 2, y0 - h / (img.height - 1) / 2, w * img.width / (img.width - 1), h * img.height / (img.height - 1)); };
    g.save(); g.beginPath(); wx.forEach((x, i) => g[i ? 'lineTo' : 'moveTo'](X(x), Y(wr[i]))); g.lineTo(X(m.x_exit), y0); g.lineTo(x0 + w, y0); g.lineTo(x0 + w, y0 + h); g.lineTo(X(m.x_exit), y0 + h); for (let i = n - 1; i >= 0; i--) g.lineTo(X(wx[i]), Y(-wr[i])); g.closePath(); g.clip(); put(); g.restore();
    if (key === 'glow') { g.save(); g.globalCompositeOperation = 'lighter'; halo(g, img, x0, y0, w, h); g.restore(); }
    for (const sg of [1, -1]) {                                                       /* the wall as metal, of a drawn thickness */
      g.beginPath(); wx.forEach((x, i) => g[i ? 'lineTo' : 'moveTo'](X(x), Y(sg * wr[i]))); for (let i = n - 1; i >= 0; i--) { const a = Math.max(0, i - 1), b = Math.min(n - 1, i + 1), sl = (wr[b] - wr[a]) / (wx[b] - wx[a]), k = th / Math.hypot(1, sl); g.lineTo(X(Math.min(m.x_exit, wx[i] - sl * k)), Y(sg * (wr[i] + k))); }
      g.closePath(); g.fillStyle = '#8f99a6'; g.fill(); g.strokeStyle = '#dfe5ec'; g.lineWidth = 1.5; g.stroke();
    }
    return { X, Y, x0, y0, w, h, s };
  };
  const chamberHistory = (g, m, t, x, y, w, h) => {
    const T = m.times[m.times.length - 1], p = v => m.gas.p_amb + (m.gas.p0 - m.gas.p_amb) * Math.min(1, v / m.ramp), X = v => x + w * v / T, Y = v => y + h - h * p(v) / m.gas.p0;
    g.strokeStyle = LINE; g.lineWidth = 1.5; seg(g, x, y, x, y + h); seg(g, x, y + h, x + w, y + h); g.strokeStyle = INK; g.lineWidth = 2.5; g.beginPath(); g.moveTo(X(0), Y(0)); g.lineTo(X(m.ramp), Y(m.ramp)); g.lineTo(X(T), Y(T)); g.stroke();
    g.fillStyle = '#f0b429'; g.beginPath(); g.arc(X(t), Y(t), 7, 0, TAU); g.fill();
    text(g, 'Inlet total pressure ' + (p(t) / 1e5).toFixed(1) + ' of ' + (m.gas.p0 / 1e5).toFixed(1) + ' bar', x - 16, y + h - 2, 21, INK, 'right');
  };
  /* the quantity along the axis, under the field and on the same x axis */
  const axisLine = (g, m, key, f, v, b) => {
    const Q = m.quantities[key], a = field(m, key, f), t = x => (Q.log ? Math.log(x / Q.lo) / Math.log(Q.hi / Q.lo) : (x - Q.lo) / (Q.hi - Q.lo)), Y = x => b.y + b.h * (1 - t(x)), ty = P.ticks(Q, 4).map(q => q[0]).filter(x => !Q.log || /^[15]/.test(String(x).replace(/^0\.0*/, '')));
    g.strokeStyle = '#2a323d'; g.lineWidth = 1; ty.forEach(x => seg(g, b.x, Y(x), b.x + b.w, Y(x))); g.setLineDash([6, 6]); g.strokeStyle = LINE; for (const [x, s] of [[0, 'throat'], [m.x_exit, 'exit']]) { seg(g, v.X(x), b.y, v.X(x), b.y + b.h); text(g, s, v.X(x), b.y - 8, 19, DIM, 'center'); } g.setLineDash([]);
    g.strokeStyle = '#ffd166'; g.lineWidth = 3; g.lineJoin = 'round'; g.beginPath(); for (let i = 0; i < m.nx; i++) g[i ? 'lineTo' : 'moveTo'](v.X(m.x0 + (m.x1 - m.x0) * i / (m.nx - 1)), b.y + b.h * (1 - a[i] / 255)); g.stroke();
    axes(g, x => v.X(x / 1e3), Y, [m.x0 * 1e3, m.x1 * 1e3], ty, b, ['x from the throat [mm]', Q.unit ? '[' + Q.unit + ']' : '']);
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
    text(g, title, 40, 56, 36); text(g, note, 40, 92, 21, DIM);
    text(g, 'UNVALIDATED. ' + m.cells.toLocaleString('en-GB') + ' cells' + (m.kind === 'manifold' ? '.' : ', one gas, frictionless walls.'), W - 40, 56, 21, '#f0b429', 'right');
  };
  const paint = (cv, m, view, key, phase, f) => {
    const g = cv.getContext('2d'); g.setTransform(cv.width / W, 0, 0, cv.height / TALL, 0, 0); g.fillStyle = BG; g.fillRect(0, 0, W, TALL);
    if (view === 'manifold') return manifold(g, m, phase, cv);
    const time = view === 'time', look = isLook(key), t = time ? m.times[f] : 0;
    if (view === 'turn') turned(g, m, key, phase, cv); else if (look) body(g, m, view, key, phase, f, { x: 0, y: 130, w: view === 'slice' ? 1240 : W, h: 780 }); else plotted(g, m, view, key, phase, f);
    header(g, VIEWS[view], time ? 'Time-resolved run. Inlet pressure ramp ' + (m.ramp * 1e3).toFixed(1) + ' ms, a chosen one with no valve model. It speeds up after ' + P.EARLY * 1e3 + ' ms.'
      : 'One settled solution (mean of ' + (m.steady.t_from * 1e3).toFixed(2) + ' to ' + (m.steady.t_to * 1e3).toFixed(2) + ' ms, halves differ ' + (m.steady.change * 100).toFixed(1) + ' % in pressure). Motion here is not change in time.', m);
    if (look) text(g, key === 'glow' ? 'A look for presentation: brightness from temperature, speed and pressure. Not a radiation model.' : 'Schlieren look: brightness from the size of the density gradient, clipped. No scale.', 40, 1040, 22); else if (view === 'turn') scale(g, key, m.quantities[key], 40, 990, 760, 24);
    if (time) { const y = look ? 190 : 156; text(g, 't = ' + (t * 1e3).toFixed(2) + ' ms', look ? 40 : 1190, y, 40); text(g, '1 s of video = ' + (P.rate(m.times, f, 30) * 1e3).toFixed(2) + ' ms of flow', look ? 290 : 1440, y, 21, DIM); if (look) chamberHistory(g, m, t, 1500, 960, 380, 80); else chamberHistory(g, m, t, 1500, 72, 380, 36); }
  };
  /* the plot: the field with its axes and scale, and the quantity along the axis below it on the same x axis */
  const plotted = (g, m, view, key, phase, f) => {
    const slice = view === 'slice', Q = m.quantities[key], wide = slice ? 1010 : 1590, v = body(g, m, view, key, phase, f, { x: 130, y: slice ? 250 : 180, w: wide, h: wide * 2 * m.r1 / (m.x1 - m.x0) }), b = { x: v.x0, y: v.y0, w: v.w, h: v.h }, mm = m.r1 * 1e3, yt = steps(-mm, mm, 5);
    text(g, '(a) ' + Q.label, b.x, b.y - 20, 24); axes(g, x => v.X(x / 1e3), r => v.Y(r / 1e3), [m.x0 * 1e3, m.x1 * 1e3], yt, b, [null, 'r [mm]']); scale(g, key, Q, slice ? 1815 : b.x + b.w + 52, b.y, 24, b.h);
    const y = b.y + b.h + 74; text(g, '(b) On the axis', b.x, y - 16, 24); axisLine(g, m, key, f, v, { x: b.x, y, w: b.w, h: 1000 - y });
  };
  const body = (g, m, view, key, phase, f, box) => {
    if (view === 'time') return section(g, m, key, f, box);
    if (view === 'stream') {
      const v = section(g, m, key, -1, box), all = lines(m), period = Math.max(...all.slice(0, 8).map(l => l[l.length - 1][2])) || 1; g.save(); g.beginPath(); g.rect(v.x0, v.y0, v.w, v.h); g.clip(); g.lineCap = 'round';
      for (const sign of [1, -1]) for (const [n0, l] of all.entries()) {
        g.strokeStyle = 'rgba(255,255,255,0.45)'; g.lineWidth = 1.3; g.beginPath(); l.forEach((p, i) => g[i ? 'lineTo' : 'moveTo'](v.X(p[0]), v.Y(sign * p[1]))); g.stroke();
        /* marks spaced equally in time of flight, so they run fast where the gas is fast */
        const T = l[l.length - 1][2], gap = period / 14, slide = ((phase * 4 + n0 * 0.618) % 1) * gap; let i = 1, last = -1e9; g.strokeStyle = '#fff'; g.lineWidth = 3.5; g.beginPath();
        for (let t = slide; t < T; t += gap) { while (l[i][2] < t) i++; const a = l[i - 1], b = l[i], dx = v.X(b[0]) - v.X(a[0]), dy = v.Y(sign * b[1]) - v.Y(sign * a[1]), n = Math.hypot(dx, dy) || 1; if (v.X(a[0]) - last < 55) continue; last = v.X(a[0]); g.moveTo(v.X(a[0]), v.Y(sign * a[1])); g.lineTo(v.X(a[0]) + dx / n * 14, v.Y(sign * a[1]) + dy / n * 14); }
        g.stroke();
      }
      g.restore(); return v;
    }
    /* slice */
    const v = section(g, m, key, -1, box), x = m.x0 + (m.x1 - m.x0) * (0.47 - 0.45 * Math.cos(TAU * phase)), look = isLook(key); g.strokeStyle = '#fff'; g.lineWidth = 3; seg(g, v.X(x), v.y0, v.X(x), v.y0 + v.h);
    const cx = look ? 1580 : 1460, Rp = look ? 280 : 230, cy = look ? v.y0 + v.h / 2 : v.y0 + Rp, img = image(m, key, -1, false, look), H2 = img.height, i = Math.round((x - m.x0) / (m.x1 - m.x0) * (img.width - 1)), px = img.getContext('2d').getImageData(i, 0, 1, H2).data, disc = g.createRadialGradient(cx, cy, 0, cx, cy, Rp);
    const inside = x <= m.x_exit, rw = inside ? P.radius(m.wall, x) : m.r1, last = Math.min(H2 - 1, Math.floor(rw / m.r1 * (H2 - 1))); for (let j = 0; j <= last; j += 2) { const o = 4 * (H2 - 1 - j); disc.addColorStop(j / (H2 - 1), 'rgba(' + px[o] + ',' + px[o + 1] + ',' + px[o + 2] + ',' + px[o + 3] / 255 + ')'); }
    g.fillStyle = disc; g.beginPath(); g.arc(cx, cy, Rp * rw / m.r1, 0, TAU); g.fill(); if (inside) { const t = 0.045 * m.d_exit / m.r1 * Rp; g.strokeStyle = '#8f99a6'; g.lineWidth = t; g.beginPath(); g.arc(cx, cy, Rp * rw / m.r1 + t / 2, 0, TAU); g.stroke(); } else { g.strokeStyle = LINE; g.lineWidth = 1.5; g.stroke(); }
    const k = Math.round((x - m.x0) / (m.x1 - m.x0) * (m.nx - 1)), at = 'x = ' + (x * 1e3).toFixed(0) + ' mm'; text(g, look ? 'Cross-section at ' + at : '(c) Cross-section at ' + at, look ? cx : cx - Rp, look ? cy - Rp - 40 : v.y0 - 20, 24, INK, look ? 'center' : 'left'); g.strokeStyle = LINE; g.lineWidth = 1.5;
    const mm = 20, L = Rp * mm / 1e3 / m.r1; seg(g, cx - L / 2, cy + Rp + 34, cx + L / 2, cy + Rp + 34); text(g, mm + ' mm', cx, cy + Rp + 62, 21, INK, 'center'); if (!look) text(g, 'On the axis: ' + num3(P.value(m.quantities[key], field(m, key, -1)[k])) + ' ' + m.quantities[key].unit, cx, cy + Rp + 110, 22, INK, 'center');
    return v;
  };
  /* the edge of the jet in the settled flow, where the gas passes Mach 1: what the turned cutaway shows as the outer side of the jet */
  const skin = (m, key) => {
    const Q = m.quantities.mach, M = m.S.mach, V = m.S[key], out = { x: [], r: [], v: [], a: [] }; let r = [];
    for (let i = 0; i < m.nx; i++) { const x = m.x0 + (m.x1 - m.x0) * i / (m.nx - 1); if (x < m.x_exit) continue; let j = m.nr - 1; while (j > 1 && P.value(Q, M[j * m.nx + i]) < 1) j--; const a = P.value(Q, M[j * m.nx + i]), b = P.value(Q, M[Math.min(m.nr - 1, j + 1) * m.nx + i]), t = a > b ? Math.max(0, Math.min(1, (a - 1) / (a - b))) : 0; out.x.push(x); r.push((j + t) / (m.nr - 1) * m.r1); out.v.push((V[j * m.nx + i] * (1 - t) + V[Math.min(m.nr - 1, j + 1) * m.nx + i] * t) / 255); out.a.push(P.fade(m, x + 0.06 * (m.x1 - m.x0), 0)); }
    for (let n = 0; n < 2; n++) r = r.map((v, i) => (r[Math.max(0, i - 1)] + 2 * v + r[Math.min(r.length - 1, i + 1)]) / 4);
    out.x.unshift(m.x_exit); r.unshift(m.d_exit / 2); out.v.unshift(out.v[0]); out.a.unshift(1); return Object.assign(out, { r });
  };
  const NO3D = g => text(g, 'This view needs WebGL, which this browser does not give.', W / 2, 540, 28, INK, 'center');
  /* a cutaway of the settled flow that swings about the upright axis */
  const turned = (g, m, key, phase, cv) => {
    const k = cv.width / W, pic = C.flow3d.cutaway(m, { w: cv.width, h: cv.height, s: 1700 / (m.x1 - m.x0) * k, off: [0, 10 * k], yaw: -0.45 + 0.6 * Math.sin(TAU * phase), pitch: 0.36, picture: image(m, key, -1, false, true), skin: isLook(key) ? null : m['skin_' + key] || (m['skin_' + key] = skin(m, key)), table: table(key), key });
    if (pic) g.drawImage(pic, 0, 0, W, TALL); else NO3D(g); if (!isLook(key)) text(g, 'Outer side of the jet: where the gas passes Mach 1. The cut shows the field.', W - 40, 1010, 21, DIM, 'right');
  };

  /* times along the lines of the manifold, its size and its middle, once */
  const timed = m => {
    if (!m.paths) {
      m.paths = m.lines.map(l => { let t = 0; return l.map((p, i) => { if (i) t += Math.hypot(p[0] - l[i - 1][0], p[1] - l[i - 1][1], p[2] - l[i - 1][2]) / 1000 / Math.max(p[3], 0.05 * m.v_top); return [p[0], p[1], p[2], p[3], t]; }); });
      const V = m.surface.positions; let R = 0, x0 = 1e9, x1 = -1e9; for (let i = 0; i < V.length; i += 3) { R = Math.max(R, Math.hypot(V[i + 1], V[i + 2])); x0 = Math.min(x0, V[i]); x1 = Math.max(x1, V[i]); } m.R = R; m.xc = (x0 + x1) / 2;
      const times = m.paths.map(l => l[l.length - 1][4]).sort((a, b) => a - b); m.period = times[times.length >> 1];
    }
    return m;
  };
  /* the built-in fuel manifold: the ring as glass, streamlines of the settled flow coloured by speed, marks that run along them, and a held close-up */
  const manifold = (g, m, phase, cv) => {
    timed(m);
    const z = P.closeup(phase), mix = (a, b) => a + (b - a) * z, wide = TAU * phase + 0.3, th = Math.atan2(m.focus[2], m.focus[1]), k = cv.width / W;
    let turnTo = -Math.PI / 2 - th - wide; turnTo -= TAU * Math.round(turnTo / TAU);     /* the passage comes to the front by the shorter way round */
    const spin = wide + turnTo * z, tilt = mix(0.82, 0.62), c = Math.cos(spin), sn = Math.sin(spin), ct = Math.cos(tilt), st = Math.sin(tilt), s = 470 / m.R * mix(1, 3.6), R = [[0, c, -sn], [st, ct * sn, ct * c], [ct, -st * sn, -st * c]];     /* right, up, towards the viewer */
    const f = R.map(r => r[1] * m.focus[1] + r[2] * m.focus[2]), pic = C.flow3d.manifold(m, { w: cv.width, h: cv.height, R, centre: [m.xc, 0, 0], s: s * k, off: [-f[0] * s * z * k, (mix(0, -20) + f[1] * s * z) * k], deep: 3 * m.R, table: table('lines'), at: phase * 13, gap: m.period / 4, top: m.v_top, tube: 0.24 });
    if (pic) g.drawImage(pic, 0, 0, W, TALL); else NO3D(g);
    const band = g.createLinearGradient(0, 0, 0, 190); band.addColorStop(0.65, BG); band.addColorStop(1, 'rgba(13,17,23,0)'); g.fillStyle = band; g.fillRect(0, 0, W, 190);    /* the close-up runs under the title */
    if (z > 0.9) text(g, 'Close-up: jacket channels into the ring, and one passage out', 40, 150, 28);
    header(g, VIEWS.manifold, 'One settled solution (time average). Motion here is not change in time. Fuel from the ' + m.channels + ' jacket channels into the ring and out through ' + m.passages + ' passages.', m);
    const foot = g.createLinearGradient(0, 900, 0, TALL); foot.addColorStop(0, 'rgba(13,17,23,0)'); foot.addColorStop(0.35, BG); g.fillStyle = foot; g.fillRect(0, 900, W, 180);
    scale(g, 'lines', { label: 'Speed', unit: 'm/s', lo: 0, hi: m.v_top }, 40, 990, 760, 24);
    text(g, 'Pressure drop ' + m.dp_bar.toFixed(2) + ' bar, channel flows within ' + (100 * m.spread).toFixed(1) + ' % of each other.' + (m.settled ? '' : ' Not settled.'), W - 40, 1010, 22, DIM, 'right');
  };

  /* ---- the page ---- */
  const data = () => (S.view === 'manifold' ? S.man : S.movie), frames = m => (S.view === 'time' ? m.play.length : S.view === 'manifold' ? 390 : 240), fps = () => 30;
  const at = (cv, m, i) => paint(cv, m, S.view, S.q, i / frames(m), S.view === 'time' ? m.play[i] : -1);
  const preview = () => { const cv = q('#cvCanvas'), m = data(); if (cv && m) { const px = Math.max(960, Math.min(1920, Math.round((cv.clientWidth || 1280) * (window.devicePixelRatio || 1)))); if (cv.width !== px) { cv.width = px; cv.height = Math.round(px * 9 / 16); } at(cv, m, Math.min(S.frame, frames(m) - 1)); const s = q('#cvSlider'); if (s) s.value = S.frame; } };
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
      : '<canvas id="cvCanvas" width="1280" height="720" style="width:100%;aspect-ratio:16/9;border-radius:6px" role="img" aria-label="' + H(VIEWS[S.view]) + '"></canvas>'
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
  /* ---- the pictures alone, without words and scale, for the videos in the pages (clips.js). The canvas is w wide in units of 1920 ---- */
  const clear = cv => { const g = cv.getContext('2d'); g.setTransform(cv.width / W, 0, 0, cv.width / W, 0, 0); g.globalAlpha = 1; g.fillStyle = BG; g.fillRect(0, 0, W, W); return [g, { x: 0, y: 0, w: W, h: W * cv.height / cv.width }]; };
  const HELD = 24, FADE = 15;      /* frames: the end of the start-up stands still, then fades into its beginning, so that the loop has no jump */
  const startup = (cv, m, key, i) => { const [g, box] = clear(cv), n = m.play.length; section(g, m, key, m.play[Math.min(i, n - 1)], box); const a = (i - n - HELD + 1) / (FADE + 1); if (a > 0) { g.globalAlpha = a; g.fillStyle = BG; g.fillRect(0, 0, W, W); section(g, m, key, m.play[0], box); g.globalAlpha = 1; } };
  const flow = (cv, m, key, phase) => { const [g, box] = clear(cv); body(g, m, 'stream', key, phase, -1, box); };
  const view3 = (a, tilt) => { const c = Math.cos(a), s = Math.sin(a), ct = Math.cos(tilt), st = Math.sin(tilt); return [[0, c, -s], [st, ct * s, ct * c], [ct, -st * s, -st * c]]; };
  const turning = (cv, m, phase) => { const [g] = clear(cv); timed(m); const w = cv.width, h = cv.height, pic = C.flow3d.manifold(m, { w, h, R: view3(TAU * phase + 0.3, 0.82), centre: [m.xc, 0, 0], s: 0.56 * h / m.R, off: [0, 0], deep: 3 * m.R, table: table('lines'), at: phase * 12, gap: m.period / 4, top: m.v_top, tube: 0.24 }); if (pic) g.drawImage(pic, 0, 0, W, W * h / w); else NO3D(g); };
  const jacket = (cv, d, phase, marks) => { const [g] = clear(cv), w = cv.width, h = cv.height, pic = C.flow3d.jacket(d, { w, h, yaw: -0.5 + 0.35 * Math.sin(TAU * phase), swing: [-0.85, -0.5, -0.15], pitch: 0.3, table: table('warm'), at: phase * marks, gap: d.time / marks }); if (pic) g.drawImage(pic, 0, 0, W, W * h / w); else NO3D(g); };
  C.cfdVideo = { S, load, save, movie, ring: ringData, table, startup, flow, turning, jacket, length: m => m.play.length + HELD + FADE, time: (m, i) => 1e3 * m.times[m.play[Math.min(i, m.play.length - 1)]] };
})(typeof window !== 'undefined' ? window : globalThis);
