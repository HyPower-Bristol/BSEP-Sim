// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the Ports and header size card of the Feed page: port count and header side of the ring at the jacket inlet for even channel flows, both rings
   together, from the 'manifold_optimise' task (bsep_sim/optimise/ring.py, docs/models/manifold-optimise.md). */
(function (C) {
  const { q, H, GL, A, card } = C, mx = C.mx, pct = v => fmt(100 * v, 2) + ' %', mm = v => kd('Lmm', v, 2);
  const S = () => (A.ring = A.ring || { goal: 'even', ports: 2, out: null, vol: null, spread: null, side: null, outlet: null, asked: null });
  const box = (k, v, ph, w) => '<input class="txt" style="width:' + (w || 56) + 'px;text-align:right" data-rg="' + k + '" value="' + (v == null ? '' : H(v)) + '" placeholder="' + (ph || '') + '" aria-label="' + k + '">';
  const upTo = n => Array.from({ length: n }, (_, i) => i + 1), man = () => (((engine.cfg.cooling || [])[0] || {}).manifold || null);
  const params = () => { const s = S(), p = { goal: s.goal, ports: upTo(s.ports) }; if (man() && s.out) p.ports_out = upTo(s.out); if (s.vol) p.volume_max_cm3 = s.vol; if (s.spread) p.spread_max_pct = s.spread; if (s.side) p.side_max_mm = s.side * 1e3; return p; };
  const ST_ = { pass: 'pass', fail: 'fail', 'NOT CHECKED': 'need' }, WORD = { pass: 'Pass', fail: 'Fail', 'NOT CHECKED': 'Not checked' };
  const M = C.ringCard = {
    html: () => card('sec-ring', 'ring-optimise', 'Ports and header size', 'even flow to the cooling channels, both rings together', '<div id="rgIn"></div><div class="two" id="rgCh" hidden><div id="ch-rgs"></div><div id="ch-rgp"></div></div><div id="rgOut"></div>'),
    draw() {
      const i = q('#rgIn'), o = q('#rgOut'), ch = q('#rgCh'); if (!i) return; const k = (engine.cfg.cooling || [])[0], s = S(), a = document.activeElement, t = A.tk['ring-opt'];
      if (!k) { i.innerHTML = '<div class="empty">This engine has no cooling jacket.</div>'; o.innerHTML = ''; ch.hidden = true; return; }
      if (!(a && a.closest('#rgIn') && a.tagName === 'INPUT')) i.innerHTML = '<div class="act"><label>Find <select data-rg="goal"><option value="even"' + (s.goal === 'even' ? ' selected' : '') + '>the most even flow</option><option value="small"' + (s.goal === 'small' ? ' selected' : '') + '>the smallest ring</option></select></label><label>Inlet ports up to ' + box('ports', s.ports, '', 36) + '</label>'
        + (man() ? '<label>Outlet ports up to ' + box('out', s.out, 'as now', 50) + '</label>' : '') + '<label>Largest volume ' + box('vol', s.vol, 'as now') + ' mL</label><label>Largest spread ' + box('spread', s.spread, s.goal === 'small' ? 'as now' : 'none') + ' %</label><label>Largest side ' + box('side', s.side == null ? null : +KIND.Lmm.to(s.side).toPrecision(5), 'none') + ' ' + ku('Lmm') + '</label><button class="bt sm def mainact" id="rgRun">Find the ring</button><span class="rg fail" role="alert" id="rgErr"></span></div>';
      if (t && t.busy) { o.innerHTML = C.progBox('manifold_optimise', 'Ring, about 30 s'); ch.hidden = true; return; }
      if (t && t.err) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; ch.hidden = true; return; }
      const d = t && t.d; ch.hidden = !d; if (!d) { o.innerHTML = ''; return; }
      const now = C.fresh('ring-opt', params()), b = d.best, two = d.outlet != null, bad = d.checks.some(c => c.status === 'fail'), cs = [...new Set(d.curve.map(c => c.ports))], CO = ['--s1', '--s2', '--s3', '--s4', '--s5'], top = 5 * Math.max(d.start.spread, d.limits.spread || 0);
      const line = (key, f) => cs.map((n, j) => { const l = d.curve.filter(c => c.ports === n && c.spread <= top); return { n: n + (n === 1 ? ' port' : ' ports'), c: CO[j % 5], x: l.map(c => KIND.Lmm.to(c.side)), y: l.map(c => f(c[key])) }; }), vl = [{ x: KIND.Lmm.to(b.side), label: d.better ? 'chosen' : 'now' }];
      C.chart(q('#ch-rgs'), { series: line('spread', v => 100 * v), right: 64, xlab: 'header side, ' + ku('Lmm'), unit: 'flow spread, %', dec: 2, zero: true, h: 170, vlines: vl, tipTitle: v => fmt(v, 2) + ' ' + ku('Lmm') });
      C.chart(q('#ch-rgp'), { series: line('volume', v => v * 1e6), right: 64, xlab: 'header side, ' + ku('Lmm'), unit: 'volume, mL', dec: 1, zero: true, h: 170, vlines: vl, tipTitle: v => fmt(v, 2) + ' ' + ku('Lmm') });
      const row = (n, r, c) => ({ cls: c ? 'sel' : '', cells: r.feasible === false ? [n, r.ports + (two ? ' + ' + r.ports_out : ''), H(r.reason), '', '', ''] : [n, r.ports + (two ? ' + ' + (r.ports_out || d.outlet.n_ports) : ''), mm(r.side), fmt(r.volume * 1e6, 1), pct(r.spread), kd('P', r.port_total, 2)] });
      o.innerHTML = (now ? '' : '<div class="hint">Inputs changed since this run</div>')
        + '<div class="tm-scroll" style="overflow-x:auto">' + mx.table(['Ring', two ? 'Ports in + out' : 'Ports', 'Side<br>' + ku('Lmm'), 'Volume<br>mL', 'Flow spread', 'Port p above exit<br>' + ku('P')], [row('Now', d.start)].concat(d.designs.map(r => row('Best of its count', r)), [d.better ? row('Chosen', b, 1) : { cls: 'sel', cells: ['Chosen', 'the ring as it is', '', '', '', ''] }])) + '</div>'
        + mx.table(['Check', 'Result'], d.checks.map(c => ['<span>' + H(c.name) + '<div class="hint">' + H(c.detail) + '</div></span>', '<span class="tm-st">' + GL[ST_[c.status]] + ' ' + WORD[c.status] + '</span>']))
        + '<ul class="flagl"><li>UNVALIDATED. The 1-D model has no port jet. On the demo engine the spread in 3-D flow is about four times as large</li></ul>'
        + (d.better && now && !bad ? '<div class="act">' + (man() ? '' : '<label>Outlet header side ' + box('outlet', s.outlet == null ? null : +KIND.Lmm.to(s.outlet).toPrecision(5), 'needed') + ' ' + ku('Lmm') + '</label>') + '<button class="bt sm def" id="rgUse">Use in the design</button><span class="hint" id="rgMsg">' + (man() ? '' : 'The outlet ring gets as many ports as the inlet. Find the ring again to check both together.') + '</span></div>' : d.better && bad ? '<div class="hint">A check fails, so this ring is not offered for the design.</div>' : '');
    }
  };
  document.addEventListener('change', e => {
    const k = e.target.dataset && e.target.dataset.rg; if (!k) return; const s = S(), v = e.target.value.trim(), x = num(v); if (k === 'goal') { s.goal = v; M.draw(); return; }
    const count = k === 'ports' || k === 'out', ok = (v === '' && k !== 'ports') || (isNum(x) && x > 0 && (!count || (Number.isInteger(x) && x <= 12))); e.target.classList.toggle('bad', !ok); if (q('#rgErr')) q('#rgErr').textContent = ok ? '' : count ? 'Ports: a whole number from 1 to 12.' : 'Give a number above zero.'; if (!ok) return;
    s[k] = v === '' ? null : k === 'side' || k === 'outlet' ? KIND.Lmm.from(x) : x; if (k !== 'outlet') setTimeout(() => M.draw(), 0);
  });
  const find = () => { if (document.querySelector('#rgIn .bad')) return; C.task('ring-opt', 'manifold_optimise', params(), { run: true, label: 'Ring, ports and size', stage: 'feed', done: () => M.draw() }); M.draw(); }, tk = () => A.tk['ring-opt'];
  C.branch('7.8/ring', { about: () => 'Port count and header side for the most even flow or the smallest ring', act: { label: 'Find the ring', doing: 'Working', run: find, cancel: () => engine.cancel('manifold_optimise'), busy: () => !!(tk() && tk().busy), off: () => ((engine.cfg.cooling || []).length ? '' : 'This engine has no cooling jacket') },
    key: () => { const d = (tk() || {}).d; return d ? d.best.ports + (d.best.ports === 1 ? ' port, ' : ' ports, ') + mm(d.best.side) + ' ' + ku('Lmm') : ''; },
    st: () => { const t = tk(), d = t && t.d; if (!t || t.busy) return ['idle', '']; if (t.err) return ['fail', H(t.err)]; if (!C.fresh('ring-opt', params())) return ['stale', 'Inputs changed since this run']; const f = d.checks.filter(c => c.status === 'fail'), u = d.checks.filter(c => c.status === 'NOT CHECKED'); return f.length ? ['fail', f[0].name + ' fails'] : u.length ? ['warn', u.length + ' of ' + d.checks.length + ' NOT CHECKED'] : ['pass', 'Every check of the ring passes']; } });
  document.addEventListener('click', e => {
    if (e.target.closest('#rgRun')) find();
    if (e.target.closest('#rgUse')) {
      const d = (A.tk['ring-opt'] || {}).d, s = S(); if (!d) return;
      if (man()) engine.edit(d.changes);
      else { if (!s.outlet) { q('#rgMsg').textContent = 'Enter the outlet header side.'; return; } const m = {}; Object.keys(d.changes).forEach(k => { m[k.split('.').pop()] = d.changes[k]; }); engine.edit('cooling.0.manifold', Object.assign(m, { outlet_area: s.outlet * s.outlet, outlet_dh: s.outlet, ports_out: d.best.ports })); }
      C.noteChange(); C.log('The jacket inlet ring now has ' + d.best.ports + (d.best.ports === 1 ? ' port' : ' ports') + ' and a header side of ' + mm(d.best.side) + ' ' + ku('Lmm') + '.', 'k'); C.pageRefresh();
    }
  });
})(CAE);
