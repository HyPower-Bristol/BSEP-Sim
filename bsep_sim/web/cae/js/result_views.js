// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: four pages of the Results tab. Wall map (hot face against x and the position between two ribs), heat balance, cooling circuit with a table by
   station, and a map of one result over two inputs with the limits of the design. The numbers come from server/result_view_tasks.py.
   Docs: docs/models/result-views.md. VIEWS holds the parts without a page (tests/test_result_views.py). */
const VIEWS = (() => {
  const val = v => (v == null || !isFinite(v) ? NaN : +v);
  /* line segments where z = level, on the grid xs, ys (z[j][i]). A cell with a missing corner has no line. A value on the level counts as inside (above) */
  const iso = (xs, ys, z, level) => {
    const out = [], L = level - 1e-9 * Math.max(1, Math.abs(level));
    for (let j = 0; j + 1 < ys.length; j++) for (let i = 0; i + 1 < xs.length; i++) {
      const c = [[i, j], [i + 1, j], [i + 1, j + 1], [i, j + 1]].map(([a, b]) => ({ x: xs[a], y: ys[b], v: val(z[b][a]) - L }));
      if (c.some(p => isNaN(p.v))) continue;
      const cut = []; c.forEach((p, k) => { const n = c[(k + 1) % 4]; if ((p.v >= 0) !== (n.v >= 0)) { const t = p.v / (p.v - n.v); cut.push([p.x + t * (n.x - p.x), p.y + t * (n.y - p.y)]); } });
      if (cut.length === 2) out.push(cut);
      else if (cut.length === 4) { const mid = c.reduce((s, p) => s + p.v, 0) >= 0, same = mid === (c[0].v >= 0); out.push(same ? [cut[0], cut[1]] : [cut[3], cut[0]], same ? [cut[2], cut[3]] : [cut[1], cut[2]]); }
    }
    return out;
  };
  /* bilinear value at x, y. NaN outside the grid or beside a missing point */
  const at = (xs, ys, z, x, y) => {
    const n = xs.length, m = ys.length; if (!(x >= xs[0] && x <= xs[n - 1] && y >= ys[0] && y <= ys[m - 1])) return NaN;
    let i = 0, j = 0; while (i < n - 2 && x > xs[i + 1]) i++; while (j < m - 2 && y > ys[j + 1]) j++;
    const u = (x - xs[i]) / (xs[i + 1] - xs[i]), v = (y - ys[j]) / (ys[j + 1] - ys[j]), a = (k, l) => val(z[l][k]);
    return (1 - v) * ((1 - u) * a(i, j) + u * a(i + 1, j)) + v * ((1 - u) * a(i, j + 1) + u * a(i + 1, j + 1));
  };
  /* heights of the bars of a flow diagram: [{ v, y0, y1 }] with a gap between them, all to one scale */
  const stack = (vals, top, scale, gap) => { let y = top; return vals.map(v => { const h = Math.max(0, v) * scale, r = { v, y0: y, y1: y + h }; y += h + (v > 0 ? gap : 0); return r; }); };
  const range = z => { let lo = Infinity, hi = -Infinity; z.forEach(r => r.forEach(v => { v = val(v); if (v < lo) lo = v; if (v > hi) hi = v; })); return [lo, hi]; };
  const around = (v, lo, hi) => { const r = x => +x.toPrecision(2); return [r(v * lo), r(v * hi)]; };
  return { iso, at, stack, range, around };
})();
if (typeof module !== 'undefined') module.exports = VIEWS;

if (typeof CAE !== 'undefined') (function (C) {
  const { q, qa, H, GL, A } = C, ST = C.STATE, K = C.resKit, V = VIEWS;
  const { task, taskBox, legendBar, dt, kv_, render } = K;
  const kT = v => KIND.T.to(v), tick = v => fmt(v, Math.abs(v) >= 100 ? 0 : Math.abs(v) >= 10 ? 1 : 2), many = n => n > 1;
  const nice = (lo, hi, n) => { const s = (hi - lo) / n, p = Math.pow(10, Math.floor(Math.log10(s))), st = [1, 2, 5, 10].map(k => k * p).find(k => k >= s), out = []; for (let v = Math.ceil(lo / st - 1e-9) * st; v <= hi + 1e-9 * st; v += st) out.push(Math.abs(v) < st * 1e-6 ? 0 : v); return out; };

  /* a colour field with its own scale on each axis. d: { xs, ys, z, lo, hi, yticks, yt (their labels), xlab, ylab, lines: [{ seg, c, w, dash }], over(g, X, Y), blank, probe(x, y) } */
  const field = (host, d) => {
    const W = host.clientWidth; if (W < 120) return; const Hh = d.h || 300, l = 64, r = 14, t = 8, b = 36, dpr = window.devicePixelRatio || 1;
    host.innerHTML = '<canvas role="img" aria-label="' + H(d.name) + '"></canvas><div class="hprobe" hidden></div>'; const cv = host.firstElementChild; cv.width = Math.round(W * dpr); cv.height = Math.round(Hh * dpr); cv.style.width = W + 'px'; cv.style.height = Hh + 'px';
    const g = cv.getContext('2d'), x0 = d.xs[0], x1 = d.xs[d.xs.length - 1], y0 = d.ys[0], y1 = d.ys[d.ys.length - 1], w = W - l - r, h = Hh - t - b;
    const X = x => l + (x - x0) / (x1 - x0) * w, Y = y => t + h - (y - y0) / (y1 - y0) * h, xi = p => x0 + (p - l) / w * (x1 - x0), yi = p => y0 + (t + h - p) / h * (y1 - y0);
    g.scale(dpr, dpr); g.fillStyle = '#fff'; g.fillRect(0, 0, W, Hh);
    const iw = Math.round(w * dpr), ih = Math.round(h * dpr), img = g.createImageData(iw, ih), a = img.data, lut = Array.from({ length: 256 }, (_, i) => K.lutAt(i / 255));
    for (let py = 0; py < ih; py++) for (let px = 0; px < iw; px++) { const z = V.at(d.xs, d.ys, d.z, Math.min(x1, xi(l + (px + .5) / dpr)), Math.min(y1, yi(t + (py + .5) / dpr))), k = (py * iw + px) * 4, c = isNaN(z) ? [226, 230, 234] : lut[Math.max(0, Math.min(255, Math.round((z - d.lo) / ((d.hi - d.lo) || 1) * 255)))]; a[k] = c[0]; a[k + 1] = c[1]; a[k + 2] = c[2]; a[k + 3] = 255; }
    g.setTransform(1, 0, 0, 1, 0, 0); g.putImageData(img, Math.round(l * dpr), Math.round(t * dpr)); g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.save(); g.beginPath(); g.rect(l, t, w, h); g.clip();
    if (d.over) d.over(g, X, Y, { l, t, w, h });
    (d.lines || []).forEach(s => { [['#fff', (s.w || 2) + 2.4, []], [s.c || '#1f2328', s.w || 2, s.dash || []]].forEach(([c, lw, ds]) => { g.strokeStyle = c; g.lineWidth = lw; g.setLineDash(ds); g.beginPath(); s.seg.forEach(([p, e]) => { g.moveTo(X(p[0]), Y(p[1])); g.lineTo(X(e[0]), Y(e[1])); }); g.stroke(); }); g.setLineDash([]); });
    g.restore(); g.strokeStyle = '#555'; g.lineWidth = 1; g.strokeRect(l + .5, t + .5, w - 1, h - 1); g.fillStyle = '#333'; g.font = '11px sans-serif'; g.textBaseline = 'middle';
    g.textAlign = 'center'; const xa = nice(x0, x1, W < 500 ? 4 : 8), ya = d.yticks || nice(y0, y1, 6), dc = a => Math.max(0, Math.min(4, -Math.floor(Math.log10(Math.abs(a[1] - a[0]) || 1) + 1e-9)));
    xa.forEach(v => { const px = X(v); g.beginPath(); g.moveTo(px, t + h); g.lineTo(px, t + h + 4); g.stroke(); g.fillText(fmt(v, dc(xa)), px, t + h + 12); }); g.fillText(d.xlab, l + w / 2, Hh - 7);
    g.textAlign = 'right'; ya.forEach(v => { const py = Y(v); g.beginPath(); g.moveTo(l - 4, py); g.lineTo(l, py); g.stroke(); g.fillText(d.yt ? d.yt(v) : fmt(v, dc(ya)), l - 6, Math.max(t + 5, Math.min(t + h - 5, py))); });
    g.save(); g.translate(8, t + h / 2); g.rotate(-Math.PI / 2); g.textAlign = 'center'; g.fillText(d.ylab, 0, 0); g.restore();
    const pr = host.lastElementChild; cv.onmousemove = e => { const bx = cv.getBoundingClientRect(), px = e.clientX - bx.left, py = e.clientY - bx.top, x = xi(px), y = yi(py), s = px >= l && px <= l + w && py >= t && py <= t + h ? d.probe(x, y) : null; pr.hidden = !s; if (s) { pr.textContent = s; pr.style.left = Math.max(0, Math.min(W - 240, px + 12)) + 'px'; pr.style.top = (py + 12) + 'px'; } if (s && d.station) C.setCursor(x, 'rv'); };
    cv.onmouseleave = () => { pr.hidden = true; };
  };
  const pick = (id, list, now) => '<select id="' + id + '">' + list.map(([v, n]) => '<option value="' + v + '"' + (v === now ? ' selected' : '') + '>' + H(n) + '</option>').join('') + '</select>';
  const S = C.resViews = { circuit: 0, fire: false, map: null };
  const circuitPick = n => many(n) ? '<label>Circuit ' + pick('rv-circ', Array.from({ length: n }, (_, i) => [String(i), String(i + 1)]), String(S.circuit)) + '</label>' : '';
  const wireCircuit = root => { const s = q('#rv-circ', root); if (s) s.onchange = () => { S.circuit = +s.value; render(); }; };
  const nCirc = () => ((engine.cfg || {}).cooling || []).length, circ = () => { if (S.circuit >= nCirc()) S.circuit = 0; return S.circuit; };
  const card = (id, wk, title, subt, body, right) => C.card(id, wk, title, subt, body, right);
  const csv = (root, id, head, rows, name) => { const b = q('#' + id, root); if (b) b.onclick = () => saveText(csvOf(head, rows), (engine.cfg.name || 'design') + '_' + name + '.csv'); };
  const lmm = (v, d) => kd('Lmm', v / 1e3, d);

  /* ================================================================== wall map ================================================================== */
  const pgWall = () => {
    if (!K.cool()) return { html: K.needCool() };
    const t = task('rv-wall', 'view_wall_map', { circuit: circ() }), d = t && t.d; if (!d) return { html: card('rv-wall-c', 'view-wall-map', 'Wall temperature map', '', circuitPick(nCirc()) + (taskBox(t, 'Solving the wall at 40 stations') || C.waitBox('')) ), wire: wireCircuit };
    const [lo, hi] = V.range(d.T), n = d.s.length, mid = (n - 1) / 2, x = d.x_mm, z = d.s.map((_, j) => x.map((_, i) => d.T[i][j])), u = ku('T'), L = d.limit, xs = x.map(v => KIND.Lmm.to(v / 1e3)), xl = 'x, ' + ku('Lmm') + ' from the throat';
    const edge = sg => [xs.slice(1).map((v, i) => [[xs[i], sg * d.width_mm[i] / d.pitch_mm[i] / 2], [v, sg * d.width_mm[i + 1] / d.pitch_mm[i + 1] / 2]])][0], lines = [{ seg: edge(1), c: '#1f2328', w: 1, dash: [5, 3] }, { seg: edge(-1), c: '#1f2328', w: 1, dash: [5, 3] }];
    const hot = L != null && hi > L; if (hot) lines.push({ seg: V.iso(xs, d.s, z, L), c: '#d62d2d', w: 2 });
    const top = '<div class="rvtwo"><div>' + kv_('Hottest point', fmt(kT(d.peak.T), 0), u) + kv_('At x', lmm(d.peak.x_mm, U.l === 'in' ? 2 : 1), ku('Lmm')) + kv_('Position', d.peak.over === 'rib' ? 'over a rib' : 'over a channel', '') + '</div><div>' + kv_('One-dimensional march', fmt(kT(Math.max(...d.T_march)), 0), u) + kv_('Largest difference across one pitch', fmt(d.spread_max, 0), ku('dT')) + (L != null ? kv_('Limit', fmt(kT(L), 0), u) : '') + '</div></div>';
    const body = top + '<div id="rv-w"></div>' + legendBar(lo, hi, v => fmt(kT(v), 0), 'Hot-wall temperature, ' + u) + '<div class="hint">Dashed lines: channel walls.' + (hot ? ' Red line: ' + fmt(kT(L), 0) + ' ' + u + ', the limit.' : L != null ? ' The whole wall is below the limit.' : '') + '</div>';
    return {
      html: '<div class="lcol">' + card('rv-wall-c', 'view-wall-map', 'Wall temperature map', '2-D conduction, one channel pitch', body, circuitPick(d.circuits) + '<button class="bt sm" id="rv-wcsv">CSV</button>') + card('rv-wall-l', 'view-wall-map', 'Along the engine', '', '<div id="rv-wl"></div>') + '</div>',
      draw: () => {
        field(q('#rv-w'), { name: 'Hot-wall temperature along the engine and across one channel pitch', xs, ys: d.s, z, lo, hi, h: 300, xlab: xl, ylab: 'Across one pitch', yticks: [-.5, 0, .5], yt: v => (v === 0 ? 'Channel' : 'Rib'), lines,
          over: (g, X, Y) => { g.strokeStyle = '#fff'; g.lineWidth = 4; g.beginPath(); g.arc(X(KIND.Lmm.to(d.peak.x_mm / 1e3)), Math.max(Y(0.5) + 6, Math.min(Y(-0.5) - 6, Y(-d.peak.s))), 5, 0, 7); g.stroke(); g.strokeStyle = '#1f2328'; g.lineWidth = 1.6; g.stroke(); },
          probe: (a, b) => { const v = V.at(xs, d.s, z, a, b); return isNaN(v) ? null : fmt(kT(v), 0) + ' ' + u + ' at x ' + fmt(a, U.l === 'in' ? 2 : 1) + ' ' + ku('Lmm'); } });
        const mk = (nm, c, f, dash) => ({ n: nm, c, x, y: x.map((_, i) => kT(f(i))), w: 1.9, dash });
        C.chart(q('#rv-wl'), { h: 190, series: [mk('Over the rib', '--k1', i => d.T[i][0]), mk('Over the channel', '--k2', i => d.T[i][mid]), mk('One-dimensional march', '--k3', i => d.T_march[i], '5 3')], xlo: x[0], xhi: x[x.length - 1], unit: u, dec: 0, xlab: 'x, mm from the throat', limit: L != null ? { y: kT(L), label: 'Limit' } : null, sync: true });
      },
      wire: root => { wireCircuit(root); csv(root, 'rv-wcsv', ['x_mm', 'position_mm', 'T_K'], x.flatMap((v, i) => d.s.map((s, j) => [v, s * d.pitch_mm[i], d.T[i][j]])), 'wall_map'); }
    };
  };

  /* ================================================================== heat balance ================================================================== */
  const flow = (host, d, fire) => {
    const f = fire ? d.fire : d, un = fire ? 'kJ' : 'kW', W = Math.max(270, host.clientWidth), narrow = W < 560, Hh = 320, bw = 16, lx = narrow ? 96 : 190, rx = W - (narrow ? 124 : 210), mx = (lx + rx) / 2;
    const src = (fire ? [['From the gas', f.from_gas, '--k2']] : [['Convection', f.convection, '--k2'], ['Radiation', f.radiation, '--k5']]).filter(a => a[1] > 0);
    const out = (fire || d.circuits.length < 2 ? [['Coolant', f.coolant_pickup, '--k1']] : d.circuits.map((c, i) => ['Coolant, circuit ' + (i + 1), c.coolant_pickup, '--k1'])).concat([['Kept by the wall', f.wall_storage, '--k3'], ['Not closed', Math.abs(f.residual), '--k4']]);
    const tot = Math.max(f.from_gas, out.reduce((s, a) => s + a[1], 0)), sc = (Hh - 110) / tot, a = V.stack(src.map(s => s[1]), 40, sc, 26), b = V.stack(out.map(s => s[1]), 28, sc, 26), m0 = 40, pc = v => fmt(v / f.from_gas * 100, v / f.from_gas < .01 ? 2 : 1) + ' %';
    let ya = m0, yb = m0, s = ''; const band = (xa, y0, y1, xb, z0, z1, c) => { const c1 = (xa + xb) / 2; return '<path d="M' + xa + ' ' + y0 + 'C' + c1 + ' ' + y0 + ' ' + c1 + ' ' + z0 + ' ' + xb + ' ' + z0 + 'L' + xb + ' ' + z1 + 'C' + c1 + ' ' + z1 + ' ' + c1 + ' ' + y1 + ' ' + xa + ' ' + y1 + 'Z" style="fill:var(' + c + ');fill-opacity:.32"/>'; };
    const tx = (x, y, anchor, t1, t2) => '<text x="' + x + '" y="' + y + '" text-anchor="' + anchor + '" class="rvt">' + t1 + '</text><text x="' + x + '" y="' + (y + 15) + '" text-anchor="' + anchor + '" class="rvt b">' + t2 + '</text>';
    a.forEach((r, i) => { const h = r.y1 - r.y0; s += band(lx, r.y0, r.y1, mx, ya, ya + h, src[i][2]) + '<rect x="' + (lx - bw) + '" y="' + r.y0 + '" width="' + bw + '" height="' + Math.max(1, h) + '" style="fill:var(' + src[i][2] + ')"/>' + tx(lx - bw - 6, (r.y0 + r.y1) / 2 - 3, 'end', src[i][0], fmt(r.v / 1e3, 1) + ' ' + un); ya += h; });
    let last = -99; b.forEach((r, i) => { const h = r.y1 - r.y0, ty = Math.max(last + 34, (r.y0 + r.y1) / 2 - 3); last = ty; if (r.v > 0) s += band(mx + bw, yb, yb + h, rx, r.y0, r.y1, out[i][2]) + '<rect x="' + rx + '" y="' + r.y0 + '" width="' + bw + '" height="' + Math.max(1, h) + '" style="fill:var(' + out[i][2] + ')"/>'; s += tx(rx + bw + 6, ty, 'start', out[i][0], fmt(r.v / 1e3, r.v / f.from_gas < .01 ? 2 : 1) + ' ' + un); yb += h; }); const Hs = Math.max(Hh, last + 28);
    s += '<rect x="' + mx + '" y="' + m0 + '" width="' + bw + '" height="' + Math.max(1, ya - m0) + '" style="fill:var(--ink2)"/><text x="' + (mx + bw / 2) + '" y="' + (m0 - 10) + '" text-anchor="middle" class="rvt b">Hot wall</text>';
    host.innerHTML = '<svg width="' + W + '" height="' + Hs + '" viewBox="0 0 ' + W + ' ' + Hs + '" role="img" aria-label="Heat balance: ' + out.map(o => o[0] + ' ' + pc(o[1])).join(', ') + '">' + s + '</svg>';
  };
  const pgHeatBal = () => {
    if (!K.cool()) return { html: K.needCool() };
    const t = task('rv-heat', 'view_heat_balance', S.fire ? { fire: true } : {}), d = t && t.d, can = d ? d.can_fire : !!(engine.cfg || {}).transient; if (!can) S.fire = false;
    const seg = can ? '<div class="seg" id="rv-fire"><button data-v="0" class="' + (S.fire ? '' : 'on') + '">Steady</button><button data-v="1" class="' + (S.fire ? 'on' : '') + '">Whole fire</button></div>' : '';
    const wire = root => qa('#rv-fire button', root).forEach(b => b.onclick = () => { S.fire = b.dataset.v === '1'; render(); });
    if (!d) return { html: card('rv-heat-c', 'view-heat-balance', 'Heat balance', '', seg + (taskBox(t, S.fire ? 'Start-up, firing and shutdown' : 'Adding up the heat') || C.waitBox(''))), wire };
    const fire = S.fire && d.fire, f = fire ? d.fire : d, un = fire ? 'kJ' : 'kW', row = (n, v, c) => ({ cells: [n, fmt(v / 1e3, 2), fmt(v / f.from_gas * 100, 2)], cls: c, raw: [n, v / 1e3, v / f.from_gas * 100] });
    const rows = (fire ? [] : [row('Convection from the gas', d.convection), row('Radiation from the gas', d.radiation)]).concat([row('From the gas', f.from_gas)], fire || !many(d.circuits.length) ? [row('Into the coolant', f.coolant_pickup)] : d.circuits.map((c, i) => row('Into the coolant, circuit ' + (i + 1), c.coolant_pickup)), [row('Kept by the wall', f.wall_storage), row('Not closed', f.residual)]);
    const note = [fire ? 'From ignition to ' + fmt(f.t_end, 1) + ' s, with shutdown. The wall holds the most at ' + fmt(f.t_wall_storage_max, 1) + ' s: ' + fmt(f.wall_storage_max / 1e3, 0) + ' kJ.' : 'In steady firing the wall keeps no heat.', !fire && !d.radiation_on ? 'Radiation is off in this design.' : '', d.uncooled_length > 5e-4 ? kv('Lmm', d.uncooled_length, 0) + ' of the engine has no jacket. Its heat is left out.' : ''].filter(Boolean).join(' ');
    return { html: card('rv-heat-c', 'view-heat-balance', 'Heat balance', fire ? 'whole fire' : 'steady firing', '<div id="rv-h"></div><div class="hint">' + note + '</div>' + dt([['Heat'], [un, 1], ['% of the gas side', 1]], rows), seg + '<button class="bt sm" id="rv-hcsv">CSV</button>'), draw: () => flow(q('#rv-h'), d, fire),
      wire: root => { wire(root); csv(root, 'rv-hcsv', ['heat', un, 'percent'], rows.map(r => r.raw), 'heat_balance'); } };
  };

  /* ================================================================== cooling circuit ================================================================== */
  const scheme = (host, d) => {
    const W = Math.max(270, host.clientWidth), narrow = W < 560, two = d.legs > 1, Hh = two ? 280 : 236, g = engine.s.t1.geometry, x = g.contour_x_mm, r = g.contour_r_mm, l = narrow ? 14 : 96, w = W - 2 * l, sc = Math.min(w / (x[x.length - 1] - x[0]), 104 / Math.max(...r)), x0 = W / 2 - (x[0] + x[x.length - 1]) / 2 * sc, X = v => x0 + v * sc, base = two ? 234 : 190, Y = v => base - v * sc, R = v => { let i = 0; while (i < x.length - 2 && x[i + 1] < v) i++; return r[i] + (r[i + 1] - r[i]) * Math.max(0, Math.min(1, (v - x[i]) / ((x[i + 1] - x[i]) || 1))); };
    const lo = Math.min(...d.rows.map(a => a.p_bar)), hi = Math.max(...d.rows.map(a => a.p_bar)), rgb = p => 'rgb(' + K.lutAt((p - lo) / ((hi - lo) || 1)).join(',') + ')', P_ = v => fmt(KIND.P.to(v * 1e5), 1) + ' ' + ku('P'), up = j => 7 + 11 * j, last = d.legs - 1;
    let s = '<path d="M' + x.map((v, i) => X(v) + ' ' + Y(r[i])).join('L') + '" style="fill:none;stroke:var(--ink);stroke-width:1.4"/><path d="M' + X(x[0]) + ' ' + base + 'H' + X(x[x.length - 1]) + '" style="stroke:var(--ink2);stroke-dasharray:10 3 2 3"/><path d="M' + X(x[0]) + ' ' + base + 'V' + Y(r[0]) + '" style="stroke:var(--ink);stroke-width:1.4"/>';
    /* every pass is a band of its own, one above the other, with the turn between them */
    for (let j = 0; j <= last; j++) { const leg = d.rows.filter(a => a.leg === j), at = (a, k) => X(a.x_mm) + ' ' + (Y(R(a.x_mm)) - up(k)); for (let i = 1; i < leg.length; i++) s += '<path d="M' + at(leg[i - 1], j) + 'L' + at(leg[i], j) + '" style="stroke:' + rgb(leg[i].p_bar) + ';stroke-width:8;stroke-linecap:round"/>'; if (j < last) { const e = leg[leg.length - 1]; s += '<path d="M' + at(e, j) + 'L' + at(e, j + 1) + '" style="stroke:' + rgb(e.p_bar) + ';stroke-width:8;stroke-linecap:round"/>'; } }
    const same = Math.abs(X(d.x_in_mm) - X(d.x_out_mm)) < 130, text = (tx, y, an, name, t) => '<text x="' + tx + '" y="' + y + '" text-anchor="' + an + '" class="rvt b">' + name + '</text><text x="' + tx + '" y="' + (y + 15) + '" text-anchor="' + an + '" class="rvt">' + t + '</text>';
    /* inlet and outlet at one end: the arrows stand apart and the two labels one above the other */
    const end = (v, name, t, into, j, shift, line) => { const px = X(v) + shift, py = Y(R(v)) - up(j) - 5, an = X(v) < W / 2 ? 'start' : 'end', y0 = Math.max(same ? 74 : 40, Y(Math.max(...r)) - up(last) - 39), in_ = an === 'start' ? 1 : -1; return '<path d="M' + px + ' ' + (into ? y0 : py) + 'V' + (into ? py : y0) + '" style="stroke:var(--ink);stroke-width:1.6" marker-end="url(#rv-ar)"/>' + text(Math.max(4, Math.min(W - 4, px + in_ * (same ? 26 - Math.abs(shift) : 9))), y0 - 16 - line * 34, an, name, t); };
    const T_ = v => fmt(kT(v), 0) + ' ' + ku('T'), side = X(d.x_in_mm) < W / 2 ? 1 : -1; s += end(d.x_in_mm, 'Inlet', P_(d.p_in_bar) + ', ' + T_(d.T_in), true, 0, same ? side * 14 : 0, same ? 1 : 0) + end(d.x_out_mm, 'Outlet', P_(d.p_out_bar) + ', ' + T_(d.T_out), false, last, 0, 0);
    let right = Infinity; d.parts.slice().sort((a, b) => b.x_to_mm - a.x_to_mm).forEach(p => { const m = Math.min(right - 50, X((p.x_from_mm + p.x_to_mm) / 2)); right = m; s += '<text x="' + m + '" y="' + (base + 18) + '" text-anchor="middle" class="rvt">' + H(p.name) + '</text><text x="' + m + '" y="' + (base + 34) + '" text-anchor="middle" class="rvt b">' + fmt(p.dp_share * 100, 0) + ' %</text>'; });
    host.innerHTML = '<svg width="' + W + '" height="' + Hh + '" viewBox="0 0 ' + W + ' ' + Hh + '" role="img" aria-label="Cooling circuit from inlet to outlet with the share of the pressure drop in each part"><defs><marker id="rv-ar" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L8 4L0 8Z" style="fill:var(--ink)"/></marker></defs>' + s + '</svg>';
  };
  const pgCircuit = () => {
    if (!K.cool()) return { html: K.needCool() };
    const t = task('rv-circuit', 'view_circuit', { circuit: circ() }), d = t && t.d; if (!d) return { html: card('rv-cir-c', 'view-circuit', 'Cooling circuit', '', circuitPick(nCirc()) + (taskBox(t, 'Cooling march') || C.waitBox(''))), wire: wireCircuit };
    const uP = ku('P'), uL = ku('Lmm'), kB = v => KIND.P.to(v * 1e5), dl = U.l === 'in' ? 4 : 2, one = d.rows.filter(r => r.leg === 0), n = Math.max(1, Math.round(d.rows.length / 24));
    const lo = Math.min(...d.rows.map(r => r.p_bar)), hi = Math.max(...d.rows.map(r => r.p_bar)), keep = []; let sum = 0; d.rows.forEach((r, i) => { sum += r.dp_share; if (i % n === 0 || i === d.rows.length - 1) { keep.push([r, sum]); sum = 0; } });
    const top = '<div class="rvtwo"><div>' + kv_('Coolant', H(d.coolant), '') + kv_('Flow', fmt(KIND.M.to(d.mdot), 3), ku('M')) + kv_('Channels', d.channels + (many(d.legs) ? ', ' + d.legs + ' passes' : ''), '') + '</div><div>' + kv_('Pressure drop', fmt(kB(d.dp_bar), 2), uP) + kv_('Temperature rise', fmt(d.T_out - d.T_in, 0), ku('dT')) + kv_('Heat taken up', fmt(d.Q / 1e3, 0), 'kW') + '</div></div>';
    const low = v => (d.Re_low && v < d.Re_low ? '<span class="st-warn" title="NOT CHECKED: below the range of the correlation">' + GL.warn + '</span> ' : '') + fmt(v, 0), under = d.rows.filter(r => d.Re_low && r.Re < d.Re_low).length;
    const parts = (under ? '<div class="banner">' + GL.warn + '<span>Coolant side NOT CHECKED at ' + under + ' of ' + d.rows.length + ' stations: the Reynolds number is below ' + fmt(d.Re_low, 0) + '.</span></div>' : '') + '<div class="scrolly">' + dt([['Part'], ['Pressure drop, ' + uP, 1], ['Share, %', 1], ['Highest speed, m/s', 1], ['Lowest Reynolds number', 1], ['Hot wall, ' + ku('T'), 1]], d.parts.map(p => ({ cells: [H(p.name), fmt(kB(p.dp_bar), 2), fmt(p.dp_share * 100, 1), fmt(p.velocity_max, 1), low(p.Re_min), fmt(kT(p.T_wg_max), 0)] }))) + '</div>';
    const table = '<div class="scrolly">' + dt([['x, ' + uL, 1]].concat(many(d.legs) ? [['Pass', 1]] : [], [['Width, ' + uL, 1], ['Height, ' + uL, 1], ['Rib, ' + uL, 1], ['Speed, m/s', 1], ['Reynolds number', 1], ['Pressure, ' + uP, 1], ['Share of the drop, %', 1], ['Coolant, ' + ku('T'), 1], ['Hot wall, ' + ku('T'), 1]]), keep.map(([r, sh]) => ({ cells: [lmm(r.x_mm, U.l === 'in' ? 2 : 1)].concat(many(d.legs) ? [r.leg + 1] : [], [lmm(r.width_mm, dl), lmm(r.height_mm, dl), lmm(r.rib_mm, dl), fmt(r.velocity, 1), low(r.Re), fmt(kB(r.p_bar), uP === 'bar' ? 2 : 1), fmt(sh * 100, 1), fmt(kT(r.T_b), 0), fmt(kT(r.T_wg), 0)]) }))) + '</div>';
    return {
      html: '<div class="lcol">' + card('rv-cir-c', 'view-circuit', 'Cooling circuit', many(d.legs) ? 'inlet to outlet, share of the pressure drop below' : 'the flow and the share of each part are on the engine above', top + (many(d.legs) ? '<div id="rv-s"></div>' + legendBar(lo, hi, v => fmt(kB(v), 1), 'Coolant pressure, ' + uP) : '') + parts, circuitPick(d.circuits)) + card('rv-cir-l', 'view-circuit', 'Along the circuit', '', '<div id="rv-c0"></div><div id="rv-c1"></div>')
        + card('rv-cir-t', 'view-circuit', 'Channels by station', 'in the direction of flow' + (n > 1 ? ', every ' + n + ' stations' : ''), table, '<button class="bt sm" id="rv-ccsv">CSV, all stations</button>') + '</div>',
      draw: () => {
        if (q('#rv-s')) scheme(q('#rv-s'), d); const o = one.slice().sort((a, b) => a.x_mm - b.x_mm), x = o.map(r => r.x_mm), ch = (h, nm, c, f, unit, dec, xl) => C.chart(q(h), { h: 130, series: [{ n: nm, c, x, y: o.map(f), w: 1.9 }], xlo: x[0], xhi: x[x.length - 1], unit, dec, zero: true, sync: true, xlab: xl });
        ch('#rv-c0', 'Coolant speed', '--k3', r => r.velocity, 'm/s', 0, null); ch('#rv-c1', 'Reynolds number', '--k2', r => r.Re, '', 0, 'x, mm from the throat');
      },
      wire: root => { wireCircuit(root); const k = Object.keys(d.rows[0]); csv(root, 'rv-ccsv', k, d.rows.map(r => k.map(c => r[c])), 'circuit_' + (d.circuit + 1)); }
    };
  };

  /* ================================================================== map over two inputs ================================================================== */
  const VK = { pc: ['P', 1e5], height: ['Lmm', 1e-3], width: ['Lmm', 1e-3], wall: ['Lmm', 1e-3], l_star: ['Lm', 1] }, OK_ = { T_wg: ['T', 1], T_out: ['T', 1], dp: ['P', 1e5], thrust: ['F', 1] };
  const show = (m, n, v) => (m[n] ? KIND[m[n][0]].to(v * m[n][1]) : v), back = (m, n, v) => (m[n] ? KIND[m[n][0]].from(v) / m[n][1] : v), unit = (m, n, o) => (m[n] ? ku(m[n][0]) : o.unit === 'deg' ? '°' : o.unit), named = (m, n, o) => { const u = unit(m, n, o); return o.label + (u ? ', ' + u : ''); };
  const LC = ['#1f2328', '#b42318', '#1e6fb0', '#8a3ffc', '#0f7b6c', '#9a6700'], LD = [[], [8, 4], [3, 3], [10, 3, 2, 3], [], [8, 4]];
  const pgMap = () => {
    const o = task('rv-mopt', 'view_map2', {}), op = o && o.d; if (!op) return { html: card('rv-map-c', 'view-map2', 'Map over two inputs', '', taskBox(o, '') || C.waitBox('')) };
    const M = S.map = S.map || { x: 'of', y: 'pc', out: 'isp', n: 7, r: {} }, names = Object.keys(op.variables), outs = Object.keys(op.outputs);
    if (!op.variables[M.x]) M.x = names[0]; if (!op.variables[M.y] || M.y === M.x) M.y = names.find(n => n !== M.x); if (!op.outputs[M.out]) M.out = outs[0];
    const rg = n => M.r[n] || V.around(op.variables[n].value, .75, 1.25), P_ = { x: { name: M.x, from: rg(M.x)[0], to: rg(M.x)[1], n: M.n }, y: { name: M.y, from: rg(M.y)[0], to: rg(M.y)[1], n: M.n }, output: M.out };
    const t = task('rv-map', 'view_map2', P_, false), d = t && !t.old && t.d, nm = n => named(VK, n, op.variables[n]), num_ = (k, i) => '<input type="number" step="any" class="rvn" data-rvr="' + k + ':' + i + '" value="' + +show(VK, M[k], rg(M[k])[i]).toPrecision(3) + '" aria-label="' + H(nm(M[k])) + (i ? ', to' : ', from') + '">';
    const line = (k, lab) => '<label>' + lab + ' ' + pick('rv-' + k, names.map(n => [n, nm(n)]), M[k]) + '</label><label>from ' + num_(k, 0) + '</label><label>to ' + num_(k, 1) + '</label>';
    const form = '<div class="htools">' + line('x', 'Across') + '</div><div class="htools">' + line('y', 'Up') + '</div><div class="htools"><label>Show ' + pick('rv-out', outs.map(n => [n, named(OK_, n, op.outputs[n])]), M.out) + '</label><label>Points ' + pick('rv-n', [5, 7, 9, 13].map(n => [String(n), n + ' x ' + n]), String(M.n)) + '</label><button class="bt def sm" id="rv-go"' + (t && t.busy ? ' disabled' : '') + '>Run map</button></div><div class="ferr" id="rv-err" hidden></div>';
    let body = '', draw = null; const open_ = (d && d.open) || [];
    if (d) {
      const xs = d.x.values.map(v => show(VK, M.x, v)), ys = d.y.values.map(v => show(VK, M.y, v)), z = d.z.map(r => r.map(v => (v == null ? null : show(OK_, M.out, v)))), [lo, hi] = V.range(z), any = isFinite(lo), un = unit(OK_, M.out, d.output);
      const lines = d.limits.map((L, i) => ({ name: C.shownLimit(L).label, seg: V.iso(xs, ys, L.margin, 0), c: LC[i % LC.length], dash: LD[i % LD.length] })).filter(L => L.seg.length), all = d.feasible.flat(), inside = d.feasible.flatMap((r, j) => r.map((v, i) => v === true && !((open_[j] || [])[i] || []).length)), good = inside.filter(Boolean).length, part = all.filter(v => v === true).length - good, says = {}; open_.flat().forEach(w => w.forEach(x => { says[x] = (says[x] || 0) + 1; })); const bad = all.filter(v => v === false).length, why = {}; d.failed.forEach(f => { why[f.why] = (why[f.why] || 0) + 1; });
      const out = d.limits.filter(L => L.margin.flat().filter(v => v != null).length && L.margin.flat().every(v => v == null || v < -1e-9)), X0 = show(VK, M.x, d.x.value), Y0 = show(VK, M.y, d.y.value), dec = v => fmt(v, Math.abs(hi) >= 100 ? 0 : 2);
      let best = null; if (/^(isp|thrust)$/.test(M.out)) d.z.forEach((r, j) => r.forEach((v, i) => { if (v != null && d.feasible[j][i] && !((open_[j] || [])[i] || []).length && (!best || v > best.v)) best = { v, i, j }; }));
      const top = '<div class="rvtwo"><div>' + kv_('Inside, everything checked', good + ' of ' + all.length, '') + (part ? kv_('Inside, not fully checked', part + ' of ' + all.length, '') : '') + (best ? kv_('Best point, everything checked', fmt(show(OK_, M.out, best.v), 1), un) : '') + '</div><div>' + (best ? kv_(H(d.x.label), tick(xs[best.i]), unit(VK, M.x, d.x)) + kv_(H(d.y.label), tick(ys[best.j]), unit(VK, M.y, d.y)) : '') + '</div></div>';
      body = any ? top + '<div id="rv-m"></div>' + legendBar(lo, hi, dec, named(OK_, M.out, d.output)) + '<div class="key2">' + lines.map(L => '<span><svg width="26" height="8" aria-hidden="true"><path d="M0 4H26" style="stroke:' + L.c + ';stroke-width:2;stroke-dasharray:' + (L.dash.join(' ') || 'none') + '"/></svg>' + H(L.name) + '</span>').join('') + (bad ? '<span><i class="rvhatch"></i>Outside a limit</span>' : '') + (part ? '<span><i class="rvdot"></i>Not fully checked</span>' : '') + '<span>+ This design</span></div>'
        + '<div class="hint">' + (op.outputs.T_wg ? 'The hot wall is the one-dimensional value of the march and can read low. ' : '') + 'Every other input stays as it is.' + (out.length ? ' Outside on the whole map: ' + out.map(L => H(L.label)).join(', ') + '.' : '') + '</div>' : '<div class="banner bad">' + GL.fail + '<span>No point of the map has a solution.</span></div>';
      body += Object.keys(says).map(w => '<div class="banner">' + GL.warn + '<span>NOT CHECKED at ' + says[w] + (says[w] > 1 ? ' points: ' : ' point: ') + H(w) + '.</span></div>').join('');
      body += Object.keys(why).slice(0, 4).map(w => '<div class="hint">No solution at ' + why[w] + (why[w] > 1 ? ' points: ' : ' point: ') + H(CAE_FIX.plain(w)) + '</div>').join('');
      if (any) draw = () => field(q('#rv-m'), { name: d.output.label + ' over ' + d.x.label + ' and ' + d.y.label, xs, ys, z, lo, hi, h: 380, xlab: nm(M.x), ylab: nm(M.y), lines,
        over: (g, X, Y, b) => {
          const st = 3; g.fillStyle = 'rgba(255,255,255,.55)'; for (let py = b.t; py < b.t + b.h; py += st) for (let px = b.l; px < b.l + b.w; px += st) { const x = xs[0] + (px + st / 2 - b.l) / b.w * (xs[xs.length - 1] - xs[0]), y = ys[0] + (b.t + b.h - py - st / 2) / b.h * (ys[ys.length - 1] - ys[0]); if (((px + py) / st) % 6 < 3 && d.limits.some(L => V.at(xs, ys, L.margin, x, y) < -1e-9)) g.fillRect(px, py, st, st); }
          open_.forEach((r, j) => r.forEach((w, i) => { if (!w.length || d.feasible[j][i] !== true) return; [['#fff', 4.2], ['#1f2328', 2.6]].forEach(([c, k]) => { g.fillStyle = c; g.beginPath(); g.arc(Math.max(b.l + 5, Math.min(b.l + b.w - 5, X(xs[i]))), Math.max(b.t + 5, Math.min(b.t + b.h - 5, Y(ys[j]))), k, 0, 7); g.fill(); }); }));
          if (X0 >= xs[0] && X0 <= xs[xs.length - 1] && Y0 >= ys[0] && Y0 <= ys[ys.length - 1]) { const p = X(X0), r = Y(Y0); [['#fff', 5], ['#1f2328', 2]].forEach(([c, w]) => { g.strokeStyle = c; g.lineWidth = w; g.beginPath(); g.moveTo(p - 8, r); g.lineTo(p + 8, r); g.moveTo(p, r - 8); g.lineTo(p, r + 8); g.stroke(); }); }
        },
        probe: (x, y) => { const v = V.at(xs, ys, z, x, y), m = d.limits.map(L => [C.shownLimit(L).label, V.at(xs, ys, L.margin, x, y)]).filter(a => a[1] < -1e-9); return isNaN(v) ? 'No solution' : dec(v) + ' ' + un + ' at ' + tick(x) + ' and ' + tick(y) + (m.length ? '. Outside: ' + m.map(a => a[0]).join(', ') : ''); } });
    } else if (!(t && t.busy)) body = '<div class="empty">' + (nCirc() ? 'Press Run map. Every point is a full cooling march, about a second each.' : 'Press Run map.') + '</div>';
    return { html: card('rv-map-c', 'view-map2', 'Map over two inputs', d ? H(d.output.label) + ' over ' + H(d.x.label) + ' and ' + H(d.y.label) : '', form + taskBox(t && !t.old ? t : null, 'Solving the points') + body, d ? '<button class="bt sm" id="rv-mcsv">CSV</button>' : ''), draw,
      wire: root => {
        const on = (id, f) => { const e = q('#' + id, root); if (e) e.onchange = () => { f(e.value); render(); }; }, other = (k, v) => { const w = k === 'x' ? 'y' : 'x'; if (M[w] === v) M[w] = M[k]; M[k] = v; };
        on('rv-x', v => other('x', v)); on('rv-y', v => other('y', v)); on('rv-out', v => { M.out = v; }); on('rv-n', v => { M.n = +v; });
        const err = q('#rv-err', root), check = () => { let bad = ''; ['x', 'y'].forEach(k => { const [a, b] = rg(M[k]); if (!(a > 0 && b > a)) bad = bad || nm(M[k]) + ': the first value must be above 0 and below the second.'; }); if (err) { err.hidden = !bad; err.textContent = bad; } const go = q('#rv-go', root); if (go) go.disabled = !!bad || !!(t && t.busy); return !bad; };
        qa('[data-rvr]', root).forEach(e => e.onchange = () => { const [k, i] = e.dataset.rvr.split(':'), r = rg(M[k]).slice(); r[+i] = back(VK, M[k], e.value === '' ? NaN : +e.value); M.r[M[k]] = r; e.setAttribute('aria-invalid', String(!check())); if (check()) { e.blur(); render(); } }); check();
        const go = q('#rv-go', root); if (go) go.onclick = () => { if (!check()) return; delete A.tk['rv-map']; task('rv-map', 'view_map2', P_, true); render(); };
        if (d) csv(root, 'rv-mcsv', [M.x, M.y, M.out, 'inside_limits', 'not_checked'].concat(d.limits.map(L => 'margin_' + L.name)), d.y.values.flatMap((y, j) => d.x.values.map((x, i) => [x, y, d.z[j][i], d.feasible[j][i], ((open_[j] || [])[i] || []).join(', ')].concat(d.limits.map(L => L.margin[j][i])))), 'map');
      } };
  };

  /* ================================================================== registration ================================================================== */
  const PAGES = [['R.3', 'Wall map', 'r:wallmap', pgWall], ['R.3b', 'Heat balance', 'r:heatbal', pgHeatBal], ['R.3c', 'Cooling circuit', 'r:circuit', pgCircuit], ['R.3d', 'Map over two inputs', 'r:map2', pgMap]];
  PAGES.forEach(p => C.resPage(p[2], 'Results: ' + p[1], p[3], p[2] === 'r:map2' ? undefined : 'cooling'));
  const at = ST.RESULTS.findIndex(r => r.id === 'R.4'); ST.RESULTS.splice(at < 0 ? ST.RESULTS.length : at, 0, ...PAGES.map(p => ({ id: p[0], label: p[1], emb: p[2] })));
})(CAE);
