// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the Jacket manifold card of the Feed page: the smallest ring that keeps the channel flows even, from the 'manifold_shape' task
   (bsep_sim/feed/manifold.py, docs/models/manifold-shape.md). */
(function (C) {
  const { q, H, rTable, card } = C, mx = C.mx, { at, inp, sel } = C.fsKit, P = 'manifold_shape.';
  const mm = v => (v == null ? '-' : kd('Lmm', v, 2)), ml = v => (v == null ? '-' : fmt(v * 1e6, 2)), pct = v => fmt(100 * v, 1) + ' %';
  const M = C.manifoldCard = {
    html: () => card('sec-manifold', 'manifold-shape', 'Jacket ring manifold', 'smallest ring with even flow to the cooling channels', '<div id="mfIn"></div><div class="two" id="mfCh" hidden><div id="ch-mfm"></div><div id="ch-mfs"></div></div><div id="mfOut"></div>'),
    draw() {
      const i = q('#mfIn'), o = q('#mfOut'), ch = q('#mfCh'); if (!i) return; const g = engine.cfg.manifold_shape, k = (engine.cfg.cooling || [])[0]; C.needCard('sec-manifold', !k); if (!C.cardShown('sec-manifold')) return;
      const off = t => { i.innerHTML = t; o.innerHTML = ''; ch.hidden = true; };
      if (!k) return off('<div class="empty">This engine has no cooling jacket.</div>');
      if (!g) return off(mx.startBox('The ring that feeds the channels from one or more ports. Size the ring and this page shows', ['Flow of each channel round the ring, against the mean', 'Section of the ring from a port to midway, tapered or constant', 'Smallest ring for each number of ports'], '<button class="bt sm def mainact" id="mfAdd">Size the ring</button>'));
      const a = document.activeElement, own = g.side_port != null;
      if (!(a && a.closest('#mfIn') && a.dataset.fp)) i.innerHTML = '<div class="act"><label>Ring ' + sel(P + 'ring', { inlet: 'Inlet', outlet: 'Outlet' }) + '</label><label>Flow spread ' + inp(P + 'target', 'pct') + '</label>'
        + '<label>Side from ' + inp(P + 'side_min', 'Lmm') + '</label><label>to ' + inp(P + 'side_max', 'Lmm') + '</label><label>Ports up to ' + inp(P + 'ports_max', '', { w: 36 }) + '</label></div>'
        + (own ? '<div class="act"><label>Side at a port ' + inp(P + 'side_port', 'Lmm') + '</label><label>midway ' + inp(P + 'side_end', 'Lmm', { opt: 1, ph: 'same' }) + '</label><label>Ports ' + inp(P + 'ports', '', { w: 36 }) + '</label><button class="bt sm mainact" id="mfFind">Size the ring</button></div>' : '');
      const r = mx.auto('manifold-shape', 'manifold_shape', {}, 'Jacket manifold', 'feed'), d = r.t && r.t.err ? null : r.d; ch.hidden = !(d && d.shape);
      if (!d) { o.innerHTML = mx.note(Object.assign({}, r, { d: null })); return; }
      if (d.shape) {
        const s = d.shape, dash = ['', '5 4', '2 3', '8 3', '1 2'];
        C.chart(q('#ch-mfm'), { series: s.cases.map((c, j) => ({ n: 'γ = ' + c.gamma, c: j ? '--s3' : '--s1', dash: dash[j], x: s.channel_angle, y: c.m })), xlab: 'channel angle, deg', xlo: 0, xhi: 360, unit: 'flow / mean', dec: 3, h: 170, tipTitle: v => fmt(v, 0) + ' deg' });
        C.chart(q('#ch-mfs'), { series: [{ n: 'Side', c: '--s2', x: s.angle, y: s.side.map(v => KIND.Lmm.to(v)) }], xlab: 'angle, deg', xlo: 0, xhi: 360, unit: ku('Lmm'), dec: 1, zero: true, h: 170, tipTitle: v => fmt(v, 0) + ' deg' });
      }
      o.innerHTML = (d.shape ? '<div class="hint">' + d.shape.cases.map((c, j) => 'γ ' + c.gamma + (j ? ' green' : ' blue')).slice(0, 2).join(', ') + '. γ: share of the ring speed the channel flow keeps</div>' + this.ring(d, own) : '') + (d.options.length ? '<div class="sub2">Smallest ring for ' + pct(d.target) + '</div>' + mx.table(['Ports', 'Tapered<br>' + ku('Lmm'), 'mL', 'Constant<br>' + ku('Lmm'), 'mL'], d.options.map(x => [x.ports, x.side_port == null ? '-' : mm(x.side_port) + ' to ' + mm(x.side_end), ml(x.volume), mm(x.constant_side), ml(x.constant_volume)])) : '')
        + (d.checks.length ? mx.table(['Check', 'Model', 'Check value', 'Ratio'], d.checks.map(c => ['<span title="' + H(c.method) + '">' + H(c.quantity) + '</span>', fmt(100 * c.sim, 2) + ' %', fmt(100 * c.hand, 2) + ' %', fmt(c.ratio, 3)])) : '') + this.against(d.pressure_3d || []) + mx.flags(d.flags);
    },
    against(rows) {                                                        // the 1-D model beside 3-D flow, a missed limit stays in sight
      return rows.length ? '<div class="sub2">Port pressure of the model against 3-D flow</div>' + mx.table(['Ring', '3-D above<br>model', 'Limit', 'Result'], rows.map(r => ['<span>' + H(r.ring) + '<div class="hint">' + H(r.why) + '</div></span>', '+' + pct(r.over), pct(r.limit),
        '<span class="tm-st">' + C.GL[r.status === 'pass' ? 'pass' : 'fail'] + ' ' + (r.status === 'pass' ? 'Pass' : 'Failed') + '</span>'])) : '';
    },
    ring(d, own) {
      const s = d.shape;
      return rTable('Ring', [['Flow spread, max less min', pct(s.spread), '', 'manifold-spread'], ['Side at a port', mm(s.side_port), ku('Lmm'), 'manifold-shape', own ? 'fixed' : 'solve'], ['Side midway', mm(s.side_end), ku('Lmm'), 'manifold-shape', own ? 'fixed' : 'solve'], ['Ports', s.ports, '', 'manifold-shape', own ? 'fixed' : 'solve'],
        ['First port from a channel', fmt(s.port_angle, 1), 'deg', 'manifold-shape'], ['Volume', ml(s.volume), 'mL', 'manifold-shape'], ['Speed beside a port', fmt(s.v_port, 1), 'm/s', 'manifold-spread']])
        + '<div class="act">' + (own ? '' : '<button class="bt sm" id="mfKeep">Edit this ring</button>') + '<button class="bt sm" id="mfCsv">Save the section, CSV</button></div>';
    },
    data() { const t = C.A.tk['manifold-shape']; return t && t.d; }
  };
  const edit = o => { engine.edit(o); C.noteChange(); M.draw(); }, block = () => engine.cfg.manifold_shape;
  /* the smallest ring for the spread that is asked: a new block, or the entered sides taken out again */
  const size = () => (block() ? edit({ [P + 'side_port']: null, [P + 'side_end']: null }) : edit({ manifold_shape: { ring: 'inlet', target: 0.02, side_min: 0.0015, side_max: 0.015, ports_max: 2, ports: 1, gammas: [0, 1] } }));
  C.branch('7.8', { act: { label: 'Size the ring', doing: 'Sizing', run: size, cancel: () => engine.cancel('manifold_shape'), busy: () => !!(block() && C.A.tk['manifold-shape'] && C.A.tk['manifold-shape'].busy), off: () => (!(engine.cfg.cooling || []).length ? 'This engine has no cooling jacket' : block() && block().side_port == null ? 'This is the smallest ring for the spread that is asked' : '') },
    key: () => { const d = block() && C.taskData('manifold-shape'); return d && d.shape ? mm(d.shape.side_port) + ' ' + ku('Lmm') : ''; }, st: C.runState(['manifold-shape'], block) });
  document.addEventListener('change', e => { const f = e.target.dataset && e.target.dataset.fp; if (f && f.startsWith(P)) M.draw(); });
  document.addEventListener('click', e => {
    if (e.target.closest('#mfAdd')) size();
    const d = M.data();
    if (e.target.closest('#mfKeep') && d && d.shape) edit({ [P + 'side_port']: +d.shape.side_port.toPrecision(4), [P + 'side_end']: +d.shape.side_end.toPrecision(4), [P + 'ports']: d.shape.ports });
    if (e.target.closest('#mfFind')) size();
    if (e.target.closest('#mfCsv') && d && d.shape) {
      const s = d.shape, a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['angle_deg,side_mm,area_mm2\n' + s.angle.map((v, j) => [v.toFixed(2), (s.side[j] * 1e3).toFixed(4), (s.side[j] * s.side[j] * 1e6).toFixed(4)].join(',')).join('\n') + '\n'], { type: 'text/csv' })); a.download = 'ring_section.csv'; a.click(); URL.revokeObjectURL(a.href);
    }
  });
})(CAE);
