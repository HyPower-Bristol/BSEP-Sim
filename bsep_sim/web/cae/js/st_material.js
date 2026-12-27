// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stage 3 Material. Replaces the round-1 page of stages2.js (same section ids).
   Picker: every liner with its values at one temperature, a preview with source and span of each property, then a button that assigns it.
   Compare: up to six liners or source tables on one property. What-if: this design with other liners (task st_materials).
   Data: GET /api/material-library, /liners?T=, /compare?ids=&prop= (materials/library.py). */
(function (C) {
  const { q, qa, H, SY, GL, A, wk, rTable, card, skeleton, inspector, emptyMsg, T1_ } = C, ST = C.STAGE;
  const old = ST.material, M = A.mat = Object.assign({ pick: null, T: null, fam: '', find: '', full: false, prop: 'k', cmp: [], add: '' }, A.mat || {}), cache = {};
  const nice = s => String(s || '').replace(/_/g, ' '), COL = ['--s1', '--s2', '--s3', '--s7', '--s5', '--s4', '--ink2'];
  const DP = { k: 0, yield: 0, uts: 0, E: 0, thermal_strain: 4, cp: 0, rho: 0, nu: 3, elongation: 0, alpha: 1 };
  const get = url => {
    const c = cache[url]; if (c) return c; const e = cache[url] = { d: null, err: null };
    fetch(url).then(r => r.json().then(d => (r.ok ? d : Promise.reject(new Error((d.error || {}).message || 'request failed'))))).then(d => { e.d = d; }, x => { e.err = x.message; setTimeout(() => delete cache[url], 5000); }).then(() => { if (A.stage === 'material') ST.material.fill(); });
    return e;
  };
  const wait = (e, what) => (e.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(e.err) + '</span></div>' : emptyMsg('Loading ' + what));
  const temp = () => (isNum(M.T) ? M.T : 600);
  const unit = r => (r.value == null || r.unit === '-' ? '' : ' ' + (r.unit === 'percent' ? '%' : H(r.unit)));
  const val = r => (r && r.value != null ? fmt(r.value, DP[r.prop]) : '<span class="hint" style="padding:0" title="' + H(r && r.why || 'not held') + '">-</span>');
  const span = r => (r.T_lo == null ? '' : r.T_hi - r.T_lo < 1 ? kd('T', r.T_lo, 0) + ' only' : kd('T', r.T_lo, 0) + ' to ' + kd('T', r.T_hi, 0));

  function pickList(cards) {
    const words = M.find.toLowerCase().split(/\s+/).filter(Boolean), cur = engine.cfg.liner, by = (c, p) => c.props.find(r => r.prop === p);
    const rows = cards.filter(c => (!M.fam || c.family === M.fam) && (!M.full || !c.structural_missing.length) && words.every(w => (c.liner + ' ' + c.description).toLowerCase().replace(/_/g, ' ').includes(w)));
    if (!rows.length) return '<div class="hint">No liner matches. Clear the search or the filters.</div>';
    return '<table class="q"><tr class="gh"><th>Liner</th>' + [['k', 'W/(m K)'], ['yield', 'MPa'], ['uts', 'MPa'], ['E', 'GPa']].map(p => '<th style="text-align:right">' + ({ k: 'Conductivity', yield: 'Yield', uts: 'Tensile', E: 'Modulus' })[p[0]] + ', ' + p[1] + '</th>').join('') + '<th style="text-align:right">Limit, ' + ku('T') + '</th><th>Compare</th></tr>'
      + rows.map(c => '<tr class="pickrow" data-mpick="' + H(c.liner) + '" style="cursor:pointer;' + (c.liner === M.pick ? 'background:var(--band)' : '') + '"><td class="sy" style="width:auto">' + H(nice(c.liner)) + (c.liner === cur ? ' <b>(in use)</b>' : '') + (c.structural_missing.length ? '<br><span style="color:var(--st-need)">no ' + H(c.structural_missing.map(p => (LAB()[p] || p).split(',')[0]).map(t => (/^(Young|Poisson)/.test(t) ? t : t.toLowerCase())).join(', ')) + '</span>' : '') + '</td>'
        + ['k', 'yield', 'uts', 'E'].map(p => '<td class="v">' + val(by(c, p)) + '</td>').join('') + '<td class="v">' + (c.T_wg_limit == null ? 'none' : kd('T', c.T_wg_limit, 0)) + '</td><td class="v"><input type="checkbox" data-mcmp="liner:' + H(c.liner) + '" aria-label="Compare ' + H(nice(c.liner)) + '"' + (M.cmp.includes('liner:' + c.liner) ? ' checked' : '') + '></td></tr>').join('') + '</table>';
  }
  const LAB = () => { const l = cache['/api/material-library']; return (l && l.d && l.d.labels) || {}; };
  function preview(c) {
    if (!c) return '<div class="hint">Select a liner to see its properties and their sources before you use it.</div>';
    const cur = engine.cfg.liner === c.liner, T = temp();
    return '<div class="sub2">' + H(nice(c.liner)) + '</div><div class="hint rec">' + H(c.description) + '</div>'
      + '<table class="q"><tr class="gh"><th>Property</th><th style="text-align:right">At ' + kd('T', T, 0) + ' ' + ku('T') + '</th><th>Held, ' + ku('T') + '</th><th>Source</th></tr>'
      + c.props.map(r => '<tr><td class="sy">' + wk('material-library', H(r.label)) + '</td><td class="v">' + (r.value != null ? fmt(r.value, DP[r.prop]) + unit(r) : r.T_lo == null ? 'not held' : 'beyond the data') + '</td><td>' + span(r) + '</td><td class="hint rec" style="white-space:normal">' + (r.borrowed ? '<b>Borrowed:</b> ' + H(r.borrowed) + '. ' : '') + H(r.source || '') + (r.note ? '. ' + H(r.note) : '') + '</td></tr>').join('') + '</table>'
      + '<table class="q">' + [['Hot-wall limit', c.T_wg_limit == null ? 'none held' : kd('T', c.T_wg_limit, 0) + ' ' + ku('T'), c.T_wg_limit_basis], ['Melting', c.T_melt == null ? 'not held' : kd('T', c.T_melt, 0) + ' ' + ku('T'), c.T_melt_kind], ['Heat flux × thickness at first yield', c.yield_flux == null ? 'needs more data' : fmt(c.yield_flux / 1e3, 1) + ' kW/m', 'restrained flat wall, wall gradient alone: 2 (1 − ν) k σy / (E α)'], ['Oxygen', '', c.oxygen_note]].map(r => '<tr><td class="sy">' + wk('material-library', H(r[0])) + '</td><td class="v">' + r[1] + '</td><td class="hint rec" style="white-space:normal">' + H(r[2] || '') + '</td></tr>').join('') + '</table>'
      + '<div class="act"><button class="bt sm def" id="matUse"' + (cur ? ' disabled' : '') + '>' + (cur ? 'In use' : 'Use this liner') + '</button><button class="bt sm" data-mcmpadd="liner:' + H(c.liner) + '">Add to the comparison</button></div>';
  }
  function compareBox(lib) {
    const e = lib.entries, name = id => nice(id.replace(/^(liner|table):/, '')), opts = k => e.filter(x => x.kind === k && !M.cmp.includes(x.id)).map(x => '<option value="' + H(x.id) + '">' + H(x.family + ': ' + nice(x.name)) + '</option>').join('');
    return '<div class="act"><label>Property <select id="mcProp">' + Object.keys(lib.units).map(p => '<option value="' + p + '"' + (p === M.prop ? ' selected' : '') + '>' + H(lib.labels[p]) + '</option>').join('') + '</select></label><label>Add <select id="mcAdd"><option value="">Choose a material</option><optgroup label="Liners">' + opts('liner') + '</optgroup><optgroup label="Tables as read from their source">' + opts('table') + '</optgroup></select></label></div>'
      + '<div class="act">' + (M.cmp.length ? M.cmp.map(id => '<button class="bt sm" data-mcdel="' + H(id) + '" title="Remove from the comparison">' + H(name(id)) + ' ×</button>').join('') : '<span class="hint">Tick two or more liners in the library, or add them here. Up to ' + lib.max_compare + '.</span>') + '</div>';
  }
  function compareChart(d) {
    const host = q('#ch-mcmp'), tb = q('#mcTbl'); if (!host) return;
    if (!d.series.length) { host.innerHTML = '<div class="hint">None of these materials holds ' + H(d.label.toLowerCase()) + '.</div>'; tb.innerHTML = ''; return; }
    const TX = v => KIND.T.to(v), color = id => COL[M.cmp.indexOf(id) % COL.length], line = d.series.filter(s => s.T.length > 1), one = d.series.filter(s => s.T.length === 1), all = d.series.flatMap(s => s.T), ys = d.series.flatMap(s => s.v), y0 = d.prop === 'thermal_strain' ? Math.min(...ys) : 0;
    const lo = Math.min(...all), hi = Math.max(...all), pad = hi > lo ? 0 : 50;
    C.chart(host, { h: 240, series: line.map((s, i) => ({ n: nice(s.label), c: color(s.id), x: s.T.map(TX), y: s.v, w: 2, label: false, dash: line.slice(0, i).some(p => p.id === s.id) ? '5 4' : null })), marks: one.map(s => ({ x: TX(s.T[0]), y: s.v[0], label: '', fill: color(s.id) })),
      xlo: TX(lo - pad), xhi: TX(hi + pad), ylo: y0, yhi: Math.max(...ys) * 1.06, unit: d.unit, dec: DP[d.prop], xlab: ku('T'), right: 12, sync: false, tipTitle: x => fmt(x, 0) + ' ' + ku('T') });
    tb.innerHTML = '<table class="q"><tr class="gh"><th></th><th>Material</th><th>Held, ' + ku('T') + '</th><th style="text-align:right">Points</th><th>Source</th></tr>' + d.series.map(s => '<tr><td><i style="display:inline-block;width:12px;height:12px;background:' + C.cv(color(s.id)) + '"></i></td><td class="sy" style="width:auto">' + H(nice(s.label)) + '</td><td>' + (s.T.length > 1 ? kd('T', s.T[0], 0) + ' to ' + kd('T', s.T[s.T.length - 1], 0) : kd('T', s.T[0], 0) + ' only') + '</td><td class="v">' + s.T.length + '</td><td class="hint rec" style="white-space:normal">' + (s.borrowed ? '<b>Borrowed:</b> ' + H(s.borrowed) + '. ' : '') + H(s.source) + '</td></tr>').join('') + '</table>'
      + (d.missing.length ? '<div class="hint">Not held: ' + H(d.missing.map(m => nice(m.replace(/^\w+:/, ''))).join(', ')) + '.</div>' : '');
  }
  function whatif() {
    const host = q('#mwOut'), t = A.tk.matwhat; if (!host) return;
    if (!t || (!t.busy && !t.err && !t.d)) { host.innerHTML = '<div class="hint">Not run. Each liner takes one cooling march of a few seconds.</div>'; return; }
    if (!t.d) { host.innerHTML = t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : emptyMsg('One cooling march for each liner'); return; }
    const n = (v, d) => (isNum(v) ? fmt(v, d) : '-'), K = v => (isNum(v) ? kd('T', v, 0) : '-');
    host.innerHTML = '<table class="q"><tr class="gh"><th>Liner</th><th style="text-align:right">Hot wall, ' + ku('T') + '</th><th style="text-align:right">Limit</th><th style="text-align:right">Yield factor</th><th style="text-align:right">Shakedown ratio</th><th>Wall temperature</th><th>Stress screen</th></tr>'
      + t.d.rows.map(r => '<tr' + (r.liner === t.d.current ? ' style="background:var(--band)"' : '') + '><td class="sy" style="width:auto">' + H(nice(r.liner)) + '</td>' + (r.error ? '<td colspan="6">NOT CHECKED: ' + H(r.error) + '</td>' : '<td class="v">' + K(r.T_wg_max_K) + '</td><td class="v">' + K(r.limit_K) + '</td><td class="v">' + n(r.min_sf_yield, 2) + '</td><td class="v">' + n(r.max_shakedown_ratio, 2) + '</td><td>' + (r.wall_margin_K == null ? 'NOT CHECKED: no limit held' : (r.wall_margin_K >= 0 ? GL.pass + ' within' : GL.fail + ' above')) + '</td><td style="white-space:normal">' + (/^NOT CHECKED/.test(r.stress_state) ? '' : (r.stress_ok ? GL.pass : GL.warn) + ' ') + H(r.stress_state) + '</td>') + '</tr>').join('') + '</table><div class="hint">' + H(t.d.basis) + ' Unvalidated for every liner.</div>';
  }

  ST.material = Object.assign({}, old, {
    html: () => skeleton(
      card('sec-assign', 'liner', 'Assigned materials', 'what each part is made of', '<div id="assignTbl"></div>')
      + card('sec-library', 'material-library', 'Library', 'select a liner to preview it, then use it', '<div class="act"><label>Find <input class="txt" id="mlFind" value="' + H(M.find) + '" placeholder="name or condition" style="width:130px"></label><label>Alloy <select id="mlFam"></select></label><label><input type="checkbox" id="mlFull"' + (M.full ? ' checked' : '') + '> with strength data</label><label>Values at <input class="txt" id="mlT" inputmode="decimal" style="width:56px"> <span id="mlTu"></span></label></div><div id="libTbl" style="max-height:330px;overflow:auto"></div>')
      + card('sec-preview', 'material-library', 'Preview', 'each property with its source and the temperatures it is held for', '<div id="mlPrev"></div>')
      + card('sec-compare', 'material-compare', 'Compare', 'one property of two or more materials, at the held points only', '<div id="mcBox"></div><div id="ch-mcmp"></div><div id="mcTbl"></div>')
      + card('sec-whatif', 'material-whatif', 'Other liners in this design', 'the same channels and firing, each liner in turn', '<div class="act"><button class="bt sm def" id="mwRun">Run the liners with strength data</button><button class="bt sm" id="mwCmp">Run the compared liners</button><span class="hint" id="mwMsg"></span></div><div id="mwOut"></div>'),
      inspector() + '<div class="panelbox"><div id="results"></div></div>'),
    update() {
      const lib = q('#libTbl'); const keep = lib && lib.scrollTop; old.update.call(this); this.fill(); if (lib && keep) lib.scrollTop = keep;          /* the round-1 update fills the banner, the assignment and the selected liner */
    },
    fill() {
      if (!q('#mlPrev')) return; const T = temp(), lib = get('/api/material-library'), li = get('/api/material-library/liners?T=' + T), tb = q('#libTbl');
      const ti = q('#mlT'); if (document.activeElement !== ti) ti.value = fmt(KIND.T.to(T), 0).replace(/,/g, ''); q('#mlTu').innerHTML = ku('T');
      if (!M.pick) M.pick = engine.cfg.liner;
      if (li.d) {
        const fams = [...new Set(li.d.liners.map(c => c.family))].sort(), fs = q('#mlFam'), h = '<option value="">All</option>' + fams.map(f => '<option' + (f === M.fam ? ' selected' : '') + '>' + H(f) + '</option>').join(''); if (fs.dataset.h !== h) { fs.innerHTML = h; fs.dataset.h = h; }
        const st = tb.scrollTop; tb.innerHTML = pickList(li.d.liners); tb.scrollTop = st; q('#mlPrev').innerHTML = preview(li.d.liners.find(c => c.liner === M.pick));
      } else { tb.innerHTML = wait(li, 'the library'); q('#mlPrev').innerHTML = ''; }
      if (lib.d) {
        q('#mcBox').innerHTML = compareBox(lib.d);
        if (M.cmp.length) { const c = get('/api/material-library/compare?ids=' + M.cmp.map(encodeURIComponent).join(',') + '&prop=' + encodeURIComponent(M.prop)); if (c.d) compareChart(c.d); else { q('#ch-mcmp').innerHTML = wait(c, 'the curves'); q('#mcTbl').innerHTML = ''; } } else { q('#ch-mcmp').innerHTML = ''; q('#ch-mcmp').className = ''; q('#mcTbl').innerHTML = ''; }
      } else q('#mcBox').innerHTML = wait(lib, 'the library');
      whatif();
    }
  });
  const max = () => { const l = cache['/api/material-library']; return l && l.d ? l.d.max_compare : 6; };
  const addCmp = id => { if (!id || M.cmp.includes(id)) return; if (M.cmp.length >= max()) { C.log('The comparison holds ' + max() + ' materials. Remove one first.', 'w'); return; } M.cmp.push(id); };
  const runWhat = liners => { q('#mwMsg').textContent = ''; delete A.tk.matwhat; C.task('matwhat', 'st_materials', { liners }, { run: true, label: 'Other liners in this design', stage: 'material' }); ST.material.fill(); };
  document.addEventListener('click', e => {
    if (A.stage !== 'material') return; const t = e.target, cb = t.closest('[data-mcmp]');
    if (cb) { e.stopPropagation(); if (cb.checked) addCmp(cb.dataset.mcmp); else M.cmp = M.cmp.filter(x => x !== cb.dataset.mcmp); ST.material.fill(); return; }
    const r = t.closest('tr[data-mpick]'); if (r) { M.pick = r.dataset.mpick; ST.material.fill(); return; }
    if (t.closest('#matUse') && M.pick) { engine.edit('liner', M.pick); C.log('Liner assigned: ' + M.pick); C.noteChange(); return; }
    const a = t.closest('[data-mcmpadd]'); if (a) { addCmp(a.dataset.mcmpadd); ST.material.fill(); return; }
    const d = t.closest('[data-mcdel]'); if (d) { M.cmp = M.cmp.filter(x => x !== d.dataset.mcdel); ST.material.fill(); return; }
    if (t.closest('#mwRun') || t.closest('#mwCmp')) {
      const li = cache['/api/material-library/liners?T=' + temp()], msg = q('#mwMsg'); if (!(engine.cfg.cooling || []).length) { msg.textContent = 'This needs a cooling circuit.'; return; }
      const names = t.closest('#mwRun') ? (li && li.d ? li.d.liners.filter(c => !c.structural_missing.length).map(c => c.liner) : []) : M.cmp.filter(x => x.startsWith('liner:')).map(x => x.slice(6));
      if (!names.length) { msg.textContent = 'Tick at least one liner in the library first.'; return; } runWhat(names);
    }
  });
  document.addEventListener('change', e => {
    const t = e.target; if (A.stage !== 'material') return;
    if (t.id === 'mlFam') M.fam = t.value; else if (t.id === 'mlFull') M.full = t.checked; else if (t.id === 'mcProp') M.prop = t.value; else if (t.id === 'mcAdd') addCmp(t.value);
    else if (t.id === 'mlT') { const v = Number(t.value); M.T = t.value.trim() && Number.isFinite(v) ? Math.round(KIND.T.from(v)) : null; if (isNum(M.T) && !(M.T > 0 && M.T < 3000)) M.T = null; } else return;
    ST.material.fill();
  });
  document.addEventListener('input', e => { if (e.target.id === 'mlFind') { M.find = e.target.value; ST.material.fill(); } });
})(CAE);
