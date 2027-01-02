// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the contour viewport at the top of every stage. Section or 3-D, body coloured by the stage field, colour legend with the
   Abaqus-rainbow / perceptual toggle, triads, hover probe. Geometry and station data come from the live tier-1 / tier-2 results. */
(function (C) {
  const { q, qa, el, cv, interp, sorted, arr, H } = C, A = C.A;
  const RAINBOW = ['#0000ff', '#005dff', '#00b9ff', '#00ffe8', '#00ff8b', '#00ff2e', '#5dff00', '#b9ff00', '#ffe800', '#ff8b00', '#ff2e00', '#ff0000'];
  const PERCEPT = ['#280b54', '#480b6a', '#65156e', '#82206c', '#9f2a63', '#bc3754', '#d44842', '#e8602d', '#f57d15', '#fb9f07', '#f9c52d', '#f1ed71'];
  const FIELDS = C.FIELDS = {
    combustion: [['mach', 'Mach', ''], ['gas_t', 'Gas T', 'K'], ['plain', 'Plain', '']],
    nozzle: [['mach', 'Mach', ''], ['wall_p', 'Wall p', 'bar(abs)'], ['plain', 'Plain', '']],
    material: [['assign', 'Assigned material', ''], ['wall_t', 'Wall T', 'K'], ['plain', 'Plain', '']],
    cooling: [['wall_t', 'Wall T', 'K'], ['coolant_t', 'Coolant T', 'K'], ['q', 'Heat flux', 'MW/m²'], ['press', 'Coolant pressure', 'bar(abs)'], ['plain', 'Plain', '']],
    structure: [['mises', 'von Mises', 'MPa'], ['util', 'Utilisation', ''], ['plain', 'Plain', '']],
    injector: [['elements', 'Elements', ''], ['plain', 'Plain', '']],
    feed: [['press', 'Coolant pressure', 'bar(abs)'], ['plain', 'Plain', '']],
    igniter: [['plain', 'Plain', '']],
    make: [['roof', 'Overhang', '°'], ['plain', 'Plain', '']],
    vehicle: [['plain', 'Plain', '']], extension: [['plain', 'Plain', '']]
  };
  const FNAME = { coolant_t: 'Coolant T', q: 'Heat flux', life: 'Life used', mach: 'Mach', gas_t: 'Gas T', wall_p: 'Wall p', assign: 'Material', wall_t: 'Wall T', mises: 'S, Mises', util: 'Utilisation', elements: 'Elements', press: 'Coolant p', roof: 'Overhang', plain: 'Plain' };
  const PLAIN = { liner: '#c4c9d3', coolant: '#aeb6c4', shell: '#b3b8c3', inj: '#bcc1cc' }, STEEL = { liner: '#8d97a6', coolant: '#7c8696', shell: '#9aa3b2', inj: '#a3abb8' };
  const REGNAME = { liner: 'Liner', coolant: 'Coolant', shell: 'Shell', inj: 'Injector' };
  const hex2 = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const shade = (h, f) => '#' + hex2(h).map(c => Math.max(0, Math.min(255, Math.round(c * f))).toString(16).padStart(2, '0')).join('');

  /* ---- model: everything the viewport needs, rebuilt after each result ---- */
  C.model = null;
  /* The app shows overhang from vertical: 0 is a vertical wall, 90 a flat ceiling. The config and the server hold the roof angle from horizontal, so the unit kind Ov
     converts at the screen. flip: the lowest held value is the highest one shown. The print limit and anything flatter take the hottest colour. */
  if (typeof KIND === 'object') KIND.Ov = { to: v => 90 - v, from: v => 90 - v, u: () => '°', flip: true };
  C.OVER_LINE = 'Overhang is measured from vertical: 0° is a vertical wall, 90° is a flat ceiling.';
  /* a Limit chip on the print limit counts before the limit of the design */
  C.withChip = pr => { const v = (A.vars || {})['limit:roof_min']; return v && v.state === 'limit' && v.min != null ? { checks: [{ name: 'roof_min', min: v.min }] } : pr; };
  C.overhang = v => 90 - v;      /* a roof angle from horizontal, as it is stored, and the overhang from vertical, as it is shown */
  C.overhangLimit = pr0 => { const pr = C.withChip(pr0); const k = ((pr && pr.checks) || []).find(c => c.name === 'roof_min'); return { v: 90 - (k && k.min != null ? k.min : 35), set: !!(k && k.min != null) }; };      /* set: false = the design holds no limit, and the usual one of the process stands in for the scale */
  /* a limit entry as it is shown: the roof angle is held from horizontal with a floor, and read as an overhang from vertical with a ceiling */
  C.shownLimit = l => (l.name !== 'roof_min' ? l : Object.assign({}, l, { label: 'Overhang from vertical', value: C.overhang(l.value), min: null, max: l.min == null ? null : C.overhang(l.min) }));
  C.overhangRange = pr => { const k = ((pr && pr.checks) || []).find(c => c.name === 'roof_min'); return [0, 90 - (k && k.min != null ? Math.min(k.min, 85) : 35)]; };

  /* the coolant pressure over the range of the jacket alone: it falls by a few bar in it, or by a tenth of a bar, and the scale ends on the numbers of the station table.
     The lines, the injector and the chamber lie far outside that range, so they are written out beside the picture */
  C.pressRange = p => { const v = p.filter(Number.isFinite), lo = Math.min(...v), hi = Math.max(...v); return hi - lo > 1e-4 ? [lo, hi] : [lo - 0.01, hi + 0.01]; };
  C.pressDp = m => { const [lo, hi] = m.ranges.press, step = Math.abs(KIND.P.to((hi - lo) * 1e5) - KIND.P.to(0)) / 12; return Math.max(0, Math.min(3, Math.ceil(-Math.log10(step)))); };
  const pressNote = (m, t1, t2) => {
    if (!m.L) return ['No coolant pressure yet: it comes from the Cooling stage']; const f = t1.feed || {}, P = v => kd('P', v, 1), s = (t2 && t2.summary) || {}, out = [], ox = (engine.cfg.operating || {}).oxidizer || 'LOX', dp = Math.max(1, C.pressDp(m));
    if (f.fuel) out.push('Fuel line ' + P(f.fuel.delivery) + ' to ' + P(f.fuel.delivery - f.fuel.lines) + (isNum(s.fuel_p_margin) ? (s.fuel_p_margin < 0 ? ', short by ' : ', spare ') + P(Math.abs(s.fuel_p_margin)) : ''));
    if (f.ox && isNum(s.ox_p_margin) && (t2.circuits || []).some(c => c.coolant === ox)) out.push('Oxidiser line ' + P(f.ox.delivery) + ' to ' + P(f.ox.delivery - f.ox.lines) + (s.ox_p_margin < 0 ? ', short by ' : ', spare ') + P(Math.abs(s.ox_p_margin)));
    out.push('Jacket ' + kd('P', m.ranges.press[1] * 1e5, dp) + ' to ' + kd('P', m.ranges.press[0] * 1e5, dp) + (t2.circuits.length > 1 ? ', circuit 1 of ' + t2.circuits.length : ''));
    if (f.fuel) out.push('Injector ' + P(t1.perf.pc + f.fuel.injector_dp) + ' fuel, ' + P(t1.perf.pc + f.ox.injector_dp) + ' ' + (ox === 'LOX' ? 'LOx' : ox)); out.push('Chamber ' + P(t1.perf.pc));
    return out;
  };
  /* the shape and the values along the engine of one design: its config and the two answers of the server. The open design, or one it is compared with (js/compare.js) */
  C.modelOf = (cfg, t1, t2) => {
    const g = t1.geometry, stride = Math.max(1, Math.floor(g.contour_x_mm.length / 380));
    const cx = [], cr = []; for (let i = 0; i < g.contour_x_mm.length; i += stride) { cx.push(g.contour_x_mm[i]); cr.push(g.contour_r_mm[i]); }
    const last = g.contour_x_mm.length - 1; if (cx[cx.length - 1] !== g.contour_x_mm[last]) { cx.push(g.contour_x_mm[last]); cr.push(g.contour_r_mm[last]); }
    const rt = g.r_t * 1e3, perf = t1.perf, gam = perf.gamma, Tc = perf.tc, pc = perf.pc / 1e5;
    const c0 = t1.circuits && t1.circuits[0], sec = c0 && c0.sections;
    const shellT = ((cfg.structures || {}).closeout_thickness || 0.001) * 1e3;
    const leg = t2 && t2.circuits && t2.circuits[0] && t2.circuits[0].legs && t2.circuits[0].legs[0];
    const L = leg ? (() => { const o = {}; const ix = leg.x_mm.map((x, i) => i).sort((a, b) => leg.x_mm[a] - leg.x_mm[b]); o.x = ix.map(i => leg.x_mm[i]); for (const k of ['T_wg', 'T_wc', 'T_b', 'p_bar', 'q_MW_m2', 'velocity', 'h_c']) o[k] = ix.map(i => leg[k][i]); return o; })() : null;
    const S = sec ? (() => { const [x, w] = sorted(sec.x_mm, sec.wall_mm); return { x, w, h: sorted(sec.x_mm, sec.height_mm)[1], roof: sorted(sec.x_mm, sec.roof_deg)[1], n: sorted(sec.x_mm, sec.n_channels)[1], wid: sorted(sec.x_mm, sec.width_mm)[1], rib: sorted(sec.x_mm, sec.rib_mm)[1] }; })() : null;
    let xt = 0, rmin = 1e9; cx.forEach((x, i) => { if (cr[i] < rmin) { rmin = cr[i]; xt = x; } });
    const m = { cfg, t1, t2, cx, cr, rt, xt, xmin: cx[0], xmax: cx[cx.length - 1], gam, Tc, pc, S, L, shellT, wall0: 0.8, lockout: null };
    m.rAt = x => interp(cx, cr, x);
    m.wallAt = x => S ? interp(S.x, S.w, x) : m.wall0;
    m.hAt = x => S ? interp(S.x, S.h, x) : 0;
    const aeat = M => (1 / M) * Math.pow((2 / (gam + 1)) * (1 + (gam - 1) / 2 * M * M), (gam + 1) / (2 * (gam - 1)));
    m.mach = x => { const ar = Math.pow(m.rAt(x) / rt, 2); if (ar <= 1.0000001) return 1; const sub_ = x < xt; let lo = sub_ ? 0.005 : 1, hi = sub_ ? 1 : 40; for (let i = 0; i < 44; i++) { const mm = (lo + hi) / 2, a = aeat(mm); if (sub_ ? a > ar : a < ar) lo = mm; else hi = mm; } return (lo + hi) / 2; };
    m.tgas = x => { const M = m.mach(x); return Tc / (1 + (gam - 1) / 2 * M * M); };
    m.pwall = x => { const M = m.mach(x); return pc / Math.pow(1 + (gam - 1) / 2 * M * M, gam / (gam - 1)); };
    m.angle = x => { const d = (m.rAt(x + 0.5) - m.rAt(x - 0.5)) / 1; return Math.atan(Math.abs(d)) * 180 / Math.PI; };
    m.rmax = m.rAt(m.xmin) + m.wallAt(m.xmin) + m.hAt(m.xmin) + shellT;
    m.gxs = (() => { const a = []; for (let i = 0; i < cx.length; i += 2) a.push(cx[i]); if (a[a.length - 1] !== cx[cx.length - 1]) a.push(cx[cx.length - 1]); return a; })();
    m.x0inj = m.xmin - 22; return m;
  };
  C.buildModel = () => {
    const t1 = engine.s.t1, t2 = engine.s.t2; if (!t1 || !t1.geometry) { C.model = null; return null; }
    const m = C.modelOf(engine.cfg, t1, t2), { S, L, pc, Tc } = m; if (C.hotWall) m.hot = C.hotWall(L);      /* the 2-D wall where a page has solved it along the engine */
    const c0 = t1.circuits && t1.circuits[0]; m.task = C.task;
    /* structure screen (fig_stress) when the task has been run */
    const fs = A.figStress && A.figStress.key === engine.key() ? A.figStress.d : null;
    if (fs && fs.stations) { const g_ = fs.stations, [sx, vm] = sorted(g_.x_mm, arr(g_.vm_hot)), sy = sorted(g_.x_mm, arr(g_.sy_hot))[1]; m.F = { x: sx, vm, util: vm.map((v, i) => v / sy[i]) }; }
    m.ranges = {};
    const ex = (f, g_) => { let lo = 1e18, hi = -1e18; m.gxs.forEach(x => { const v = g_(x); if (v != null && isFinite(v)) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }); return [lo, hi]; };
    const nice = (lo, hi, n) => { const t = niceTicks(lo, hi, n || 6); return [Math.min(lo, t[0]), Math.max(hi, t[t.length - 1])]; };
    m.ranges.mach = [0, Math.max(1, Math.ceil(ex(0, m.mach)[1] * 2) / 2)];
    m.ranges.gas_t = nice(Math.floor(ex(0, m.tgas)[0] / 50) * 50, Math.ceil(Tc / 50) * 50);
    m.ranges.wall_p = [0, Math.ceil(pc / 10) * 10];
    m.ranges.wall_t = L ? nice(Math.floor(Math.min(...L.T_b) / 10) * 10, Math.ceil(Math.max(...(m.hot || L.T_wg)) / 10) * 10) : [290, 1300];
    m.ranges.mises = m.F ? nice(0, Math.max(...m.F.vm)) : [0, 1];
    m.ranges.util = m.F ? nice(0, Math.max(...m.F.util)) : [0, 1];
    m.ranges.coolant_t = L ? nice(Math.floor(Math.min(...L.T_b) / 10) * 10, Math.ceil(Math.max(...L.T_b) / 10) * 10) : [290, 400];
    m.ranges.q = L ? nice(0, Math.max(...L.q_MW_m2)) : [0, 10];
    m.ranges.press = L ? C.pressRange(L.p_bar) : [0, pc];
    m.pressNote = pressNote(m, t1, t2);
    m.ranges.roof = C.overhangRange(C.withChip(c0 && c0.printability));
    return (C.model = m);
  };

  const cmapC = () => A.cmap === 'rainbow' ? RAINBOW : PERCEPT;
  const hx = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const palCache = {};
  const palN = (n, cm) => { const base = cm || cmapC(), key = base[0] + n; if (palCache[key]) return palCache[key]; const b = base.map(hx), out = []; for (let i = 0; i < n; i++) { const t = n > 1 ? i / (n - 1) * (b.length - 1) : 0, j = Math.min(b.length - 2, Math.floor(t)), u = t - j; out.push('#' + b[j].map((v, k) => Math.round(v + (b[j + 1][k] - v) * u).toString(16).padStart(2, '0')).join('')); } return (palCache[key] = out); };
  const NB = () => A.nb || 256;
  const swatch = (pal, dir) => { const n = pal.length; return '<div class="lsw" style="background:linear-gradient(to ' + (dir || 'top') + ',' + pal.map((c, i) => c + ' ' + (i / n * 100).toFixed(3) + '% ' + ((i + 1) / n * 100).toFixed(3) + '%').join(',') + ')"></div>'; };
  /* the same key as one line of height, for a view narrower than SLIM: css/responsive.css shows this one there and the tall one elsewhere */
  const SLIM = 500, legStrip = (name, lo, hi, f, pal) => '<div class="ls"><div class="lsh">' + name + '</div>' + swatch(pal || palN(NB()), 'right') + '<div class="lsn">' + [0, 1, 2, 3, 4].map(i => '<span>' + f(lo + (hi - lo) * i / 4) + '</span>').join('') + '</div></div>';
  /* temperatures in the inferno of the app, every other quantity in the viridis of the solved fields, both the rainbow when Spectrum is set to it */
  const fieldCols = f => (!f || TF.has(f) ? palN(NB()) : C.fieldPal('field'));
  const band = (f, v, m) => { const [lo, hi] = m.ranges[f], n = NB(); return fieldCols(f)[Math.max(0, Math.min(n - 1, Math.floor((v - lo) / ((hi - lo) || 1) * n)))]; };
  const TF = new Set(['gas_t', 'wall_t', 'coolant_t', 'T_wg', 'T_wc', 'T_b']), PF = new Set(['wall_p', 'press', 'p']);
  const unitF = f => (Object.values(C.FIELDS || {}).flat().find(a => a[0] === f) || [])[2] || '';
  const dispV = (f, v) => TF.has(f) ? KIND.T.to(v) : PF.has(f) ? KIND.P.to(v * 1e5) : C.uv(v, unitF(f));
  const dispU = (f, u) => TF.has(f) && u === 'K' ? ku('T') : PF.has(f) && /^bar/.test(u) ? ku('P') + (/\(abs\)/.test(u) ? '(abs)' : '') : C.uu(u);
  const fmtv0 = (f, v) => f === 'life' ? (v && v < 0.02 ? v.toFixed(5) : v.toFixed(3)) : (f === 'mach' || f === 'util') ? v.toFixed(2) : (f === 'wall_p' || f === 'roof' || f === 'q') ? v.toFixed(1) : String(Math.round(v));
  const fmtv = (f, v) => (f === 'press' && C.model ? dispV(f, v).toFixed(C.pressDp(C.model)) : fmtv0(f, dispV(f, v)));

  /* field value at (region, x, t) with t = 0 at the gas side; null = not coloured by this field */
  function value(f, reg, x, t, m) {
    const sub_ = m.L, near = (xs, ys) => interp(xs, ys, x);
    switch (f) {
      case 'mach': return reg === 'core' ? m.mach(x) : null;
      case 'gas_t': return reg === 'core' ? m.tgas(x) : null;
      case 'wall_p': return reg === 'core' ? m.pwall(x) : null;
      case 'wall_t': { if (!sub_) return null; const Twg = near(m.L.x, m.hot || m.L.T_wg), Twc = near(m.L.x, m.L.T_wc), Tb = near(m.L.x, m.L.T_b); return reg === 'liner' ? Twg + (Twc - Twg) * t : reg === 'coolant' ? Tb : reg === 'shell' ? Tb : 293; }
      case 'coolant_t': return sub_ && reg === 'coolant' ? near(m.L.x, m.L.T_b) : null;
      case 'q': return sub_ && reg === 'liner' ? near(m.L.x, m.L.q_MW_m2) : null;
      case 'mises': case 'util': case 'life': { if (!m.F) return null; if (f === 'life' && !m.F.life) return null; if (reg === 'liner') return f === 'mises' ? near(m.F.x, m.F.vm) : f === 'life' ? near(m.F.x, m.F.life) : near(m.F.x, m.F.util); return null; }
      case 'press': { if (!m.L) return null; return reg === 'coolant' ? near(m.L.x, m.L.p_bar) : null; }
      case 'roof': { if (!m.S) return null; return reg === 'coolant' || reg === 'liner' ? 90 - near(m.S.x, m.S.roof) : null; }
      default: return null;
    }
  }
  const regionColor = (f, reg, x, t, m, o) => {
    const pal = o.steel ? STEEL : PLAIN;
    if (o.steel) return pal[reg];
    if (f === 'assign') { if (reg === 'inj') return cv('--warn-fill'); if (reg === 'coolant') return cv('--fluid'); return cv('--mat'); }
    if (f === 'elements') return reg === 'inj' ? cv('--a-injector') : pal[reg];
    if (f === 'plain') return pal[reg];
    const v = value(f, reg, x, t, m); return v == null ? '#8f96a3' : band(f, v, m);
  };

  /* ---- section drawing (half section, mirrored) ---- */
  function section(W, H_, m, o) {
    const WK = o.thick || 1, xa = m.x0inj, xb = m.xmax, slim = W < SLIM, vs = 1;      /* the lines of text stand below the drawing, and the key of a narrow view above it */
    const rout = Math.max(m.rmax, ...m.gxs.map(x => m.rAt(x) + (m.wallAt(x) + m.hAt(x) + m.shellT) * WK));
    /* the key stands left of the engine, the throat label above it, the length and the lines of text below it */
    const Q = o.room, side = !Q && o.f === 'press' && W > 900, MR = Q ? Q[1] : 70, ML = Q ? Q[3] : side ? 330 : o.f === 'assign' ? (W > 900 ? 320 : 64) : W > 450 ? 180 : 64, head = Q ? Q[0] : o.f === 'assign' && W <= 900 ? 58 : 26, foot = Q ? Q[2] : side ? 34 : 34 + 15 * (o.lines || 3);
    const s = Math.min((W - ML - MR) / (xb - xa), slim && !Q ? (H_ / 2 - 72) / rout : (H_ - head - foot) / 2 / rout), cy = slim && !Q ? H_ / 2 - 5 : Math.max(head + rout * s, Math.min(Q ? (head + H_ - foot) / 2 : H_ / 2 - 8, H_ - foot - rout * s)), left = ML + Math.max(0, (W - ML - MR) - (xb - xa) * s) / 2;
    const X = x => left + (x - xa) * s, Y = r => cy - r * s * vs;
    const D = pts => pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ',' + p[1].toFixed(1)).join('') + 'Z';
    const xs = NB() > 12 ? m.gxs.flatMap((x, i, a) => i ? [a[i - 1] + (x - a[i - 1]) / 3, a[i - 1] + 2 * (x - a[i - 1]) / 3, x] : [x]) : m.gxs;
    /* edges of the wall layers: offset along the wall normal (thicknesses are normal), rounded where the drawn layer is thicker than the throat arc (offset.js) */
    const gx = m.gxs, gr = gx.map(m.rAt), E = [x => 0, x => m.wallAt(x) * WK, x => (m.wallAt(x) + m.hAt(x)) * WK, x => (m.wallAt(x) + m.hAt(x) + m.shellT) * WK].map((d, n) => { if (!n) return xs.map(m.rAt); const e = WALL_EDGE(gx, gr, gx.map(d), 6 * WK); return xs === gx ? e : xs.map(x => C.interp(gx, e, x)); });
    const LAY = { liner: 0, coolant: 1, shell: 2 }, P = (reg, i, t) => [X(xs[i]), Y(E[LAY[reg]][i] + (E[LAY[reg] + 1][i] - E[LAY[reg]][i]) * t)];
    const fine = NB() > 12, NL = fine ? { liner: 10, coolant: 4, shell: 2 } : { liner: 6, coolant: 3, shell: 2 }, f = o.f, edge = o.wire ? 'none' : '#0e1117';
    let g = '';
    const hasField = !['plain', 'assign', 'elements'].includes(f) && !o.steel;
    if (hasField && ['mach', 'gas_t', 'wall_p'].includes(f)) {
      const acc = {}; for (let k = 0; k < xs.length - 1; k++) { const xm = (xs[k] + xs[k + 1]) / 2, c = regionColor(f, 'core', xm, 0, m, o); (acc[c] = acc[c] || []).push(D([[X(xs[k]), Y(0)], [X(xs[k + 1]), Y(0)], [X(xs[k + 1]), Y(m.rAt(xs[k + 1]))], [X(xs[k]), Y(m.rAt(xs[k]))]])); }
      for (const c in acc) g += '<path d="' + acc[c].join('') + '" fill="' + c + '" stroke="' + c + '" stroke-width="1.4"/>';
    }
    ['liner', 'coolant', 'shell'].forEach(reg => {
      const acc = {}, nl = hasField ? NL[reg] : 1;
      for (let k = 0; k < xs.length - 1; k++) {
        const xa_ = xs[k], xb_ = xs[k + 1], xm = (xa_ + xb_) / 2;
        for (let l = 0; l < nl; l++) { const t0 = l / nl, t1 = (l + 1) / nl, c = regionColor(f, reg, xm, (t0 + t1) / 2, m, o); (acc[c] = acc[c] || []).push(D([P(reg, k, t0), P(reg, k + 1, t0), P(reg, k + 1, t1), P(reg, k, t1)])); }
      }
      for (const c in acc) g += '<path d="' + acc[c].join('') + '" fill="' + (o.wire ? 'none' : c) + '" stroke="' + (o.wire ? '#e8eef7' : c) + '" stroke-width="' + (o.wire ? '.5' : '1.2') + '"/>';
      g += '<path d="' + xs.map((x, i) => (i ? 'L' : 'M') + P(reg, i, 1).map(v => v.toFixed(1)).join(',')).join('') + '" fill="none" stroke="' + (o.wire ? '#e8eef7' : '#0e1117') + '" stroke-width=".8"/>';
    });
    g += '<path d="' + xs.map((x, i) => (i ? 'L' : 'M') + X(x).toFixed(1) + ',' + Y(m.rAt(x)).toFixed(1)).join('') + '" fill="none" stroke="' + (o.wire ? '#e8eef7' : '#0e1117') + '" stroke-width="1.2"/>';
    { const c = regionColor(f, 'inj', 0, 0, m, o); g += '<path d="' + D([[X(m.x0inj), Y(0)], [X(m.xmin), Y(0)], [X(m.xmin), Y(m.rmax)], [X(m.x0inj), Y(m.rmax)]]) + '" fill="' + (o.wire ? 'none' : c) + '" stroke="' + (o.wire ? '#e8eef7' : '#0e1117') + '" stroke-width=".9"/>';
      if (f === 'elements') { const n = (engine.cfg.injector || {}).n_elements || (engine.cfg.orifice_injector ? 1 : 0), rr = m.rAt(m.xmin) * 0.8; for (let i = 0; i < n; i++) { const yy = n === 1 ? 0 : -rr + 2 * rr * (i + 0.5) / n; g += '<circle cx="' + X(m.xmin - 8) + '" cy="' + Y(yy) + '" r="4.5" fill="#fff" stroke="#0e1117"/>'; } } }
    let netMarks = '';
    const net = A.stage === 'nozzle' && A.net !== false && !o.steel && engine.s.t1 && engine.s.t1.moc_net;
    if (net) {
      const L = (lines, col) => lines.map(l => '<path d="' + l.map((p, i) => (i ? 'L' : 'M') + X(p[0]).toFixed(1) + ',' + Y(p[1]).toFixed(1)).join('') + '" fill="none" stroke="' + col + '" stroke-width=".7" opacity=".75"/>').join('');
      const pt = (p, lab, tip) => '<g data-wkgo="moc" style="cursor:pointer"><title>' + H(tip + '. Opens the wiki.') + '</title><circle cx="' + X(p[0]).toFixed(1) + '" cy="' + Y(p[1]).toFixed(1) + '" r="3.2" fill="#fff" stroke="#0e1117" stroke-width=".8"/><text x="' + (X(p[0]) + 6).toFixed(1) + '" y="' + (Y(p[1]) - 7).toFixed(1) + '" fill="#fff" font-size="11" font-family="Verdana,sans-serif" stroke="#0e1117" stroke-width="2.4" paint-order="stroke">' + lab + '</text></g>';
      const pm = engine.s.t1.perf || {};
      g += '<g class="moc-net" pointer-events="none">' + L(net.arc, '#ffffff') + L(net.turning, '#ffe9a8') + (net.ae && net.ae.length ? '<path d="' + net.ae.map((p, i) => (i ? 'L' : 'M') + X(p[0]).toFixed(1) + ',' + Y(p[1]).toFixed(1)).join('') + '" fill="none" stroke="#ffd25a" stroke-width="1.1" stroke-dasharray="5 3"/>' : '') + '</g>';
      netMarks = (net.T ? pt(net.T, 'T', 'End of the throat arc' + (isNum(pm.moc_theta_arc_deg) ? ', wall angle ' + fmt(pm.moc_theta_arc_deg, 2) + '°' : '')) : '')
        + (net.A ? net.kind === 'toc' ? pt(net.A, 'D', 'Start of the control surface D-E that fixes the greatest thrust') : pt(net.A, 'A', 'On the axis at the design Mach number' + (isNum(pm.moc_mach_design) ? ' ' + fmt(pm.moc_mach_design, 3) : '') + '. The A-E line leaves here at the Mach angle ' + fmt(net.mu_deg, 1) + '°') : '') ;
    }
    const half = '<g id="half">' + g + '</g>';
    const axisL = '<line x1="' + (X(xa) - 14) + '" x2="' + (X(xb) + 14) + '" y1="' + cy + '" y2="' + cy + '" stroke="#fff" stroke-width=".7" stroke-dasharray="14 3 2 3" opacity=".6"/>';
    return { svg: half + '<use href="#half" transform="translate(0 ' + 2 * cy + ') scale(1 -1)"/>' + axisL + netMarks, X, Y, s, vs, cy, xa, left, wk: WK, rout, W, H: H_, leg: o.leg };
  }
  const dims = (e, m, W) => {
    const t = (x, y, s_, a) => '<text x="' + x + '" y="' + y + '" fill="#fff" font-size="11" text-anchor="' + (a || 'middle') + '" font-family="Verdana,sans-serif">' + s_ + '</text>', { X, Y, cy } = e;
    const rc = m.rAt(m.xmin), re = m.rAt(m.xmax), dia = (v, dp) => C.mmT(v, dp).replace(/ \S+$/, '');
    const vd = (x, r, lab, side) => '<path d="M' + x + ',' + Y(r) + 'V' + Y(-r) + 'M' + (x - 4) + ',' + Y(r) + 'h8M' + (x - 4) + ',' + Y(-r) + 'h8" stroke="#fff" fill="none"/>' + t(x + (side < 0 ? -8 : 8), cy + 4, lab, side < 0 ? 'end' : 'start');
    let o = vd(X(m.x0inj) - 16, rc, 'Ø' + dia(2 * rc, 1), -1) + vd(X(m.xmax) + 14, re, 'Ø' + dia(2 * re, 1), 1);
    const ty = Math.max(16, Y(e.rout) - 7); o += '<path d="M' + X(0) + ',' + Y(m.rt) + 'V' + (ty - 9) + '" stroke="#fff"/>' + t(X(0) + 7, ty, 'Ø' + dia(2 * m.rt, 2) + ' throat', 'start') + '<circle cx="' + X(0) + '" cy="' + Y(m.rt) + '" r="2.5" fill="#fff"/>';
    const by = Y(-e.rout) + 10; return o + '<path d="M' + X(m.xmin) + ',' + by + 'H' + X(m.xmax) + 'M' + X(m.xmin) + ',' + (by - 4) + 'v8M' + X(m.xmax) + ',' + (by - 4) + 'v8" stroke="#fff" fill="none"/>' + t((X(m.xmin) + X(m.xmax)) / 2, by + 14, 'L ' + C.mmT(m.xmax - m.xmin, 0));
  };

  /* ---- 3-D: js/view3d.js (WebGL engine viewport) ---- */

  const TRIAD = '<svg class="tri" width="60" height="60" viewBox="0 0 60 60"><path d="M12 48V12" stroke="#18b34a" stroke-width="2"/><path d="M12 8l-3 7h6Z" fill="#18b34a"/><path d="M12 48h38" stroke="#d62d2d" stroke-width="2"/><path d="M54 48l-7-3v6Z" fill="#d62d2d"/><circle cx="12" cy="48" r="3.5" fill="#2755d6"/><text x="16" y="10" fill="#fff" font-size="9">Y</text><text x="52" y="44" fill="#fff" font-size="9">X</text></svg>'
    + '<svg class="vtri" width="34" height="34" viewBox="0 0 34 34"><path d="M6 28V6a22 22 0 0 1 22 22Z" fill="#6fb0d8" stroke="#dfe9f3"/><path d="M6 30h22" stroke="#e24" stroke-width="1.5"/></svg>';
  const LOCK = '<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="#fff" stroke-width="1.8" stroke-linejoin="round"><rect x="5" y="11" width="14" height="9" rx="1.5" fill="rgba(255,255,255,.18)"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>';

  /* the fields of a run that has not given a result: a scale beside them would show numbers that belong to nothing */
  const empty = (f, m) => (['mises', 'util'].includes(f) ? !m.F : ['wall_t', 'coolant_t', 'q', 'press'].includes(f) ? !m.L : f === 'roof' ? !m.S : false);
  function legend(f, m) {
    if (empty(f, m)) return '<div class="legend"><div class="lt">' + FNAME[f] + '</div><div style="margin-top:3px;color:#444;font-size:11px">' + (C.coolNone && C.coolNone() ? 'No jacket' : C.coolFail && C.coolFail() ? 'No cooling result' : 'No result') + '</div></div>';
    if (['plain', 'assign', 'elements'].includes(f) || f === 'press' && !m.L) return '';
    const [lo, hi] = m.ranges[f], lv = []; for (let i = 6; i >= 0; i--) lv.push(lo + (hi - lo) * i / 6);
    const unit = dispU(f, (FIELDS[A.stage].find(a => a[0] === f) || [])[2] || '');
    return '<div class="legend"><div class="lt">' + FNAME[f] + '</div><div class="lsc"><div>' + swatch(fieldCols(f)) + '</div><div>' + lv.map(v => '<div class="lr"><span>' + fmtv(f, v) + '</span></div>').join('') + '</div></div><div style="margin-top:3px;color:#444;font-size:11px">' + unit + (f === 'roof' ? ' from vertical<br>' + C.overLimitText() : '') + '</div>'
      + legStrip(FNAME[f] + (unit ? ', ' + unit : '') + (f === 'roof' ? ' from vertical, ' + C.overLimitText() : ''), lo, hi, v => fmtv(f, v), fieldCols(f)) + '</div>';
  }
  C.overLimitText = () => { const c = ((engine.s.t1 || {}).circuits || [])[0], l = C.overhangLimit(c && c.printability); return (l.set ? 'print limit ' : 'usual limit ') + fmt(l.v, 0) + '°'; };
  function keyLegend(f, m) {
    if (f === 'assign') return '<div class="legend' + (q('#vp').clientWidth <= 900 ? ' lline' : '') + '"><div class="lt">Material</div><div class="lr" style="height:14px"><i style="background:' + cv('--mat') + '"></i><span style="min-width:0;text-align:left">Liner, shell: ' + H(C.matName(engine.cfg.liner) || 'none') + '</span></div><div class="lr" style="height:14px"><i style="background:' + cv('--fluid') + '"></i><span style="min-width:0;text-align:left">Channels: ' + H(((engine.cfg.cooling || [])[0] || {}).coolant || 'none') + '</span></div><div class="lr" style="height:14px"><i style="background:' + cv('--warn-fill') + '"></i><span style="min-width:0;text-align:left">Injector plate: not assigned</span></div></div>';
    if (f === 'elements') return '<div class="legend"><div class="lt">Injector</div><div class="lr" style="height:14px"><i style="background:' + cv('--a-injector') + '"></i><span style="min-width:0;text-align:left">' + (engine.cfg.orifice_injector ? engine.cfg.orifice_injector.n_holes_ox + ' ox + ' + engine.cfg.orifice_injector.n_holes_fuel + ' fuel holes' : (((engine.cfg.injector || {}).n_elements) || 0) + ((engine.cfg.injector || {}).n_elements === 1 ? ' element' : ' elements')) + '</span></div></div>';
    return '';
  }

  /* ---- draw ---- */
  C.drawView = () => {
    const vp = q('#vp'); if (!vp) return; const W = vp.clientWidth, H_ = vp.clientHeight; if (W < 50) return;
    let m = C.model || C.buildModel(); const st = A.stage, test = A.mode === 'test', own = st === 'extension' && !test;
    vp.classList.remove('plain');
    if (A.view === '3d' && m && C.view3d) { C.vpE = null; if (C.view3d.draw(vp, m)) return; }
    if (C.view3d) C.view3d.park();
    if (!m) { vp.innerHTML = '<div style="color:#fff;padding:20px;font-family:var(--vfont)">Waiting for the first calculation</div>'; return; }
    const engineOnly = m, long = own && C.extModel(m); if (long) m = long;      /* the stage that lengthens the nozzle draws it */
    let f = A.field[st]; if (!FIELDS[st].some(a => a[0] === f)) f = A.field[st] = FIELDS[st][0][0];
    const o = { f, steel: test, wire: A.wire, thick: ['material', 'structure'].includes(st) ? 2 : st === 'cooling' || f === 'press' ? 3 : 1 };
    const tb = f === 'press' && !test ? [(engine.cfg.name || 'engine') + ' (BSEP-Sim)', 'Primary var: ' + FNAME[f] + ', ' + ku('P') + '(abs)'].concat(m.pressNote.map(x => (/^Jacket/.test(x) ? x + ', wall drawn x' + o.thick : x))).join('\n') : [(engine.cfg.name || 'engine') + ' (BSEP-Sim)', test ? (A.frozen ? 'Frozen copy, geometry locked' : 'The open design, not frozen') : (['plain', 'assign', 'elements'].includes(f) ? 'Model: ' + FNAME[f] : 'Primary var: ' + FNAME[f] + (st === 'structure' && ['mises', 'util'].includes(f) ? ' (elastic wall screen, hot face)' : '') + (['mach', 'gas_t', 'wall_p'].includes(f) ? ' (1-D isentropic)' : '')), 'Y scale x' + '1.0' + (o.thick > 1 ? ', wall thickness x' + o.thick : '')].concat(own ? [C.extNote(!!long)] : []).concat(st === 'nozzle' && A.net !== false && engine.s.t1 && engine.s.t1.moc_net ? ['Characteristic lines (MOC): white arc, yellow turning region', (engine.s.t1.moc_net.kind === 'toc' ? 'Dashed D-E control surface, T end of throat arc' : 'Dashed A-E line, T end of throat arc, A axis point')] : []).join('\n');
    o.lines = tb.split('\n').length;
    const key = test ? '' : legend(f, m) || keyLegend(f, m); o.leg = !!key; o.room = C.focus ? C.focus.room(m, W, !!key, o.thick > 1) : null;      /* the page's own labels take the place of the sizes of the engine (focus.js) */
    let inner, e = null;
    const z = A.vz || (A.vz = { k: 1, x: 0, y: 0 });
    { e = section(W, H_, m, o); inner = '<g id="vpg" transform="translate(' + z.x + ' ' + z.y + ') scale(' + z.k + ')">' + e.svg + (o.room ? '' : dims(e, m, W)) + (long ? C.extSection(e, engineOnly) : '') + '<line id="vcur" y1="0" y2="' + H_ + '" stroke="#fff" opacity=".85" display="none"/></g>'; }
    C.vpE = e;
    vp.innerHTML = '<svg class="eng" role="img" aria-label="' + H((engine.cfg.name || 'Engine') + ', half section, ' + (FNAME[f] || 'plain')) + '" width="' + W + '" height="' + H_ + '">' + inner + '</svg>' + key + (test && A.frozen ? '<div class="lockg">' + LOCK + 'Locked</div>' : '') + TRIAD + '<div class="tblock"' + (o.room ? ' hidden' : '') + '>' + tb + '</div><div class="probe" id="probe" hidden></div>';
    C.wireView(m, e, o);
    C.updateViewCursor();
  };

  C.updateViewCursor = () => {
    const l = q('#vcur'), e = C.vpE; if (!l || !e) return; const x = A.cursor; if (x == null) { l.setAttribute('display', 'none'); return; }
    l.setAttribute('display', ''); l.setAttribute('x1', e.X(x)); l.setAttribute('x2', e.X(x));
  };

  C.wireView = (m, e, o) => {
    const vp = q('#vp'), svg = q('svg.eng', vp), pr = q('#probe', vp), z = A.vz;
    const px2x = ev => { const r = svg.getBoundingClientRect(); return { x: e ? (((ev.clientX - r.left) - z.x) / z.k - e.left) / e.s + e.xa : null, y: (ev.clientY - r.top) }; };
    let drag = null;
    svg.addEventListener('mousedown', ev => { drag = { x: ev.clientX, y: ev.clientY, z0: { ...z }, moved: false }; });
    window.addEventListener('mouseup', () => { if (drag && drag.moved) { C.drawView(); } drag = null; }, { once: true });
    svg.addEventListener('mousemove', ev => {
      if (drag) {
        const dx = ev.clientX - drag.x, dy = ev.clientY - drag.y; if (Math.abs(dx) + Math.abs(dy) > 3) drag.moved = true;
        if (drag.moved) { z.x = drag.z0.x + dx; z.y = drag.z0.y + dy; const g = q('#vpg') || q('svg.eng > g'); if (g) g.setAttribute('transform', 'translate(' + z.x + ' ' + z.y + ') scale(' + z.k + ')'); }
        return;
      }
      if (!e) { pr.hidden = true; return; }
      const p = px2x(ev), x = p.x; if (x < m.xmin - 1 || x > m.xmax + 1) { pr.hidden = true; C.setCursor(A.cursor, null); return; }
      const rr = (e.cy - (p.y - z.y) / z.k) / (e.s * e.vs); const ar = Math.abs(rr);
      const r0 = m.rAt(x), w = m.wallAt(x), h = m.hAt(x); let reg = 'core'; if (ar > r0 + w + h + m.shellT) reg = null; else if (ar > r0 + w + h) reg = 'shell'; else if (ar > r0 + w) reg = 'coolant'; else if (ar > r0) reg = 'liner';
      if (x < m.xmin) reg = 'inj'; const f = o.f;
      let txt = 'x ' + C.mmT(x, 1) + ', r ' + C.mmT(ar, 1);
      if (reg) { txt += '  ' + (reg === 'core' ? 'Gas' : REGNAME[reg]); const v = value(f, reg, x, 0.5, m); if (v != null) txt += '  ' + FNAME[f] + ' ' + fmtv(f, v) + ' ' + dispU(f, (FIELDS[A.stage].find(a => a[0] === f) || [])[2] || ''); else if (f === 'assign') txt += '  ' + (reg === 'inj' ? 'unassigned' : reg === 'coolant' ? ((engine.cfg.cooling || [])[0] || {}).coolant : engine.cfg.liner); }
      pr.hidden = false; pr.textContent = txt; const rect = vp.getBoundingClientRect(); pr.style.left = Math.min(vp.clientWidth - pr.offsetWidth - 6, ev.clientX - rect.left + 14) + 'px'; pr.style.top = Math.max(2, ev.clientY - rect.top - 28) + 'px';
      C.setCursor(Math.max(m.xmin, Math.min(m.xmax, x)), 'vp');
    });
    svg.addEventListener('mouseleave', () => { pr.hidden = true; });
    svg.addEventListener('wheel', ev => { if (!C.wheelZooms(svg, ev)) return; ev.preventDefault(); const k0 = z.k, k1 = Math.max(0.4, Math.min(8, k0 * (ev.deltaY < 0 ? 1.15 : 1 / 1.15))); const r = svg.getBoundingClientRect(), cx_ = ev.clientX - r.left, cy_ = ev.clientY - r.top; z.x = cx_ - (cx_ - z.x) * k1 / k0; z.y = cy_ - (cy_ - z.y) * k1 / k0; z.k = k1; C.drawView(); }, { passive: false });
    svg.addEventListener('dblclick', () => { A.vz = { k: 1, x: 0, y: 0 }; C.drawView(); });
  };

  /* the stage field switch and spectrum toggle live in the content header, so they take the stage accent */
  C.setField = k => { A.field[A.stage] = k; log('vp.odbDisplay.setPrimaryVariable(variableLabel=\'' + FNAME[k] + '\')'); C.renderHead(); C.drawView(); };
  const log = m => C.log(m);
  C.fieldName = FNAME; C.RAINBOW = RAINBOW; C.PERCEPT = PERCEPT; C.palN = palN; C.fieldCols = fieldCols; C.dispV = dispV; C.dispU = dispU; C.swatch = swatch; C.legStrip = legStrip; C.SLIM = SLIM; C.NB = NB;
  C.viewValue = value;
})(CAE);
