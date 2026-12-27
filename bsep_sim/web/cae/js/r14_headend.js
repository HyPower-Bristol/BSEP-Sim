// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE, cooling: heat flux on the wall near the injector from a chamber measured with LOx/ethanol and GOx/ethanol beside the march (screens.head_end, bsep_sim.heat.head_end).
   One input row, one card, one tree entry. The numbers come from the task opts_results. Docs: docs/models/heat-injector-face.md, "Head-end wall". */
(function (C) {
  const { q, H, GL, card, emptyMsg, busyNote } = C, ST = C.STAGE;
  const cfg = () => engine.cfg || {}, sc = () => cfg().screens || {}, on = () => !!sc().head_end;
  const chip = w => '<span class="rg idle">' + GL.idle + w + '</span>';
  const flags = d => ((d && d.flags) || []).filter(f => /^wall near injector/i.test(f)).map(f => '<div class="flg">' + GL.warn + '<span>' + H(C.unitText(f)) + '</span></div>').join('');

  C.ROWS.cooling.push({ k: 'o_she', lab: 'Wall near the injector', wk: 'head-end', vkey: 'screens.head_end', stateFn: () => (on() ? 'fixed' : 'off'),
    html: () => '<select data-r14="head_end" aria-label="Wall near the injector" style="max-width:150px"><option value="off"' + (on() ? '' : ' selected') + '>Off</option><option value="on"' + (on() ? ' selected' : '') + '>On</option></select>' });
  document.addEventListener('change', e => {
    const s = e.target.closest && e.target.closest('select[data-r14]'); if (!s) return;
    engine.edit('screens', Object.assign({ axial_conduction: false, ipa_decomposition: false }, sc(), { head_end: s.value === 'on' })); C.log('Edited wall near the injector: ' + s.value); s.blur(); C.afterEdit();
  });

  const headend = () => {
    const host = q('#headendBody'); if (!host) return;
    if (!on()) { host.innerHTML = '<div class="hint">Off. Switch on Wall near the injector in the inputs.</div>'; return; }
    if (!cfg().cooling) { host.innerHTML = chip('Not checked') + '<div class="hint">The check needs a cooling circuit.</div>'; return; }
    const t = C.task('headend', 'opts_results', {}, { run: true, label: 'Wall near the injector', stage: 'cooling' }), d = t && t.d;
    if (!d) { host.innerHTML = t && t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : emptyMsg('Calculating') + busyNote(t); return; }
    const S = d.summary, h = d.head;
    if (!h) { host.innerHTML = chip('Not checked') + flags(d); return; }
    const mw = v => fmt(v / 1e6, 2), pc = v => (v > 0 ? '+' : '') + fmt(100 * v, 1) + ' %';
    const row = (lab, k) => [lab, mw(S['head_' + k + '_q_low']), mw(S['head_' + k + '_q_mid']), mw(S['head_' + k + '_q_high']), pc(S['head_' + k + '_Q_change_mid'])];
    const rows = [['March', '', mw(S.head_q_march), '', ''], row('Triplet-injector data', 'triplet'), row('Platelet-injector data', 'platelet'), row('Gaseous-oxygen data', 'gox')];
    host.innerHTML = '<table class="ot"><tr>' + ['Mean heat flux, MW/m²', 'Lowest', 'Middle', 'Highest', 'Jacket heat'].map(x => '<th>' + x + '</th>').join('') + '</tr>' + rows.map(r => '<tr>' + r.map((c, i) => '<td' + (i ? ' class="n"' : '') + '>' + c + '</td>').join('') + '</tr>').join('') + '</table>'
      + '<div class="hint">From ' + fmt(S.head_x_over_d_start, 2) + ' to ' + fmt(S.head_x_over_d_end, 2) + ' chamber diameters from the injector, ' + fmt(100 * S.head_heat_share, 0) + ' % of the jacket heat. The last column is the change of the jacket heat with the middle value.</div><div class="hint">Highest at one place: ' + fmt(S.head_worst_over_march, 2) + ' times the march, ' + mw(S.head_worst_q) + ' MW/m² at x = ' + fmt(S.head_worst_x_mm, 0) + ' mm.</div><div id="headend-x"></div>' + flags(d);
    const M = a => a.map(v => (v == null ? null : v / 1e6)), sr = (n, c, y, dash) => ({ n, c, x: h.x_mm, y: M(y), dash });
    C.chart(q('#headend-x'), { h: 150, series: [sr('March', '--s2', h.q_march), sr('Triplet', '--s1', h.triplet[1]), sr('Platelet', '--s3', h.platelet[1]), sr('Gaseous oxygen, highest', '--s4', h.gox[2], true)], ylo: 0, unit: 'MW/m²', dec: 2, xlab: 'x, mm from throat', sync: true, tipTitle: v => 'x ' + fmt(v, 1) + ' mm' });
  };
  C.branch('4.15', { act: { get label() { return on() ? 'Switch the check off' : 'Switch the check on'; }, run: () => { engine.edit('screens', Object.assign({ axial_conduction: false, ipa_decomposition: false }, sc(), { head_end: !on() })); C.noteChange(); }, off: () => (cfg().cooling ? '' : 'Needs a cooling circuit') },
    key: () => { const d = on() && C.taskData('headend'), v = d && d.head && d.summary.head_worst_over_march; return v ? fmt(v, 2) + ' × march' : on() ? '' : 'off'; } });
  C.CARDS = Object.assign(C.CARDS || {}, { headend });          // tests/cae_cards.js runs it by name

  setTimeout(() => {
    const S = ST.cooling, h0 = S.html, u0 = S.update;
    S.html = function () { return h0.apply(this, arguments).replace('</div><div class="side">', () => card('sec-headend', 'head-end', 'Wall near the injector', 'a measured LOx and GOx/ethanol chamber beside the march', '<div id="headendBody"></div>', '<span class="unv" title="No test or CFD result supports this model yet">Unvalidated</span>') + '</div><div class="side">'); };
    S.update = function () { const r = u0.apply(this, arguments); if (engine.cfg) { try { headend(); } catch (e) { console.error(e); } } return r; };
  }, 0);
})(CAE);
