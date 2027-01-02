// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: cards of the Material branches. Library: one page for each held material with its property curves, their source and the span the data cover
   (GET /api/materials/{liner}/curves). Compare: the curves of any materials on one plot, this design in every material ('st_materials') and the best channels
   for each material (the Studies optimiser, one run per material). A property that is not held is shown as such. */
(function (C) {
  const { q, qa, H, A, wk, GL, SY } = C, card = C.card, ST = CAE_STATE, V = C.cvisis;
  const shown = id => { const e = q('#' + id); return !!(e && e.offsetParent); }, put = (e, h) => { if (e && e._h !== h) { e._h = h; C.keepFocus(e, () => { e.innerHTML = h; }); return true; } return false; };
  const wait = t => (t && t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : C.waitBox('Calculating')), nm = n => C.matName(n), mats = () => A.materials || [];
  const COL = ['--s1', '--s2', '--s3', '--s7', '--s5', '--s4'], M = C.BM_ = { prop: 'k', on: null, sort: 'T_wg_max_K' };
  /* property: name, unit text, factor to it, decimals */
  const PROPS = [['k', 'Conductivity', 'W/(m K)', 1, 0], ['yield', 'Yield strength', 'MPa', 1, 0], ['uts', 'Tensile strength', 'MPa', 1, 0], ['E', 'Modulus', 'GPa', 1, 0], ['thermal_strain', 'Thermal strain', '', 1, 4], ['cp', 'Specific heat', 'J/(kg K)', 1, 0], ['rho', 'Density', 'kg/m³', 1, 0], ['nu', 'Poisson ratio', '', 1, 3], ['emissivity', 'Emissivity', '', 1, 2], ['elongation', 'Elongation', '%', 1, 0]];
  const pName = k => (PROPS.find(p => p[0] === k) || [k, k.replace(/_/g, ' ')])[1], uTxt = c => (c.unit && c.unit !== '-' && c.unit !== '1' && c.unit !== 'strain' ? c.unit.replace('percent', '%') : '');
  const curves = name => { const c = (A.mcurves = A.mcurves || {})[name]; if (c !== undefined) return c; A.mcurves[name] = null; fetch('/api/materials/' + encodeURIComponent(name) + '/curves?n=60').then(r => (r.ok ? r.json() : Promise.reject(new Error('none')))).then(d => { A.mcurves[name] = d; }, () => { A.mcurves[name] = false; }).then(draw); return null; };
  const one = c => c.span[1] - c.span[0] < 1e-6, spanT = c => (one(c) ? 'at ' + kd('T', c.span[0], 0) : kd('T', c.span[0], 0) + ' to ' + kd('T', c.span[1], 0)) + ' ' + ku('T'), TX = v => KIND.T.to(v);
  const peak = () => { const t = engine.s.t2; return t && t.summary ? t.summary.T_wg_max : null; };

  /* ---- the lines of the library ---- */
  ST.DYN['3.1'] = () => mats().map(m => ({ id: '3.1/' + m.name, label: nm(m.name) }));
  const nameNow = () => (/^3\.1\//.test(C.here()) ? C.here().slice(4) : engine.cfg.liner), rec = n => mats().find(m => m.name === n);
  const assign = n => { if (A.vars && A.vars['limit:T_wg_max']) { delete A.vars['limit:T_wg_max']; C.log('The hot-wall limit chip was set for ' + nm(engine.cfg.liner) + ' and was dropped.', 'w'); } engine.edit('liner', n); C.log('Liner assigned: ' + nm(n)); C.noteChange(); };

  const drawOne = () => {
    if (!shown('sec-matone')) return; const n = nameNow(), m = rec(n), d = n && curves(n), h = q('#moBody'); if (!m) { put(h, '<div class="empty">This material is not held.</div>'); return; } q('#sec-matone .cap .wk').textContent = nm(n);
    if (d === false) { put(h, '<div class="empty">No property curves are held for this material.</div>'); return; } if (!d) { put(h, C.waitBox('Loading')); return; }
    const cs = d.curves, L = d.limits, cur = n === engine.cfg.liner, pk = cur ? peak() : null, T = v => (v == null ? 'no source' : kd('T', v, 0) + ' ' + ku('T'));
    const plots = Object.keys(cs).filter(k => !one(cs[k]) && !['yield', 'uts', 'k'].includes(k)).sort((a, b) => PROPS.findIndex(p => p[0] === a) - PROPS.findIndex(p => p[0] === b));
    const key = n + JSON.stringify(U) + pk; if (h._k === key && q('.mp', h)) return; h._k = key; h._h = null;
    h.innerHTML = '<div class="hint">' + H(d.description || '') + '</div><div class="kstrip">' + [['Hot-wall limit', T(L.T_wg_limit.value)], ['Caution', T(L.T_wg_caution.value)], ['Melting', T(L.melt.value)], ['Oxygen', m.aluminium ? 'ignition hazard' : 'rated']].map(c => '<div class="kc"><span>' + c[0] + '</span><b>' + H(c[1]) + '</b></div>').join('') + '</div>'
      + '<div class="hint">On the plots the red dashed line is the hot-wall limit' + (pk ? ' and the dark line is the hottest wall of this design, ' + kd('T', pk, 0) + ' ' + ku('T') + ' from the 1-D run' : '') + '.</div><div class="mpgrid">' + plots.map((k, i) => '<div class="mp"><div class="sub2">' + H(pName(k)) + (uTxt(cs[k]) ? ', ' + H(C.uu(uTxt(cs[k]))) : '') + '</div><div id="mo' + i + '"></div></div>').join('') + '</div>'
      + '<div class="tm-scroll"><table class="dt"><thead><tr><th>Property</th><th>Covers</th><th class="n">Points</th><th>State of the metal</th><th>Source</th></tr></thead><tbody>' + Object.keys(cs).map(k => '<tr><td>' + H(pName(k)) + '</td><td>' + spanT(cs[k]) + '</td><td class="n">' + cs[k].n_table + '</td><td>' + H((cs[k].condition || '') + (cs[k].borrowed ? ', taken from ' + cs[k].borrowed : '')) + '</td><td class="src">' + H(cs[k].source || '') + '</td></tr>').join('')
      + d.missing.map(k => '<tr><td>' + H(pName(k)) + '</td><td colspan="4"><b>not held</b></td></tr>').join('') + '</tbody></table></div>' + (L.T_wg_limit.basis ? '<div class="hint">Hot-wall limit: ' + H(C.unitText(L.T_wg_limit.basis)) + '</div>' : '');
    const lim = L.T_wg_limit.value, lo = Math.min(...plots.map(k => cs[k].span[0])), hi = Math.max(...plots.map(k => cs[k].span[1]), lim || 0, pk || 0);
    plots.forEach((k, i) => { const c = cs[k], y0 = k === 'thermal_strain' ? Math.min(...c.v) : 0, y1 = Math.max(...c.v) * 1.06, ln = (t, v, col, dash) => (v == null ? [] : [{ n: t, c: col, x: [TX(v), TX(v)], y: [y0, y1], dash, w: 1.3, label: false }]); C.chart(q('#mo' + i), { h: 120, series: [{ n: pName(k), c: '--s1', x: c.T.map(TX), y: c.v, w: 2, label: false }].concat(ln('Hot-wall limit', lim, '--crit', '5 4'), ln('Hot wall of this design', pk, '--ink')), xlo: TX(lo), xhi: TX(hi) * 1.01, ylo: y0, yhi: y1, dec: k === 'thermal_strain' ? 3 : k === 'nu' || k === 'emissivity' ? 2 : 0, right: 10, xlab: ku('T'), tipTitle: x => fmt(x, 0) + ' ' + ku('T') }); });
  };

  /* ---- curves of any materials on one plot ---- */
  const chosen = () => { if (!M.on) { const c = engine.cfg.liner; M.on = [c].concat(['GRCop42_LPBF_HIP', 'CuCrZr_wrought_SAA', 'Haynes282_wrought_twostepaged', 'OFHC_wrought'].filter(n => n !== c && rec(n)).slice(0, 3)); } return M.on.filter(rec); };
  const propsHeld = () => { const s = new Set(); mats().forEach(m => { const c = curves(m.name); if (c) Object.keys(c.curves).forEach(k => s.add(k)); }); return PROPS.filter(p => s.has(p[0])); };
  const drawProps = () => {
    if (!shown('sec-matprops')) return; const on = chosen(), ps = propsHeld();
    put(q('#mpTools'), '<div class="seg" id="mpSeg">' + (ps.length ? ps : PROPS.slice(0, 6)).map(p => '<button data-v="' + p[0] + '" class="' + (p[0] === M.prop ? 'on' : '') + '">' + p[1] + '</button>').join('') + '</div>');
    put(q('#mpPick'), mats().map(m => { const i = on.indexOf(m.name); return '<label class="ck mpk"><input type="checkbox" data-mpk="' + H(m.name) + '"' + (i >= 0 ? ' checked' : '') + '><i style="background:' + (i >= 0 ? C.cv(COL[i % 6]) : 'transparent') + (i > 5 ? ';opacity:.5' : '') + '"></i>' + H(nm(m.name)) + (m.name === engine.cfg.liner ? ', in use' : '') + '</label>'; }).join(''));
    const ds = on.map(n => [n, curves(n)]); if (ds.some(x => x[1] === null)) { q('#mpCh').innerHTML = C.waitBox('Loading'); return; } const has = ds.map(([n, d], i) => [n, d && d.curves[M.prop], i]), line = has.filter(x => x[1]), pk = peak();
    if (!line.length) q('#mpCh').innerHTML = '<div class="empty">None of the chosen materials holds this property.</div>'; else {
      const xs = line.flatMap(x => x[1].span), y1 = Math.max(...line.flatMap(x => x[1].v)) * 1.06, y0 = M.prop === 'thermal_strain' ? Math.min(...line.flatMap(x => x[1].v)) : 0, lo = Math.min(...xs), hi = Math.max(...xs, pk || 0);
      const ser = line.map(([n, c, i]) => ({ n: nm(n), c: COL[i % 6], dash: i > 5 ? '6 4' : null, x: one(c) ? [TX(c.span[0]) - 6, TX(c.span[0]) + 6] : c.T.map(TX), y: one(c) ? [c.v[0], c.v[0]] : c.v, w: n === engine.cfg.liner ? 2.8 : 1.8, label: false })); if (pk) ser.push({ n: 'Hot wall of this design', c: '--ink', x: [TX(pk), TX(pk)], y: [y0, y1], w: 1.3, dash: '5 4', label: false });
      C.chart(q('#mpCh'), { h: 270, series: ser, xlo: TX(lo), xhi: TX(hi) * 1.01, ylo: y0, yhi: y1, unit: uTxt(line[0][1]), dec: M.prop === 'thermal_strain' ? 4 : M.prop === 'nu' || M.prop === 'emissivity' ? 2 : 0, right: 12, xlab: 'Temperature, ' + ku('T'), tipTitle: x => fmt(x, 0) + ' ' + ku('T') });
    }
    if (pk && line.length) q('#mpCh').insertAdjacentHTML('beforeend', '<div class="hint">Dashed line: the hottest wall of this design, ' + kd('T', pk, 0) + ' ' + ku('T') + ' from the 1-D run.</div>');
    const at = (c, T) => (!c || T == null || T < c.span[0] - 1e-6 || T > c.span[1] + 1e-6 ? null : one(c) ? c.v[0] : C.interp(c.T, c.v, T)), dp = M.prop === 'thermal_strain' ? 5 : M.prop === 'nu' || M.prop === 'emissivity' ? 3 : 0;
    put(q('#mpTbl'), '<div class="tm-scroll"><table class="dt"><thead><tr><th>Material</th><th class="n">At ' + kd('T', 300, 0) + ' ' + ku('T') + '</th><th class="n">' + (pk ? 'At the hot wall, ' + kd('T', pk, 0) + ' ' + ku('T') : 'At the hot wall') + '</th><th>Covers</th><th>Source</th></tr></thead><tbody>' + has.map(([n, c]) => '<tr class="' + (n === engine.cfg.liner ? 'sel' : '') + '"><td><a class="wk" role="link" tabindex="0" data-brgo="3.1/' + H(n) + '">' + H(nm(n)) + '</a></td>' + (c ? [300, pk].map(T => { const v = at(c, T); return '<td class="n">' + (v == null ? 'outside the data' : fmt(v, dp)) + '</td>'; }).join('') + '<td>' + spanT(c) + '</td><td class="src">' + H(c.source || '') + '</td>' : '<td colspan="4"><b>not held</b></td>') + '</tr>').join('') + '</tbody></table></div>');
    M.csv = line;
  };

  /* ---- this design in every held material ---- */
  const cmpTask = run => C.task('mat-cmp', 'st_materials', { liners: mats().filter(m => m.thermal_complete).map(m => m.name) }, { run, label: 'Materials in this design', stage: 'material' });
  const COLS = [['T_wg_max_K', 'Hot wall, 1-D', 'T', 1], ['wall_T_K', 'Judged wall', 'T', 1], ['wall_margin_K', 'Judged wall under its limit', 'dT', -1], ['melt_margin_K', 'Under melting', 'dT', -1], ['sf_yield', 'Yield factor', '', -1], ['max_shakedown_ratio', 'Shakedown ratio', '', 1], ['life', 'Life, fires', '', -1], ['jacket_dp_bar', 'Jacket drop', 'bar', 1], ['pressure_margin_bar', 'Spare fuel pressure', 'bar', -1]];
  const val = (c, v) => (v == null ? null : c[2] === 'T' ? kd('T', v, 0) : c[2] === 'dT' ? kd('dT', v, 0) : c[2] === 'bar' ? kd('P', v * 1e5, 1) : fmt(v, c[0] === 'life' ? 0 : 3)), unit = c => (c[2] === 'T' || c[2] === 'dT' ? ku(c[2]) : c[2] === 'bar' ? ku('P') : '');
  const cmpStop = () => M.stop === engine.key();      /* after Cancel the comparison waits for its button, or for a change */
  const drawCmp = () => {
    if (!shown('sec-matcmp')) return; const h = q('#mcBody'); if (!(engine.cfg.cooling || []).length) { put(h, '<div class="empty">The design has no cooling circuit, so no material can be compared in it.</div>'); return; }
    if (cmpStop()) { put(h, '<div class="empty">Cancelled. Press Compare every material to start it again.</div>'); return; }
    const t = cmpTask(true), d = t && t.d; if (!d) { put(h, t && t.err ? wait(t) : C.waitBox('One cooling run for each material, about 5 s')); return; }
    const c = COLS.find(x => x[0] === M.sort), ok = d.rows.filter(r => !r.error).sort((a, b) => (a[c[0]] == null) - (b[c[0]] == null) || c[3] * (a[c[0]] - b[c[0]]));
    const word = r => (r.feasible === false ? GL.fail + '<span>above the limit</span>' : r.limit_K == null ? GL.warn + '<span>no limit held</span>' : r.fuel_margin_ok === false ? GL.fail + '<span>short of fuel pressure</span>' : r.sf_yield == null || /^NOT CHECKED/.test(r.stress_state || '') ? GL.warn + '<span title="' + H(r.stress_state || r.stress_note || '') + '">stress not checked</span>' : r.coolant_not_checked || r.wall_close ? GL.warn + '<span>limit met, close or unchecked</span>' : GL.pass + '<span>meets its limit</span>');
    const why = (r, k) => (k === 'wall_margin_K' ? 'no limit held' : k === 'sf_yield' ? r.stress_note : k === 'life' ? r.life_note || r.stress_note || 'Not assessed' : '');
    put(h, '<div class="tm-scroll"><table class="dt"><thead><tr><th>Material</th>' + COLS.map(x => '<th class="n"><button class="thb' + (x[0] === M.sort ? ' on' : '') + '" data-mcs="' + x[0] + '" title="Sort">' + x[1] + (unit(x) ? ', ' + unit(x) : '') + '</button></th>').join('') + '<th>State</th><th></th></tr></thead><tbody>'
      + ok.map(r => '<tr class="' + (r.liner === engine.cfg.liner ? 'sel' : '') + '"><td><a class="wk" role="link" tabindex="0" data-brgo="3.1/' + H(r.liner) + '">' + H(nm(r.liner)) + '</a></td>' + COLS.map(x => { const v = val(x, r[x[0]]); return '<td class="n"' + (v == null ? ' title="' + H(why(r, x[0]) || '') + '"' : '') + '>' + (v == null ? (x[0] === 'sf_yield' || x[0] === 'life' ? 'not checked' : 'none held') : v) + '</td>'; }).join('') + '<td class="brst">' + word(r) + '</td><td>' + (r.liner === engine.cfg.liner ? 'in use' : '<button class="bt sm" data-matuse="' + H(r.liner) + '">Use</button>') + '</td></tr>').join('')
      + d.rows.filter(r => r.error).map(r => '<tr><td>' + H(nm(r.liner)) + '</td><td colspan="10">' + H(CAE_FIX.plain(r.error)) + '</td></tr>').join('') + '</tbody></table></div><div class="hint">Channels, coolant and flows held. The limit is judged against the judged wall, from the 2-D wall section where there is one. Use the largest margin judges the wall temperature only.</div>' + (d.coolant_note ? '<div class="hint">' + H(d.coolant_note) + '</div>' : ''));
  };

  /* ---- the best channels for each material ---- */
  const drawBest = () => {
    if (!shown('sec-matbest')) return; const run = C.studyOf('3.3/best'), vs = C.studyVars().filter(v => v.stage === 'cooling'), h = q('#mbVars'), nv = vs.length || 3, bt = C.bestTime(nv); C.studyMetrics();
    put(h, '<table class="dt"><thead><tr><th>Moved for each material</th><th class="n">Now</th><th class="n">From</th><th class="n">To</th></tr></thead><tbody>' + (vs.length ? vs.map(v => '<tr><td>' + H(v.label) + (v.unit ? ', ' + H(v.unit) : '') + '</td><td class="n">' + C.chipText(v.row, +C.rowVal(v.row)) + '</td><td class="n">' + C.chipText(v.row, v.lo) + '</td><td class="n">' + C.chipText(v.row, v.hi) + '</td></tr>').join('') : '<tr><td colspan="4">No channel input is marked for optimising, so the run moves the spiral angle, the liner thickness and the channel count.</td></tr>') + '</tbody></table><div class="act"><button class="bt sm" data-brgo="4.3">Choose the inputs</button><span class="hint">For each material compared, the channels with the lowest hot wall inside its own limit and the print limits. ' + (bt.m ? bt.m + ' materials take ' + bt.text + ' in all, ' + bt.from + '.' : '') + '</span></div>');
    const o = q('#mbOut'); if (C.studyMsg('3.3/best') && !(run && run.status === 'Running')) { put(o, '<div class="banner stl">' + GL.warn + '<span>' + H(C.studyMsg('3.3/best')) + '</span></div>'); return; }
    if (!run) { put(o, ''); return; }
    if (run.status === 'Running') { const n = run.result && run.result.items ? run.result.items.length : 0; put(o, C.waitBox('Material ' + (n + 1) + ', ' + H(nm(run.msg || '')) + '. ' + n + ' done, ' + C.bestTime(nv, run).text + ' left')); if (!n) return; }
    if (run.err) { put(o, '<div class="banner bad">' + GL.fail + '<span>' + H(run.err) + '</span></div>'); return; }
    const k = run.id + run.status + (run.result && run.result.items ? run.result.items.length : 0) + JSON.stringify(U) + engine.key(); if (o._k !== k && run.result) { o._k = k; o._h = null; C.studyView(o, run); }
  };
  const runBest = () => { if (!C.studyVars().some(v => v.stage === 'cooling')) ['hx', 'wl', 'n'].forEach(k => C.setChip('cooling', k, 'range')); C.studyRun('3.3/best', 'best', { board: { material: 'compare', cooling: 'vary' }, goals: [{ metric: 'T_wg_max_K', sense: 'min' }] }); draw(); };

  /* ---- 3.2: the strength this design is worked with ---- */
  const drawSel = () => {
    if (!shown('sec-matsel')) return; const n = engine.cfg.liner, d = n && curves(n), h = q('#msBody'), st = engine.cfg.structures || {}; if (!d) { put(h, d === false || !n ? '<div class="empty">No property curves are held for this liner.</div>' : C.waitBox('Loading')); return; }
    const pk = peak(), cs = d.curves, L = d.limits.T_wg_limit.value, ks = ['yield', 'uts'].filter(k => cs[k] && !one(cs[k])), k = cs.k && !one(cs.k) ? cs.k : null, s2 = engine.s.t2 && engine.ready2() ? engine.s.t2.summary : null, y = cs.yield, yv = !y || pk == null || pk < y.span[0] || pk > y.span[1] ? null : one(y) ? y.v[0] : C.interp(y.T, y.v, pk), kc = (a, b) => '<div class="kc"><span>' + a + '</span><b>' + b + '</b></div>', wm = C.wallMargin && C.wallMargin();
    if (put(h, '<div class="kstrip">' + kc('Hot wall, 1-D', pk == null ? 'running' : kd('T', pk, 0) + ' ' + ku('T')) + (wm ? kc('Judged wall', kd('T', wm.T, 0) + ' ' + ku('T')) : '') + kc('Judged wall ' + (wm && wm.margin < 0 ? 'over' : 'under') + ' the limit by', !wm ? (L == null ? 'no limit held' : 'running') : kd('dT', Math.abs(wm.margin), 0) + ' ' + ku('dT')) + kc('Yield strength at the 1-D wall', yv == null ? 'no data' : fmt(yv, 0) + ' ' + H(y.unit)) + kc('Jacket drop', s2 ? kd('P', s2.jacket_dp, 2) + ' ' + ku('P') : 'running') + '</div>' + (ks.length ? '<div class="sub2">Strength, ' + H(C.uu(cs[ks[0]].unit)) + '</div><div id="msS"></div>' : '<div class="banner stl">' + GL.warn + '<span>No strength is held for this liner over temperature, so the wall stress is not checked.</span></div>') + (k ? '<div class="sub2">Conductivity, ' + H(k.unit) + '</div><div id="msK"></div>' : '')) || (ks.length && !q('#msS svg')) || h._k !== pk + JSON.stringify(U)) {
      h._k = pk + JSON.stringify(U); const all = ks.map(x => cs[x]).concat(k ? [k] : []), lo = Math.min(...all.map(c => c.span[0])), hi = Math.max(...all.map(c => c.span[1]), pk || 0, L || 0), mk = y1 => [['Hot wall, 1-D', pk, '--ink', null], ['Hot-wall limit', L, '--crit', '5 4']].filter(a => a[1]).map(a => ({ n: a[0] + ' ' + kd('T', a[1], 0), c: a[2], dash: a[3], x: [TX(a[1]), TX(a[1])], y: [0, y1], w: 1.4, label: false })), tags = [['Now', pk, '--ink2'], ['Limit', L, '--crit']].filter(a => a[1]).map(a => ({ x: TX(a[1]), label: a[0], c: a[2] }));
      if (ks.length) { const y1 = Math.max(...ks.flatMap(x => cs[x].v)) * 1.06; C.chart(q('#msS'), { h: 170, series: ks.map((x, i) => ({ n: pName(x), c: COL[i], x: cs[x].T.map(TX), y: cs[x].v, w: 2 })).concat(mk(y1)), vlines: tags, xlo: TX(lo), xhi: TX(hi) * 1.01, ylo: 0, yhi: y1, dec: 0, tipTitle: x => fmt(x, 0) + ' ' + ku('T') }); }
      if (k) { const y1 = Math.max(...k.v) * 1.06; C.chart(q('#msK'), { h: 140, series: [{ n: 'Conductivity', c: '--s3', x: k.T.map(TX), y: k.v, w: 2 }].concat(mk(y1)), xlo: TX(lo), xhi: TX(hi) * 1.01, ylo: 0, yhi: y1, dec: 0, xlab: 'Temperature, ' + ku('T'), tipTitle: x => fmt(x, 0) + ' ' + ku('T') }); }
    }
  };

  const draw = () => [drawOne, drawProps, drawCmp, drawBest, drawSel].forEach(f => { try { f(); } catch (e) { console.error(e); } });
  C.BM = {
    draw,
    html: () => card('sec-matsel', 'allowables', 'What the wall is worked with', '', '<div id="msBody"></div>') + card('sec-matone', 'liner-registry', 'Material', '', '<div id="moBody"></div>')
      + card('sec-matprops', 'liner-registry', 'Property curves', 'each inside the span its data cover', '<div class="htools act" id="mpTools"></div><div class="mptwo"><div id="mpPick"></div><div id="mpCh"></div></div><div id="mpTbl"></div>')
      + card('sec-matcmp', 'study-materials', 'This design in each material', 'cooling held', '<div id="mcBody"></div>') + card('sec-matbest', 'study-materials', 'Best channels for each material', '', '<div id="mbVars"></div><div id="mbOut"></div>')
  };
  const bs0 = C.branchStudy; C.branchStudy = () => { if (bs0) bs0(); drawBest(); };
  document.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return; if (b.dataset.matuse) assign(b.dataset.matuse); if (b.dataset.mcs) { M.sort = b.dataset.mcs; drawCmp(); } if (b.parentElement && b.parentElement.id === 'mpSeg') { M.prop = b.dataset.v; drawProps(); }
  });
  document.addEventListener('change', e => { const k = e.target.dataset && e.target.dataset.mpk; if (!k) return; const on = chosen(); M.on = e.target.checked ? on.concat(k) : on.filter(x => x !== k); drawProps(); });

  const cmpBest = () => { const t = A.tk['mat-cmp'], l = t && t.d ? t.d.rows.filter(r => r.wall_margin_K != null) : []; return l.sort((a, b) => b.wall_margin_K - a.wall_margin_K)[0]; };
  const csv = (h, r, n) => saveText(csvOf(h, r), (engine.cfg.name || 'design') + '_' + n + '.csv');
  C.branch('3.1', { list: false, act: { label: 'Compare the curves', run: () => C.selectNode('3.3/props') }, key: () => (mats().length ? mats().length + ' held' : ''), lines: id => { const n = id.slice(4); return [{ t: 'Assign to the liner', f: () => assign(n) }, { t: 'Add to the comparison', f: () => { const on = chosen(); if (!on.includes(n)) M.on = on.concat(n); C.selectNode('3.3/props'); } }]; } });
  C.branchLine['3.1'] = id => { const n = id.slice(4), cur = n === engine.cfg.liner; return { key: () => (cur ? 'in use' : ''), act: { label: 'Use this material', run: () => assign(n), off: () => (cur ? 'This is the liner of the design' : '') } }; };
  C.branch('3.2', { act: { label: 'Compare materials', run: () => C.selectNode('3.3/design') } });
  C.branch('3.3', { act: { label: 'Compare every material', run: () => C.selectNode('3.3/design') } });
  C.branch('3.3/props', { about: () => 'Any property of any materials on one plot, with its source', act: { label: 'Save as CSV', run: () => { const l = M.csv || []; csv(['material', 'T_K', M.prop], l.flatMap(([n, c]) => c.T.map((t, i) => [n, t, c.v[i]])), M.prop + '_curves'); }, off: () => (M.csv && M.csv.length ? '' : 'Loading') } });
  C.branch('3.3/design', { about: () => 'Hot wall, margins, stress and life with the channels held', key: () => { const r = cmpBest(); return r ? kd('dT', r.wall_margin_K, 0) + ' ' + ku('dT') + ' best' : ''; }, act: { get label() { return cmpStop() ? 'Compare every material' : 'Use the largest margin'; }, run: () => { if (cmpStop()) { M.stop = null; drawCmp(); return; } const r = cmpBest(); if (r) assign(r.liner); }, busy: () => !!(A.tk['mat-cmp'] && A.tk['mat-cmp'].busy), doing: 'Comparing', cancel: () => { M.stop = engine.key(); engine.cancel('st_materials'); drawCmp(); }, off: () => { const r = cmpBest(); return cmpStop() ? '' : !r ? 'No material with a limit was calculated' : r.wall_margin_K < 0 ? 'No material is under its limit' : r.liner === engine.cfg.liner ? 'In use' : ''; } } });
  C.branch('3.3/best', { about: () => 'The channels optimised again for each material', act: { label: 'Optimise for each material', doing: 'Optimising', run: runBest, busy: () => { const r = C.studyOf('3.3/best'); return !!(r && r.status === 'Running'); }, cancel: () => C.studyCancel('3.3/best'), off: () => ((engine.cfg.cooling || []).length ? '' : 'The design has no cooling circuit') } });
})(CAE);
