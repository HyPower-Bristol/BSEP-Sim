// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE, cooling: thickness of the gas boundary layer drawn on the wall, and the acceleration of the flow (task layer, bsep_sim.heat.layer). Docs: docs/models/heat-layer.md. */
(function (C) {
  const { q, H, GL, card, emptyMsg, busyNote } = C, ST = C.STAGE, cfg = () => engine.cfg || {};
  const g = C.STATE.TREE.find(x => x.stage === 'cooling'); if (g && !g.kids.some(k => k.id === '4.16')) g.kids.push({ id: '4.16', label: 'Boundary layer', sec: 'sec-layer' });
  const layer = () => {
    const host = q('#layerBody'); if (!host) return;
    if (!(cfg().cooling || []).length) { host.innerHTML = '<div class="hint">Needs a cooling circuit for the wall temperatures.</div>'; return; }
    const t = C.task('layer', 'layer', {}, { run: true, label: 'Boundary layer', stage: 'cooling' }), d = t && t.d;
    if (!d) { host.innerHTML = t && t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : emptyMsg('Calculating') + busyNote(t); return; }
    const S = d.summary, mm = v => kd('Lmm', v, 3), e = v => v.toExponential(1).replace('e', ' x 10^').replace('+', ''), from = v => (v == null ? 'nowhere' : 'from x = ' + kd('Lmm', v, 1) + ' ' + ku('Lmm') + ' to the throat');
    const rows = [['Thickness at the throat, ' + ku('Lmm'), mm(S.delta_throat)], ['Largest thickness before it, ' + ku('Lmm'), mm(S.delta_max)], ['Thickness at the exit, ' + ku('Lmm'), mm(S.delta_exit)], ['Largest acceleration K', e(S.K_max)],
      ['Measured heat flux starts to fall below turbulent', from(S.x_falling)], ['Midway between turbulent and laminar in tests', from(S.x_midway)]];
    host.innerHTML = '<table class="ot">' + rows.map(r => '<tr><td>' + r[0] + '</td><td class="n">' + r[1] + '</td></tr>').join('') + '</table><div id="layer-r"></div><div id="layer-K"></div><div class="hint">' + H(d.note) + '.</div>';
    const x = d.x.map(v => 1e3 * v), L = v => KIND.Lmm.to(v), tip = v => 'x ' + fmt(v, 1) + ' mm', by = k => d.r.map((r, i) => (d.band[i] === k ? L(r - d.delta[i]) : null)), names = ['Edge, turbulent', 'Edge, flux starts to fall', 'Edge, midway to laminar', 'Edge, not compared'], col = ['--s1', '--s4', '--crit', '--s7'];
    C.chart(q('#layer-r'), { h: 190, series: [{ n: 'Wall', c: '--s2', x, y: d.r.map(L) }].concat(names.map((n, k) => ({ n, c: col[k], x, y: by(k) })).filter(s => s.y.some(v => v != null))), ylo: 0, unit: ku('Lmm'), dec: 2, sync: true, tipTitle: tip });
    C.chart(q('#layer-K'), { h: 110, series: [{ n: 'K, millionths', c: '--s1', x, y: d.K.map(v => 1e6 * Math.max(v, 0)) }].concat(d.limits.map(v => ({ n: fmt(1e6 * v, 1), c: '--s7', x: [x[0], x[x.length - 1]], y: [1e6 * v, 1e6 * v], dash: '5 4' }))), ylo: 0, unit: '', dec: 1, xlab: 'x, mm from throat', sync: true, tipTitle: tip });
  };
  C.CARDS = Object.assign(C.CARDS || {}, { layer });          // tests/cae_cards.js runs it by name
  setTimeout(() => {
    const S = ST.cooling, h0 = S.html, u0 = S.update;
    S.html = function () { return h0.apply(this, arguments).replace('</div><div class="side">', () => card('sec-layer', 'gas-layer', 'Boundary layer on the wall', 'thickness to scale, and where the flow accelerates', '<div id="layerBody"></div>', '<span class="unv" title="Bands from heated air in one nozzle">Unvalidated</span>') + '</div><div class="side">'); };
    S.update = function () { const r = u0.apply(this, arguments); if (engine.cfg) { try { layer(); } catch (e) { console.error(e); } } return r; };
  }, 0);
})(CAE);
