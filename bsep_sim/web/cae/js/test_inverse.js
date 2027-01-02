// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE Test mode, two more cards of T9 Test data: heat flux at the hot wall from thermocouples in it, and flows and c* efficiency through the burn.
   Tasks: testdata_heatflux, testdata_filter (bsep_sim/data/inverse.py, kalman.py, docs/models/inverse-heat-flux.md). */
(function (C) {
  const { q, H, GL, A, SY } = C, TM = C.TM, W = {}, F = {};
  const flags = l => (l && l.length ? '<ul class="flagl">' + l.map(f => '<li>' + H(C.unitText(f)) + '</li>').join('') + '</ul>' : '');
  const reset = () => { Object.assign(W, { tc: {}, mat: 'IN718', far: '', r: null, L: null, h: null, Tc: null, last: null, msg: '' }); Object.assign(F, { inj: false, last: null }); }; reset();
  const names = () => Object.entries((TM.td.map || {}).thermocouples || {}).filter(x => !x[1].coolant).map(x => x[0]);
  const row = n => { if (!W.tc[n]) { const e = TM.td.wall && TM.td.wall.depths[n]; W.tc[n] = { on: true, d: e == null ? null : e, lag: e == null ? null : 0 }; } return W.tc[n]; };
  const box = (id, v, k, ph, w) => '<input class="txt" style="width:' + (w || 60) + 'px;text-align:right" data-iv="' + id + '" data-k="' + (k || '') + '" value="' + (v == null ? '' : +(k ? KIND[k].to(v) : v).toPrecision(5)) + '" placeholder="' + (ph || '') + '" aria-label="' + H(id) + '">' + (k ? ' ' + ku(k) : '');
  const inputs_ = () => {
    const l = names(), sel = (id, list, cur) => '<select data-iv="' + id + '">' + list.map(x => '<option value="' + H(x[0]) + '"' + (x[0] === cur ? ' selected' : '') + '>' + H(x[1]) + '</option>').join('') + '</select>';
    if (!l.length) return '<div class="empty">The channel map has no wall thermocouple.</div>';
    return '<table class="q tm-chk"><tr class="gh"><th>Thermocouple</th><th>Depth from the hot wall</th><th>Time constant of the junction</th></tr>' + l.map((n, i) => { const c = row(n); return '<tr><td class="sy"><label><input type="checkbox" data-iv="on.' + i + '"' + (c.on ? ' checked' : '') + '> ' + H(n) + '</label></td><td>' + box('d.' + i, c.d, 'Lmm', 'needed') + '</td><td>' + box('lag.' + i, c.lag == null ? null : c.lag * 1e3, '', 'not known') + ' ms</td></tr>'; }).join('') + '</table>'
      + '<div class="act">Material ' + sel('mat', ((TM.td.look || {}).liners || ['IN718']).map(x => [x, x.replace(/_/g, ' ')]), W.mat) + ' Wall radius ' + box('r', W.r, 'Lmm', 'flat') + '</div><div class="act">Far side of the wall ' + sel('far', [['', 'not known'], ['insulated', 'insulated'], ['coolant', 'coolant']], W.far)
      + (W.far ? ' Thickness ' + box('L', W.L, 'Lmm', 'needed') : '') + (W.far === 'coolant' ? ' Coefficient ' + box('h', C.uv(W.h, 'W/(m² K)'), '', 'needed') + ' ' + C.uu('W/(m² K)') + ' Temperature ' + box('Tc', W.Tc, 'T', 'needed') : '') + '</div>'
      + '<div class="act"><button class="bt sm def" id="ivRun">Work out the heat flux</button><span class="hint" id="ivMsg">' + H(W.msg) + '</span></div>';
  };
  const wp = () => {
    const l = names().filter(n => row(n).on), gap = []; if (!l.length) gap.push('a thermocouple'); l.forEach(n => { if (row(n).d == null) gap.push('the depth of ' + n); }); if (W.far && W.L == null) gap.push('the wall thickness'); if (W.far === 'coolant' && (W.h == null || W.Tc == null)) gap.push('the coefficient and temperature of the coolant');
    if (gap.length) return 'Enter ' + gap.join(', ') + '.'; const p = Object.assign(TM.tdParams(), { tcs: l.map(n => Object.assign({ name: n, depth: row(n).d }, row(n).lag == null ? {} : { lag: row(n).lag })), material: W.mat }); if (W.r != null) p.radius = W.r; if (W.far) { p.thickness = W.L; p.far = W.far === 'coolant' ? [W.h, W.Tc] : 'insulated'; } return p;
  };
  const checks = l => (l.length ? TM.standTable(['Check', 'Result', 'By hand', 'Ratio'], l.map(k => ['<span title="' + H(k.method) + '">' + H(k.quantity) + '</span>', k.sim > 1e4 ? fmt(k.sim / 1e6, 3) + ' MW/m²' : sig(k.sim, 4), k.sim > 1e4 ? fmt(k.hand / 1e6, 3) + ' MW/m²' : sig(k.hand, 4), fmt(k.ratio, 3)])) : '');
  const bad = t => '<div class="banner">' + GL.need + '<span>' + H(String(t.err).replace(/^[A-Za-z_.]+: /, '')) + '</span></div>';
  const flux = () => {
    const o = q('#ivOut'); if (!o) return; const t = W.last ? TM.get('t9flux', W.last) : null; if (!t) { o.innerHTML = ''; return; } if (t.err) { o.innerHTML = bad(t); return; } if (!t.d) { o.innerHTML = C.waitBox(GL.running + ' Working back to the hot wall'); return; }
    const d = t.d, s = 2 * d.sigma / 1e6; o.innerHTML = (t.old ? '<div class="banner stl">' + GL.stale + '<span>Inputs have changed since this run.</span></div>' : '')
      + TM.ro('', [['Peak heat flux', fmt(d.peak / 1e6, 2) + ' ± ' + sig(s, 2), 'MW/m²', 'inverse-heat-flux', 'solve'], ['Lowest time constant that is resolved', sig(1e3 * d.tau, 2), 'ms', 'inverse-resolution', 'solve'], ['Peak hot wall', kd('T', Math.max(...d.T_hot), 0), ku('T'), 'inverse-heat-flux', 'solve'], ['Future steps', d.steps + ' of ' + sig(1e3 * d.dt, 2), 'ms', 'inverse-heat-flux', 'solve']])
      + '<div id="ivQ"></div><div id="ivT"></div><div class="act"><button class="bt sm" id="ivCsv">Export CSV</button></div>' + checks(d.checks) + flags(d.flags);
    const y = d.q.map(v => v / 1e6), x = { xlo: d.t[0], xhi: d.t[d.t.length - 1], ml: 60, right: 124 }; C.chart(q('#ivQ'), Object.assign({ h: 190, unit: 'MW/m²', dec: 1, series: [{ n: '+2σ', c: '--axis', x: d.t, y: y.map(v => v + s), w: 0.8, label: false }, { n: '−2σ', c: '--axis', x: d.t, y: y.map(v => v - s), w: 0.8, label: false }, { n: 'Heat flux', c: '--s1', x: d.t, y, w: 1.5 }], tipTitle: v => 't ' + fmt(v, 3) + ' s' }, x));
    const tr = ((TM.get('t9read', TM.td.last) || {}).d || {}).series || {}; C.chart(q('#ivT'), Object.assign({ h: 170, unit: ku('T'), dec: 0, xlab: 'Time in the file, s', series: [{ n: 'Hot wall', c: '--s2', x: d.t, y: d.T_hot.map(v => KIND.T.to(v)), w: 1.5 }].concat(names().filter(n => tr[n]).map((n, i) => ({ n, c: ['--s3', '--s4', '--s5'][i % 3], x: tr[n].t, y: tr[n].v.map(v => (v == null ? null : KIND.T.to(v))), w: 1.1 }))), tipTitle: v => 't ' + fmt(v, 3) + ' s' }, x));
  };
  const filt = () => {
    const o = q('#kfOut'); if (!o) return; const t = F.last ? TM.get('t9filt', F.last) : null; if (!t) { o.innerHTML = ''; return; } if (t.err) { o.innerHTML = bad(t); return; } if (!t.d) { o.innerHTML = C.waitBox(GL.running + ' Filtering the burn'); return; }
    const d = t.d, n = d.t.length, mid = Math.floor(n / 2); o.innerHTML = (t.old ? '<div class="banner stl">' + GL.stale + '<span>Inputs have changed since this run.</span></div>' : '')
      + TM.ro('', [[SY.cs + ' efficiency, middle of the burn', fmt(d.eta[mid], 4) + ' ± ' + sig(2 * d.sd_eta[mid], 2), '', 'fire-filter', 'solve'], ['Efficiency followed within', sig(1e3 * d.tau_eta, 2), 'ms', 'fire-filter', 'solve'], ['Flows followed within', sig(1e3 * d.tau_flow, 2), 'ms', 'fire-filter', 'solve']]) + '<div id="kfE"></div><div id="kfM"></div><div class="act"><button class="bt sm" id="kfCsv">Export CSV</button></div>' + checks(d.checks) + flags(d.flags);
    const x = { xlo: d.t[0], xhi: d.t[n - 1], ml: 60, right: 124, tipTitle: v => 't ' + fmt(v, 3) + ' s' }; C.chart(q('#kfE'), Object.assign({ h: 170, unit: '', dec: 3, series: [{ n: '+2σ', c: '--axis', x: d.t, y: d.eta.map((v, i) => v + 2 * d.sd_eta[i]), w: 0.8, label: false }, { n: '−2σ', c: '--axis', x: d.t, y: d.eta.map((v, i) => v - 2 * d.sd_eta[i]), w: 0.8, label: false }, { n: 'c* efficiency', c: '--s1', x: d.t, y: d.eta, w: 1.5 }] }, x));
    C.chart(q('#kfM'), Object.assign({ h: 150, unit: ku('M'), dec: 3, xlab: 'Time in the file, s', series: [{ n: 'Oxidiser flow', c: '--s2', x: d.t, y: d.mdot_ox.map(v => KIND.M.to(v)), w: 1.4 }, { n: 'Fuel flow', c: '--s3', x: d.t, y: d.mdot_fuel.map(v => KIND.M.to(v)), w: 1.4 }] }, x));
  };
  TM.tdMore = {
    reset, html: () => TM.card('sec-tdflux', 'inverse-heat-flux', 'Heat flux at the hot wall', 'from thermocouples inside the wall', '<div id="ivIn"></div><div id="ivOut"></div>') + TM.card('sec-tdfilt', 'fire-filter', 'Flows and c* efficiency through the burn', 'filtered from the pressure and feed readings', '<div id="kfIn"></div><div id="kfOut"></div>'),
    update() { const i = q('#ivIn'), a = document.activeElement; if (!i) return; if (!(a && a.closest && a.closest('#ivIn') && a.tagName === 'INPUT')) i.innerHTML = inputs_(); const ch = (TM.td.map || {}).channels || {}; q('#kfIn').innerHTML = '<div class="act"><button class="bt sm def" id="kfRun">Filter the burn</button>' + (ch.p_ox_manifold || ch.p_fuel_manifold ? '<label><input type="checkbox" data-iv="inj"' + (F.inj ? ' checked' : '') + '> use the injector pressures</label>' : '') + '<span class="hint" id="kfMsg"></span></div>'; flux(); filt(); }
  };
  const on = () => A.mode === 'test' && A.node === 'T9';
  document.addEventListener('change', e => {
    const id = e.target.dataset && e.target.dataset.iv; if (!on() || !id) return; const [k, i] = id.split('.'), v = e.target.value.trim(), kk = e.target.dataset.k, x = v === '' ? null : num(v), c = i == null ? null : row(names()[+i]);
    if (k === 'inj') { F.inj = e.target.checked; return; } if (k === 'on') c.on = e.target.checked; else if (k === 'mat') W.mat = v; else if (k === 'far') W.far = v; else { const ok = x === null || (isNum(x) && (k === 'lag' ? x >= 0 : x > 0 || k === 'Tc')); e.target.classList.toggle('bad', !ok); if (!ok) return; const y = x === null ? null : kk ? KIND[kk].from(x) : k === 'h' ? C.si(x, 'W/(m² K)') : x; if (k === 'd') c.d = y; else if (k === 'lag') c.lag = y == null ? null : y / 1e3; else W[k] = y; }
    if (k === 'far') q('#ivIn').innerHTML = inputs_(); flux();
  });
  document.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!on() || !b) return; const T = TM.td;
    if (b.id === 'ivRun') { const p = wp(); W.msg = typeof p === 'string' ? p : ''; q('#ivMsg').textContent = W.msg; if (W.msg) return; W.last = p; TM.run('t9flux', 'testdata_heatflux', p, 'Heat flux at the wall'); flux(); }
    if (b.id === 'kfRun') { const c = T.map.channels, gap = [['pc', 'chamber pressure'], ['mdot_ox', 'oxidiser flow'], ['mdot_fuel', 'fuel flow']].filter(x => !c[x[0]] && !(F.inj && c[x[0].replace('mdot', 'p') + '_manifold'])).map(x => x[1]); q('#kfMsg').textContent = gap.length ? 'The channel map has no ' + gap.join(', ') + '.' : ''; if (gap.length) return; F.last = Object.assign(TM.tdParams(), F.inj ? { injector: true } : {}); TM.run('t9filt', 'testdata_filter', F.last, 'Flows and efficiency'); filt(); }
    const csv = (d, cols, name) => saveText('# file: ' + T.path.split('/').pop().replace(/,/g, ' ') + '\n' + cols.map(c => c[0]).join(',') + '\n' + d.t.map((_, i) => cols.map(c => +(+c[1][i]).toPrecision(8)).join(',')).join('\n') + '\n', name);
    if (b.id === 'ivCsv') { const d = TM.get('t9flux', W.last).d; csv(d, [['t [s]', d.t], ['heat flux [W/m2]', d.q], ['2 sigma [W/m2]', d.t.map(() => 2 * d.sigma)], ['hot wall [K]', d.T_hot]], 'heat_flux.csv'); }
    if (b.id === 'kfCsv') { const d = TM.get('t9filt', F.last).d; csv(d, [['t [s]', d.t], ['oxidiser flow [kg/s]', d.mdot_ox], ['fuel flow [kg/s]', d.mdot_fuel], ['c* efficiency', d.eta], ['2 sigma of the efficiency', d.sd_eta.map(v => 2 * v)]], 'fire_filter.csv'); }
  });
})(CAE);
