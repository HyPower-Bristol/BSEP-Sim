// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE, cooling: thickness of the gas boundary layer drawn on the wall, and the acceleration of the flow (task layer, bsep_sim.heat.layer). Docs: docs/models/heat-layer.md. */
(function (C) {
  const { q, H, GL, card, emptyMsg, busyNote } = C, ST = C.STAGE, cfg = () => engine.cfg || {};
  const layer = () => {
    const host = q('#layerBody'); if (!host) return;
    if (!(cfg().cooling || []).length) { host.innerHTML = '<div class="hint">Needs a cooling circuit for the wall temperatures.</div>'; return; }
    const t = C.task('layer', 'layer', {}, { run: true, label: 'Boundary layer', stage: 'cooling' }), d = t && t.d;
    if (!d) { host.innerHTML = t && t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : emptyMsg('Calculating') + busyNote(t); return; }
    const S = d.summary, mm = v => (v == null ? 'not known' : kd('Lmm', v, 3)), e = v => v.toExponential(1).replace('e', ' x 10^').replace('+', ''), from = v => (v == null ? 'nowhere here' : 'from x = ' + kd('Lmm', v, 1) + ' ' + ku('Lmm') + ' on');
    const rows = [['Thickness at the throat, ' + ku('Lmm'), mm(S.delta_throat)], ['Largest thickness before it, ' + ku('Lmm'), mm(S.delta_max)], ['Thickness at the exit, ' + ku('Lmm'), mm(S.delta_exit)], ['Largest acceleration K', e(S.K_max)],
    ];
    const lim = v => fmt(1e6 * v, 1), bands = ['K up to ' + lim(d.limits[0]), lim(d.limits[0]) + ' to ' + lim(d.limits[1]), 'above ' + lim(d.limits[1])], where = ['', from(S.x_above[0]), from(S.x_above[1])];
    host.innerHTML = '<table class="ot">' + rows.map(r => '<tr><td>' + r[0] + '</td><td class="n">' + r[1] + '</td></tr>').join('') + '</table><table class="ot"><tr><th>Largest K upstream, millionths</th><th>Measured heat flux over this model, heated air</th><th></th></tr>' + bands.map((b, i) => '<tr><td>' + b + '</td><td class="n">' + fmt(S.measured[i], 2) + '</td><td>' + where[i] + '</td></tr>').join('') + '</table>'
      + S.not_cooled.map(w => '<div class="hint">No jacket from x = ' + kd('Lmm', w[0], 0) + ' to ' + kd('Lmm', w[1], 0) + ' ' + ku('Lmm') + '. The layer is not shown there, and its wall temperature is assumed for what lies downstream (nearest cooled station, or a straight line between two jackets).</div>').join('') + '<div id="layer-key" class="key2"></div><div id="layer-r"></div><div id="layer-K"></div><div class="hint">' + H(d.note) + '.</div>';
    const x = d.x.map(v => 1e3 * v), L = v => KIND.Lmm.to(v), tip = v => 'x ' + kd('Lmm', v / 1e3, 1) + ' ' + ku('Lmm'), by = k => d.r.map((r, i) => (d.band[i] === k && d.cooled[i] ? L(r - d.delta[i]) : null)), names = bands.map((b, i) => 'Edge, ' + b + (i ? '' : ' millionths')).concat('Edge, not compared'), col = ['--s1', '--s4', '--crit', '--s7'], edges = names.map((n, k) => ({ n, c: col[k], x, y: by(k), label: false })).filter(s => s.y.some(v => v != null));
    q('#layer-key').innerHTML = edges.map(s => '<span><i style="background:var(' + s.c + ')"></i>' + H(s.n) + '</span>').join('');
    C.chart(q('#layer-r'), { h: 190, series: [{ n: 'Wall', c: '--s2', x, y: d.r.map(L) }].concat(edges), ylo: 0, unit: ku('Lmm'), dec: 2, sync: true, tipTitle: tip });
    C.chart(q('#layer-K'), { h: 110, series: [{ n: 'K, millionths', c: '--s1', x, y: d.K.map(v => 1e6 * Math.max(v, 0)) }].concat(d.limits.map(v => ({ n: fmt(1e6 * v, 1), c: '--s7', x: [x[0], x[x.length - 1]], y: [1e6 * v, 1e6 * v], dash: '5 4' }))), ylo: 0, unit: '', dec: 1, xlab: 'x, ' + ku('Lmm') + ' from throat', sync: true, tipTitle: tip });
  };
  C.branch('4.16', { act: { label: 'Save as CSV', run: () => { const d = C.taskData('layer'); saveText(csvOf(['x_m', 'r_m', 'thickness_m', 'K'], d.x.map((v, i) => [v, d.r[i], d.delta[i], d.K[i]])), 'boundary-layer.csv'); }, off: () => (C.taskData('layer') ? '' : 'No result yet') },
    key: () => { const d = C.taskData('layer'), v = d && d.summary.delta_throat; return v == null ? '' : kd('Lmm', v, 3) + ' ' + ku('Lmm'); } });
  C.CARDS = Object.assign(C.CARDS || {}, { layer });          // tests/cae_cards.js runs it by name
  setTimeout(() => {
    const S = ST.cooling, h0 = S.html, u0 = S.update;
    S.html = function () { return h0.apply(this, arguments).replace('</div><div class="side">', () => card('sec-layer', 'gas-layer', 'Boundary layer on the wall', 'thickness to scale, and where the flow accelerates', '<div id="layerBody"></div>', '<span class="unv" title="Bands from heated air in one nozzle">Unvalidated</span>') + '</div><div class="side">'); };
    S.update = function () { const r = u0.apply(this, arguments); if (engine.cfg) { try { layer(); } catch (e) { console.error(e); } } return r; };
  }, 0);
})(CAE);
