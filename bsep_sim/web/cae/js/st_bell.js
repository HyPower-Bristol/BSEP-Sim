// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the Bell inside a length card of the Nozzle page: area ratio and length of the bell with the most thrust at sea level, from the 'nozzle_optimise'
   task (bsep_sim/optimise/nozzle.py, docs/models/nozzle-optimise.md). A long search, so it runs on a press only. */
(function (C) {
  /* the checks that a bell failed: it goes into the design only after a question. Tested in node (tests/test_optimise_nozzle.py) */
  const failed = d => ((d && d.checks) || []).filter(c => c.status === 'FAIL');
  if (typeof module !== 'undefined' && module.exports) { module.exports = { failed }; return; }
  const { q, H, rTable, card, wk, SY, GL } = C, A = C.A, W = 'bell-length';
  const F = [['max_length', 'Injector face to exit, at most', 'length'], ['max_exit', 'Exit Ø, at most', 'exit_diameter']], pct = (v, d) => (v > 0 ? '+' : '') + fmt(100 * v, d == null ? 2 : d) + ' %';
  const own = k => { const v = ((engine.cfg.limits || {})[k] || {}).max; return v == null ? null : v; }, V = () => A.bell = A.bell || { flow: false };
  const params = () => { const v = V(), p = { flow: !!v.flow, engine: true }; F.forEach(f => { if (v[f[0]] != null) p[f[0]] = v[f[0]]; }); if (v.max_angle != null) p.max_angle = v.max_angle; return p; };
  const pill = s => '<span class="st-pill">' + (s === 'pass' ? GL_('pass') + 'Pass' : s === 'FAIL' ? GL_('fail') + 'Fail' : GL_('idle') + 'NOT CHECKED') + '</span>', GL_ = k => GL[k] || ''
  const SHOW = k => (k.startsWith('T_') ? [v => kd('T', v, 0), ku('T')] : k === 'q_max' ? [v => fmt(v / 1e6, 2), 'MW/m²'] : k === 'Q_jacket' ? [v => fmt(v / 1e3, 1), 'kW'] : k.endsWith('_dp') ? [v => fmt(KIND.P.to(v), 2), ku('P')] : [v => fmt(v, 3), '']);
  const B = C.bellCard = {
    html: () => card('sec-bellfit', W, 'Bell inside a length', 'most thrust at sea level, unvalidated', '<div id="blForm"></div><div class="act"><button class="bt sm" id="blRun">Find the bell</button><button class="bt sm def" id="blUse" hidden>Use this bell</button></div><div id="blOut"></div><div class="two" id="blCh" hidden><div id="ch-blr"></div><div id="ch-blt"></div></div><div id="ch-blp"></div>'),
    draw() {
      const f = q('#blForm'), o = q('#blOut'), ch = q('#blCh'); if (!f) return; const v = V(), k = (engine.cfg.chamber || {});
      if (!f.contains(document.activeElement)) f.innerHTML = '<table class="q mt">' + F.map(([n, lab, l]) => '<tr><td class="sy">' + wk(W, lab) + '</td><td class="n"><input data-bl="' + n + '" size="7" inputmode="decimal" aria-label="' + lab + '" placeholder="' + (own(l) != null ? sig(KIND.Lmm.to(own(l)), 6) : n === 'max_length' ? 'required' : 'none') + '" value="' + (v[n] == null ? '' : sig(KIND.Lmm.to(v[n]), 6)) + '"></td><td>' + ku('Lmm') + '</td></tr>').join('')
        + '<tr><td class="sy">' + wk(W, 'Steepest wall to the axis') + '</td><td class="n"><input data-bl="max_angle" size="7" inputmode="decimal" aria-label="Steepest wall to the axis" placeholder="45" value="' + (v.max_angle == null ? '' : sig(v.max_angle, 4)) + '"></td><td>°</td></tr></table><div class="act"><label><input type="checkbox" id="blFlow"' + (v.flow ? ' checked' : '') + '> Check in the 2-D flow solver, about 4 minutes</label></div>';
      const t = C.task(W, 'nozzle_optimise', params()), d = t && !t.old && !t.err ? t.d : null, ready = v.max_length != null || own('length') != null;
      q('#blRun').disabled = !ready || !!k.contour_xr || !!(t && t.busy); q('#blUse').hidden = !(d && d.better); ch.hidden = !(d && d.contours); q('#ch-blp').innerHTML = '';
      if (!d) { o.innerHTML = k.contour_xr ? '<div class="hint">The wall of this design comes from a file. The search needs a chamber from numbers.</div>' : !t ? (ready ? '' : '<div class="hint">Give the largest length. More length nearly always gives more thrust, so there is no answer without it.</div>') : t.busy ? C.progBox(t.name, 'Looking for the bell') : t.err ? '<div class="banner bad">' + GL_('fail') + '<span>' + H(t.err) + '</span></div>' : '<div class="hint">The design or a limit changed. Press Find the bell.</div>'; return; }
      const s = d.start, b = d.best, two = (lab, f_, u) => ({ cells: [lab, f_(s), b ? f_(b) : '-', u || ''] }), L = x => kd('Lmm', x, 1);
      o.innerHTML = '<div class="hint">' + H(d.answer.charAt(0).toUpperCase() + d.answer.slice(1)) + '.</div>' + C.mx.table(['', 'Now', 'Best bell', ''], [two('Length', r => L(r.total_length), ku('Lmm')), two('Area ratio', r => fmt(r.eps, 2)), two('Exit Ø', r => L(r.exit_diameter), ku('Lmm')), two('Thrust, sea level', r => kd('F', r.thrust, 0), ku('F')), two(SY.isp, r => fmt(r.isp, 1), 's'),
        two('Divergence λ', r => fmt(r.lambda_div, 4)), two('Friction', r => (r.d_cf_friction == null ? 'not checked' : fmt(100 * r.d_cf_friction / r.cf, 2) + ' %')), two('Exit p / separation p', r => (r.margin == null ? 'not checked' : fmt(r.margin, 2)))])
        + (d.flow ? rTable('2-D flow solver', [['Gain after friction', pct(d.flow.net), '', W], ['Change between its meshes', fmt(100 * d.flow.mesh, 2) + ' %', '', W], ['Exit wall pressure, best bell', fmt(KIND.P.to(d.flow.wall.best.exit_p), 2), ku('P') + '(abs)', W]]) : '')
        + C.mx.table(['Check', 'Result', ''], d.checks.map(c => ['<span title="' + H(c.detail) + '">' + H(c.name.charAt(0).toUpperCase() + c.name.slice(1)) + '</span>', pill(c.status), '<span class="hint">' + H(c.detail) + '</span>']))
        + (d.engine ? C.mx.table(['What else changes', 'Now', 'Best bell', ''], Object.keys(d.engine).map(k_ => { const e = d.engine[k_], [f_, u] = SHOW(k_), t_ = e.meaning.split(',')[0]; return [H(t_.charAt(0).toUpperCase() + t_.slice(1)), f_(e.start), f_(e.best), u]; })) : '')
        + '<div class="hint">In the charts the best bell is blue and the design as it is now is grey.</div>';
      const c = d.contours, mm = a => a.map(x => KIND.Lmm.to(x)), cut = a => { const i = a.r.indexOf(Math.min(...a.r)); return { x: mm(a.x.slice(i)), r: mm(a.r.slice(i)) }; };
      if (c) {
        const p = [['Now', '--ink2', c.start]].concat(c.best ? [['Best bell', '--s1', c.best]] : []).map(([n, col, a]) => { const w = cut(a); return { n, c: col, x: w.x, y: w.r }; });
        C.chart(q('#ch-blr'), { h: 160, series: p, unit: ku('Lmm'), xlab: 'x from the throat, ' + ku('Lmm'), ylo: 0, dec: 1, tipTitle: x => 'x ' + fmt(x, 1) + ' ' + ku('Lmm') });
        const g = d.curve.filter(r => r.best);
        C.chart(q('#ch-blt'), { h: 160, series: [{ n: 'Thrust', c: '--s2', x: g.map(r => KIND.Lmm.to(r.total_length)), y: g.map(r => KIND.F.to(r.best.thrust)) }], unit: ku('F'), xlab: 'length from the injector face, ' + ku('Lmm'), dec: 0, tipTitle: x => fmt(x, 1) + ' ' + ku('Lmm') });
      }
      if (d.flow) C.chart(q('#ch-blp'), { h: 160, series: [['Now', '--ink2', d.flow.wall.start], ['Best bell', '--s1', d.flow.wall.best]].map(([n, col, w]) => { const i = w.x.findIndex(x => x >= 0); return { n, c: col, x: mm(w.x.slice(i)), y: w.p_over_pc.slice(i).map(y => KIND.P.to(y * engine.cfg.operating.pc)) }; }), unit: ku('P') + '(abs)', xlab: 'wall pressure, x from the throat, ' + ku('Lmm'), ylo: 0, dec: 2, tipTitle: x => 'x ' + fmt(x, 1) + ' ' + ku('Lmm') });
    }
  };
  C.branch('2.2/fit', { about: () => 'The bell with the most thrust at sea level inside a length and an exit', act: { label: 'Find the bell', doing: 'Looking', run: () => q('#blRun').click(), busy: () => !!(A.tk[W] && A.tk[W].busy), off: () => ((engine.cfg.chamber || {}).contour_xr ? 'The contour comes from a file' : V().max_length == null && own('length') == null ? 'Give the largest length first' : '') },
    key: () => { const d = C.taskData(W); return d && d.best ? 'ε ' + fmt(d.best.eps, 2) : ''; } });
  document.addEventListener('change', e => {
    const el = e.target, n = el.dataset && el.dataset.bl; if (el.id === 'blFlow') { V().flow = el.checked; B.draw(); return; } if (!n) return;
    const s = el.value.trim(), x = num(s); if (s !== '' && !(isNum(x) && x > 0)) { el.classList.add('bad'); return; }
    if (s === '') delete V()[n]; else V()[n] = n === 'max_angle' ? x : KIND.Lmm.from(x); el.classList.remove('bad'); el.blur(); B.draw();
  });
  document.addEventListener('click', e => {
    if (e.target.closest('#blRun')) { C.task(W, 'nozzle_optimise', params(), { run: true, label: 'Bell inside a length', stage: 'nozzle' }); B.draw(); }
    if (e.target.closest('#blUse')) { const t = C.task(W, 'nozzle_optimise', params()), d = t && !t.old && t.d; if (!d || !d.better) return;
      const use = () => { engine.edit(Object.assign({}, d.changes)); C.noteChange(); C.log('The bell was put into the design (one undoable edit).', 'k'); }, bad = failed(d);
      if (!bad.length) { use(); return; }
      C.dialog('Use this bell', '<div class="note" style="margin:10px 14px">This bell failed ' + (bad.length === 1 ? 'a check' : bad.length + ' checks') + '. Put it into the design all the same?</div>' + bad.map(c => '<div class="banner bad" style="margin:0 14px 8px">' + GL_('fail') + '<span>' + H(c.name.charAt(0).toUpperCase() + c.name.slice(1) + ': ' + c.detail) + '.</span></div>').join(''), [['Cancel', 'cancel', 1], ['Use it', 'ok']], { w: 460, on: k => { if (k === 'ok') use(); } }); }
  });
})(typeof CAE !== 'undefined' ? CAE : null);
