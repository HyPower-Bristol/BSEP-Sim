// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE, structure: the cards "Bolted joints" (task joints, bsep_sim.structures.joints) and "Flaw in the wall" (task flaw, bsep_sim.structures.crack). Both blocks are in the
   design file. Docs: docs/models/structures-joints.md, structures-crack.md. */
(function (C) {
  const { q, H, GL, card, emptyMsg, busyNote } = C, ST = C.STAGE;
  const cfg = () => engine.cfg || {}, chip = s => '<span class="rg ' + (s === 'PASS' ? 'pass">' + GL.pass + 'Pass' : s === 'FAIL' ? 'fail">' + GL.fail + 'Fail' : 'idle">' + GL.idle + 'Not checked') + '</span>';
  const table = (head, rows) => '<table class="ot"><tr>' + head.map(x => '<th>' + x + '</th>').join('') + '</tr>' + rows.map(r => '<tr>' + r.map((c, i) => '<td' + (i ? ' class="n"' : '') + '>' + c + '</td>').join('') + '</tr>').join('') + '</table>';
  const g = C.STATE.TREE.find(x => x.stage === 'structure'); if (g && !g.kids.some(k => k.id === '5.9')) g.kids.push({ id: '5.9', label: 'Bolted joints', sec: 'sec-joints' }, { id: '5.10', label: 'Flaw in the wall', sec: 'sec-flaw' });
  const joints = () => {
    const host = q('#jointsBody'); if (!host) return;
    if (!((cfg().structures || {}).joints || []).length) { host.innerHTML = '<div class="hint">No joint in this design. Add a joints list to the structures block of the design file.</div>'; return; }
    const t = C.task('st-joints', 'joints', {}, { run: true, label: 'Bolted joints', stage: 'structure' }), d = t && t.d;
    if (!d) { host.innerHTML = t && t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : emptyMsg('Calculating') + busyNote(t); return; }
    host.innerHTML = d.joints.map(j => '<div class="sub2">' + H(j.name) + ' ' + chip(j.status) + '</div>' + (j.pressure == null ? '' : '<div class="hint">' + kd('P', j.pressure, 1) + ' ' + ku('P') + ' gauge, ' + H(j.basis) + (j.phi == null ? '' : '. ' + j.n + ' x ' + H(j.bolt) + ', preload ' + fmt(j.preload_min / 1e3, 1) + ' to ' + fmt(j.preload_max / 1e3, 1) + ' kN a bolt') + '.</div>')
      + table(['Check', 'Margin', ''], j.rows.map(r => [H(r.label) + (r.why ? '<div class="hint">' + H(r.why) + '</div>' : ''), r.margin == null ? '' : (r.margin >= 0 ? '+' : '') + fmt(r.margin, 2), chip(r.status)]))
      + (j.sizes.some(s => s.n) ? table(['Smallest that passes', 'Bolts', 'Flange, ' + ku('Lmm')], j.sizes.filter(s => s.n).map(s => [H(s.bolt), String(s.n), kd('Lmm', s.thickness, 1)])) : j.sizes.length ? '<div class="hint">No bolt size passes with these diameters.</div>' : '')).join('');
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
  C.CARDS = Object.assign(C.CARDS || {}, { joints, flaw });          // tests/cae_cards.js runs it by name
  setTimeout(() => {
    const S = ST.structure, h0 = S.html, u0 = S.update;
    S.html = function () { return h0.apply(this, arguments).replace('</div><div class="side">', () => card('sec-joints', 'st-joints', 'Bolted joints', 'bolts, flange, separation and seal', '<div id="jointsBody"></div>', '<span class="unv" title="No joint test is held">Unvalidated</span>') + card('sec-flaw', 'st-flaw', 'Flaw in the wall', 'growth over the fires', '<div id="flawBody"></div>', '<span class="unv" title="Growth data of wrought IN718">Unvalidated</span>') + '</div><div class="side">'); };
    S.update = function () { const r = u0.apply(this, arguments); if (engine.cfg) [joints, flaw].forEach(f => { try { f(); } catch (e) { console.error(e); } }); return r; };
  }, 0);
})(CAE);
