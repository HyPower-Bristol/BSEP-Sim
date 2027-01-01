// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE Results tab: every held fire against its prediction. Task `fires` (bsep_sim/validation/fires.py, docs/verification/fires.md). Does not depend on the
   design on screen. All rows are drawn alike, whether the model meets them or not. */
(function (C) {
  const { q, qa, H, GL, A, cap, cv } = C, F = C.heldFires = { d: null, err: null, busy: false, g: null, pick: null }, COL = { yes: '--k1', no: '--k2', unknown: '--k3' }, SPAN = [0.1, 10];
  const on = () => A.tab === 'results' && A.emb && A.emb.page === 'r:fires', n3 = v => (v == null ? '-' : sig(v, 3)), lg = v => Math.log10(v);
  const seat = r => (r.ratio == null ? (r.predicted > r.measured ? SPAN[1] : SPAN[0]) : Math.min(SPAN[1], Math.max(SPAN[0], r.ratio)));
  const dot = (x, y, r, i, edge) => { const c = cv(COL[r.before]), a = 'data-fr="' + i + '" fill="' + (r.scored ? c : cv('--surf')) + '" stroke="' + (F.pick === i ? cv('--ink') : c) + '" stroke-width="' + (F.pick === i ? 2.6 : 1.3) + '" style="cursor:pointer"', t = '<title>' + H([r.engine, r.fire, r.detail].filter(Boolean).join(', ') + ': predicted ' + n3(r.predicted) + ', measured ' + n3(r.measured) + (r.why ? '. Not scored: ' + r.why : '')) + '</title>';
    return edge ? '<path d="M' + (x + 5 * edge) + ',' + y + 'l' + (-9 * edge) + ',-4.5v9z" ' + a + '>' + t + '</path>' : '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="3.6" ' + a + '>' + t + '</circle>'; };
  const svg = (w, h, s, lab) => '<svg style="display:block;width:100%;height:auto;max-width:' + w + 'px" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="' + H(lab) + '">' + s + '</svg>';
  const all = host => {
    const W = host.clientWidth, d = F.d, narrow = W < 560, L = narrow ? 8 : 230, rowH = narrow ? 48 : 34, T = 8, h = T + rowH * d.groups.length + 40, ink = cv('--ink2'), x = v => L + 10 + (lg(v) - lg(SPAN[0])) / (lg(SPAN[1]) - lg(SPAN[0])) * (W - L - 24); if (W < 160) return; let s = '';
    [0.1, 0.2, 0.5, 1, 2, 5, 10].forEach(t => { s += '<line x1="' + x(t) + '" x2="' + x(t) + '" y1="' + T + '" y2="' + (h - 38) + '" stroke="' + cv(t === 1 ? '--ink' : '--grid') + '"/><text x="' + x(t) + '" y="' + (h - 24) + '" text-anchor="middle" class="tick" fill="' + ink + '">' + t + '</text>'; });
    d.groups.forEach((g, j) => { const y0 = T + rowH * (j + 0.5) + (narrow ? 8 : 0); if (F.g === g.key) s += '<rect x="0" y="' + (T + rowH * j) + '" width="' + W + '" height="' + rowH + '" fill="' + cv('--s1') + '" opacity="0.08"/>'; s += '<text data-fg="' + g.key + '" x="' + (narrow ? 4 : L - 4) + '" y="' + (narrow ? T + rowH * j + 12 : y0 + 4) + '" text-anchor="' + (narrow ? 'start' : 'end') + '" class="lab" style="cursor:pointer" fill="' + cv('--ink') + '">' + H(g.label) + '</text>';
      let k = 0; d.rows.forEach((r, i) => { if (r.group !== g.key) return; const v = seat(r), y = y0 + (rowH - (narrow ? 26 : 12)) * ((k++ * 0.618) % 1 - 0.5); s += dot(x(v), y, r, i, v === SPAN[1] ? 1 : v === SPAN[0] ? -1 : 0); }); });
    host.innerHTML = svg(W, h, s + '<text x="' + ((W + L) / 2) + '" y="' + (h - 6) + '" text-anchor="middle" class="unit" fill="' + ink + '">Predicted over measured</text>', 'Predicted over measured for every held fire, by quantity');
  };
  const one = host => {
    const W = Math.min(host.clientWidth, 560), g = F.d.groups.find(k => k.key === F.g), mine = F.d.rows.map((r, i) => [r, i]).filter(p => p[0].group === F.g), h = Math.min(W, 400), m = { l: 60, r: 14, t: 20, b: 40 }, ink = cv('--ink2'); if (W < 160) return;
    const v = mine.flatMap(([r]) => [r.measured, r.predicted, r.lo, r.hi]).filter(isNum), t = niceTicks(Math.min(0, ...v), Math.max(...v), 5), a = t[0], b = Math.max(t[t.length - 1], ...v), sx = x => m.l + (x - a) / (b - a) * (W - m.l - m.r), sy = y => h - m.b - (y - a) / (b - a) * (h - m.t - m.b), dc = Math.max(0, -Math.floor(lg(t[1] - t[0]) + 1e-9)); let s = '';
    t.forEach(k => { s += '<line x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + sy(k) + '" y2="' + sy(k) + '" stroke="' + cv('--grid') + '"/><text x="' + (m.l - 7) + '" y="' + (sy(k) + 4) + '" text-anchor="end" class="tick" fill="' + ink + '">' + fmt(k, dc) + '</text><text x="' + sx(k) + '" y="' + (h - m.b + 16) + '" text-anchor="middle" class="tick" fill="' + ink + '">' + fmt(k, dc) + '</text>'; });
    s += '<line x1="' + sx(a) + '" y1="' + sy(a) + '" x2="' + sx(b) + '" y2="' + sy(b) + '" stroke="' + cv('--ink') + '"/>';
    mine.forEach(([r]) => { if (r.lo != null) s += '<line x1="' + sx(r.measured) + '" x2="' + sx(r.measured) + '" y1="' + sy(r.lo) + '" y2="' + sy(r.hi) + '" stroke="' + cv(COL[r.before]) + '" opacity="0.5"/>'; }); mine.forEach(([r, i]) => { s += dot(sx(r.measured), sy(r.predicted), r, i, 0); });
    const u = g.unit ? ', ' + g.unit.replace('m2', 'm²') : ''; host.innerHTML = svg(W, h, s + '<text x="' + ((W + m.l) / 2) + '" y="' + (h - 5) + '" text-anchor="middle" class="unit" fill="' + ink + '">Measured' + H(u) + '</text><text x="4" y="12" class="unit" fill="' + ink + '">Predicted' + H(u) + '</text>', g.label + ', predicted against measured');
  };
  const tb = (head, rows) => '<div class="tm-scroll" style="overflow-x:auto"><table class="dt"><thead><tr>' + head.map(x => '<th' + (x[1] ? ' class="n"' : '') + '>' + x[0] + '</th>').join('') + '</tr></thead><tbody>' + rows.map(r => '<tr' + (r.cls ? ' class="' + r.cls + '"' : '') + (r.at || '') + '>' + r.c.map((c, i) => '<td' + (head[i][1] ? ' class="n"' : '') + '>' + c + '</td>').join('') + '</tr>').join('') + '</tbody></table></div>';
  const word = b => ({ yes: 'Fixed before', no: 'After seeing data', unknown: 'Not recorded' })[b];
  const page = () => {
    const d = F.d, g = d.groups.find(k => k.key === F.g), key = '<div class="key2">' + Object.keys(COL).map(b => '<span><i style="background:var(' + COL[b] + ')"></i>' + H(d.before[b]) + '</span>').join('') + '<span><i style="border:1.5px solid var(--ink2);background:none"></i>Not scored</span></div>', box = (t, s, b, r) => '<div class="xyt">' + cap('fires', t, s, r) + '<div class="cbd">' + b + '</div></div>';
    const what = [...new Set(d.outcomes.map(o => o.what))], mine = d.rows.map((r, i) => [r, i]).filter(p => p[0].group === F.g);
    return box('Prediction against every held fire', d.rows.length + ' measured values, the misses included', '<div id="frAll"></div>' + key + '<div class="hint">An arrow at the edge is off the scale, or measured at zero or below. Click a name or a point.</div>', '<button class="bt sm" id="frCsv">Export CSV</button>')
      + box(H(g.label), H(g.source), '<div id="frOne"></div><div class="hint">' + H(g.inputs[0].toUpperCase() + g.inputs.slice(1)) + '.' + (g.verdict ? ' <b>' + H(g.verdict) + '.</b>' : '') + '</div><div class="scrolly">' + tb([['Engine'], ['Fire'], ['Where'], ['Predicted', 1], ['Measured', 1], ['Ratio', 1], ['Settings'], ['Scored']], mine.map(([r, i]) => ({ cls: F.pick === i ? 'sel' : '', at: ' data-frow="' + i + '"', c: [H(r.engine), H(r.fire), H(r.detail), n3(r.predicted), n3(r.measured), r.ratio == null ? '-' : n3(r.ratio), word(r.before), r.scored ? 'yes' : 'no, ' + H(r.why)] }))) + '</div>')
      + box('By quantity', 'predicted over measured of the scored values, or of all when none is scored', tb([['Quantity'], ['Values', 1], ['Scored', 1], ['Fixed before', 1], ['Middle', 1], ['10 to 90 %', 1], ['Within 20 %', 1], ['Its page says']], d.groups.map(k => ({ cls: k.key === F.g ? 'sel' : '', at: ' data-fgrow="' + k.key + '"', c: [H(k.label), k.n, k.scored, k.before.yes, n3(k.median), k.p10 == null ? '-' : n3(k.p10) + ' to ' + n3(k.p90), k.within == null ? '-' : fmt(100 * k.within, 0) + ' %', H(k.verdict)] }))))
      + box('Yes or no', '', tb([['Outcome'], ['Fires', 1], ['Agree', 1]], what.map(w => { const o = d.outcomes.filter(x => x.what === w); return { c: [H(w), o.length, o.filter(x => x.agrees).length] }; })))
      + box('Checks', 'one value of a group from the printed number and a formula', tb([['Check'], ['In the list', 1], ['By hand', 1], ['Ratio', 1], ['How']], d.checks.map(k => ({ c: [H(k.quantity), n3(k.sim) + ' ' + H(k.unit.replace('m2', 'm²')), n3(k.hand) + ' ' + H(k.unit.replace('m2', 'm²')), fmt(k.ratio, 4), '<span class="hint">' + H(k.method) + '</span>'] }))))
      + box('Not in the list', '', tb([['Comparison'], ['Why']], d.left_out.map(k => ({ c: [H(k.what), H(k.why)] }))));
  };
  const csv = () => { const c = v => (v == null ? '' : /[",\n]/.test(String(v)) ? '"' + String(v).replace(/"/g, '""') + '"' : v), lab = Object.fromEntries(F.d.groups.map(g => [g.key, g])); saveText([['group', 'engine', 'fire', 'detail', 'predicted', 'measured', 'unit', 'ratio', 'low', 'high', 'before_the_comparison', 'scored', 'why_not_scored', 'page'].join(',')].concat(F.d.rows.map(r => [lab[r.group].label, r.engine, r.fire, r.detail, r.predicted, r.measured, lab[r.group].unit, r.ratio, r.lo, r.hi, F.d.before[r.before], r.scored ? 'yes' : 'no', r.why, lab[r.group].doc].map(c).join(','))).join('\n') + '\n', 'held_fires.csv'); };
  const draw = () => { const h = q('#frAll'); if (!h) return; F.w = h.clientWidth; all(h); one(q('#frOne')); };
  const watch = new ResizeObserver(() => { const h = q('#frAll'); if (h && h.clientWidth !== F.w) draw(); });
  const render = () => {
    if (!on()) return; const nat = q('#nat'); if (!nat) return;
    if (!F.d && !F.err && !F.busy) { F.busy = true; engine.run('fires', {}).then(d => { F.d = d; F.g = d.groups[0].key; }, e => { if (!e.superseded) F.err = e.message; }).then(() => { F.busy = false; render(); }); }
    const top = window.scrollY; nat.innerHTML = '<div class="natpage" style="--mod:var(--a-neutral)">' + (F.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(F.err) + '</span></div>' : F.d ? page() : C.waitBox(GL.running + ' Reading the held fires')) + '</div>'; watch.disconnect(); if (F.d) { draw(); watch.observe(q('#frAll')); window.scrollTo(0, top); }
  };
  const choose = (g, i) => { F.g = g; F.pick = i == null ? null : i; render(); };
  document.addEventListener('click', e => {
    if (!on() || !F.d) return; const t = e.target.closest('[data-fr],[data-fg],[data-frow],[data-fgrow],#frCsv'); if (!t) return; if (t.id === 'frCsv') return csv();
    const s = t.dataset, i = s.fr != null ? +s.fr : s.frow != null ? +s.frow : null; choose(i == null ? s.fg || s.fgrow : F.d.rows[i].group, i);
  });
  C.natPages['r:fires'] = { title: 'Results: Held fires', mount: render };
  C.STATE.RESULTS.push({ id: 'R.6f', label: 'Held fires', emb: 'r:fires' });
})(CAE);
