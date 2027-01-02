// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of stage 3, Material (js/views.js). The wall in its materials, the property curves against the temperatures the wall works at, and the liners
   side by side. The comparison of liners shows the results of the 'mat-cmp' task. A temperature drop for another liner is only ever plain conduction, q t / k, at the
   heat flux of the design, and says so. */
(function (C) {
  const V = C.views, { A } = C;
  const need = 'The cooling run has no result for this design.', COL = ['--s1', '--s2', '--s3', '--s7', '--s5', '--s4'].map(c => 'var(' + c + ')');
  const nm = n => C.matName(n), T = v => C.T(v), dT = v => C.dT(v, 0), TK = v => KIND.T.to(v), TD = v => KIND.dT.to(v), q2 = v => fmt(v, 2) + ' MW/m²', cap = s => s.charAt(0).toUpperCase() + s.slice(1);
  const matCol = n => ((C.view3d && C.view3d._build.finishOf(n, 'liner', true)) || ['#dba588'])[0];
  const CN = { WATER: 'water', IPA: 'isopropanol', ETHANOL: 'ethanol', LOX: 'liquid oxygen' }, cool = m => [].concat(m.cfg.cooling || [])[0] || {}, cname = m => { const c = cool(m).coolant || ''; return CN[c] || c; };

  /* the property curves of a material, from the same store as the cards (br_material.js) */
  const waiting = new Set(), redraw = n => (A.mcurves[n] === null ? setTimeout(redraw, 200, n) : (waiting.delete(n), V.draw(), C.drawView()));
  const curves = n => {
    if (!n) return false;      /* a design without a cooling jacket has no liner */
    const all = (A.mcurves = A.mcurves || {}); if (all[n] === null && !waiting.has(n)) { waiting.add(n); setTimeout(redraw, 200, n); }      /* a card asked first: it redraws only itself */
    if (all[n] !== undefined) return all[n]; all[n] = null;
    fetch('/api/materials/' + encodeURIComponent(n) + '/curves?n=60').then(r => (r.ok ? r.json() : Promise.reject(new Error('none')))).then(d => { all[n] = d; }, () => { all[n] = false; }).then(() => { C.BM.draw(); V.draw(); C.drawView(); }); return null;
  };
  const noData = d => (d === null ? 'Loading the property data' : 'No property curves are held for this material.');
  const single = c => c.span[1] - c.span[0] < 1e-6, val = (c, t) => (single(c) ? c.v[0] : C.interp(c.T, c.v, Math.max(c.span[0], Math.min(c.span[1], t)))), inside = (c, t) => t >= c.span[0] - 0.5 && t <= c.span[1] + 0.5;
  const limit = (m, n) => { if (n === m.cfg.liner) { const l = m.t1.limit_defs && m.t1.limit_defs.T_wg_max; if (l && l.max != null) return l.max; } const d = curves(n); return d ? d.limits.T_wg_limit.value : null; };

  /* ---- the wall of the design: the station on the screen, or where the hot face is hottest ---- */
  const along = (m, k, x) => C.interp(m.L.x, m.L[k], Math.max(m.L.x[0], Math.min(m.L.x[m.L.x.length - 1], x)));
  const hot = m => m.L.x[m.L.T_wg.indexOf(Math.max(...m.L.T_wg))];
  const st = m => (A.cursor == null ? hot(m) : Math.max(m.L.x[0], Math.min(m.L.x[m.L.x.length - 1], A.cursor)));
  const where = m => (A.cursor == null ? 'hottest station, ' : '') + 'x = ' + C.mmT(st(m), 1);
  const top = (m, x) => m.rAt(x) + m.wallAt(x) + m.hAt(x) + m.shellT;
  const wallBox = m => { if (!m.L) return null; const x = st(m); return [x - 1.5, m.rAt(x), x + 1.5, top(m, x)]; };
  /* plain conduction through the liner of this design made of material n: the drop that carries the heat flux with the held conductivity at the mean liner temperature */
  const drop = (m, n, t) => {
    const d = curves(n), c = d && d.curves.k; if (!c) return null; const x = st(m), q = along(m, 'q_MW_m2', x) * 1e6, cold = along(m, 'T_wc', x), tw = (t == null ? m.wallAt(x) : t) / 1e3; let v = 0;
    for (let i = 0; i < 30; i++) v = (v + q * tw / val(c, cold + v / 2)) / 2;
    return { v, k: val(c, cold + v / 2), out: !inside(c, cold + v / 2), one: single(c), at: c.span[0] };
  };
  const dropState = (m, names) => (!m.L || !m.S ? need : names.some(n => curves(n) === null) ? 'Loading the property data' : '');
  /* the note under a drop that leans on data it does not have */
  const lean = z => (z.one ? 'conductivity held at ' + T(z.at) + ' only' : z.out ? 'beyond the held conductivity' : '');
  const rect = (d, x0, y0, x1, y1, fill, o) => d.path([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], Object.assign({ fill, c: 'none' }, o));
  /* a name over up to n lines of at most w px */
  const lines = (t, w) => { const max = Math.max(6, Math.floor(w / 6.6)); return String(t).split(' ').reduce((l, s) => { const a = l[l.length - 1]; if (a && (a + ' ' + s).length <= max) l[l.length - 1] = a + ' ' + s; else l.push(s); return l; }, []); };
  const dot = (d, x, y, col, hollow, f) => d.raw('<circle cx="' + d.X(x).toFixed(1) + '" cy="' + d.Y(y).toFixed(1) + '" r="4" fill="' + (hollow ? 'var(--bg,#fff)' : col) + '" stroke="' + col + '" stroke-width="2"/>', f);

  /* with a second design on the page, both drawings must put the same thing in the same place */
  const other = () => (C.compare && C.compare.model()) || null;

  /* ================================================ the wall section in the materials of the design ================================================ */
  const parts = { id: 'parts', title: 'What the wall is made of', sub: m => (m.L ? where(m) : ''), h: 320, at: true, box: wallBox,
    draw(d, m) {
      if (!m.L || !m.S) return need; const x = st(m), n = m.cfg.liner, col = matCol(n);
      const c = V.cell(d, m, x, { pad: d.W < 520 ? [66, 10, 52, 10] : [62, 60, 46, 60], n: 3, gas: 0.6, liner: d.hatch(col), shell: d.hatch(col, true) }); if (!c) return need; const e = c.half * c.r;
      const up = -c.co * d.s - 30;
      d.note(...c.at(-e * 0.5, c.tw + c.h + c.co * 0.55, 0), -6, up * 0.7, 'Outer wall ' + C.mmT(c.co, 2), { f: 'shell' });
      d.note(...c.at(0, c.tw + c.h * 0.6, 0), 10, up - c.h * d.s * 0.4, cap(cname(m)));
      d.note(...c.at(e * 0.5, c.tw * 0.45, 0), 20, up - (c.h + c.tw * 0.5) * d.s + 16, 'Liner ' + C.mmT(c.tw, 2), { f: 'liner' });
      d.text(...c.at(0, -0.48, 0), 'Hot gas', { c: 'soft' });
      d.textPx(d.W / 2, d.H - 24, 'Liner and outer wall: ' + nm(n), { b: 1, f: 'liner' }); d.textPx(d.W / 2, d.H - 7, 'The injector plate has no material in the model', { c: 'soft' });
    } };

  /* ================================================ one material against temperature ================================================ */
  /* the temperatures the wall of this design goes through, shaded, then the limit and the hot face */
  const wallRange = m => (m.L ? [Math.min(...m.L.T_wc), Math.max(...m.L.T_wg)] : null);
  const tChart = (d, m, n, list, yName, o) => {
    const cs = curves(n).curves, w = wallRange(m), L = o.limit ? limit(m, n) : null, have = list.filter(k => cs[k[0]]);
    const lo = Math.min(...have.map(k => cs[k[0]].span[0]), w ? w[0] : 1e9), hi = Math.max(...have.map(k => cs[k[0]].span[1]), w ? w[1] : 0, L || 0), pad = (hi - lo) * 0.05 || 60, Y = v => C.uv(v, yName), y1 = Y(Math.max(...have.flatMap(k => cs[k[0]].v))) * 1.3;
    d.frame(TK(lo - pad), 0, TK(hi + pad), y1, { free: true, pad: [70, 18, 44, 52] }); if (w) rect(d, TK(w[0]), 0, TK(w[1]), y1, 'var(--mod)', { op: 0.13 });
    d.ticks({ x: 'Temperature, ' + ku('T'), y: C.uu(yName), nx: d.W < 420 ? 3 : 5 });
    have.forEach(([k, name, col]) => { const c = cs[k]; if (!single(c)) d.path(c.T.map((t, i) => [TK(t), Y(c.v[i])]), { c: col, w: 2.4, f: 'liner' }); else dot(d, TK(c.span[0]), Y(c.v[0]), col, false, 'liner'); });
    if (L) { d.path([[TK(L), 0], [TK(L), y1 * 0.86]], { c: 'bad', dash: '6 4', same: true, f: 'lim' }); d.text(TK(L), y1 * 0.89, 'Limit ' + T(L), { c: 'bad', f: 'lim' }); }
    if (w) { d.raw('<rect x="52" y="26" width="14" height="10" fill="var(--mod)" opacity=".2"/>'); d.textPx(71, 35, 'Wall of this design', { a: 'start', c: 'soft' }); }
    return { cs, w, L, have, y1 };
  };
  const keyRow = (d, l) => { let x = 52; l.forEach(([name, col]) => { d.raw('<path d="M' + x + ' 14h14" stroke="' + col + '" stroke-width="3"/>'); d.textPx(x + 19, 18, name, { a: 'start' }); x += 40 + name.length * 6.6; }); };
  const strength = n => ({ id: 'strength', title: n ? 'Strength against temperature' : 'Strength of the liner', h: 320, noScale: true,
    draw(d, m) {
      const who = n || m.cfg.liner, D = curves(who); if (!D) return noData(D); if (!D.curves.yield && !D.curves.uts) return 'No yield or tensile strength over temperature is held for this material, so its wall stress is not checked.';
      const r = tChart(d, m, who, [['yield', 'Yield', COL[0]], ['uts', 'Tensile', COL[1]]], D.curves.yield ? D.curves.yield.unit : 'MPa', { limit: true }); keyRow(d, r.have.map(k => [k[1], k[2]]));
      const y = r.cs.yield; if (y && r.w && inside(y, r.w[1])) { const v = val(y, r.w[1]); dot(d, TK(r.w[1]), C.uv(v, y.unit), 'var(--ink)', false, 'liner'); d.textPx(d.W - 6, 35, d.both('Yield at hot face ' + fmt(v, 0) + ' ' + y.unit, 'y'), { a: 'end', b: 1 }); }
      else if (y && r.w) d.textPx(d.W - 6, 34, 'No yield data at ' + T(r.w[1]), { a: 'end', c: 'bad' });
      if (single(r.have[0] && r.cs[r.have[0][0]])) d.textPx(d.W - 6, 18, 'Held at ' + T(r.cs[r.have[0][0]].span[0]) + ' only', { a: 'end', c: 'soft' });
    } });
  const conduct = n => ({ id: 'conduct', title: 'Conductivity against temperature', h: 320, noScale: true,
    draw(d, m) {
      const D = curves(n); if (!D) return noData(D); const k = D.curves.k; if (!k) return 'No conductivity is held for this material.';
      const r = tChart(d, m, n, [['k', 'Conductivity', COL[2]]], k.unit, {});
      const say = (t, row, o) => d.textPx(d.W - 6, 17 + 18 * row, t, Object.assign({ a: 'end' }, o));
      if (single(k)) { say(d.both(fmt(k.v[0], 0) + ' ' + k.unit, 'k'), 0, { b: 1 }); say('Held at ' + T(k.span[0]) + ' only', 1, { c: 'soft' }); }
      else if (r.w) { const t = Math.max(k.span[0], Math.min(k.span[1], r.w[1])), v = val(k, t), short = r.w[1] > k.span[1]; dot(d, TK(t), v, 'var(--ink)', false, 'liner'); say(d.both((short ? 'Last held ' : 'At hot face ') + fmt(v, 0) + ' ' + k.unit, 'k'), 0, { b: 1 }); if (short) say('Data end at ' + T(k.span[1]), 1, { c: 'soft' }); }
    } });

  /* ---- the liner in one material beside the liner of the design ---- */
  const oneDrop = n => ({ id: 'onedrop', title: 'Liner drop', sub: () => 'plain conduction', h: 320, at: true, noScale: true, box: wallBox,
    draw(d, m) {
      const s = dropState(m, [n, m.cfg.liner]); if (s) return s; const a = drop(m, n), b = drop(m, m.cfg.liner); if (!a) return 'No conductivity is held for this material.';
      const x = st(m), tw = m.wallAt(x), other = n !== m.cfg.liner && b, M = Math.max(a.v, other ? b.v : 0), y1 = TD(M) * 1.28;
      d.frame(-0.22 * tw, 0, 1.22 * tw, y1, { free: true, pad: [24, 14, 66, 52] });
      rect(d, -0.22 * tw, 0, 0, y1, V.COL.gas); rect(d, 0, 0, tw, y1, d.hatch(matCol(n)), { f: 'liner' }); rect(d, tw, 0, 1.22 * tw, y1, V.COL.fluid); d.ticks({ y: 'Above the channel side, ' + ku('dT'), ny: 4 });
      d.path([[0, TD(a.v)], [tw, 0]], { c: 'ink', w: 2.8, f: 'liner' }); dot(d, 0, TD(a.v), 'var(--ink)'); d.note(0, TD(a.v), 26, -14, dT(a.v) + (other ? ' in this material' : ''), { f: 'liner' });
      if (other) { d.path([[0, TD(b.v)], [tw, 0]], { c: 'mod', w: 2, dash: '6 4' }); d.note(tw * 0.55, TD(b.v) * 0.45, b.v < 0.3 * M ? 8 : -14, b.v < 0.3 * M ? -30 : 24, dT(b.v) + ' in this design\'s liner', { c: 'mod' }); }
      const by = d.H - 48; d.textPx(d.X(-0.11 * tw), by, 'Gas', { c: 'soft' }); d.textPx(d.X(1.11 * tw), by, d.W < 420 ? 'Coolant' : cap(cname(m)), { c: 'soft' }); d.textPx(d.X(tw / 2), by, 'Liner ' + C.mmT(tw, 2) + ', to scale', {});
      d.textPx(d.W / 2, d.H - 27, 'Same flux, ' + q2(along(m, 'q_MW_m2', x)) + ', k ' + fmt(a.k, 0) + ' W/(m K)', {}); const why = lean(a); d.textPx(d.W / 2, d.H - 9, why ? cap(why) : (A.cursor == null ? 'Hottest station, ' : '') + 'x = ' + C.mmT(x, 1), { c: why ? 'bad' : 'soft' });
    } });

  /* ================================================ 3.2 the wall the allowables are taken for ================================================ */
  const through = { id: 'through', title: 'Through the wall', sub: () => '1-D run', h: 340, at: true, noScale: true, box: wallBox,
    draw(d, m) {
      if (!m.L || !m.S) return need; const x = st(m), tw = m.wallAt(x), h = m.hAt(x), n = m.cfg.liner, D = curves(n), a = along(m, 'T_wg', x), b = along(m, 'T_wc', x), c = along(m, 'T_b', x), L = limit(m, n), small = d.W < 420;
      const hi = Math.max(a, L || 0), y0 = TK(c - (hi - c) * 0.12), y1 = TK(hi + (hi - c) * 0.22), X0 = -0.45 * tw, X1 = tw + h;
      d.frame(X0, y0, X1, y1, { free: true, pad: [24, 14, 62, 54] }); rect(d, X0, y0, 0, y1, V.COL.gas); rect(d, 0, y0, tw, y1, d.hatch(matCol(n)), { f: 'liner' }); rect(d, tw, y0, X1, y1, V.COL.fluid); d.ticks({ y: ku('T') });
      d.path([[0, TK(a)], [tw, TK(b)], [tw + 0.08 * h, TK(c + (b - c) * 0.25)], [tw + 0.22 * h, TK(c)], [X1, TK(c)]], { c: 'ink', w: 2.6 });
      if (L) { d.path([[0, TK(L)], [tw, TK(L)]], { c: 'bad', dash: '6 4', same: true, f: 'lim' }); d.textPx(d.X(tw) - 4, d.Y(TK(L)) - 7, 'Limit ' + T(L), { a: 'end', c: 'bad', f: 'lim' }); }
      dot(d, 0, TK(a), 'var(--ink)'); d.note(0, TK(a), 18, 30, 'Hot face ' + T(a), {}); dot(d, tw, TK(b), 'var(--ink)'); d.note(tw, TK(b), 16, -14, 'Channel side ' + T(b), {}); d.note(tw + 0.6 * h, TK(c), 0, -20, 'Coolant ' + T(c), {});
      const by = d.H - 44; if (d.X(0) - d.X(X0) > 30) d.textPx(d.X(X0 / 2), by, 'Gas', { c: 'soft' }); d.textPx(d.X(tw / 2), by, 'Liner ' + C.mmT(tw, 2), { f: 'liner' }); d.textPx(d.X(tw + h / 2), by, small ? 'Channel' : 'Channel ' + C.mmT(h, 2), { c: 'soft' });
      const y = D && D.curves.yield, at_ = t => (y && inside(y, t) ? fmt(val(y, t), 0) + ' ' + y.unit : 'no data'), ys = ['hot face ' + at_(a), 'channel side ' + at_(b)];
      d.textPx(d.W - 8, 14, 'At x = ' + C.mmT(x, 1), { a: 'end', c: 'soft', sz: 11 }); d.textPx(d.W / 2, d.H - 25, D === null ? 'Loading the property data' : (d.W < 380 ? 'Yield: ' : 'Yield strength: ') + ys.join(', '), { sz: 11 });
      const j = judged(m), one = (small ? '1-D here: ' : 'Here, 1-D: ') + (a > L ? dT(a - L) + ' above' : dT(L - a) + ' under') + (small ? '' : ' the limit'), two = j ? '. Judged wall ' + T(j.T) + ', ' + dT(Math.abs(j.margin)) + (j.margin < 0 ? ' above' : ' under') : ''; d.textPx(d.W / 2, d.H - 7, L == null ? 'No hot-wall limit is held for this liner' : one + two, { b: 1, c: L != null && (a > L || j && j.margin < 0) ? 'bad' : 'ink', f: 'lim', sz: small ? 11 : null });
    } };
  const near3 = { id: 'near3', title: 'Hottest place', sub: () => '3-D, 1-D run', h: 340,
    cad: m => (m.L ? { look: [28, 18], at: [hot(m), 0, 0], span: 5.2 * m.rt, cut: 60, field: 'wall_t' } : need),
    draw(d, m) {
      if (!m.L) return; const x = hot(m), a = along(m, 'T_wg', x), L = limit(m, m.cfg.liner);
      const two = m.t2.summary && m.t2.summary.wall_judged_T_max, margin = v => (L == null ? '' : v > L ? dT(v - L) + ' above' : dT(L - v) + ' under'), narrow = d.W < 420;
      /* one short line for each value where the picture is narrow */
      const rows = [['Hottest wall ' + T(a), 'at x = ' + C.mmT(x, 1), margin(a), a]].concat(two ? [['Judged wall ' + T(two), '', margin(two), two]] : []).flatMap(z => (d.W < 240 ? [[z[0].replace(' wall', '')], [z[2], z[3]]] : narrow ? [[z[0].replace(' wall', '') + (z[2] && ', ' + z[2]), z[3]]] : [[z[0] + (z[1] ? ' ' + z[1] : '')], [z[2] && z[2] + ' the limit', z[3]]])).filter(z => z[0]);
      d.raw('<rect x="3" y="' + (d.H - 23 - 16 * (rows.length - 1)) + '" width="' + (narrow ? 190 : 250) + '" height="' + (16 * rows.length + 3) + '" rx="4" fill="#fff" opacity=".9"/>');
      rows.forEach((z, i) => d.textPx(8, d.H - 10 - 16 * (rows.length - 1 - i), z[0], { a: 'start', sz: 11, b: z[1] != null, c: z[1] != null && z[1] > L ? 'bad' : 'ink', f: z[1] != null ? 'lim' : '' }));
    } };
  const room = { id: 'room', title: 'Room along the engine', sub: () => '1-D run, engine wall below', h: 300, wide: true, x: true, noScale: true, box: m => [m.xmin, 0, m.xmax, top(m, m.xmin)],
    draw(d, m) {
      if (!m.L) return need; const L = limit(m, m.cfg.liner), xs = m.L.x, v = m.L.T_wg, lo = Math.min(...m.L.T_wc), hi = Math.max(...v, L || 0), y0 = lo - (hi - lo) * 0.3, y1 = hi + (hi - lo) * 0.18;
      d.frame(m.xmin, TK(y0), m.xmax, TK(y1), { free: true, pad: [44, 16, 44, 54] }); const rm = m.rAt(m.xmin), gh = (TK(lo) - TK(y0)) * 0.85; d.path([[m.xmin, TK(y0)]].concat(m.gxs.map(x => [x, TK(y0) + m.rAt(x) / rm * gh]), [[m.xmax, TK(y0)]]), { fill: 'var(--grid)', c: 'none' });
      d.ticks({ x: 'x from the throat, ' + ku('Lmm'), ux: KIND.Lmm.to(1e-3), y: ku('T'), fx: u => String(+KIND.Lmm.to(u / 1e3).toPrecision(3)) });
      if (L != null) d.path(xs.map((x, i) => [x, TK(v[i])]).concat(xs.map(x => [x, TK(L)]).reverse()), { fill: Math.max(...v) > L ? 'var(--crit)' : 'var(--mod)', c: 'none', op: 0.12 });
      d.path(xs.map((x, i) => [x, TK(v[i])]), { c: 'ink', w: 2.4 }); d.path(xs.map((x, i) => [x, TK(m.L.T_wc[i])]), { c: 'soft', w: 1.4 });
      d.key([['var(--ink)', 'Hot face'], ['var(--ink2)', 'Channel side']]);
      if (L != null) { d.path([[m.xmin, TK(L)], [m.xmax, TK(L)]], { c: 'bad', dash: '6 4', same: true, f: 'lim' }); d.text(m.xmin, TK(L + (y1 - y0) * 0.025), 'Limit ' + T(L), { a: 'start', c: 'bad', f: 'lim' }); }
      const i = v.indexOf(Math.max(...v)), x = xs[i], right = d.X(x) > d.W / 2; d.note(x, TK(v[i]), right ? -30 : 30, 30, 'Hottest ' + T(v[i]), {}); if (L != null) d.textPx(d.W - 8, 16, v[i] > L ? 'Most over the limit, 1-D: ' + dT(v[i] - L) : 'Least room, 1-D: ' + dT(L - v[i]), { a: 'end', b: 1, c: v[i] > L ? 'bad' : 'ink' }); const j = judged(m); if (L != null && j) d.textPx(d.W - 8, 30, 'Judged wall: ' + dT(Math.abs(j.margin)) + (j.margin < 0 ? ' over' : ' under'), { a: 'end', c: j.margin < 0 ? 'bad' : 'ink', sz: 11 });
    } };

  /* ================================================ 3.3 the picked materials by conduction ================================================ */
  /* the materials ticked on the property page, or the ones it starts with */
  const picked = m => { const first = (C.model || m).cfg.liner, held = (A.materials || []).map(z => z.name), on = C.BM_.on || [first].concat(['GRCop42_LPBF_HIP', 'CuCrZr_wrought_SAA', 'Haynes282_wrought_twostepaged', 'OFHC_wrought'].filter(n => n !== first).slice(0, 3)); return on.filter(n => held.includes(n)); };
  const colOf = i => COL[i % COL.length];
  const drops = { id: 'drops', title: 'Liner drop by material', sub: () => 'plain conduction at this design\'s heat flux, same liner', h: 340, wide: true, at: true, noScale: true, box: wallBox,
    draw(d, m) {
      const on = picked(m); if (!on.length) return 'Tick one or more materials to see them here.'; const s = dropState(m, on); if (s) return s;
      const x = st(m), tw = m.wallAt(x), z = on.map(n => drop(m, n)), M = Math.max(1, ...z.filter(Boolean).map(a => a.v)), n = on.length, head = q2(along(m, 'q_MW_m2', x)) + ' through ' + C.mmT(tw, 2) + ' of liner, ' + where(m);
      d.textPx(d.W / 2, 16, d.both(head, 'head'), { b: 1, sz: d.W < 520 ? 11 : null });
      if (d.W / n < 125) {      /* many materials or a phone: one bar each */
        const small = d.W < 520, left = small ? 10 : 250; d.frame(0, 0, TD(M), n, { free: true, pad: [26, small ? 96 : 130, 10, left] }); const step = d.Y(0) - d.Y(1);
        on.forEach((nn, i) => { const y = n - i - 1, a = z[i], t = nm(nn) + (nn === m.cfg.liner ? ', in use' : ''); if (a) rect(d, 0, y + 0.1, TD(a.v), y + (small ? 0.5 : 0.85), colOf(i), { f: 'liner' }); d.textPx(small ? 10 : left - 8, d.Y(y + 1) + (small ? Math.min(13, step * 0.45) : step / 2 + 4), small && t.length > 50 ? t.slice(0, 49) + '…' : t, { a: small ? 'start' : 'end', sz: 11 }); d.textPx(a ? d.X(TD(a.v)) + 6 : d.X(0) + 4, d.Y(y) - step * (small ? 0.25 : 0.4), a ? d.both(dT(a.v), 'd' + i) + (lean(a) ? ' *' : '') : 'no conductivity', { a: 'start', sz: 11 }); });
        if (z.some(a => a && lean(a))) d.textPx(d.W - 6, d.H - 4, '* beyond the held data', { a: 'end', c: 'soft', sz: 11 });
        return;
      }
      d.frame(-0.1, 0, n * 1.4 - 0.3, TD(M) * 1.2, { free: true, pad: [34, 10, 62, 10] });
      on.forEach((nn, i) => {
        const a = z[i], x0 = i * 1.4, x1 = x0 + 1, y1 = TD(M) * 1.2; rect(d, x0, 0, x1, y1, d.hatch(matCol(nn)), { f: 'liner', op: 0.55 }); d.path([[x0, 0], [x0, y1]], { c: 'ink', w: 1.6 }); d.path([[x1, 0], [x1, y1]], { c: 'ink' }); d.path([[x0, 0], [x1, 0]], { c: 'line' });
        if (a) { d.path([[x0, TD(a.v)], [x1, 0], [x0, 0]], { fill: colOf(i), c: 'none', op: 0.45 }); d.path([[x0, TD(a.v)], [x1, 0]], { c: 'ink', w: 2.4 }); d.textPx(d.X(x0) + 5, d.Y(TD(a.v)) - 7, d.both(dT(a.v), 'd' + i), { a: 'start', b: 1 }); } else d.text(x0 + 0.5, y1 / 2, 'No data');
        const w = d.X(x1) - d.X(x0) + 26, l = lines(nm(nn) + (nn === m.cfg.liner ? ', in use' : ''), w).slice(0, 3); l.forEach((t, j) => d.textPx(d.X(x0 + 0.5), d.Y(0) + 16 + j * 14, t, { sz: 11, f: 'liner' }));
        if (a && lean(a)) d.textPx(d.X(x0 + 0.5), d.Y(0) + 16 + l.length * 14, a.one ? 'One temperature only' : 'Beyond its data', { sz: 11, c: 'bad' });
      });
      d.textPx(d.W / 2, d.H - 4, 'Each block is the liner: hot face at the left, channel side at the right', { c: 'soft', sz: 11 });
    } };
  const byThick = { id: 'bythick', title: 'Drop against liner thickness', sub: () => 'plain conduction at this design\'s heat flux', h: 320, wide: true, noScale: true,
    draw(d, m) {
      const on = picked(m); if (!on.length) return 'Tick one or more materials to see them here.'; const s = dropState(m, on); if (s) return s;
      const x = st(m), tw = m.wallAt(x), t1 = 2 * tw, ts = Array.from({ length: 13 }, (_, i) => t1 * i / 12), l = on.map((n, i) => ({ n, i, now: drop(m, n), p: ts.map(t => { const a = drop(m, n, t); return a && [t, TD(a.v)]; }).filter(Boolean) })).filter(a => a.now);
      if (!l.length) return 'No conductivity is held for the picked materials.'; const y1 = Math.max(...l.map(a => a.p[a.p.length - 1][1])) * 1.06, small = d.W < 520;
      d.frame(0, 0, t1, y1, { free: true, pad: small ? [40 + 17 * l.length, 16, 44, 54] : [34, 260, 44, 54] }); d.ticks({ x: 'Liner thickness, ' + ku('Lmm'), ux: KIND.Lmm.to(1e-3), y: ku('dT'), fx: u => String(+KIND.Lmm.to(u / 1e3).toPrecision(3)) });
      d.path([[tw, 0], [tw, y1]], { c: 'mod', w: 1.6, dash: '5 4', same: true }); d.textPx(d.X(tw) - 6, d.Y(y1 * 0.94), 'Now ' + C.mmT(tw, 2), { a: 'end', c: 'mod' });
      l.forEach(a => { d.path(a.p, { c: colOf(a.i), w: 2.4, f: 'liner' }); dot(d, tw, TD(a.now.v), colOf(a.i)); });
      l.slice().sort((a, b) => b.now.v - a.now.v).forEach((a, j) => { const px = small ? 10 : d.W - 250, py = small ? 16 + j * 17 : 44 + j * 34; d.raw('<path d="M' + px + ' ' + (py - 4) + 'h14" stroke="' + colOf(a.i) + '" stroke-width="3"/>'); const t = nm(a.n); d.textPx(px + 20, py, (t.length > 34 ? t.slice(0, 33) + '…' : t), { a: 'start', sz: 11, f: 'liner' }); if (!small) d.textPx(px + 20, py + 14, d.both(dT(a.now.v) + ' now', 'n' + a.i), { a: 'start', sz: 11, c: 'soft' }); });
    } };

  /* ================================================ 3.3 the results of the comparison ================================================ */
  /* the same task as the card of 3.3/design (br_material.js). It is started here only for the design that is compared, which has no card */
  const cmp = (m, run) => { const liners = (A.materials || []).filter(z => z.thermal_complete).map(z => z.name); return m.task('mat-cmp', 'st_materials', { liners }, { run: run && m !== C.model, label: 'Materials in this design', stage: 'material' }); };
  const cmpState = (m, t, idle) => (!(m.cfg.cooling || []).length ? 'The design has no cooling circuit, so no material can be compared in it.' : t && t.d && !t.old ? '' : t && t.busy ? 'Comparing the materials' : t && t.err ? 'The comparison did not finish: ' + t.err : idle);
  const rowsOf = t => t.d.rows.filter(r => !r.error && r.T_wg_max_K != null);
  const ladder = run => ({ id: 'ladder', title: 'Wall in each material', sub: () => 'one cooling run each, highest temperatures', get h() { return typeof innerWidth === 'number' && innerWidth < 700 ? 680 : 440; }, wide: true, noScale: true,
    draw(d, m) {
      const t = cmp(m, run), s = cmpState(m, t, run ? 'Comparing the materials' : 'Open "This design in each" to run the comparison. Its results are then drawn here.'); if (s) return s;
      const rows = other() ? rowsOf(t) : rowsOf(t).slice().sort((a, b) => a.T_wg_max_K - b.T_wg_max_K); if (!rows.length) return 'No material could be calculated.';
      const all = rows.flatMap(r => [r.T_wg_max_K, r.T_wc_max_K, r.limit_K, r.melt_K]).filter(v => v != null), lo = Math.min(...all), hi = Math.max(...all), n = rows.length, small = d.W < 520, left = small ? 10 : 300, two = rows.some(r => r.wall_T_K != null);
      d.frame(TK(lo - 40), 0, TK(hi + 40), n, { free: true, pad: [small ? 66 : 36, small ? 14 : 120, 42, left] }); const step = d.Y(0) - d.Y(1);
      d.ticks({ x: 'Temperature, ' + ku('T'), nx: small ? 4 : 8 });
      rows.forEach((r, i) => {
        const y = n - i - 1, cy = y + (small ? 0.28 : 0.5), cur = r.liner === m.cfg.liner, over = r.wall_margin_K != null && r.wall_margin_K < 0, col = over ? 'var(--crit)' : 'var(--ink)';
        if (cur) rect(d, TK(lo - 40), y, TK(hi + 40), y + 1, 'var(--mod)', { op: 0.13 });
        if (r.T_wc_max_K != null) { d.path([[TK(r.T_wc_max_K), cy], [TK(r.T_wg_max_K), cy]], { c: matCol(r.liner), w: Math.min(7, step * 0.3), f: 'liner' }); dot(d, TK(r.T_wc_max_K), cy, col, true); }
        if (r.melt_K != null) d.path([[TK(r.melt_K), cy - 0.25], [TK(r.melt_K), cy + 0.25]], { c: 'soft', w: 2, same: true });
        if (r.limit_K != null) d.path([[TK(r.limit_K), cy - (small ? 0.25 : 0.4)], [TK(r.limit_K), cy + (small ? 0.25 : 0.4)]], { c: 'bad', w: 3, same: true, f: 'lim' });
        dot(d, TK(r.T_wg_max_K), cy, col);
        if (r.wall_T_K != null) d.text(TK(r.wall_T_K), cy - 0.28, '◆', { c: col, sz: 11 });
        const name = nm(r.liner) + (cur ? ', in use' : ''); d.textPx(small ? 10 : left - 8, d.Y(y + 1) + (small ? Math.min(12, step * 0.45) : step / 2 + 4), name.length > 52 ? name.slice(0, 51) + '…' : name, { a: small ? 'start' : 'end', sz: 11, b: cur, f: 'liner' });
        if (!small) d.textPx(d.W - 112, d.Y(y + 1) + step / 2 + 4, T(r.T_wg_max_K), { a: 'start', sz: 11, c: over ? 'bad' : 'ink' });
      });
      const key = ['● hottest gas face, 1-D', '○ hottest channel side, 1-D'].concat(two ? ['◆ wall as judged against the limit'] : [], ['Red bar: hot-wall limit', 'Grey bar: melting']);
      if (small) key.forEach((t, j) => d.textPx(j % 2 ? d.W / 2 + 8 : 8, 14 + 15 * Math.floor(j / 2), t.replace(', 1-D', '').replace(' as judged against the limit', ' as judged'), { a: 'start', sz: 11 }));
      else { let x = 8; key.forEach(t => { d.textPx(x, 16, t, { a: 'start', sz: 11 }); x += t.length * 6.2 + 22; }); }
    } });
  const pairView = { id: 'pair', title: 'Liner in use and best', sub: () => 'channels held, geometry at the hottest station', h: 320, wide: true, box: wallBox,
    draw(d, m) {
      if (!m.L || !m.S) return need; const t = cmp(m, true), s = cmpState(m, t, 'Comparing the materials'); if (s) return s;
      const rows = rowsOf(t), now = rows.find(r => r.liner === m.cfg.liner), best = rows.filter(r => r.wall_margin_K != null).sort((a, b) => b.wall_margin_K - a.wall_margin_K)[0]; if (!now) return 'The liner of this design has no row in the comparison.';
      const two = best && best.liner !== now.liner ? [now, best] : [now], x = hot(m), half = d.W / two.length, small = d.W < 520, rg = (m.ranges && m.ranges.wall_t) || [300, 1300];
      two.forEach((r, i) => {
        const side = small ? 8 : 40, c = V.cell(d, m, x, { pad: [58, (two.length - 1 - i) * half + side, small ? 88 : 76, i * half + side], n: 1, gas: 0.6, liner: d.hatch(matCol(r.liner)), shell: d.hatch(matCol(r.liner), true) }); if (!c) return;
        const cx = i * half + half / 2, w = half - 6, head = lines(nm(r.liner), w).slice(0, 2); head.forEach((l, j) => d.textPx(cx, 16 + j * 15, l, { b: 1, f: 'liner' }));
        d.textPx(cx, 16 + head.length * 15, i ? (r.wall_margin_K < 0 ? 'Least over its limit' : 'Most room under its limit') : two.length > 1 || !best ? 'In use' : r.wall_margin_K < 0 ? 'In use, and the least over' : 'In use, and the most room', { c: 'soft', sz: 11 });
        d.path(c.at(0, 0, 0) && c.arc(c.r, -c.half, c.half), { c: V.ramp(r.T_wg_max_K, rg[0], rg[1]), w: 6, same: true });
        const y = d.H - (small ? 72 : 60), l = [[r.wall_T_K != null ? (small ? 'Judged ' : 'Wall as judged ') + T(r.wall_T_K) : (small ? 'Gas face ' : 'Hot face up to ') + T(r.T_wg_max_K)], [(small ? 'Channel ' : 'Channel side up to ') + T(r.T_wc_max_K)], [r.wall_margin_K == null ? 'No limit held' : r.wall_margin_K < 0 ? dT(-r.wall_margin_K) + ' above the limit' : dT(r.wall_margin_K) + ' under the limit', r.wall_margin_K < 0 ? 'bad' : 'ink']];
        l.forEach((z, j) => d.textPx(cx, y + j * 16 + (small ? 0 : 4), z[0], { sz: small ? 11 : null, c: z[1] || 'ink', b: j === 2, f: j === 2 ? 'lim' : '' }));
      });
      if (!best) d.textPx(d.W / 2, d.H - 4, 'No other material has a limit to compare', { c: 'soft', sz: 11 });
    } };

  /* ================================================ 3.3/best the channels found for each material ================================================ */
  const runOf = m => (m === C.model ? C.studyOf('3.3/best') : null);
  const dims = c => { const at = v => (v == null ? null : typeof v === 'number' ? v : v.throat), z = { tw: at(c.wall) * 1e3, h: at(c.height) * 1e3, w: at(c.width) * 1e3, n: at(c.n_channels), helix: at(c.helix_deg) || 0 }; return [z.tw, z.h, z.w, z.n].every(isFinite) && z.n ? z : null; };
  const panels = m => {
    const list = [{ name: 'This design', liner: m.cfg.liner, z: dims(cool(m)), t: m.t2 && m.t2.summary ? m.t2.summary.T_wg_max : null }], run = runOf(m);
    if (run && run.result && !C.runOld(run) && !other()) (run.result.items || []).forEach(it => { const r = it.r, b = r && r.designs.find(z => z.id === r.best_id), cfg = b && r.configs[String(r.best_id)]; list.push({ name: 'Found', liner: it.liner, z: cfg && !cfg.error ? dims([].concat(cfg.cooling || [])[0] || {}) : null, t: b ? b[r.objectives[0].col] : null, bad: b && !b.feasible, open: b && (b.status === 'not checked' || (r.not_checked || []).length > 0) }); });
    return list;
  };
  const found = { id: 'found', title: 'Throat channel by material', sub: () => 'one scale, wall unrolled flat, 1-D hot wall', wide: true, noScale: true,
    get h() { const n = C.model && !other() ? panels(C.model).length : 1, phone = typeof innerWidth === 'number' && innerWidth < 700; return Math.max(260, Math.ceil(n / (phone ? 2 : 4)) * (phone ? 200 : 180) + (n === 1 ? 40 : 0)); },
    box: m => [-1.5, m.rt, 1.5, top(m, 0)],
    draw(d, m) {
      if (!cool(m).coolant) return 'The design has no cooling circuit.'; const list = panels(m); if (!list[0].z) return 'The channel sizes of this design are not given at the throat.';
      const both = other() ? [C.model, other()].map(z => dims(cool(z))).filter(Boolean).map(z => ({ z })) : [];
      const n = list.length, cols = Math.max(1, Math.min(n, d.W < 520 ? 2 : d.W < 900 ? 3 : 4)), rows = Math.ceil(n / cols), head = 38, foot = d.W / cols < 220 ? 70 : 56, run = runOf(m);
      const pitch = z => 2 * Math.PI * ((C.model || m).rt + z.tw) / z.n, cut = z => z.w / (Math.cos(z.helix * Math.PI / 180) || 1), got = list.filter(a => a.z).concat(both);
      const wide = Math.max(...got.map(a => 2 * pitch(a.z))), tall = Math.max(...got.map(a => a.z.tw + a.z.h + m.shellT)), cw = d.W / cols, ch = (d.H - (n === 1 ? 22 : 0)) / rows;
      const s = Math.max(0.1, Math.min((cw - 24) / wide, (ch - head - foot) / tall));
      d.frame(0, 0, d.W, d.H, { pad: [0, 0, 0, 0] });      /* in px: the panels place themselves, at one scale s */
      list.forEach((a, i) => {
        const cx = (i % cols + 0.5) * cw, ty = Math.floor(i / cols) * ch, px = u => cx + u * s, py = v => d.H - (ty + ch - foot) + v * s, z = a.z, col = matCol(a.liner);
        lines(nm(a.liner), cw - 8).slice(0, 2).forEach((t, j) => d.textPx(cx, ty + 14 + j * 14, t, { b: j === 0 || undefined, sz: 11, f: 'liner' }));
        if (!z) { d.textPx(cx, ty + ch / 2, 'No design found', { c: 'bad' }); return; }
        const p = pitch(z), half = p, H1 = z.tw + z.h, H2 = H1 + m.shellT, R = (x0, y0, x1, y1, fill, o) => d.path([[px(x0), py(y0)], [px(x1), py(y0)], [px(x1), py(y1)], [px(x0), py(y1)]], Object.assign({ fill, c: 'ink', w: 0.8 }, o));
        R(-half, 0, half, H1, d.hatch(col), { f: 'liner' }); R(-half, H1, half, H2, d.hatch(col, true)); [-p / 2, p / 2].forEach(u => R(u - cut(z) / 2, z.tw, u + cut(z) / 2, H1, V.COL.fluid));
        const y = ty + ch - foot + 14; d.textPx(cx, y, 'Liner ' + C.mmT(z.tw, 2) + (cw < 270 ? '' : ', channel ' + fmt(KIND.Lmm.to(z.w / 1e3), U.l === 'in' ? 3 : 2) + ' × ' + C.mmT(z.h, 2)), { sz: 11 });
        const below = (cw < 220 ? [Math.round(z.n) + ' channels', a.t != null ? 'Hot wall ' + T(a.t) : ''] : [Math.round(z.n) + ' channels' + (a.t != null ? ', hot wall ' + T(a.t) : '')]).filter(Boolean); below.forEach((t, j) => d.textPx(cx, y + 14 + 14 * j, t, { sz: 11 }));
        d.textPx(cx, y + 14 + 14 * below.length, i === 0 ? 'This design' : a.bad ? 'Limits not met' : a.open ? 'Limits met, not all checked' : 'Limits met', { sz: 11, c: a.bad ? 'bad' : i === 0 ? 'mod' : 'soft' });
      });
      if (n > 1) return; const say = other() ? 'Stop comparing to see the channels found for each material' : run && C.runOld(run) ? 'The design changed since the last run. Run it again.' : run && run.status === 'Running' ? 'Optimising. Each material appears when it is done.' : 'Press "Optimise for each material" to add the channels found for each';
      lines(say, d.W - 16).forEach((t, j, l) => d.textPx(d.W / 2, d.H - 5 - 14 * (l.length - 1 - j), t, { c: 'soft', sz: 11 }));
    } };

  V.add('3.1', [parts, strength(null)]);
  V.add('3.1/*', id => { const n = id.slice(4); return [strength(n), conduct(n), oneDrop(n)]; });
  V.add('3.2', [through, near3, room]);
  V.add('3.3', [drops, ladder(false)]);
  V.add('3.3/props', [drops, byThick]);
  V.add('3.3/design', [ladder(true), pairView]);
  V.add('3.3/best', [found]);
  /* ticking a material on the property page, and the progress of the optimiser, redraw the views */
  document.addEventListener('change', e => { if (e.target.dataset && e.target.dataset.mpk) setTimeout(V.draw, 0); });
  let seen = ''; setInterval(() => { if (C.here && C.here() === '3.3/best') { const r = C.studyOf('3.3/best'), k = r ? r.id + r.status + ((r.result && r.result.items) || []).length : ''; if (k !== seen) { seen = k; V.draw(); } } }, 1000);

  /* ================================================================ the picture of the engine (js/focus.js) ================================================================ */
  const F = () => C.fx, HI_ = '#ffe27a';
  /* the hot wall of the design: the 1-D hottest station, and the value that the limit is judged against (fix5.js) */
  const peakX = m => (m.L ? hot(m) : m.xt), pt = (m, t, v, o) => Object.assign({ t, v, x: peakX(m), r: m.rAt(peakX(m)) }, o), liner = (m, t, v, o) => Object.assign({ t, v, x: m.xmin + 0.3 * (m.xt - m.xmin), r: m.rAt(m.xmin) }, o), exitP = (m, t, v, o) => Object.assign({ t, v, x: m.xmax, r: m.rAt(m.xmax) }, o);
  const judged = m => (m === C.model && C.wallMargin ? C.wallMargin() : m.t2 && m.t2.summary && limit(m, m.cfg.liner) != null ? { T: C.wallT(m.t2), limit: limit(m, m.cfg.liner), margin: limit(m, m.cfg.liner) - C.wallT(m.t2) } : null);
  const wallTags = m => {
    const w = judged(m), one = m.L && Math.max(...m.L.T_wg);
    if (!m.L) return [liner(m, 'Wall temperature', cool(m).coolant ? 'calculating' : 'no cooling jacket')];
    return [w && pt(m, 'Judged wall', T(w.T), { bad: w.margin < 0, f: 'lim' }), pt(m, 'Hot wall, 1-D', T(one), { low: true }), w && pt(m, 'Limit', T(w.limit), { f: 'lim' }), w && pt(m, w.margin < 0 ? 'Over the limit' : 'Under the limit', dT(Math.abs(w.margin)), { low: true, bad: w.margin < 0, f: 'lim' })];
  };
  const mark = (d, m) => { F().wall(d, m, m.xmin, m.xmax, { w: 2 }); if (m.L) F().stn(d, m, hot(m), { dash: '' }); };
  const page3 = (ids, tags, draw, field) => C.focus.add(ids, { tags, draw: draw || mark }, field);
  const inUse = m => liner(m, 'Liner in use', m.cfg.liner ? nm(m.cfg.liner) : 'none', { f: 'liner', low: true });
  const under = l => l.filter(Boolean).map(t => Object.assign(t, { low: true }));
  page3('material', m => { const w = wallTags(m); return under([inUse(m)].concat(w.slice(0, 1), w.slice(2))); });
  page3('3.1', m => { const w = wallTags(m); return [inUse(m)].concat(w.slice(0, 1), w.slice(2, 3), exitP(m, 'Held materials', String((A.materials || []).length), { low: true })); });
  /* one material: its lines, and where the wall of this design is above its caution temperature */
  const over = (d, m, T0) => { if (!m.L || T0 == null) return; const xs = m.L.x, on = xs.filter((x, i) => m.L.T_wg[i] > T0); let a = null; xs.forEach((x, i) => { const hotter = m.L.T_wg[i] > T0; if (hotter && a == null) a = x; if (a != null && (!hotter || i === xs.length - 1)) { F().wall(d, m, a, x, { c: '#ff9f43', w: 5 }); a = null; } }); return on.length; };
  page3('3.1/*', m => {
    const n = C.focus.id().slice(4), D = curves(n); if (!D) return [liner(m, 'Property data', D === null ? 'loading' : 'not held')];
    const L = D.limits, cur = n === m.cfg.liner, lim = limit(m, n), w = cur && judged(m), one = m.L && Math.max(...m.L.T_wg), t = v => (v == null ? 'none held' : T(v));
    return [liner(m, cur ? 'Liner in use' : 'Not in use', nm(n), { f: 'liner' }), pt(m, 'Hot-wall limit', t(lim), { f: 'lim' }), w ? pt(m, 'Judged wall', T(w.T), { bad: w.margin < 0, f: 'lim' }) : m.L && pt(m, cur ? 'Hot wall, 1-D' : 'Hot wall now, 1-D', T(one), { low: true }), L.T_wg_caution.value != null && liner(m, 'Caution above', T(L.T_wg_caution.value), { low: true }), exitP(m, 'Melting', t(L.melt.value), { low: true })];
  }, (d, m) => { const n = C.focus.id().slice(4), D = curves(n); mark(d, m); if (D) over(d, m, D.limits.T_wg_caution.value); });
  page3('3.2', m => under(wallTags(m)));
  page3('3.3', m => wallTags(m).slice(0, 3).concat(inUse(m)));
  const range = m => [pt(m, 'Hottest gas face', T(Math.max(...m.L.T_wg))), liner(m, 'Coldest liner face', T(Math.min(...m.L.T_wc)), { low: true })];
  const coldest = (d, m) => { mark(d, m); if (m.L) F().stn(d, m, m.L.x[m.L.T_wc.indexOf(Math.min(...m.L.T_wc))], { c: '#8cc0ff', dash: '' }); };
  page3('3.3/props', m => (m.L ? range(m) : wallTags(m)).concat(inUse(m), exitP(m, 'Compared', picked(m).length + ' materials')), coldest);
  page3('3.3/tables', m => (m.L ? range(m) : wallTags(m)).concat(inUse(m)), coldest);
  page3('3.3/design', m => {
    const t = cmp(m, false), ok = t && t.d && !t.old ? rowsOf(t).filter(r => r.wall_margin_K != null).sort((a, b) => b.wall_margin_K - a.wall_margin_K) : null;
    return wallTags(m).concat(ok && ok.length ? liner(m, ok[0].wall_margin_K < 0 ? 'Least over the limit' : 'Most room', nm(ok[0].liner) + ', ' + dT(Math.abs(ok[0].wall_margin_K)), { low: true }) : cool(m).coolant && F().wait(m, 'Comparison'));
  });
  page3('3.3/best', m => { const z = cool(m).coolant && panels(m)[0].z; return (z ? [pt(m, 'Liner at throat', C.mmT(z.tw, 2), { f: 'liner', x: m.xt, r: m.rt }), pt(m, 'Channels', String(Math.round(z.n)), { x: m.xt, r: m.rt, low: true })] : []).concat(wallTags(m).filter((q, i) => i === 0 || i === 2)); }, (d, m) => { mark(d, m); F().throat(d, m); });
})(CAE);
