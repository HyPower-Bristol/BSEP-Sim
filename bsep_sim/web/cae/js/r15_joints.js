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
    const t = C.task('st-joints', 'joints', {}, { run: true, label: 'Bolted joints', stage: 'structure' }), d = t && t.d;
    if (!d) { host.innerHTML = t && t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : emptyMsg('Calculating') + busyNote(t); return; }
    host.innerHTML = d.joints.map(j => '<div class="sub2">' + H(j.name) + ' ' + chip(j.status) + '</div>' + (j.pressure == null ? '' : '<div class="hint">' + kd('P', j.pressure, 1) + ' ' + ku('P') + ' gauge, ' + H(j.basis) + (j.phi == null ? '' : '. ' + j.n + ' x ' + H(j.bolt) + ', preload ' + fmt(j.preload_min / 1e3, 1) + ' to ' + fmt(j.preload_max / 1e3, 1) + ' kN a bolt') + '.</div>')
      + table(['Check', 'Margin', ''], j.rows.map(r => [H(r.label) + (r.why ? '<div class="hint">' + H(C.unitText(r.why)) + '</div>' : ''), r.margin == null ? '' : (r.margin >= 0 ? '+' : '') + fmt(r.margin, 2), chip(r.status)]))
      + (j.sizes.some(s => s.n) ? table([(j.sizes_open || []).length ? 'Smallest for bolts and flange' : 'Smallest that passes', 'Bolts', 'Flange, ' + ku('Lmm')], j.sizes.filter(s => s.n).map(s => [H(s.bolt), String(s.n), kd('Lmm', s.thickness, 1)])) + ((j.sizes_open || []).length ? '<div class="hint">Still open for these sizes: ' + H(j.sizes_open.join(', ').toLowerCase()) + '.</div>' : '') : j.sizes.length ? '<div class="hint">No bolt size passes with these diameters.</div>' : '')).join('');
  };
  const flaw = () => {
    const host = q('#flawBody'); if (!host) return;
    if (!cfg().cooling || !cfg().structures) { host.innerHTML = '<div class="hint">Needs a cooling and a structures block.</div>'; return; }
    const t = C.task('st-flaw', 'flaw', {}, { run: true, label: 'Flaw in the wall', stage: 'structure' }), d = t && t.d;
    if (!d) { host.innerHTML = t && t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : emptyMsg('Calculating') + busyNote(t); return; }
    const mm = v => kd('Lmm', v, 3), n = v => (v == null ? 'no limit' : fmt(v, 0)), rows = [];
    if (d.worst) {
      rows.push(['Largest flaw that survives ' + d.n_fires + ' fires, ' + ku('Lmm'), mm(d.allowable), mm(d.allowable_tension)]);
      if (d.depth != null) rows.push(['Fires that a flaw of ' + mm(d.depth) + ' ' + ku('Lmm') + ' lasts', n(d.fires), n(d.fires_tension)]);
    }
    host.innerHTML = chip(d.status) + (d.why ? '<div class="hint">' + H(C.unitText(d.why)) + '.</div>' : '') + (rows.length ? table(['', 'Whole cycle, a bound', 'Tensile part only'], rows) : '');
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
  const print = () => { delete C.A.tk['st-pstrain']; C.task('st-pstrain', 'print_strain', {}, { run: true, label: 'Print distortion', stage: 'structure' }); pstrain(); };
  const num = id => { const s = String(IN[id] == null ? '' : IN[id]).trim(); return s ? Number(s) : null; };
  document.addEventListener('input', e => { const k = e.target.dataset && e.target.dataset.pstrain; if (k) IN[k] = e.target.value; });
  document.addEventListener('click', e => {
    if (e.target.closest('#pstrain-set')) {
      const m = q('#pstrain-msg'), s = num('strain'), tol = num('tol');
      if (s != null && !(Math.abs(s) < 5)) { m.textContent = 'Strain: a number between -5 and 5 %, negative for shrinking.'; return; } if (tol != null && !(tol > 0)) { m.textContent = 'Tolerance: a number above 0.'; return; }
      m.textContent = ''; engine.edit('structures.print_strain', s == null && tol == null ? null : { strain: s == null ? null : s / 100, along: ps().along || 0, tolerance: tol == null ? null : KIND.Lmm.from(tol) }); C.afterEdit(); pstrain(); return;
    }
    if (e.target.closest('#pstrain-run')) print();
  });
  /* the branches 5.9 to 5.11 of the tree */
  const need = () => (!(cfg().cooling || []).length ? 'The design has no cooling circuit' : !cfg().structures ? 'The design has no structures block' : C.coolFail() ? 'No cooling result' : ''), tk = id => { const t = C.A.tk[id]; return t && t.key.startsWith(engine.key()) ? t : null; }, busy = id => () => !!(tk(id) || {}).busy;
  const again = (id, f) => () => { if (!busy(id)()) delete C.A.tk[id]; f(); C.renderTree(); }, noJoint = () => need() || ((cfg().structures.joints || []).length ? '' : 'The design file holds no joints');
  const verdict = (id, off, no) => () => { if (off()) return ['idle', '']; const t = tk(id), d = t && t.d; if (!d) return t && t.busy ? ['running', 'Running'] : ['warn', 'NOT CHECKED: ' + (t && t.err ? C.unitText(t.err) : 'not run')]; const s = d.joints ? (d.joints.some(j => j.status === 'FAIL') ? 'FAIL' : d.joints.every(j => j.status === 'PASS') ? 'PASS' : '') : no && no() ? '' : d.status;
    return s === 'FAIL' ? ['fail', d.joints ? 'A joint fails' : C.unitText(d.why || 'Fails')] : s === 'PASS' ? ['pass', 'Passes'] : ['warn', 'NOT CHECKED: ' + ((no && no()) || C.unitText(d.why || 'an input or its data are missing'))]; };
  const noStrain = () => (ps().strain == null ? 'no strain measured on your machine is given' : ps().tolerance == null ? 'no tolerance is given' : '');
  C.branch('5.9', { act: { label: 'Check the joints', doing: 'Checking', run: again('st-joints', joints), busy: busy('st-joints'), off: noJoint }, key: () => (noJoint() ? 'no joints' : ''), st: verdict('st-joints', noJoint) });
  C.branch('5.10', { act: { label: 'Grow the flaw', doing: 'Running', run: again('st-flaw', flaw), busy: busy('st-flaw'), off: need }, st: verdict('st-flaw', need) });
  C.branch('5.11', { act: { label: 'Run the print', doing: 'Running', run: print, busy: busy('st-pstrain'), off: need }, st: verdict('st-pstrain', need, noStrain) });
  C.CARDS = Object.assign(C.CARDS || {}, { joints, flaw, pstrain });          // tests/cae_cards.js runs it by name
  setTimeout(() => {
    const S = ST.structure, h0 = S.html, u0 = S.update;
    S.html = function () { return h0.apply(this, arguments).replace('</div><div class="side">', () => card('sec-bolted', 'st-joints', 'Bolted joints', 'bolts, flange, separation and seal', '<div id="jointsBody"></div>', '<span class="unv" title="No joint test is held">Unvalidated</span>') + card('sec-flaw', 'st-flaw', 'Flaw in the wall', 'growth over the fires', '<div id="flawBody"></div>', '<span class="unv" title="Growth data of wrought IN718">Unvalidated</span>') + card('sec-pstrain', 'st-pstrain', 'Print distortion', 'bore after the cut from the plate, and the stress left', '<div id="pstrainForm"></div><div id="pstrainBody"></div>', '<span class="unv" title="No measured distortion of a printed chamber is held">Unvalidated</span>') + '</div><div class="side">'); };
    S.update = function () { const r = u0.apply(this, arguments); if (engine.cfg) [joints, flaw, pstrain].forEach(f => { try { f(); } catch (e) { console.error(e); } }); return r; };
  }, 0);
})(CAE);
