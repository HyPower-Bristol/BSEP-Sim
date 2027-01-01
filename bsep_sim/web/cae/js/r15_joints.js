// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE, structure: the cards "Bolted joints" (task joints, bsep_sim.structures.joints) and "Flaw in the wall" (task flaw, bsep_sim.structures.crack), whose blocks are in the
   design file, and "Print distortion". Docs: docs/models/structures-joints.md, structures-crack.md, structures-print-strain.md. */
(function (C) {
  const { q, H, GL, card, emptyMsg, busyNote } = C, ST = C.STAGE;
  const cfg = () => engine.cfg || {}, chip = s => '<span class="rg ' + (s === 'PASS' ? 'pass">' + GL.pass + 'Pass' : s === 'FAIL' ? 'fail">' + GL.fail + 'Fail' : 'idle">' + GL.idle + 'Not checked') + '</span>';
  const table = (head, rows) => '<table class="ot"><tr>' + head.map(x => '<th>' + x + '</th>').join('') + '</tr>' + rows.map(r => '<tr>' + r.map((c, i) => '<td' + (i ? ' class="n"' : '') + '>' + c + '</td>').join('') + '</tr>').join('') + '</table>';
  const joints = () => {
    const host = q('#jointsBody'); if (!host) return;
    if (!((cfg().structures || {}).joints || []).length) { host.innerHTML = '<div class="hint">No joint in this design. Add a joints list to the structures block of the design file.</div>'; return; }
    const t = C.task('st-joints', 'joints', {}, { run: true, auto: true, label: 'Bolted joints', stage: 'structure' }), d = t && t.d;
    if (!d) { host.innerHTML = t && t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : emptyMsg('Calculating') + busyNote(t); return; }
    host.innerHTML = d.joints.map(j => '<div class="sub2">' + H(j.name) + ' ' + chip(j.status) + '</div>' + (j.pressure == null ? '' : '<div class="hint">' + kd('P', j.pressure, 1) + ' ' + ku('P') + ' gauge, ' + H(j.basis) + (j.phi == null ? '' : '. ' + j.n + ' x ' + H(j.bolt) + ', preload ' + fmt(j.preload_min / 1e3, 1) + ' to ' + fmt(j.preload_max / 1e3, 1) + ' kN a bolt') + '.</div>')
      + table(['Check', 'Margin', ''], j.rows.map(r => [H(r.label) + (r.why ? '<div class="hint">' + H(C.unitText(r.why)) + '</div>' : ''), r.margin == null ? '' : (r.margin >= 0 ? '+' : '') + fmt(r.margin, 2), chip(r.status)]))
      + (j.sizes.some(s => s.n) ? table([(j.sizes_open || []).length ? 'Smallest for bolts and flange' : 'Smallest that passes', 'Bolts', 'Flange, ' + ku('Lmm')], j.sizes.filter(s => s.n).map(s => [H(s.bolt), String(s.n), kd('Lmm', s.thickness, 1)])) + ((j.sizes_open || []).length ? '<div class="hint">Still open for these sizes: ' + H(j.sizes_open.join(', ').toLowerCase()) + '.</div>' : '') : j.sizes.length ? '<div class="hint">No bolt size passes with these diameters.</div>' : '')).join('');
  };
  /* the growth data end at T_END of structures/crack.py: a wall that is hotter everywhere has no answer, and that is known before the check is run */
  const T_END = 922.15, tooHot = () => { const d = C.taskData('st-flaw'), L = C.model && C.model.L, low = d && d.stations && d.not_covered === d.stations ? Math.min(...d.rows.map(r => r.T_wg)) : L && engine.ready2() ? Math.min(...L.T_wg) : 0; return low > T_END ? 'the check can give no result for this wall: its hot face is ' + kd('T', low, 0) + ' ' + ku('T') + ' at the coolest place, and no growth data are held above ' + kd('T', T_END, 0) + ' ' + ku('T') : ''; };
  const flaw = () => {
    const host = q('#flawBody'); if (!host) return;
    if (!cfg().cooling || !cfg().structures) { host.innerHTML = '<div class="hint">Needs a cooling and a structures block.</div>'; return; }
    const t = C.task('st-flaw', 'flaw', {}, { run: true, auto: true, label: 'Flaw in the wall', stage: 'structure' }), d = t && t.d;
    if (!d) { const none = t && /wall stresses/.test(t.err || '');
      host.innerHTML = none ? chip('NOT CHECKED') + '<div class="hint">There is no wall stress to start from, so the inputs move nothing here. The strength data in use do not cover every temperature of the wall, the hottest or, beside a cryogenic coolant, the coldest. The Wall stress page names it. Choose <b>Tensile data</b> that cover it, where they are held.</div>' : t && t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : emptyMsg('Calculating') + busyNote(t); return; }
    const late = tooHot(), mm = v => kd('Lmm', v, 3), n = v => (v == null ? 'no limit' : fmt(v, 0)), rows = [];
    if (d.worst) {
      rows.push(['Largest flaw that survives ' + d.n_fires + ' fires, ' + ku('Lmm'), mm(d.allowable), mm(d.allowable_tension)]);
      if (d.depth != null) rows.push(['Fires that a flaw of ' + mm(d.depth) + ' ' + ku('Lmm') + ' lasts', n(d.fires), n(d.fires_tension)]);
    }
    host.innerHTML = chip(d.status) + (late ? '<div class="hint">' + GL.warn + ' ' + H(late) + '.</div>' : '') + (d.why ? '<div class="hint">' + H(C.unitText(d.why)) + '.</div>' : '') + (rows.length ? table(['', 'Whole cycle, a bound', 'Tensile part only'], rows) : '');
  };
  /* print distortion (task print_strain, bsep_sim.structures.print_strain): about 40 s, so it runs on a button. Without a strain from the user nothing is judged */
  const ps = () => (cfg().structures || {}).print_strain || {}, IN = {};
  const shown = () => ({ strain: ps().strain == null ? '' : String(+(100 * ps().strain).toPrecision(4)), tol: ps().tolerance == null ? '' : String(+KIND.Lmm.to(ps().tolerance).toPrecision(4)) });
  const field = (id, lab, ph) => '<label>' + lab + '<input type="text" class="txt" inputmode="decimal" size="8" data-pstrain="' + id + '" value="' + H(IN[id]) + '" placeholder="' + ph + '"></label>';
  const pstrain = () => {
    const host = q('#pstrainBody'); if (!host) return;
    if (!cfg().cooling || !cfg().structures) { host.innerHTML = '<div class="hint">Needs a cooling and a structures block.</div>'; return; }
    const f = q('#pstrainForm'), now = JSON.stringify([ps(), ku('Lmm')]);
    if (f && IN.seed !== now) { IN.seed = now; Object.assign(IN, shown()); f.innerHTML = '<div class="act">' + field('strain', 'Inherent strain in the layer, %', 'not given') + field('tol', 'Tolerance of the bore, ' + ku('Lmm'), 'not given') + '<button class="bt sm" id="pstrain-set">Use</button><button class="bt sm def mainact" id="pstrain-run">Run</button><span class="hint" id="pstrain-msg"></span></div>'; }
    const t = C.A.tk['st-pstrain'], d = t && t.d, no = ps().strain == null ? 'No strain measured on your machine is given, so the numbers are an estimate and nothing is judged' : ps().tolerance == null ? 'No tolerance is given' : '';
    const head = s => (d && !no ? chip(s) : chip('NOT CHECKED')) + (no ? '<div class="hint">' + no + '.</div>' : '');
    if (!d) { host.innerHTML = head() + (t && t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : t ? busyNote(t) : '<div class="hint">Not run. About 40 s.</div>'); return; }
    const mm = v => (v > 0 ? '+' : '') + kd('Lmm', v, 3), MP = v => fmt(v / 1e6, 0), st = d.stress.throat;
    host.innerHTML = (t.key !== engine.key() + JSON.stringify({}) ? '<div class="hint">Out of date: the design changed since this run. Run it again.</div>' + chip('NOT CHECKED') : head(d.status)) + (d.why && !no ? '<div class="hint">' + H(C.unitText(d.why)) + '.</div>' : '')
      + table(['After the cut from the plate', ''], [['Inherent strain, ' + (d.given ? 'given' : 'estimate'), fmt(100 * d.strain, 3) + ' %'], ['Throat radius, ' + ku('Lmm'), mm(d.move_throat)], ['Throat area', (d.area_change > 0 ? '+' : '') + fmt(100 * d.area_change, 2) + ' %'], ['Largest movement of the bore, ' + ku('Lmm'), mm(d.move_max)],
        ['Stress at the throat, hot face, around and along, MPa', MP(st.hot.hoop) + ', ' + MP(st.hot.axial)], ['Stress at the throat, channel side, around and along, MPa', MP(st.wet.hoop) + ', ' + MP(st.wet.axial)], [d.as_built === false ? 'Yield strength of the treated metal, MPa' : 'Yield strength as built, MPa', MP(d.yield_as_built)]]);
  };
  const runStrain = () => { delete C.A.tk['st-pstrain']; C.task('st-pstrain', 'print_strain', {}, { run: true, auto: true, label: 'Print distortion', stage: 'structure' }); pstrain(); };
  const num = id => { const s = String(IN[id] == null ? '' : IN[id]).trim(); return s ? Number(s) : null; };
  document.addEventListener('input', e => { const k = e.target.dataset && e.target.dataset.pstrain; if (k) IN[k] = e.target.value; });
  document.addEventListener('click', e => {
    if (e.target.closest('#pstrain-set')) {
      const m = q('#pstrain-msg'), s = num('strain'), tol = num('tol');
      if (s != null && !(Math.abs(s) < 5)) { m.textContent = 'Strain: a number between -5 and 5 %, negative for shrinking.'; return; } if (tol != null && !(tol > 0)) { m.textContent = 'Tolerance: a number above 0.'; return; }
      m.textContent = ''; engine.edit('structures.print_strain', s == null && tol == null ? null : { strain: s == null ? null : s / 100, along: ps().along || 0, tolerance: tol == null ? null : KIND.Lmm.from(tol) }); C.afterEdit(); pstrain(); return;
    }
    if (e.target.closest('#pstrain-run')) runStrain();
  });
  /* the three pages in the model tree: 5.9 Bolted joints, 5.10 Flaw in the wall, 5.11 Print distortion */
  const need = () => (!(cfg().cooling || []).length ? 'The design has no cooling circuit' : !cfg().structures ? 'The design has no structures block' : ''), busy = id => () => !!(C.A.tk[id] && C.A.tk[id].busy);
  const state = (st, why, ok) => (st === 'PASS' ? ['pass', ok] : st === 'FAIL' ? ['fail', C.unitText(why)] : ['warn', 'NOT CHECKED: ' + C.unitText(why)]), given = () => ((cfg().structures || {}).joints || []).length;
  const again = (id, f) => () => { if (!busy(id)()) delete C.A.tk[id]; f(); };
  C.branch('5.11', { about: () => 'How far the bore moves when the part is cut from the build plate, and the stress left in the wall', act: { label: 'Run the print distortion', doing: 'Running', run: runStrain, busy: busy('st-pstrain'), off: need }, st: () => { if (need() || busy('st-pstrain')()) return null; const d = C.taskData('st-pstrain'); return !d ? ['warn', 'NOT CHECKED: not run yet'] : ps().strain == null ? ['warn', 'NOT CHECKED: no strain measured on your machine is given'] : state(d.status, d.why, 'The bore stays inside its tolerance'); } });
  C.branch('5.10', { about: () => 'Growth of a flaw over the fires, and the largest one that survives', act: { label: 'Run the flaw check', doing: 'Running', run: again('st-flaw', flaw), busy: busy('st-flaw'), off: () => need() || tooHot() }, key: () => { const d = C.taskData('st-flaw'); return d && d.worst ? kd('Lmm', d.allowable, 3) + ' ' + ku('Lmm') : ''; }, st: () => { if (need() || busy('st-flaw')()) return null; const d = C.taskData('st-flaw'), late = tooHot(); if (late) return ['warn', 'NOT CHECKED: ' + late]; return d ? state(d.status, d.why, 'Survives the fires') : ['warn', 'NOT CHECKED: not run yet']; } });
  C.branch('5.9', { about: () => 'Bolt strength, flange, separation and seal of the joints in the design file', act: { label: 'Run the joint checks', doing: 'Running', run: again('st-joints', joints), busy: busy('st-joints'), off: () => need() || (given() ? '' : 'The design file holds no joints list') }, key: () => (given() ? given() + (given() > 1 ? ' joints' : ' joint') : 'none given'), st: () => { if (need() || busy('st-joints')()) return null; if (!given()) return ['idle', '']; const d = C.taskData('st-joints'); if (!d) return ['warn', 'NOT CHECKED: not run yet']; const x = d.joints.find(j => j.status === 'FAIL') || d.joints.find(j => j.status !== 'PASS'), r = x && (x.rows.find(y => y.status === x.status) || {}); return x ? state(x.status, x.name + (r.label ? ', ' + r.label : '') + (r.why ? ': ' + r.why : ''), '') : ['pass', 'Every margin above 0']; } });
  C.CARDS = Object.assign(C.CARDS || {}, { joints, flaw, pstrain });          // tests/cae_cards.js runs it by name
  setTimeout(() => {
    const S = ST.structure, h0 = S.html, u0 = S.update;
    S.html = function () { return h0.apply(this, arguments).replace('</div><div class="side">', () => card('sec-bolted', 'st-joints', 'Bolted joints', 'bolts, flange, separation and seal', '<div id="jointsBody"></div>', '<span class="unv" title="No joint test is held">Unvalidated</span>') + card('sec-flaw', 'st-flaw', 'Flaw in the wall', 'growth over the fires', '<div id="flawBody"></div>', '<span class="unv" title="Growth data of wrought IN718">Unvalidated</span>') + card('sec-pstrain', 'st-pstrain', 'Print distortion', 'bore after the cut from the plate, and the stress left', '<div id="pstrainForm"></div><div id="pstrainBody"></div>', '<span class="unv" title="No measured distortion of a printed chamber is held">Unvalidated</span>') + '</div><div class="side">'); };
    S.update = function () { const r = u0.apply(this, arguments); if (engine.cfg) [joints, flaw, pstrain].forEach(f => { try { f(); } catch (e) { console.error(e); } }); return r; };
  }, 0);
})(CAE);
