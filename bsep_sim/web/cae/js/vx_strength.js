// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of stage 5, Structure: pressure parts and joints (5.5 and its pages), bolted joints, flaw in the wall and print distortion (see js/views.js).
   Numbers come from the tasks that the pages run. A movement is drawn only where a task gives it, with its factor. A buckling shape has no size. */
(function (C) {
  const V = C.views, { A } = C;

  /* ================================================================ data ================================================================ */
  const task = (m, id, name, run) => { const t = m.task(id, name, {}, { run: run !== false || m !== C.model, stage: 'structure' }); return t && !t.old ? t : null; };
  const st = m => m.cfg.structures || {};
  const noWall = m => (![].concat(m.cfg.cooling || []).length || !m.S ? 'This design has no cooling jacket.' : !m.cfg.structures ? 'This design has no structures check.' : null);
  const surv = m => { if (noWall(m)) return null; const t = task(m, 'st-surv', 'survival'); return t && t.d && t.d.assessed ? t.d : null; };
  const noSurv = m => noWall(m) || (() => { const t = task(m, 'st-surv', 'survival'); return t && (t.err || t.d) ? 'The pressure checks have no result for this design.' : 'Waiting for the pressure checks.'; })();
  const MPa = v => (isNum(v) ? fmt(v, Math.abs(v) < 10 ? 1 : 0) + ' MPa' : 'no value'), ms = v => (isNum(v) ? fmt(v, Math.abs(v) < 10 ? 2 : 0) : 'not checked'), atX = x => 'x = ' + C.mmT(Math.abs(x) < 0.05 ? 0 : x, 1);
  const pct = f => (f < 0.001 ? 'under 0.1 %' : fmt(f * 100, f < 0.1 ? 1 : 0) + ' %'), gbar = v => C.barT(v, 0, '(g)'), cap = t => t.charAt(0).toUpperCase() + t.slice(1);
  const PART = { closeout_hoop: 'Outer wall, hoop', closeout_panel: 'Outer wall between ribs', liner_ligament: 'Liner between ribs', rib: 'Ribs', ring_composite: 'Wall as one ring' };
  const COL = { pass: '#15803d', warn: '#b45309', bad: 'var(--crit)', cool: '#1d4ed8', gas: '#b45309', fluid: '#a9d3e6' };
  const rout = (m, x) => m.rAt(x) + m.wallAt(x) + m.hAt(x) + m.shellT, inX = (m, x) => Math.max(m.xmin, Math.min(m.xmax, x));
  const box = (m, x) => { const s = 0.012 * (m.xmax - m.xmin); return [x - s, m.rAt(x), x + s, rout(m, x)]; };
  const engBox = m => [m.xmin, 0, m.xmax, rout(m, m.xmin)];

  /* ================================================================ drawing helpers ================================================================ */
  const P = (d, p) => [d.X(p[0]), d.Y(p[1])], n1 = v => v.toFixed(1);
  /* a text at a place in px. It goes through K.text, so a compared design adds its value in brackets */
  const say = (d, x, y, t, o) => d.text(d.x0 + (x - d.ox) / d.s, d.y0 + (d.oy - y) / d.sy, t, o);
  const line = (d, a, b, c, w, dash) => d.raw('<path d="M' + n1(a[0]) + ' ' + n1(a[1]) + 'L' + n1(b[0]) + ' ' + n1(b[1]) + '" stroke="' + (c || 'currentColor') + '" stroke-width="' + (w || 1) + '" fill="none"' + (dash ? ' stroke-dasharray="' + dash + '"' : '') + '/>');
  const dot = (d, p, r, c) => d.raw('<circle cx="' + n1(p[0]) + '" cy="' + n1(p[1]) + '" r="' + (r || 2) + '" fill="' + (c || 'currentColor') + '"/>');
  /* an arrow in px from a to b */
  const arrow = (d, a, b, c, w, h) => {
    const t = Math.atan2(b[1] - a[1], b[0] - a[0]), p = (k, n) => n1(b[0] - k * Math.cos(t) - n * Math.sin(t)) + ' ' + n1(b[1] - k * Math.sin(t) + n * Math.cos(t)); h = h || 7; c = c || 'currentColor';
    return d.raw('<path d="M' + n1(a[0]) + ' ' + n1(a[1]) + 'L' + p(h - 1, 0) + '" stroke="' + c + '" stroke-width="' + (w || 1.4) + '" fill="none"/><path d="M' + p(0, 0) + 'L' + p(h, h * 0.42) + 'L' + p(h, -h * 0.42) + 'Z" fill="' + c + '"/>');
  };
  const wrap = (t, w) => String(t).split(' ').reduce((l, s) => { const last = l[l.length - 1]; if (last && (last.length + s.length + 1) * 6.6 <= w) l[l.length - 1] = last + ' ' + s; else l.push(s); return l; }, []);
  /* lines of text, one under the other, from y down (or ending at y with up) */
  const para = (d, x, y, list, o) => { o = o || {}; const a = o.a || 'start', w = o.w || d.W - x - 6, l = list.filter(Boolean).flatMap(r => { const [t, q] = [].concat(r); return wrap(t, w).map(s => [s, q || {}]); }), y0 = o.up ? y - 15 * (l.length - 1) : y; l.forEach(([s, q], i) => say(d, x, y0 + i * 15, s, Object.assign({ a }, q))); };
  /* labels in a column from x = tx, each with a line to its point. list: [point in px, lines, feature, tone] */
  const column = (d, tx, list, top, bot) => {
    const room = d.W - tx - 4, l = list.filter(Boolean).map(a => ({ p: a[0], t: [].concat(a[1]).flatMap(s => wrap(s, room)), f: a[2], tone: a[3] })).sort((a, b) => a.p[1] - b.p[1]), n = l.length; top = top || 14; bot = bot || d.H - 6;
    const gap = Math.max(2, Math.min(10, (bot - top - l.reduce((s, a) => s + a.t.length * 13, 0)) / Math.max(1, n - 1))), Hh = a => a.t.length * 13 + gap;
    let y = top; l.forEach(a => { a.y = Math.max(y, a.p[1]); y = a.y + Hh(a); }); y = bot + gap; for (let i = n - 1; i >= 0; i--) { l[i].y = Math.min(l[i].y, y - Hh(l[i]) + 13); y = l[i].y - 13; }
    l.forEach(a => { line(d, a.p, [tx - 4, a.y - 4], 'var(--axis)'); dot(d, a.p); a.t.forEach((s, i) => say(d, tx, a.y + i * 13, s, { a: 'start', f: a.f, c: a.tone, b: !i })); });
  };
  /* the wall cut across at a station, one channel, its labels in a column. l: [point (t, y) in mm, lines, feature, tone] */
  const cell = (d, m, x, o) => {
    o = o || {}; const narrow = d.W < 520, c = V.cell(d, m, x, { n: 1, gas: o.gas == null ? 1.1 : o.gas, pad: [o.top || 22, narrow ? d.W * 0.52 : d.W * 0.5, o.bot || 10, o.left || (narrow ? 26 : 50)], liner: o.liner, fill: o.fill }); if (!c) return null;
    c.e = c.half * c.r; c.tx = Math.max(...[c.tw, c.tw + c.h, c.H].map(y => d.X(c.at(c.e, y)[0]))) + (narrow ? 26 : 40); c.px = (t, y) => P(d, c.at(t, y));
    c.labels = l => column(d, c.tx, l.filter(Boolean).map(a => [c.px(a[0][0], a[0][1]), a[1], a[2], a[3]])); return c;
  };
  const noCell = 'The cooling run has no result for this design.';
  /* the upper half of the engine cut along the axis, to scale, with room px above it for labels */
  const engine_ = (d, m, top, bot) => { const R = Math.max(...m.gxs.map(x => rout(m, x))); d.frame(m.xmin, 0, m.xmax, R, { pad: [top, 20, bot || 24, 20] }); V.layers(d, m, m.xmin, m.xmax); d.axis(); };
  /* labels in rows above points of the engine: [px point, lines, feature, tone] */
  const above = (d, list, y0) => {
    const ends = [], wid = t => Math.max(...t.map(s => s.length * 6.3)) + 12;
    list.slice().sort((a, b) => a[0][0] - b[0][0]).forEach(([p, t, f, tone]) => {
      const w = wid(t), x0 = Math.max(4, Math.min(d.W - w - 4, p[0] - w / 2)); let r = ends.findIndex(e => e <= x0); if (r < 0) r = ends.length; ends[r] = x0 + w;
      const y = (y0 || 16) + r * (t.length * 13 + 12); line(d, p, [x0 + w / 2, y + (t.length - 1) * 13 + 5], 'var(--axis)'); dot(d, p, 3); t.forEach((s, i) => say(d, x0 + w / 2, y + i * 13, s, { f, c: tone, b: !i }));
    });
  };
  const ready3 = m => { if (m === C.model) m.task('g3d', 'geom3d', { nx: 220 }, { run: true, label: '3-D geometry', done: () => V.draw() }); };
  const cut3 = (m, extra) => Object.assign({ look: [28, 18], at: [0.15 * m.rt, 0, 0], span: 5 * m.rt, cut: 60 }, extra);

  /* ================================================================ 5.5 pressure parts ================================================================ */
  const lowest = r => (isNum(r.burst.MS) && !(r.proof.MS < r.burst.MS) ? r.burst : r.proof);
  const parts = {
    id: 'ps-parts', title: 'Where each part is tried hardest', h: 300, wide: true, x: true, noScale: true, box: engBox, sub: () => 'cut along the axis, to scale. Lower of the proof and burst margin, below 0 fails',
    draw(d, m) {
      const sv = surv(m); if (!sv) return noSurv(m); const narrow = d.W < 560; engine_(d, m, narrow ? 190 : 120, 24);
      const B = sv.buckling, bk = ['startup', 'steady', 'shutdown'].flatMap(s => ['ligament', 'ring_on_ties'].map(k => B[s][k])).filter(a => isNum(a.MS)).sort((a, b) => a.MS - b.MS)[0], cr = sv.creep.liner_screen;
      const at = x => P(d, [inX(m, x), rout(m, inX(m, x))]), l = sv.members.map(r => { const a = lowest(r); return [at(a.x_mm), [narrow ? PART[r.member].replace('Outer wall', 'Outer') : PART[r.member] || r.member, 'margin ' + ms(a.MS)], 'pr co', a.MS < 0 ? 'bad' : 'ink']; });
      if (bk) l.push([at(bk.x_mm), ['Buckling', 'margin ' + ms(bk.MS)], 'meop', bk.MS < 0 ? 'bad' : 'ink']);
      if (cr && isNum(cr.fraction)) l.push([at(cr.x * 1e3), ['Creep', pct(cr.fraction) + ' of life'], 'nf bt', cr.fraction > 1 ? 'bad' : 'ink']);
      above(d, l);
    }
  };
  const margins = {
    id: 'ps-cell', title: 'Stress at proof and burst', h: 360, noScale: true, box: m => (m.S ? box(m, m.xt) : null),
    sub: m => { const s = surv(m); return s ? 'proof ' + gbar(s.proof_bar) + ', burst ' + gbar(s.burst_bar) : ''; },
    draw(d, m) {
      const sv = surv(m); if (!sv) return noSurv(m); const c = cell(d, m, m.xt, { gas: 0.9 }); if (!c) return noCell; const e = c.e, w = c.w / 2, tw = c.tw, h = c.h;
      const mid = c.px(0, tw + h / 2); [[0, tw], [0, tw + h], [-w, tw + h / 2], [w, tw + h / 2]].forEach(a => { const q = c.px(a[0], a[1]); arrow(d, [mid[0] + (q[0] - mid[0]) * 0.25, mid[1] + (q[1] - mid[1]) * 0.25], [mid[0] + (q[0] - mid[0]) * 0.95, mid[1] + (q[1] - mid[1]) * 0.95], COL.cool); });
      const row = (k, pt, f) => { const r = sv.members.find(a => a.member === k); if (!r) return null; const S = v => fmt(C.uv(v, 'MPa'), C.conv('MPa') ? 1 : 0), one = (n, a) => n + ' ' + S(a.stress_MPa) + ' of ' + S(a.allow_MPa) + ' ' + C.uu('MPa'); return [pt, [PART[k], one('proof', r.proof), one('burst', r.burst)], f, Math.min(r.proof.MS, r.burst.MS) < 0 ? 'bad' : 'ink']; };
      c.labels([row('closeout_hoop', [0.6 * e, c.H - c.co * 0.3], 'co pf bf'), row('closeout_panel', [0, c.H - c.co * 0.75], 'co pf bf'), row('ring_composite', [0.75 * e, tw + h + c.co * 0.1], 'meop'), row('rib', [(w + e) / 2, tw + h / 2], 'pr'), row('liner_ligament', [0.3 * e, tw / 2], 'pr')]);
    }
  };
  /* the outer wall over one channel, with the thickness that each criterion asks for */
  const panel = {
    id: 'ps-panel', title: 'Outer wall thickness needed', h: 360, sub: m => (surv(m) ? 'one channel, each thickness to scale' : ''),
    draw(d, m) {
      const sv = surv(m); if (!sv) return noSurv(m); const z = sv.sizing.filter(r => r.part === 'closeout'), c = m.t1.circuits && m.t1.circuits[0], mk = C.mkViz; if (!z.length || !c || !mk) return noCell;
      const s = mk.sortSec(c.sections), pan = z.find(r => /panel/.test(r.criterion)) || z[0], i = mk.idxNear(s.x_mm, pan.x * 1e3), w = s.width_mm[i], rib = s.rib_mm[i], t = z[0].given * 1e3, h = s.height_mm[i], top = Math.max(t, ...z.map(r => (r.needed || 0) * 1e3)), half = w / 2 + rib / 2, low = -Math.min(h, 1.2 * top);
      const narrow = d.W < 520; d.frame(-half, low, half, top, { pad: [62, narrow ? 12 : 20, 100, narrow ? 12 : 20] });
      const R = (a, b, c_, e, fill, o) => d.path([[a, b], [c_, b], [c_, e], [a, e]], Object.assign({ fill, c: 'ink', w: 1, close: true }, o));
      R(-half, 0, half, t, d.hatch('#cfd4dc', true), { f: 'co' }); R(-w / 2, low, w / 2, 0, COL.fluid, { f: 'chan' }); [-1, 1].forEach(k => R(k * w / 2, low, k * half, 0, d.hatch(V.COL.liner)));
      [-0.3, 0, 0.3].forEach(k => arrow(d, [d.X(k * w), d.Y(low * 0.75)], [d.X(k * w), d.Y(0) + 3], COL.cool));
      d.dim([-w / 2, low], [w / 2, low], -22, 'span ' + C.mmT(w, 2), { along: 'x' }); d.dim([half, 0], [half, t], -10, C.mmT(t, 2), { side: -1, f: 'co' });
      const NAME = { 'hoop at proof, first yield': 'hoop at proof', 'hoop at burst': 'hoop at burst', 'panel between ribs at proof, first yield': 'span at proof', 'panel between ribs at burst': 'span at burst' }, DASH = ['2 3', '6 3', '10 3 2 3', '14 4'], COLS = ['#1d4ed8', '#7c3aed', '#b45309', '#0f766e'];
      z.forEach((r, k) => { if (r.needed == null) return; const y = r.needed * 1e3; d.path([[-half, y], [half, y]], { c: COLS[k], w: 2, dash: DASH[k], f: /proof/.test(r.criterion) ? 'pf meop' : 'bf meop' }); });
      say(d, 8, 18, 'Given ' + C.mmT(t, 2) + ' (hatched)', { a: 'start', f: 'co', b: 1 });
      z.forEach((r, k) => { const x = 8 + (k % 2) * d.W / 2, y = 34 + Math.floor(k / 2) * 15; line(d, [x, y - 4], [x + 18, y - 4], COLS[k], 2, DASH[k]); say(d, x + 23, y, (NAME[r.criterion] || r.criterion) + ' ' + (r.needed == null ? 'none holds' : C.mmT(r.needed * 1e3, 2)), { a: 'start', c: r.ok === false ? 'bad' : 'ink' }); });
      say(d, d.W / 2, d.H - 8, 'Ribs ' + C.mmT(rib, 2) + ' wide, channel ' + atX(pan.x * 1e3), { c: 'soft' });
    }
  };

  /* ---- the check list on the engine ---- */
  /* where each check of the list looks, mm. null: it has no single place */
  const place = (m, sv, r) => {
    const n = r.name, mem = k => { const l = sv.members.map(a => a[k]).filter(a => isNum(a.MS)).sort((a, b) => a.MS - b.MS)[0]; return l && l.x_mm; }, ls = (kind) => { const a = sv.load_split.rows.filter((q, i) => i % 2 === kind).sort((a, b) => (kind ? b.range_use - a.range_use : b.primary_use - a.primary_use))[0]; return a && a.x * 1e3; };
    if (/closeout at proof/i.test(n)) return mem('proof'); if (/closeout at burst/i.test(n)) return mem('burst');
    const bk = /buckling.*(start|steady|shut)/i.exec(n); if (bk) { const q = sv.buckling[{ start: 'startup', steady: 'steady', shut: 'shutdown' }[bk[1].toLowerCase()]]; return [q.ligament, q.ring_on_ties].filter(a => isNum(a.MS)).sort((a, b) => a.MS - b.MS).map(a => a.x_mm)[0]; }
    if (/^Collapse/.test(n)) return ls(0); if (/^Shakedown/.test(n)) return ls(1); if (/^Ratchet/.test(n)) { const a = (sv.load_split.ratchets_total || [])[0]; return a ? a.x * 1e3 : ls(1); }
    if (/^Creep/.test(n)) return sv.creep.liner_screen.x * 1e3; if (/flange|face plate|dome|joint.*injector/i.test(n)) return m.xmin;
    return null;
  };
  const checks = {
    id: 'ps-list', title: 'The checks on the engine', get h() { return typeof innerWidth === 'number' && innerWidth < 600 ? 640 : 440; }, wide: true, x: true, noScale: true, box: engBox, sub: () => 'numbered in the order of the list, cut to scale',
    draw(d, m) {
      const sv = surv(m); if (!sv) return noSurv(m); const R = sv.checklist.rows, cols = d.W >= 900 ? 3 : d.W >= 560 ? 2 : 1, per = Math.ceil(R.length / cols), step = 14.5, legend = per * step + 12, free = d.H - legend, sc = Math.max(...m.gxs.map(x => rout(m, x)));
      d.frame(m.xmin, 0, m.xmax, sc, { pad: [Math.min(110, free * 0.6), 20, legend + 8, 20] }); V.layers(d, m, m.xmin, m.xmax); d.axis();
      const col = s => (s === 'PASS' ? COL.pass : s === 'FAIL' ? '#dc2626' : '#b45309');
      const badge = (x, y, i, s) => { d.raw('<circle cx="' + n1(x) + '" cy="' + n1(y) + '" r="7.5" fill="' + col(s) + '"/><text x="' + n1(x) + '" y="' + n1(y + 3.5) + '" text-anchor="middle" style="font-size:10px;fill:#fff;stroke:none;font-weight:600">' + (i + 1) + '</text>'); };
      const put = R.map((r, i) => ({ i, r, x: place(m, sv, r) })), on = put.filter(a => a.x != null && isFinite(a.x)).sort((a, b) => a.x - b.x);
      /* checks at one place stand side by side on one leader, so that no leader runs through a number */
      const spots = []; on.forEach(a => { const px = d.X(inX(m, a.x)), g = spots[spots.length - 1]; if (g && px - g.px < 17) g.l.push(a); else spots.push({ px, x: inX(m, a.x), l: [a] }); });
      let end = 2; spots.forEach(g => { const w = 16 * g.l.length; g.a = Math.max(end, Math.min(d.W - w - 2, g.px - w / 2)); end = g.a + w + 4; });
      spots.forEach((g, k) => { const py = d.Y(rout(m, g.x)), y = d.Y(sc) - 14 - (k && g.a - 8 < spots[k - 1].a + 16 * spots[k - 1].l.length ? 18 : 0), c = col((g.l.find(a => a.r.status === 'FAIL') || g.l[0]).r.status); line(d, [g.px, py], [g.a + 8 * g.l.length, y + 8], c); dot(d, [g.px, py], 2.5, c); g.l.sort((a, b) => a.i - b.i).forEach((a, j) => badge(g.a + 8 + 16 * j, Math.max(9, y), a.i, a.r.status)); });
      const w = d.W / cols; R.forEach((r, i) => { const x = 14 + Math.floor(i / per) * w, y = d.H - legend + 12 + (i % per) * step; badge(x, y - 4, i, r.status); let t = r.name.replace('Maximum expected pressure', 'MEOP'); const most = Math.floor((w - 40) / 6.7); if (t.length > most) t = t.slice(0, most - 3).trim() + '...'; say(d, x + 12, y, t + (put[i].x == null ? ' *' : ''), { a: 'start' }); });
      say(d, d.W - 4, d.Y(0) + 16, '* no single place on the wall', { a: 'end', c: 'soft' });
      say(d, 6, 14, 'Green passes, red fails, amber not checked', { a: 'start', c: 'soft' });
    }
  };

  /* ---- load split ---- */
  const lsRow = (sv, k, kind) => sv.load_split.rows.filter(r => r.member === k)[kind];
  const splitView = (id, title, kind, sub) => ({
    id, title, h: 340, noScale: true, sub: () => sub, box: m => { const s = surv(m); return s ? box(m, inX(m, lsRow(s, 'liner', kind).x * 1e3)) : null; },
    draw(d, m) {
      const sv = surv(m); if (!sv) return noSurv(m); const L = lsRow(sv, 'liner', kind), R = lsRow(sv, 'rib', kind), O = lsRow(sv, 'closeout', kind); if (!L || !R || !O) return 'The load split has no result for this design.';
      const c = cell(d, m, inX(m, L.x * 1e3), { gas: 0.9, left: d.W < 520 ? 44 : 70 }); if (!c) return noCell; const e = c.e, tw = c.tw, h = c.h, w = c.w / 2;
      const big = Math.max(...sv.load_split.rows.map(r => Math.abs(r.restraint))) / 1e6, len = v => 12 + 36 * Math.min(1, Math.abs(v) / 1e6 / (big || 1)); c.tx += 20;
      /* a hoop stress at both cut faces: tension pulls out of the piece, compression pushes in */
      const hoop = (y, v, col) => { [-1, 1].forEach(k => { const q = c.px(k * e, y), n = len(v), out = [q[0] + k * n, q[1]], near = [q[0] + k * 2, q[1]]; if (v >= 0) arrow(d, near, out, col, 2.4, 8); else arrow(d, out, near, col, 2.4, 8); }); };
      const at = r => 'x = ' + C.mmT(r.x * 1e3, 0), use = r => fmt(r.primary_use * 100, 0) + ' % of yield';
      if (!kind) {
        hoop(c.H - c.co / 2, O.pm, '#475569'); hoop(tw / 2, L.pm, '#c2410c'); [-1, 1].forEach(k => { const x = k * (w + e) / 2; arrow(d, c.px(x, tw + h * 0.2), c.px(x, tw + h * 0.9), COL.cool, 2); });
        c.labels([[[0.6 * e, c.H - c.co / 2], ['Outer wall ' + MPa(O.pm / 1e6) + ' hoop', 'bending ' + MPa(O.pb / 1e6), use(O) + ', ' + at(O)], 'meop co'], [[(w + e) / 2, tw + h / 2], ['Ribs ' + MPa(R.pm / 1e6) + ' pulled', use(R) + ', ' + at(R)], 'meop'], [[0.5 * e, tw / 2], ['Liner ' + MPa(L.pm / 1e6) + ' hoop', 'bending ' + MPa(L.pb / 1e6), use(L) + ', ' + at(L)], 'meop']]);
      } else {
        hoop(c.H - c.co / 2, O.restraint, O.restraint >= 0 ? '#1d4ed8' : '#dc2626'); hoop(tw / 2, L.restraint, L.restraint >= 0 ? '#1d4ed8' : '#dc2626');
        const word = v => (v >= 0 ? ' tension' : ' compression');
        c.labels([[[0.6 * e, c.H - c.co / 2], ['Outer wall ' + MPa(Math.abs(O.restraint) / 1e6) + word(O.restraint), 'it holds the hot liner', at(O)], 'co ts'], [[(w + e) / 2, tw + h / 2], ['Ribs', 'none taken here'], ''], [[0.5 * e, tw / 2], ['Liner ' + MPa(Math.abs(L.restraint) / 1e6) + word(L.restraint), 'across its thickness ±' + MPa(L.gradient / 1e6), 'yield ' + MPa(L.sy / 1e6) + ', ' + at(L)], 'ts', Math.abs(L.restraint) > L.sy ? 'bad' : 'ink']]);
      }
    }
  });
  const splitP = splitView('ps-splitp', 'Stress from pressure', 0, 'stays until the part fails'), splitT = splitView('ps-splitt', 'Stress from held-back expansion', 1, 'relaxes when the metal yields, same arrow scale');

  /* ---- buckling ---- */
  const SC = [['Start-up', 'startup'], ['Steady', 'steady'], ['Shutdown', 'shutdown']];
  const ligament = {
    id: 'ps-lig', title: 'Liner buckling between two ribs', h: 340, noScale: true, sub: () => 'shape only, no size', box: m => { const s = surv(m); return s ? box(m, s.buckling.steady.ligament.x_mm) : null; },
    draw(d, m) {
      const sv = surv(m); if (!sv) return noSurv(m); const B = sv.buckling, c = cell(d, m, inX(m, B.steady.ligament.x_mm), { gas: 1.4 }); if (!c) return noCell; const e = c.e, tw = c.tw, h = c.h, w = c.w / 2;
      const bow = (y, t) => y - 0.7 * tw * Math.pow(Math.cos(Math.PI * t / (2 * w)), 2), pts = y => Array.from({ length: 25 }, (_, i) => { const t = -w + i * w / 12; return c.at(t, bow(y, t)); });
      d.path(pts(tw), { c: 'bad', w: 2, dash: '5 3' }); d.path(pts(0), { c: 'bad', w: 2, dash: '5 3' });
      [-0.5, 0, 0.5].forEach(k => arrow(d, c.px(k * w, tw + h * 0.75), c.px(k * w, tw + h * 0.12), COL.cool, 2));
      c.labels([[[0, tw + h * 0.6], ['Coolant pushes in', 'start and stop: ' + gbar(sv.meop_bar)], 'meop'], [[w, tw * 0.5], ['Held at both ribs', 'liner ' + C.mmT(tw, 2) + ', span ' + C.mmT(c.width, 2)], 'co'], [[0.1 * e, bow(0, 0)], ['Margin between ribs'].concat(SC.map(([n, k]) => n + ' ' + ms(B[k].ligament.MS))), 'meop', SC.some(s => B[s[1]].ligament.MS < 0) ? 'bad' : 'ink']]);
    }
  };
  const ring = {
    id: 'ps-ring', title: 'Liner ring buckling on its ribs', h: 340, noScale: true, sub: () => 'wave shape only, no size', box: m => { const s = surv(m); return s ? box(m, s.buckling.steady.ring_on_ties.x_mm) : null; },
    draw(d, m) {
      const sv = surv(m); if (!sv) return noSurv(m); const B = sv.buckling, q = B.steady.ring_on_ties, x = inX(m, q.x_mm), n = q.detail && q.detail.n; if (!n || !m.S) return 'The ring mode has no result for this design.';
      const r = m.rAt(x), tw = m.wallAt(x), h = m.hAt(x), R = rout(m, x), nch = Math.round(C.interp(m.S.x, m.S.n, x)), narrow = d.W < 520;
      d.frame(-R, -R, R, R, { pad: [16, narrow ? d.W * 0.42 : d.W * 0.4, 16, 12] });
      d.circle(0, 0, R, { fill: d.hatch('#cfd4dc', true), c: 'ink', f: 'co' }); d.circle(0, 0, r + tw + h, { fill: COL.fluid, c: 'ink' }); d.circle(0, 0, r + tw, { fill: d.hatch(V.COL.liner), c: 'ink' }); d.circle(0, 0, r, { fill: '#fff', c: 'ink' });
      for (let i = 0; i < nch; i++) { const a = 2 * Math.PI * (i + 0.5) / nch; d.path([[(r + tw) * Math.sin(a), (r + tw) * Math.cos(a)], [(r + tw + h) * Math.sin(a), (r + tw + h) * Math.cos(a)]], { c: '#a87c62', w: Math.max(2, 0.4 * 2 * Math.PI * r / nch * d.s) }); }
      d.path(Array.from({ length: 24 * n + 1 }, (_, i) => { const a = 2 * Math.PI * i / (24 * n), rr = r + tw / 2 - 0.09 * r * (1 + Math.cos(n * a)) / 2; return [rr * Math.sin(a), rr * Math.cos(a)]; }), { c: 'bad', w: 1.8, dash: '5 3' });
      const tx = d.X(R) + 18, ang = (a, rr) => P(d, [rr * Math.cos(a), rr * Math.sin(a)]);
      column(d, tx, [[ang(0.8, R - m.shellT / 2), ['Outer wall', C.mmT(m.shellT, 2)], 'co'], [ang(0.25, r + tw + h / 2), [nch + ' ribs and channels'], 'chan'], [ang(-0.25, r - 0.04 * r), [n + ' waves', 'buckles at ' + C.barT(q.detail.p / 1e5, 0)], 'meop', 'bad'], [ang(-0.8, r * 0.5), ['Margin of the ring'].concat(SC.map(([t, k]) => t + ' ' + ms(B[k].ring_on_ties.MS))), 'meop']]);
    }
  };
  const alone = {
    id: 'ps-alone', title: 'The liner without its outer wall', h: 340, sub: () => '3-D', cad: m => (noWall(m) ? noWall(m) : !m.L ? noCell : (ready3(m), cut3(m, { cut: null, hide: ['closeout', 'inj'], look: [24, 20], at: [(m.xmin + m.xmax) / 2, 0, 0], span: 3 * rout(m, m.xmin), wide: 1.12 * (m.xmax - m.xmin) }))),
    draw(d, m) {
      const sv = surv(m); if (!sv) return; const u = SC.map(([n, k]) => [n, sv.buckling[k].unsupported_liner.MS]);
      para(d, 8, d.H - 10, [['If nothing held the liner, margin:', { b: 1 }], [u.map(a => a[0].toLowerCase() + ' ' + ms(a[1])).join(', '), { c: u.some(a => a[1] < 0) ? 'bad' : 'ink' }], ['For information. The ribs and outer wall hold it', { c: 'soft' }]], { up: true });
    }
  };

  /* ---- creep ---- */
  const crX = (m, sv) => inX(m, sv.creep.liner_screen.x * 1e3);
  const creepCell = {
    id: 'ps-creep', title: 'The part that creeps', h: 330, noScale: true, sub: m => { const s = surv(m); return s && isNum(s.creep.liner_screen.fraction) ? atX(crX(m, s)) + ', hot face of the liner, 2-D section temperature' : ''; }, box: m => { const s = surv(m); return s && isNum(s.creep.liner_screen.fraction) ? box(m, crX(m, s)) : null; },
    draw(d, m) {
      const sv = surv(m); if (!sv) return noSurv(m); const a = sv.creep.liner_screen, cr = sv.creep; if (!isNum(a.fraction)) return a.why ? 'Not checked: ' + C.unitText(a.why) + '.' : 'No creep data are held for this liner.';
      const c = cell(d, m, crX(m, sv), { gas: 1.2 }); if (!c) return noCell; const e = c.e, tw = c.tw;
      d.path(Array.from({ length: 21 }, (_, k) => c.at(-e + k * e / 10, 0)), { c: '#dc2626', w: 6 });
      [-1, 1].forEach(k => { const q = c.px(0, 0); arrow(d, [q[0] + k * 70, q[1] + 16], [q[0] + k * 14, q[1] + 16], '#dc2626', 2.4, 9); });
      const hrs = a.hours, life = hrs * 3600 < 600 ? fmt(hrs * 3600, 0) + ' s' : hrs < 2 ? fmt(hrs * 60, 0) + ' min' : hrs < 100 ? fmt(hrs, 1) + ' h' : fmt(hrs, 0) + ' h';
      c.labels([[[0.7 * e, c.H - c.co / 2], [fmt(cr.n_fires, 0) + ' fires of ' + fmt(cr.burn_time, 1) + ' s', 'use ' + pct(a.fraction) + ' of the life'], 'nf bt', a.fraction > 1 ? 'bad' : 'ink'], [[0.6 * e, tw * 0.25], ['Hot face ' + C.T(a.T), 'held at yield, ' + MPa(a.stress / 1e6)], 'pr'], [[0.4 * e, 0], ['Held there all the time', 'it breaks after ' + life], 'bt'], cr.above_data_K > 0 ? [[0.2 * e, -0.7], [C.dT(cr.above_data_K, 0) + ' above the hottest', 'rupture test: extrapolated'], '', 'bad'] : [[0.2 * e, -0.7], ['Inside the rupture tests'], '']]);
    }
  };
  const creep3 = {
    id: 'ps-creep3', title: 'Where the wall is hot', h: 330, sub: () => '3-D, hot-face temperature, drag to turn',
    cad: m => (noWall(m) ? noWall(m) : !m.L ? noCell : (ready3(m), cut3(m, { field: 'wall_t', at: [surv(m) && isNum(surv(m).creep.liner_screen.fraction) ? 0.9 * crX(m, surv(m)) : 0.15 * m.rt, 0, 0] }))),
    draw(d, m) {
      const R = (m.ranges || {}).wall_t; if (R) d.bar(R[0], R[1], 'Wall, ' + ku('T'), v => String(Math.round(KIND.T.to(v))));
      const sv = surv(m); if (sv && d.at && isNum(sv.creep.liner_screen.fraction)) { const x = crX(m, sv), p = d.at([x, -m.rAt(x), 0]); column(d, Math.min(p[0] + 40, d.W - 180), [[p, ['Most creep', atX(x)], 'nf bt']], d.H - 34, d.H - 6); }
    }
  };

  /* ---- throat growth ---- */
  const thFac = g => { const raw = 0.22 * g.r_cold_mm / (Math.max(Math.abs(g.free.dr), Math.abs(g.ring.dr)) * 1e3 || 1), p = Math.pow(10, Math.floor(Math.log10(raw))); return [5, 2, 1].map(k => k * p).find(v => v <= raw) || p; };
  const throatFront = {
    id: 'ps-throat', title: 'Throat cold and firing', h: 340, noScale: true, box: m => box(m, m.xt),
    sub: m => { const s = surv(m); return s ? 'seen along the axis, growth drawn ' + fmt(thFac(s.throat_growth), 0) + ' times' : ''; },
    draw(d, m) {
      const sv = surv(m); if (!sv) return noSurv(m); const g = sv.throat_growth, f = thFac(g), r = g.r_cold_mm, ra = r + g.ring.dr * 1e3 * f, rb = r + g.free.dr * 1e3 * f, R = Math.max(ra, rb, r), narrow = d.W < 520;
      d.frame(-R, -R, R, R, { pad: [16, narrow ? d.W * 0.46 : d.W * 0.42, 16, 12] });
      d.circle(0, 0, r, { fill: '#fdf1e4', c: 'ink', w: 1.8 }); d.circle(0, 0, ra, { c: '#dc2626', w: 2 }); d.circle(0, 0, rb, { c: 'soft', w: 1.4, dash: '6 4' });
      const p = (a, rr) => P(d, [rr * Math.cos(a), rr * Math.sin(a)]);
      d.circle(0, 0, 1.5 / d.s, { fill: 'currentColor' }); d.path([[0, 0], [r, 0]], { c: 'ink', w: 1, same: true });
      const pc = v => (v > 0 ? '+' : '') + fmt(v * 100, 2) + ' %', grow = v => (v > 0 ? '+' : '') + C.mmT(v * 1e3, 3);
      column(d, d.X(R) + 18, [[p(0.9, rb), ['Free to grow', 'radius ' + grow(g.free.dr), 'for comparison'], '', 'soft'], [p(0.35, ra), ['Held by the outer wall', 'radius ' + grow(g.ring.dr)], 'ts', 'bad'], [p(0, r * 0.7), ['Cold radius ' + C.mmT(r, 2)]], [p(-0.35, r), ['Area ' + pc(g.ring.area_ratio - 1)]], [p(-0.9, r * 0.6), ['Chamber pressure ' + pc(g.ring.dpc_frac), 'thrust ' + pc(g.ring.dthrust_frac), 'at the same flow']]]);
    }
  };
  const throatCell = {
    id: 'ps-thcell', title: 'Why the throat opens', h: 340, noScale: true, sub: () => 'section at the throat, elastic, 2-D section temperature',
    draw(d, m) {
      const sv = surv(m); if (!sv) return noSurv(m); const g = sv.throat_growth, c = cell(d, m, m.xt, { gas: 1.2 }); if (!c) return noCell; const e = c.e, tw = c.tw;
      [-0.6, 0, 0.6].forEach(k => { arrow(d, c.px(k * e, tw * 0.2), c.px(k * e, tw * 0.2 + c.H * 0.3), '#dc2626', 2.4, 9); arrow(d, c.px(k * e, c.H + c.H * 0.14), c.px(k * e, c.H - c.co * 0.5), '#1d4ed8', 2.4, 9); });
      c.labels([[[0.75 * e, c.H - c.co / 2], ['Cold outer wall', 'holds the liner back'], 'co ts'], [[0.75 * e, tw / 2], ['Hot face ' + C.T(g.T_wg), 'free it would stretch ' + fmt(g.eps_free * 100, 2) + ' %'], 'ts'], [[0.3 * e, 0], ['The wall moves out ' + fmt(g.eps_ring * 100, 2) + ' %'], '', 'bad'], [[0.2 * e, -0.7], ['Permanent growth over', 'the fires: not checked'], '', 'soft']]);
    }
  };

  /* ---- trapped liquid ---- */
  const trap = m => { const s = surv(m); return s && s.trapped.heating_to_reach ? s : null; };
  const noTrap = m => { const s = surv(m); return s ? 'Not checked: ' + ((s.trapped.note || 'no result for this coolant').replace(/^NOT CHECKED: /, '')) + '.' : noSurv(m); };
  const pAbs = (m, sv, k) => sv[k] + (m.cfg.operating.p_amb || 101325) / 1e5;
  const closed = {
    id: 'ps-closed', title: 'Coolant closed into the jacket', h: 300, wide: true, x: true, noScale: true, box: engBox, sub: () => 'both ends shut after cut-off. Engine to scale, valves as symbols',
    draw(d, m) {
      const sv = trap(m); if (!sv) return noTrap(m); const t = sv.trapped, w = t.worst, narrow = d.W < 560; engine_(d, m, narrow ? 100 : 76, 56);
      d.path(m.gxs.map(x => [x, m.rAt(x) + m.wallAt(x) + m.hAt(x) / 2]), { c: '#1d4ed8', w: 3.5, f: 'meop' });
      [m.xmin, m.xmax].forEach(x => { const p = P(d, [x, m.rAt(x) + m.wallAt(x) + m.hAt(x) / 2]), k = x === m.xmin ? 1 : -1, y = d.Y(0) + 20, vx = p[0] + k * 24; d.raw('<path d="M' + n1(p[0]) + ' ' + n1(p[1]) + 'V' + n1(y) + 'H' + n1(vx - k * 8) + '" stroke="#1d4ed8" stroke-width="2" fill="none"/><path d="M' + n1(vx - 8) + ' ' + n1(y - 7) + 'L' + n1(vx + 8) + ' ' + n1(y + 7) + 'V' + n1(y - 7) + 'L' + n1(vx - 8) + ' ' + n1(y + 7) + 'Z" fill="#fff" stroke="currentColor" stroke-width="1.4"/>'); say(d, vx + k * 14, y + 4, 'shut', { a: k > 0 ? 'start' : 'end', b: 1 }); });
      const list = [[P(d, [m.xmin + 0.22 * (m.xmax - m.xmin), rout(m, m.xmin + 0.22 * (m.xmax - m.xmin))]), ['Closed in at ' + C.T(t.T_cold), C.barT(t.p_cold / 1e5, 0, '(abs)')], 'ts']];
      if (w) { const x = inX(m, w.x * 1e3); list.push([P(d, [x, rout(m, x)]), ['Soak-back heats most here', 'by up to ' + C.dT(w.T2 - w.T0, 0)], '', w.T2 - w.T0 > t.heating_to_reach.MEOP ? 'bad' : 'ink']); }
      above(d, list);
    }
  };
  const rise = {
    id: 'ps-rise', title: 'Pressure against heating', h: 320, wide: true, noScale: true, sub: () => 'the three points of the run, joined by straight lines. Rigid walls',
    draw(d, m) {
      const sv = trap(m); if (!sv) return noTrap(m); const t = sv.trapped, h = t.heating_to_reach, u = v => KIND.dT.to(v), p = v => KIND.P.to(v * 1e5), M = pAbs(m, sv, 'meop_bar'), Pf = pAbs(m, sv, 'proof_bar'), B = pAbs(m, sv, 'burst_bar'), c = t.p_cold / 1e5;
      if (!isNum(h.MEOP) || !isNum(h.proof)) return 'The run gives no heating to reach these pressures.';
      const X = 1.35 * u(Math.max(h.proof, h.MEOP)) || 1, Y = p(Math.max(B, Pf) * 1.06); d.frame(0, Math.min(0, p(c)), X, Y, { free: true, pad: [24, 24, 46, 56] });
      d.ticks({ x: 'Heating of the closed-in coolant, ' + ku('dT'), y: 'Pressure, ' + ku('P') + '(abs)', nx: d.W < 500 ? 4 : 8 });
      [[M, 'MEOP', 'meop'], [Pf, 'Proof test', 'pf'], [B, 'Burst', 'bf']].forEach(([v, n, f]) => { d.path([[0, p(v)], [X, p(v)]], { c: 'bad', dash: '6 4', f }); say(d, d.X(0) + 6, d.Y(p(v)) - 5, n + ' ' + C.barT(v, 0, '(abs)'), { a: 'start', c: 'bad', f }); });
      const pts = [[0, p(c)], [u(h.MEOP), p(M)], [u(h.proof), p(Pf)]].sort((a, b) => a[0] - b[0]); d.path(pts, { c: 'mod', w: 2.4 }); pts.forEach(q => dot(d, P(d, q), 4, 'var(--mod)'));
      say(d, d.X(u(h.MEOP)) + 8, d.Y(p(M)) + 16, 'MEOP after ' + C.dT(h.MEOP, 1), { a: 'start', b: 1 }); say(d, d.X(u(h.proof)) + 8, d.Y(p(Pf)) + 16, 'proof after ' + C.dT(h.proof, 1), { a: 'start', b: 1 });
      if (t.worst) say(d, d.X(X), d.Y(Math.min(0, p(c))) - 8, 'Soak-back bound ' + C.dT(t.worst.T2 - t.worst.T0, 0) + ', far off this chart →', { a: 'end', c: 'bad' });
    }
  };

  /* ================================================================ 5.5.8 flange, face plate and dome ================================================================ */
  const flange = m => st(m).flange;
  const flangeRes = m => { const s = surv(m); return s && s.optional && s.optional.flange; };
  const fforces = {
    id: 'ps-fl', title: 'Forces at the flange', h: 340, noScale: true, when: m => !!flange(m), sub: () => 'schematic',
    draw(d, m) {
      const f = flange(m), r = flangeRes(m); if (!r) return noSurv(m); const narrow = d.W < 520, W = narrow ? d.W * 0.5 : d.W * 0.52, x0 = W * 0.18, x1 = W * 0.9, cx = W * 0.64, y = d.H / 2, t = 34; d.frame(0, 0, d.W, d.H, { pad: [0, 0, 0, 0] });
      const R = (a, b, c, e, fill) => d.raw('<rect x="' + n1(a) + '" y="' + n1(b) + '" width="' + n1(c - a) + '" height="' + n1(e - b) + '" fill="' + fill + '" stroke="currentColor"/>');
      R(x0, y - t, x1, y, d.hatch('#cfd4dc')); R(x0, y, x1, y + t, d.hatch('#cfd4dc', true));
      R(cx - 9, y - t - 2, cx + 9, y + t + 2, '#8b93a1'); R(cx - 20, y - t - 18, cx + 20, y - t, '#8b93a1'); R(cx - 20, y + t, cx + 20, y + t + 15, '#8b93a1');
      const sx = W * 0.4; dot(d, [sx, y], 7, '#111827'); [0.12, 0.22, 0.32].forEach(k => { const px = x0 + (sx - x0) * (k - 0.12) * 4.2 + 8; arrow(d, [px, y], [px, y - 26], '#b45309', 1.8); arrow(d, [px, y], [px, y + 26], '#b45309', 1.8); });
      arrow(d, [cx, y - t - 58], [cx, y - t - 20], '#1d4ed8', 3, 10); arrow(d, [cx, y + t + 55], [cx, y + t + 17], '#1d4ed8', 3, 10);
      const per = r.load / f.n_bolts, pre = f.preload_stress != null ? f.preload_stress * f.bolt_stress_area : null;
      column(d, W + 18, [[[sx, y], ['Seal, diameter ' + C.mmT(f.seal_diameter * 1e3, 1), f.gasket_load == null ? 'seal load not given' : f.gasket_load ? 'needs ' + C.forceT(f.gasket_load) : 'needs no load of its own'], '', f.gasket_load == null ? 'soft' : 'ink'], [[cx + 4, y - t - 45], ['Preload of one bolt', pre == null ? 'not given' : C.forceT(pre) + ', ' + MPa(f.preload_stress / 1e6)], '', pre == null ? 'soft' : 'ink'],
        [[x0 + 10, y - 20], ['Pressure forces them apart', C.forceT(r.load) + ' at ' + gbar(surv(m).meop_bar), C.forceT(per) + ' for each bolt'], 'meop'], [[cx + 9, y + 12], ['Bolt ' + MPa(r.stress / 1e6), 'proof margin ' + ms(r.MS_proof), 'tensile margin ' + ms(r.MS_uts)], 'meop', Math.min(r.MS_proof, r.MS_uts) < 0 ? 'bad' : 'ink'],
        [[cx + 20, y + t + 10], isNum(r.separation_margin) ? ['Joint stays shut', 'margin ' + ms(r.separation_margin)] : ['Opening: not checked', 'no preload given'], 'meop', r.separation_margin < 0 ? 'bad' : 'ink']]);
    }
  };
  const fcircle = {
    id: 'ps-flc', title: 'Bolts round the seal', h: 340, noScale: true, when: m => !!flange(m), sub: () => 'front view, seal and bore to scale, bolt circle not given',
    draw(d, m) {
      const f = flange(m), rs = f.seal_diameter * 500, rb = m.rAt(m.xmin), R = Math.max(rs, rb) * 1.35, narrow = d.W < 520;
      d.frame(-R, -R, R, R, { pad: [12, narrow ? d.W * 0.4 : d.W * 0.38, 12, 12] });
      d.circle(0, 0, R * 0.98, { c: 'soft', dash: '3 4' }); d.circle(0, 0, rb, { fill: '#fdf1e4', c: 'ink' }); d.circle(0, 0, rs, { c: '#111827', w: 3 });
      for (let k = 0; k < f.n_bolts; k++) { const a = Math.PI / 2 - 2 * Math.PI * k / f.n_bolts; d.circle(R * 0.84 * Math.cos(a), R * 0.84 * Math.sin(a), R * 0.055, { fill: '#8b93a1', c: 'ink' }); }
      const p = (a, r) => P(d, [r * Math.cos(a), r * Math.sin(a)]);
      column(d, d.X(R) + 14, [[p(Math.PI / 2 - 2 * Math.PI / f.n_bolts, R * 0.84), [f.n_bolts + ' bolts', 'stress area ' + fmt(f.bolt_stress_area * 1e6, 1) + ' mm² each']], [p(0, rs), ['Seal ' + C.mmT(2 * rs, 1), 'the pressure acts inside it'], '', 'ink'], [p(-0.7, rb), ['Bore ' + C.mmT(2 * rb, 1), 'at the injector end']]]);
    }
  };
  const platePart = (id, k, title) => ({
    id, title, h: 320, when: m => !!st(m)[k], sub: () => 'cut through the middle',
    draw(d, m) {
      const b = st(m)[k], sv = surv(m); if (!sv) return noSurv(m); const r = (sv.joints || {})[k], a = b.radius * 1e3, t = b.thickness * 1e3, dome = k === 'injector_dome' && b.height != null, hh = dome ? b.height * 1e3 : 0;
      const narrow = d.W < 520; d.frame(-a - 2 * t, -t * 1.5, a + 2 * t, Math.max(hh + t, t) + a * 0.28, { pad: [16, 16, 96, 16] });
      if (dome) { const arc = (ra, rb) => Array.from({ length: 41 }, (_, i) => { const q = Math.PI * i / 40; return [-ra * Math.cos(q), rb * Math.sin(q)]; }); d.path(arc(a + t, hh + t).concat(arc(a, hh).reverse()), { fill: d.hatch('#cfd4dc'), c: 'ink', close: true }); [-0.6, -0.3, 0, 0.3, 0.6].forEach(q => arrow(d, [d.X(q * a), d.Y(0)], [d.X(q * a * 1.15), d.Y(hh * Math.sqrt(1 - q * q)) + 3], COL.cool)); }
      else { d.path([[-a - t, 0], [a + t, 0], [a + t, t], [-a - t, t]], { fill: d.hatch('#cfd4dc'), c: 'ink', close: true }); [-0.75, -0.45, -0.15, 0.15, 0.45, 0.75].forEach(q => arrow(d, [d.X(q * a), d.Y(t + a * 0.22)], [d.X(q * a), d.Y(t) - 1], COL.cool)); }
      [-1, 1].forEach(q => d.path([[q * a, 0], [q * (a + 2 * t), 0], [q * (a + 2 * t), -t * 1.5], [q * a, -t * 1.5]], { fill: d.hatch('#9aa2ae', true), c: 'ink', close: true }));
      d.dim([-a, -t * 1.5], [a, -t * 1.5], -14, 'diameter held ' + C.mmT(2 * a, 1), { along: 'x' }); 
      const res = !r ? [['Waiting for the pressure checks']] : r.MS == null ? [['Not checked: ' + C.unitText(CAE_FIX.plain(r.why)), { c: 'soft' }]] : [['Thickness ' + C.mmT(t, 2) + (r.needed ? ', needs ' + C.mmT(r.needed * 1e3, 2) : ''), { b: 1, c: Math.min(r.MS, r.MS_burst) < 0 ? 'bad' : 'ink' }], ['At proof ' + MPa(r.proof.stress / 1e6) + ', margin ' + ms(r.MS) + '. Burst margin ' + ms(r.MS_burst)], ['Pressure ' + gbar(r.pressure / 1e5) + ', edge ' + (b.edge || 'not given: worse case'), { c: 'soft' }]];
      para(d, 8, d.H - 8, res, { up: true });
    }
  });
  const noFlange = {
    id: 'ps-none', title: 'Flange, face plate and dome', h: 120, noScale: true, wide: true, when: m => !st(m).flange && !st(m).injector_plate && !st(m).injector_dome,
    draw: () => 'This design holds no sizes for a flange, a face plate or a dome. Enter them in the card of this page or on page 6.13.'
  };

  /* ================================================================ 5.9 bolted joints ================================================================ */
  const joints = m => st(m).joints || [];
  /* the joint that is drawn: the first that fails, else the first that is not checked. With its sizes in mm, from the design or the smallest that passes */
  const joint = m => {
    const l = joints(m); if (!l.length) return null; const t = task(m, 'st-joints', 'joints'), R = t && t.d && t.d.joints; if (!R) return { wait: t && t.err ? 'The joint check has no result for this design.' : 'Waiting for the joint check.' };
    let k = R.findIndex(r => r.status === 'FAIL'); if (k < 0) k = R.findIndex(r => r.status !== 'PASS'); k = Math.max(0, k); const j = l[k], r = R[k], s = (r.sizes || []).find(q => q.n);
    const bolt = j.bolt || (s && s.bolt), n = j.n_bolts || (s && s.n), th = j.thickness || (s && s.thickness); if (!bolt || !n || !th) return { wait: 'No bolt size, count or flange thickness to draw for ' + j.label + '.' };
    const bd = +bolt.slice(1), t1 = th * 1e3; return { j, r, bolt, n, d: bd, t1, t2: j.mate_thickness ? j.mate_thickness * 1e3 : t1, rb: j.bore * 500, rs: j.seal_diameter * 500, rc: j.bolt_circle * 500, ro: j.outer_diameter * 500, own: j.bolt && j.n_bolts && j.thickness, of: l.length > 1 ? j.label + ', 1 of ' + l.length + ' joints' : j.label, o: j.o_ring };
  };
  const NOJ = 'This design has no bolted joints. Add a joints list to the structures block of the design file.';
  const jwait = m => { const q = joint(m); return !q ? NOJ : q.wait || null; };
  const jsub = (m, more) => { const q = joint(m); return q && !q.wait ? q.of + (q.own ? '' : ', smallest size that passes') + (more ? ', ' + more : '') : ''; };
  const row = (r, id) => (r.rows || []).find(a => a.id === id) || {};
  const mtxt = (r, id) => { const a = row(r, id); return isNum(a.margin) ? 'margin ' + ms(a.margin) : 'not checked'; };
  const bad = (r, id) => (row(r, id).status === 'FAIL' ? 'bad' : 'ink');
  /* the squeezed ring: as high as the groove is deep, its area kept */
  const ringPts = (cx, cr, w, h) => Array.from({ length: 33 }, (_, i) => { const a = i * Math.PI / 16; return [cx + h / 2 * Math.cos(a), cr + w / 2 * Math.sin(a)]; });
  const boltSection = {
    id: 'bj-sec', title: 'Section through one bolt', h: 380, when: m => joints(m).length > 0, sub: m => jsub(m), box: m => [m.xmin, 0, m.xmin + 0.05 * (m.xmax - m.xmin), rout(m, m.xmin)],
    draw(d, m) {
      const e = jwait(m); if (e) return e; const q = joint(m), { t1, t2, rb, rs, rc, ro, d: bd, r } = q, o = q.o, narrow = d.W < 520, hr = 0.75 * bd, y0 = Math.max(0, rb - 0.2 * (ro - rb)), x0 = -t1 - bd, x1 = t2 + 1.2 * bd;
      d.frame(x0 - 0.7 * bd, y0, x1 + 0.7 * bd, Math.max(ro, rc + hr) + 0.5 * bd, { pad: [24, narrow ? d.W * 0.44 : d.W * 0.4, 30, 8] });
      const R = (a, b, c, e_, fill, o_) => d.path([[a, b], [c, b], [c, e_], [a, e_]], Object.assign({ fill, c: 'ink', w: 1, close: true }, o_));
      d.path([[-t1, y0], [t2, y0], [t2, rb], [0, rb], [0, rs], [0, rb], [-t1, rb]], { fill: '#fdf1e4', c: 'none' });
      const g = o ? [o.groove_depth * 1e3, o.groove_width * 1e3] : [0, 0];
      R(-t1, rb, 0, rc - bd / 2, d.hatch('#cfd4dc')); R(-t1, rc + bd / 2, 0, ro, d.hatch('#cfd4dc'));
      d.path(o ? [[0, rb], [t2, rb], [t2, rc - bd / 2], [0, rc - bd / 2], [0, rs + g[1] / 2], [g[0], rs + g[1] / 2], [g[0], rs - g[1] / 2], [0, rs - g[1] / 2]] : [[0, rb], [t2, rb], [t2, rc - bd / 2], [0, rc - bd / 2]], { fill: d.hatch('#b9c0cb', true), c: 'ink', w: 1, close: true }); R(0, rc + bd / 2, t2, ro, d.hatch('#b9c0cb', true));
      if (o) { const s = o.section * 1e3; d.path(ringPts(g[0] / 2, rs, Math.min(g[1], s * s / g[0]), g[0]), { fill: '#1f2937', c: 'ink', w: 0.8, close: true }); } else d.circle(0, rs, 0.8 / d.s * 3, { fill: '#1f2937' });
      R(-t1, rc - bd / 2, t2 + 1.2 * bd, rc + bd / 2, '#8b93a1'); R(x0, rc - hr, -t1, rc + hr, '#8b93a1'); R(t2, rc - hr, t2 + 0.8 * bd, rc + hr, '#8b93a1');
      d.path([[x0 - 0.4 * bd, rc], [x1 + 0.4 * bd, rc]], { c: 'soft', dash: '12 3 2 3', same: true });
      /* the preload clamps, the pressure inside the seal pushes the faces apart */
      arrow(d, [d.X(x0) - 34, d.Y(rc)], [d.X(x0) - 2, d.Y(rc)], '#1d4ed8', 3, 10); arrow(d, [d.X(x1) + 34, d.Y(rc)], [d.X(x1) + 2, d.Y(rc)], '#1d4ed8', 3, 10);
      [0.3, 0.7].forEach(k => { const y = d.Y(rb + (rs - g[1] / 2 - rb) * k); arrow(d, [d.X(0), y], [d.X(-t1 * 0.6), y], '#b45309', 2); arrow(d, [d.X(0), y], [d.X(t2 * 0.6), y], '#b45309', 2); });
      say(d, 8, d.H - 6, (narrow ? 'Head, nut, groove place: assumed' : 'Head, nut and groove place are assumed, both parts drawn as rings'), { a: 'start', c: 'soft' }); if (narrow) d.dim([-t1, y0], [t2, y0], -12, C.mmT(t1, 1) + ' + ' + C.mmT(t2, 1), { along: 'x' }); else { d.dim([-t1, y0], [0, y0], -12, C.mmT(t1, 1), { along: 'x' }); d.dim([0, y0], [t2, y0], -12, C.mmT(t2, 1), { along: 'x' }); }
      column(d, d.X(x1 + 0.7 * bd) + 40, [[P(d, [x1, rc]), [q.n + ' × ' + q.bolt + ' bolts', 'preload of each', C.forceT(r.preload_min) + ' to ' + C.forceT(r.preload_max)], ''], [P(d, [t2 * 0.5, rc + bd * 0.4]), ['Bolt at proof', mtxt(r, 'bolt_yield'), 'at burst ' + ms(row(r, 'bolt_ultimate').margin)], 'pf bf meop', bad(r, 'bolt_yield')],
        [P(d, [t2 * 0.5, rb + (rs - rb) * 0.5]), ['Pressure pushes apart', C.forceT(r.load_per_bolt) + ' a bolt', 'at ' + gbar(r.pressure / 1e5)], 'meop'], [P(d, [0, ro - 1 / d.s]), ['Joint stays closed', mtxt(r, 'separation'), 'needs ' + C.forceT(r.need) + ' a bolt'], 'meop', bad(r, 'separation')],
        [P(d, [t2, ro * 0.98]), ['Flange ring', mtxt(r, 'flange')], 'meop', bad(r, 'flange')]]);
    }
  };
  const boltFront = {
    id: 'bj-front', title: 'Bolt circle from the front', h: 380, when: m => joints(m).length > 0, sub: m => jsub(m), draw(d, m) {
      const e = jwait(m); if (e) return e; const q = joint(m), { rb, rs, rc, ro, d: bd, n, r } = q, narrow = d.W < 520, hr = 0.75 * bd;
      d.frame(-ro, -ro, ro, ro, { pad: [16, narrow ? d.W * 0.4 : d.W * 0.36, 16, 12] });
      d.circle(0, 0, ro, { fill: d.hatch('#cfd4dc'), c: 'ink', w: 1.6 }); d.circle(0, 0, rs, { c: '#111827', w: Math.max(2, (q.o ? q.o.section * 1e3 : 1) * d.s) }); d.circle(0, 0, rb, { fill: '#fdf1e4', c: 'ink' }); d.circle(0, 0, rc, { c: 'soft', dash: '10 3 2 3' });
      for (let k = 0; k < n; k++) { const a = Math.PI / 2 - 2 * Math.PI * k / n, cx = rc * Math.cos(a), cy = rc * Math.sin(a); d.circle(cx, cy, hr, { fill: '#aeb5c0', c: 2 * Math.PI * rc / n < 2 * hr ? 'bad' : 'ink' }); d.circle(cx, cy, bd / 2, { c: 'ink', w: 0.8 }); }
      const p = (a, rr) => P(d, [rr * Math.cos(a), rr * Math.sin(a)]), a1 = Math.PI / 2, a2 = a1 - 2 * Math.PI / n;
      d.path([p(a1, rc), p(a2, rc)].map(s => [d.x0 + (s[0] - d.ox) / d.s, d.y0 + (d.oy - s[1]) / d.sy]), { c: 'mod', w: 2 });
      column(d, d.X(ro) + 14, [[p((a1 + a2) / 2, rc * Math.cos(Math.PI / n)), ['Pitch ' + C.mmT(2 * rc * Math.sin(Math.PI / n), 1), 'head ' + C.mmT(2 * hr, 1) + ' wide'], '', bad(r, 'spacing')], [p(0.55, ro), ['Outer ' + C.mmT(2 * ro, 1), 'hole to rim ' + C.mmT(ro - rc, 1)], '', bad(r, 'rim')], [p(0.05, rc + hr), ['Bolt circle ' + C.mmT(2 * rc, 1), n + ' × ' + q.bolt]], [p(-0.5, rs), ['Seal ' + C.mmT(2 * rs, 1)]], [p(-1.0, rb), ['Bore ' + C.mmT(2 * rb, 1)]]]);
    }
  };
  const flange3 = {
    id: 'bj-3d', title: 'Flange cut open', h: 380, when: m => joints(m).length > 0, sub: m => jsub(m, '3-D, drag to turn'),
    cad: m => {
      const e = jwait(m); if (e) return e; const q = joint(m), { t1, t2, rb, rs, rc, ro, d: bd, n } = q, o = q.o, g = o ? [o.groove_depth * 1e3, o.groove_width * 1e3] : null;
      return {
        engine: false, look: [52, 22], at: [0, 0, 0], span: 2.3 * Math.max(ro, rc + bd), wide: 2.4 * ro,
        solids: () => {
          const S = V.solid, half = { from: 180, to: 360, n: 72 }, key = JSON.stringify([t1, t2, rb, rs, rc, ro, bd, n, g]), l = [];
          l.push({ id: 'a', key, group: 'mach', ...S.turn([[-t1, rb], [0, rb], [0, ro], [-t1, ro]], half) });
          l.push({ id: 'b', key, fin: ['#8e98a8', 0.5, 0, 0, 0], ...S.turn(g ? [[0, rb], [0, rs - g[1] / 2], [g[0], rs - g[1] / 2], [g[0], rs + g[1] / 2], [0, rs + g[1] / 2], [0, ro], [t2, ro], [t2, rb]] : [[0, rb], [0, ro], [t2, ro], [t2, rb]], half) });
          if (o) { const s = o.section * 1e3; l.push({ id: 'o', key, fin: ['#1b1f27', 0.7, 0, 0, 0], ...S.turn(ringPts(g[0] / 2, rs, Math.min(g[1], s * s / g[0]), g[0]).slice(0, 32), half) }); }
          const bolts = []; for (let k = 0; k < n; k++) { const a = 2 * Math.PI * k / n, y = rc * Math.cos(a), z = rc * Math.sin(a); if (z > 1e-6) continue; const at = x => [x, y, z]; bolts.push(S.bar(at(-t1), at(t2 + 1.2 * bd), bd / 2, 0, { n: 48 }), S.bar(at(-t1 - bd), at(-t1), 0.75 * bd, 0.35 * bd, { n: 48 }), S.bar(at(t2), at(t2 + 0.8 * bd), 0.75 * bd, 0, { n: 6 })); }
          l.push({ id: 'bolts', key, fin: ['#5d6573', 0.35, 0, 0, 0], ...S.join(...bolts) }); return l;
        }
      };
    },
    draw(d, m) {
      const q = joint(m); if (!q || q.wait || !d.at) return; const { t2, rc, ro, rs } = q, p = d.at([t2 / 2, -ro, 0]), s = d.at([0, -rs, 0]);
      d.raw('<path d="M' + n1(p[0]) + ' ' + n1(p[1]) + 'L' + n1(d.W - 90) + ' ' + (d.H - 26) + 'M' + n1(s[0]) + ' ' + n1(s[1]) + 'L90 ' + (d.H - (d.W < 360 ? 46 : 26)) + '" stroke="currentColor" fill="none" opacity=".6"/>'); dot(d, p); dot(d, s);
      say(d, d.W - 90, d.H - 10, 'Outer ' + C.mmT(2 * ro, 1), { b: 1 }); say(d, 90, d.H - (d.W < 360 ? 30 : 10), q.o ? 'Seal in its groove' : 'Seal diameter', { b: 1 });
    }
  };
  const groove = {
    id: 'bj-seal', title: 'Seal in its groove', h: 300, when: m => !!(joints(m).length && (joint(m) || {}).o), sub: m => jsub(m),
    draw(d, m) {
      const e = jwait(m); if (e) return e; const q = joint(m), o = q.o, s = o.section * 1e3, h = o.groove_depth * 1e3, w = o.groove_width * 1e3, narrow = d.W < 520;
      d.frame(-w, -h - s * 0.5, w, s * 0.8, { pad: [16, narrow ? d.W * 0.42 : d.W * 0.4, 40, 16] });
      d.path([[-w, 0], [-w / 2, 0], [-w / 2, -h], [w / 2, -h], [w / 2, 0], [w, 0], [w, -h - s * 0.5], [-w, -h - s * 0.5]], { fill: d.hatch('#b9c0cb', true), c: 'ink', close: true });
      d.path([[-w, 0], [w, 0], [w, s * 0.8], [-w, s * 0.8]], { fill: d.hatch('#cfd4dc'), c: 'ink', close: true });
      const we = Math.min(w, s * s / h); d.path(Array.from({ length: 33 }, (_, i) => [we / 2 * Math.cos(i * Math.PI / 16), -h / 2 + h / 2 * Math.sin(i * Math.PI / 16)]), { fill: '#1f2937', c: 'ink', close: true });
      d.circle(0, -h + s / 2, s / 2, { c: '#dc2626', dash: '5 3', w: 1.6 });
      d.dim([-w / 2, -h - s * 0.5], [w / 2, -h - s * 0.5], -14, 'groove ' + C.mmT(w, 2), { along: 'x' });
      const sq = row(q.r, 'squeeze'), fl = row(q.r, 'fill'), T = row(q.r, 'seal_T');
      column(d, d.X(w) + 14, [[P(d, [s * 0.35, -h + s * 0.85]), ['Free ring ' + C.mmT(s, 2), 'dashed'], ''], [P(d, [w / 2, -h / 2]), ['Depth ' + C.mmT(h, 2), 'squeeze ' + fmt(sq.value * 100, 0) + ' %, range 8 to 32 %'], '', sq.status === 'FAIL' ? 'bad' : 'ink'], [P(d, [we * 0.3, -h / 2]), ['Fills ' + fmt(fl.value * 100, 0) + ' % of the groove'], '', fl.status === 'FAIL' ? 'bad' : 'ink'], [P(d, [-we * 0.3, -h * 0.5]), T.value != null ? ['Seal at ' + C.T(T.value), 'limit ' + C.T(T.limit)] : ['Temperature: not checked'], '', T.status === 'FAIL' ? 'bad' : 'soft']]);
    }
  };
  const noJoint = { id: 'bj-none', title: 'Bolted joints', h: 120, wide: true, noScale: true, when: m => !joints(m).length, draw: () => NOJ };

  /* ================================================================ 5.10 flaw in the wall ================================================================ */
  const flaw = m => { if (noWall(m)) return null; const t = task(m, 'st-flaw', 'flaw'); return t && t.d && t.d.rows ? t.d : null; };
  const noFlaw = m => noWall(m) || (() => { const t = task(m, 'st-flaw', 'flaw'); return t && t.err ? 'The flaw check has no result for this design.' : 'Waiting for the flaw check.'; })();
  /* the row drawn: the worst, else the hottest station */
  const flawRow = f => f.worst || f.rows.reduce((a, b) => (b.T_wg > a.T_wg ? b : a), f.rows[0]);
  const given = (m, f) => (f.depth != null ? f.depth * 1e3 : null);
  const crackView = {
    id: 'fw-crack', title: 'Flaw in the liner, to scale', h: 340, noScale: true, sub: m => { const f = flaw(m); return f && f.rows.length ? 'plane of the flaw, ' + (f.worst ? 'worst station, ' : 'hottest station, ') + atX(flawRow(f).x * 1e3) : ''; },
    box: m => { const f = flaw(m); return f && f.rows.length ? box(m, inX(m, flawRow(f).x * 1e3)) : null; },
    draw(d, m) {
      const f = flaw(m); if (!f) return noFlaw(m); if (!f.rows.length) return 'Not checked: ' + C.unitText(f.why) + '.';
      const r = flawRow(f), t = r.t * 1e3, a0 = given(m, f), asp = f.aspect, al = f.worst ? f.allowable * 1e3 : null, half = Math.max(1.7 * t, ...[a0, al].filter(v => v != null).map(v => 1.15 * v / asp)), narrow = d.W < 520;
      d.frame(-half, -0.55 * t, half, 1.45 * t, { pad: [20, 16, 110, 16] });
      const R = (b, e, fill) => d.path([[-half, b], [half, b], [half, e], [-half, e]], { fill, c: 'none' });
      R(-0.55 * t, 0, '#fdf1e4'); R(0, t, d.hatch(V.COL.liner)); R(t, 1.45 * t, COL.fluid);
      d.path([[-half, 0], [half, 0]], { c: 'ink', w: 1.6 }); d.path([[-half, t], [half, t]], { c: 'ink' });
      const ell = a => Array.from({ length: 41 }, (_, i) => { const q = Math.PI * i / 40; return [-a / asp * Math.cos(q), Math.min(a, t) * Math.sin(q)]; });
      if (a0 != null) d.path(ell(a0), { fill: '#7f1d1d', c: '#7f1d1d', close: true });
      if (al != null) d.path(ell(al), { c: '#1d4ed8', w: 2, dash: '6 3', close: true });
      d.path([[-half, 0.8 * t], [half, 0.8 * t]], { c: 'bad', dash: '3 4' });
      d.dim([-half, 0], [-half, t], -4, '', {}); say(d, d.X(-half) + 8, d.Y(t / 2) + 4, 'liner ' + C.mmT(t, 2), { a: 'start', f: 'ts' }); say(d, d.X(half) - 6, d.Y(0.8 * t) - 5, '0.8 of the wall, counted as through', { a: 'end', c: 'bad' });
      say(d, d.X(-half) + 8, d.Y(-0.3 * t) + 4, 'Gas, hot face, 2-D ' + C.T(r.T_wg), { a: 'start' }); say(d, d.X(-half) + 8, d.Y(1.25 * t) + 4, 'Coolant side ' + C.T(r.T_wc), { a: 'start' });
      para(d, 8, d.H - 8, [al != null ? ['Dashed: largest flaw that survives ' + f.n_fires + ' fires, ' + C.mmT(al, 3) + ' deep, ' + C.mmT(2 * al / asp, 3) + ' long', { b: 1, f: 'fires', c: 'mod' }] : ['No largest flaw: no station lies inside the crack growth data', { b: 1, c: 'bad' }],
        a0 != null ? ['Dark: your flaw, ' + C.mmT(a0, 3) + ' deep' + (isNum(f.fires) ? ', lasts ' + fmt(f.fires, 0) + ' fires' : ''), { c: isNum(f.fires) && f.fires < f.n_fires ? 'bad' : 'ink' }] : ['No flaw depth is given (structures.flaw.depth), so none is drawn', { c: 'soft' }], ['Strain range of a fire ' + fmt(r.strain * 100, 2) + ' %', { f: 'ts', c: 'soft' }]], { up: true });
    }
  };
  const flawAlong = {
    id: 'fw-along', title: 'Where the wall can be judged', h: 340, x: true, noScale: true, box: engBox, sub: () => 'cut to scale, band outside the wall',
    draw(d, m) {
      const f = flaw(m); if (!f) return noFlaw(m); if (!f.rows.length) return 'Not checked: ' + C.unitText(f.why) + '.';
      const l = f.rows.slice().sort((a, b) => a.x - b.x), known = l.filter(r => r.allowable != null), hi = Math.max(0, ...known.map(r => r.allowable)) * 1e3, lo = Math.min(...known.map(r => r.allowable)) * 1e3;
      engine_(d, m, 118, 80);
      const col = r => (r.allowable == null ? '#9ca3af' : V.ramp(hi - r.allowable * 1e3, 0, hi - lo || 1));
      for (let i = 1; i < l.length; i++) { const a = l[i - 1], b = l[i], xa = inX(m, a.x * 1e3), xb = inX(m, b.x * 1e3), t = 7 / d.sy, ya = rout(m, xa) + 3 / d.sy, yb = rout(m, xb) + 3 / d.sy; d.path([[xa, ya], [xb + 0.4 / d.s, yb], [xb + 0.4 / d.s, yb + t], [xa, ya + t]], { fill: col(b), c: 'none' }); }
      const pts = [], hot = l.reduce((a, b) => (b.T_wg > a.T_wg ? b : a), l[0]), at = r => { const x = inX(m, r.x * 1e3); return [d.X(x), d.Y(rout(m, x)) - 10]; };
      if (f.worst) pts.push([at(f.worst), ['Smallest flaw survives', C.mmT(f.allowable * 1e3, 3) + ' deep'], 'fires', 'mod']);
      pts.push([at(hot), ['Hottest, 2-D ' + C.T(hot.T_wg), hot.allowable == null ? 'above the data' : 'inside the data'], 'ts', hot.allowable == null ? 'bad' : 'ink']);
      above(d, pts);
      para(d, 8, d.H - 8, [[(f.not_covered ? 'Grey: ' + f.not_covered + ' of ' + f.stations + ' stations are too hot for the growth data' : 'Every station is inside the growth data'), { b: 1, c: f.not_covered ? 'bad' : 'ink' }], known.length ? ['Colour: flaw that survives, ' + C.mmT(lo, 3) + ' to ' + C.mmT(hi, 3) + ', red smallest'] : null, ['Growth data of wrought IN718, not checked for a printed wall', { c: 'soft' }]], { up: true });
    }
  };

  /* ================================================================ 5.11 print distortion ================================================================ */
  /* the card runs it, about 40 s. The compared design shows it only when it has run */
  const dist = m => { if (noWall(m)) return null; const t = m.task('st-pstrain', 'print_strain', {}); return t && !t.old && t.d && t.d.rows ? t.d : null; };
  const noDist = m => noWall(m) || (() => { const t = m.task('st-pstrain', 'print_strain', {}); return t && t.busy ? 'Calculating, about 40 s.' : t && t.err ? 'The print distortion has no result for this design.' : 'Run the print distortion to see this. It takes about 40 s.'; })();
  const distRows = p => p.rows.slice().sort((a, b) => a.x - b.x).map(r => ({ x: r.x * 1e3, r: r.r * 1e3, cut: r.cut * 1e3, plate: r.plate * 1e3 }));
  const nice = v => { const p = Math.pow(10, Math.floor(Math.log10(v))); return [5, 2, 1].map(k => k * p).find(k => k <= v) || p; };
  const bore = {
    id: 'pd-bore', title: 'Bore as drawn and as printed', h: 340, wide: true, x: true, noScale: true, box: engBox,
    sub: m => { const p = dist(m); return p ? 'after the cut from the plate, movement drawn ' + fmt(nice(0.2 * Math.max(...distRows(p).map(r => r.r)) / (Math.abs(p.move_max) * 1e3 || 1)), 0) + ' times' + (p.given ? '' : ', strain is an estimate') : ''; },
    draw(d, m) {
      const p = dist(m); if (!p) return noDist(m); const l = distRows(p), top = Math.max(...l.map(r => r.r)), k = nice(0.2 * top / (Math.abs(p.move_max) * 1e3 || 1)), narrow = d.W < 560, tol = p.tolerance != null ? p.tolerance * 1e3 : null;
      d.frame(l[0].x, 0, l[l.length - 1].x, top * 1.18, { pad: [50, 24, 30, 24] }); d.axis();
      d.path([[l[0].x, 0]].concat(l.map(r => [r.x, r.r]), [[l[l.length - 1].x, 0]]), { fill: '#fdf1e4', c: 'none' });
      if (tol != null) [-1, 1].forEach(s => d.path(l.map(r => [r.x, r.r + s * tol * k]), { c: '#15803d', dash: '4 4', w: 1 }));
      d.path(l.map(r => [r.x, r.r]), { c: 'ink', w: 1.8 }); d.path(l.map(r => [r.x, r.r + r.cut * k]), { c: '#dc2626', w: 2, dash: '7 3' });
      const worst = l.reduce((a, b) => (Math.abs(b.cut) > Math.abs(a.cut) ? b : a), l[0]), mv = v => (v > 0 ? '+' : '') + C.mmT(v, 3), th = p.x_throat * 1e3, thr = l.reduce((a, b) => (Math.abs(b.x - th) < Math.abs(a.x - th) ? b : a), l[0]);
      above(d, [[P(d, [worst.x, worst.r + worst.cut * k]), ['Largest movement ' + mv(worst.cut), atX(worst.x)], '', tol != null && Math.abs(worst.cut) > tol ? 'bad' : 'ink'], [P(d, [thr.x, thr.r + thr.cut * k]), ['Throat radius ' + mv(p.move_throat * 1e3), 'area ' + (p.area_change > 0 ? '+' : '') + fmt(p.area_change * 100, 2) + ' %'], '']]);
      say(d, 8, d.H - 8, 'Black: as drawn. Red: as printed' + (tol != null ? '. Green: tolerance ±' + C.mmT(tol, 3) : narrow ? '' : '. No tolerance is given'), { a: 'start' });
    }
  };
  const moveChart = {
    id: 'pd-move', title: 'Movement of the bore along the engine', h: 300, wide: true, x: true, noScale: true, sub: m => (dist(m) ? 'outward is plus' : ''),
    draw(d, m) {
      const p = dist(m); if (!p) return noDist(m); const l = distRows(p), u = v => KIND.Lmm.to(v / 1e3), tol = p.tolerance != null ? p.tolerance * 1e3 : null, all = l.flatMap(r => [r.cut, r.plate]).concat(tol != null ? [tol, -tol] : [], [0]), lo = u(Math.min(...all)), hi = u(Math.max(...all)), q = 0.12 * (hi - lo || 1);
      d.frame(l[0].x, lo - q, l[l.length - 1].x, hi + q, { free: true, pad: [40, 24, 44, 62] }); d.ticks({ x: 'x from the throat, ' + ku('Lmm'), ux: KIND.Lmm.to(1e-3), fx: v => String(+KIND.Lmm.to(v / 1e3).toPrecision(3)), y: 'Movement, ' + ku('Lmm'), fy: v => String(+v.toPrecision(3)) });
      d.path([[l[0].x, 0], [l[l.length - 1].x, 0]], { c: 'soft', same: true });
      if (tol != null) [-1, 1].forEach(s => d.path([[l[0].x, u(s * tol)], [l[l.length - 1].x, u(s * tol)]], { c: 'bad', dash: '6 4' }));
      d.path(l.map(r => [r.x, u(r.plate)]), { c: 'soft', w: 1.6, dash: '4 3' }); d.path(l.map(r => [r.x, u(r.cut)]), { c: 'mod', w: 2.4 });
      d.key([['var(--mod)', 'cut from the plate'], ['var(--ink2)', 'still on the plate (dashed)']]);
    }
  };

  /* ================================================================ pages ================================================================ */
  V.add('5.5', [parts, margins, panel]);
  V.add('5.5/list', [checks]);
  V.add('5.5/proof', [margins, panel]);
  V.add('5.5/split', [splitP, splitT]);
  V.add('5.5/buckling', [ligament, ring, alone]);
  V.add('5.5/creep', [creepCell, creep3]);
  V.add('5.5/throat', [throatFront, throatCell]);
  V.add('5.5/trapped', [closed, rise]);
  V.add('5.5/joints', [fforces, fcircle, platePart('ps-plate', 'injector_plate', 'Injector face plate'), platePart('ps-dome', 'injector_dome', 'Propellant dome'), noFlange]);
  V.add('5.9', [boltSection, boltFront, flange3, groove, noJoint]);
  V.add('5.10', [crackView, flawAlong]);
  V.add('5.11', [bore, moveChart]);
  /* ================================================================ the picture of the engine ================================================================ */
  if (C.focus && C.focus.struct) {
    const K = C.focus.kit, Kt = K.tag, Kat = K.at, full = K.full, { page, pend } = C.focus.struct;
    const wait = (m, t) => pend(m, t, 'st-surv', 'survival');
    const on = (m, x, side, low) => { const v = inX(m, x); return Kat(m, v, side ? full(m, v) : 0, low); };
    const withS = f => m => { const sv = surv(m); return sv ? f(m, sv) : [wait(m, 'Pressure checks')]; };
    const marks = f => (d, m) => { const sv = surv(m); if (sv) f(m, sv).forEach(x => { if (x != null && isFinite(x)) K.cut(d, m, inX(m, x)); }); };
    const lowMS = sv => sv.members.flatMap(r => ['proof', 'burst'].filter(k => isNum(r[k].MS)).map(k => ({ r, k, v: r[k].MS, x: r[k].x_mm }))).sort((a, b) => a.v - b.v)[0];
    const lowBk = sv => ['startup', 'steady', 'shutdown'].flatMap(c => ['ligament', 'ring_on_ties'].map(k => Object.assign({ c, k }, sv.buckling[c][k]))).filter(a => isNum(a.MS)).sort((a, b) => a.MS - b.MS)[0];
    const msTag = (n, v, at) => Kt(n, ms(v), at, { bad: v < 0 });
    const proofT = (m, sv, low) => Kt('Proof test', gbar(sv.proof_bar), on(m, 0.6 * m.xmin, true, low)), burstT = (m, sv, low) => Kt('Burst', gbar(sv.burst_bar), on(m, m.xt, true, low));
    const creepT = (m, sv, low) => { const a = sv.creep.liner_screen; return Kt('Creep life used', isNum(a.fraction) ? pct(a.fraction) : 'not checked', on(m, a.x * 1e3 || m.xt, false, low), { bad: a.fraction > 1 }); };
    const NAME = { startup: 'at start-up', steady: 'steady', shutdown: 'at shutdown' };

    page('5.5', withS((m, sv) => { const a = lowMS(sv), b = lowBk(sv); return [proofT(m, sv), burstT(m, sv), a && msTag('Lowest strength margin', a.v, on(m, a.x, false)), b && msTag('Lowest buckling margin', b.MS, on(m, b.x_mm, false, true)), creepT(m, sv, true)]; }), marks((m, sv) => { const a = lowMS(sv); return [a && a.x]; }));
    page('5.5/list', withS((m, sv) => { const R = sv.checklist.rows, n = t => R.filter(r => r.status === t).length, f = n('FAIL'), x = R.filter(r => r.status === 'FAIL').map(r => place(m, sv, r)).find(v => v != null && isFinite(v));
      return [Kt('Failed', f + ' of ' + R.length + ' checks', on(m, x == null ? m.xt : x, false), { bad: f > 0 }), Kt('Not checked', String(n('NOT CHECKED')), on(m, 0.5 * m.xmin, true)), Kt('Passed', String(n('PASS')), on(m, 0.75 * m.xmin, false, true)), proofT(m, sv, true)]; }), marks((m, sv) => sv.checklist.rows.filter(r => r.status === 'FAIL').map(r => place(m, sv, r))));
    page('5.5/proof', withS((m, sv) => { const a = lowMS(sv), z = sv.sizing.filter(r => r.part === 'closeout'), need = Math.max(...z.map(r => r.needed || 0));
      return [proofT(m, sv), burstT(m, sv), a && msTag('Lowest margin, ' + a.k, a.v, on(m, a.x, false)), z.length && Kt('Outer wall given', C.mmT(z[0].given * 1e3, 2), on(m, m.xmin * 0.4, true, true)), need > 0 && Kt('Outer wall needed', C.mmT(need * 1e3, 2), on(m, m.xt, true, true), { bad: need > z[0].given })]; }), marks((m, sv) => { const a = lowMS(sv); return [a && a.x]; }));
    page('5.5/split', withS((m, sv) => { const L = lsRow(sv, 'liner', 0), O = lsRow(sv, 'closeout', 0), R = lsRow(sv, 'rib', 0), H_ = lsRow(sv, 'liner', 1); if (!L || !O || !R || !H_) return [Kt('Load split', 'no result', on(m, m.xt, false))];
      return [Kt('Liner hoop, pressure', MPa(L.pm / 1e6), on(m, L.x * 1e3, false)), Kt('Liner, held expansion', MPa(H_.restraint / 1e6), on(m, H_.x * 1e3, false, true)), Kt('Outer wall hoop', MPa(O.pm / 1e6), on(m, O.x * 1e3, true)), Kt('Ribs pulled', MPa(R.pm / 1e6), on(m, R.x * 1e3, true, true))]; }), marks((m, sv) => [0, 1].map(k => (lsRow(sv, 'liner', k) || {}).x * 1e3)));
    page('5.5/buckling', withS((m, sv) => { const B = sv.buckling, low = k => ['startup', 'steady', 'shutdown'].map(c => Object.assign({ c }, B[c][k])).filter(a => isNum(a.MS)).sort((a, b) => a.MS - b.MS)[0], l = low('ligament'), r = low('ring_on_ties'), u = low('unsupported_liner');
      return [l && msTag('Between ribs, ' + NAME[l.c], l.MS, on(m, l.x_mm, false)), r && msTag('Ring on ribs, ' + NAME[r.c], r.MS, on(m, r.x_mm, true)), Kt('Coolant pressure', gbar(sv.meop_bar), on(m, 0.6 * m.xmin, true, true)), u && Kt('Liner with nothing holding', ms(u.MS), on(m, u.x_mm == null ? m.xt : u.x_mm, false, true))]; }), marks((m, sv) => { const b = lowBk(sv); return [b && b.x_mm]; }));
    page('5.5/creep', withS((m, sv) => { const a = sv.creep.liner_screen; if (!isNum(a.fraction)) return [creepT(m, sv)]; const x = a.x * 1e3;
      return [creepT(m, sv), Kt('Hot face there, 2-D', C.T(a.T), on(m, x, true)), Kt('Held at yield', MPa(a.stress / 1e6), on(m, x, false, true)), Kt('Fires', fmt(sv.creep.n_fires, 0) + ' of ' + fmt(sv.creep.burn_time, 1) + ' s', on(m, 0.6 * m.xmin, true, true))]; }), marks((m, sv) => [sv.creep.liner_screen.x * 1e3]));
    page('5.5/throat', withS((m, sv) => { const g = sv.throat_growth, pc = v => (v > 0 ? '+' : '') + fmt(v * 100, 2) + ' %';
      return [Kt('Throat radius, held', (g.ring.dr > 0 ? '+' : '') + C.mmT(g.ring.dr * 1e3, 3), on(m, m.xt, false)), Kt('Throat area', pc(g.ring.area_ratio - 1), on(m, m.xt, true)), Kt('Chamber pressure', pc(g.ring.dpc_frac), on(m, 0.6 * m.xmin, false, true)), Kt('Thrust, same flow', pc(g.ring.dthrust_frac), on(m, m.xmax, false, true))]; }), marks(m => [m.xt]));
    page('5.5/trapped', withS((m, sv) => { const t = sv.trapped, h = t.heating_to_reach; if (!h) return [Kt('Trapped coolant', 'not checked', on(m, m.xt, true))];
      return [Kt('MEOP after heating', isNum(h.MEOP) ? C.dT(h.MEOP, 1) : 'not reached', on(m, 0.5 * m.xmin, true)), Kt('Proof after heating', isNum(h.proof) ? C.dT(h.proof, 1) : 'not reached', on(m, m.xt, true)), t.worst && Kt('Soak-back bound', C.dT(t.worst.T2 - t.worst.T0, 0), on(m, m.xt, false, true)), Kt('MEOP', C.barT(pAbs(m, sv, 'meop_bar'), 0, '(abs)'), on(m, 0.75 * m.xmin, false, true))]; }), (d, m) => { if (surv(m)) K.jacket(d, m); });

    /* the joints at the injector end */
    const end = (m, low) => on(m, m.xmin, true, low);
    page('5.5/joints', m => { const s = st(m); if (!s.flange && !s.injector_plate && !s.injector_dome) return [Kt('Joint sizes', 'not given', end(m))];
      const sv = surv(m); if (!sv) return [wait(m, 'Joint checks')]; const f = (sv.optional || {}).flange, j = sv.joints || {}, l = [], add = (n, v, low) => { if (isNum(v)) l.push(msTag(n, v, end(m, low))); };
      if (f) { add('Bolts at proof', f.MS_proof); add('Bolts at burst', f.MS_uts, true); add('Joint opening', f.separation_margin); }
      [['injector_plate', 'Face plate'], ['injector_dome', 'Dome']].forEach(([k, n]) => { if (j[k]) add(n, Math.min(...[j[k].MS, j[k].MS_burst].filter(isNum)), true); }); return l.length ? l : [Kt('Joint checks', 'not checked', end(m))]; }, (d, m) => K.ring(d, m, m.xmin, 5));
    page('5.9', m => { if (!joints(m).length) return [Kt('Bolted joints', 'none in this design', end(m))]; const q = joint(m); if (q.wait) return [pend(m, 'Joint check', 'st-joints', 'joints')];
      const { r } = q, one = (n, id, low) => { const a = row(r, id); return isNum(a.margin) ? msTag(n, a.margin, end(m, low)) : null; }, sq = row(r, 'squeeze');
      return [Kt('Bolts', q.n + ' × ' + q.bolt, end(m)), Kt('Seal diameter', C.mmT(2 * q.rs, 1), end(m, true)), isNum(sq.value) && Kt('Seal squeeze', fmt(sq.value * 100, 0) + ' %', end(m), { bad: sq.status === 'FAIL' }), Kt('Joint', r.status === 'PASS' ? 'passes' : r.status === 'FAIL' ? 'fails' : 'not fully checked', end(m, true), { bad: r.status === 'FAIL' })]; }, (d, m) => K.ring(d, m, m.xmin, 5));
    page('5.10', m => { const f = flaw(m); if (!f) return [pend(m, 'Flaw check', 'st-flaw', 'flaw')]; if (!f.rows.length) return [Kt('Flaw check', 'not checked', on(m, m.xt, false))]; const r = flawRow(f), x = r.x * 1e3, a0 = given(m, f);
      return [f.worst ? Kt('Survivable flaw depth', C.mmT(f.allowable * 1e3, 3), on(m, x, false)) : Kt('Survivable flaw depth', 'none known', on(m, x, false)), Kt('Hot face there, 2-D', C.T(r.T_wg), on(m, x, true)), a0 != null && isNum(f.fires) ? Kt('Your flaw lasts', fmt(f.fires, 0) + ' fires', on(m, x, false, true), { bad: f.fires < f.n_fires }) : Kt('Your flaw', 'not given', on(m, x, false, true)), Kt('Too hot to judge', fmt(f.not_covered || 0, 0) + ' of ' + f.stations + ' stations', on(m, 0.6 * m.xmin, true, true))]; },
      (d, m) => { const f = flaw(m); if (f && f.rows.length) K.cut(d, m, inX(m, flawRow(f).x * 1e3)); });
    page('5.11', m => { const p = dist(m); if (!p) { const t = m.task('st-pstrain', 'print_strain', {}); return [Kt('Print distortion', t && t.busy ? 'calculating' : t && t.err ? 'no result' : 'not run', on(m, m.xt, false))]; }
      const tol = p.tolerance != null ? p.tolerance * 1e3 : null, mv = v => (v > 0 ? '+' : '') + C.mmT(v, 3), w = distRows(p).reduce((a, b) => (Math.abs(b.cut) > Math.abs(a.cut) ? b : a));
      return [Kt('Largest movement', mv(w.cut), on(m, w.x, false), { bad: tol != null && Math.abs(w.cut) > tol }), Kt('Throat radius', mv(p.move_throat * 1e3), on(m, p.x_throat * 1e3, false, true)), Kt('Throat area', (p.area_change > 0 ? '+' : '') + fmt(p.area_change * 100, 2) + ' %', on(m, p.x_throat * 1e3, true)), tol != null && Kt('Tolerance', '±' + C.mmT(tol, 3), on(m, 0.6 * m.xmin, true, true))]; },
      (d, m) => { const p = dist(m); if (!p) return; const w = distRows(p).reduce((a, b) => (Math.abs(b.cut) > Math.abs(a.cut) ? b : a)); K.cut(d, m, w.x); K.cut(d, m, p.x_throat * 1e3); });
  }
})(CAE);
