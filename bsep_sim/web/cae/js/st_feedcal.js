// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the Calibrate from a fire card of the Feed page: line loss factor and orifice area from steady readings, from the 'feed_calibrate' task
   (bsep_sim/feed/calibrate.py, docs/models/feed-calibration.md). Fires are kept in feed_system.fires. */
(function (C) {
  const { q, H, GL, A, rTable, card } = C, mx = C.mx, { kn } = C.fsKit, S = () => [['fuel', mx.prop().fuelName], ['ox', mx.prop().oxName]];
  const F = [['mdot', 'Flow', 'M', 1], ['p_tank', 'Gas pressure in the tank', 'P', 1], ['p_engine', 'Pressure at the engine inlet', 'P', 1], ['T', 'Liquid temperature', 'T'], ['p_orifice_in', 'Ahead of the orifice', 'P'], ['p_orifice_out', 'Behind the orifice', 'P'], ['err_mdot', 'Error of the flow', 'pct'], ['err_p', 'Error of each pressure', 'P']];
  C.feedCalKind = k => (F.find(f => f[0] === k) || [])[2] || null;
  const D = () => (A.feedCal = A.feedCal || { name: '', fuel: {}, ox: {} });
  const box = (s, f) => { const v = D()[s][f[0]]; return '<input class="txt" style="width:62px;text-align:right" data-fc="' + s + '.' + f[0] + '" value="' + (v == null ? '' : +kn(f[2]).to(v).toPrecision(6)) + '" placeholder="' + (f[3] ? 'needed' : 'none') + '" aria-label="' + H(s + ' ' + f[1]) + '"> ' + kn(f[2]).u(); };
  const P = (v, n) => (v == null ? '-' : kd('P', v, n == null ? 2 : n));
  const M = C.feedCalCard = {
    html: () => card('sec-feedcal', 'feed-calibration', 'Calibrate from a fire', 'line loss and orifice area from steady readings, absolute pressures', '<div class="two" id="fcCh" hidden><div id="ch-fcfuel"></div><div id="ch-fcox"></div></div><div id="fcIn"></div><div id="fcOut"></div>'),
    draw() {
      const i = q('#fcIn'), o = q('#fcOut'); if (!i) return; const fs = engine.cfg.feed_system, a = document.activeElement, ch = q('#fcCh'); C.needCard('sec-feedcal', !fs); if (!C.cardShown('sec-feedcal')) return; ch.hidden = true;
      if (!fs) { i.innerHTML = C.needFeed('sec-feedcal'); o.innerHTML = ''; return; }
      const L = fs.fires || [];
      if (!(a && a.closest('#fcIn') && a.tagName === 'INPUT')) i.innerHTML = (L.length ? mx.table(['Fire', S()[0][1] + ', ' + ku('M'), S()[1][1] + ', ' + ku('M'), ''], L.map((f, j) => [H(f.name), f.fuel ? kd('M', f.fuel.mdot, 3) : '-', f.ox ? kd('M', f.ox.mdot, 3) : '-', '<button class="bt sm" data-fcdel="' + j + '" aria-label="Remove">✕</button>'])) : '<div class="hint">No fire entered yet.</div>')
        + '<div class="sub2">Add a fire</div><div class="act"><label>Test and window <input class="txt" style="width:190px" data-fc="name" value="' + H(D().name) + '"></label></div>' + mx.table(['Steady reading', S()[0][1], S()[1][1]], F.map(f => [f[1], box('fuel', f), box('ox', f)]))
        + '<div class="act"><button class="bt sm" id="fcAdd">Add this fire</button><button class="bt sm" id="fcEx">Fill in three made-up fires</button><button class="bt sm def mainact" id="fcRun"' + (L.length ? '' : ' disabled') + '>Calibrate</button></div><div class="hint" id="fcMsg"></div>';
      const t = A.tk['feed-cal'];
      if (t && t.busy) { o.innerHTML = C.progBox('feed_calibrate', 'Calibration'); return; } if (t && t.err) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
      if (!t || !t.d || !L.length) { o.innerHTML = ''; return; }
      const d = t.d, now = C.fresh('feed-cal', {}), ks = S().filter(s => d.sides[s[0]]), some = ks.some(s => d.sides[s[0]].factor != null);
      /* loss of the line against flow: read in the fires, of the model as entered, and with the factor that fits */
      const cs = ks.filter(s => d.sides[s[0]].factor != null && d.sides[s[0]].rows.length); ch.hidden = !cs.length;
      S().forEach(s => { const host = q('#ch-fc' + s[0]), r = (d.sides[s[0]] || {}); host.hidden = !cs.some(x => x[0] === s[0]); if (host.hidden) return; const w = r.rows.slice().sort((x, y) => x.mdot - y.mdot), xs = w.map(x => KIND.M.to(x.mdot)), P2 = f => w.map(x => KIND.P.to(f(x))), pad = (xs[xs.length - 1] - xs[0]) * 0.1 || xs[0] * 0.1;
        C.chart(host, { h: 180, series: [{ n: 'Model', c: '--s4', x: xs, y: P2(x => x.model_loss), dash: '5 4' }, { n: 'Fitted', c: '--s1', x: xs, y: P2(x => x.model_loss * r.factor), w: 2 }], xlo: xs[0] - pad, xhi: xs[xs.length - 1] + pad, zero: true, unit: ku('P'), dec: 2, xlab: s[1] + ' flow, ' + ku('M') + '. Circles: line loss read in the fires', right: 54, marks: w.map((x, j) => ({ x: xs[j], y: KIND.P.to(x.loss), label: '' })), tipTitle: v => fmt(v, 3) + ' ' + ku('M') }); });
      o.innerHTML = (now ? '' : '<div class="hint">Inputs changed since this run</div>') + ks.map(s => {
        const r = d.sides[s[0]], b = r.budget; if (!r.rows.length) return '';
        return '<div class="sub2">' + s[1] + '</div><div class="tm-scroll" style="overflow-x:auto">' + mx.table(['Fire', 'Line loss ×', 'Orifice, mm²', 'Inlet p off by, ' + ku('P') + '<br>before', '<br>after', '<br>left out'], r.rows.map(x => [H(x.name), fmt(x.factor, 2) + (x.err_factor == null ? '' : ' ± ' + fmt(x.err_factor, 2)), x.cda == null ? '-' : fmt(x.cda * 1e6, 2) + (x.err_cda == null ? '' : ' ± ' + fmt(x.cda * x.err_cda * 1e6, 2)), P(x.before), P(x.after), P(x.held_out)])) + '</div>'
          + (r.factor == null ? '' : rTable('Result', [['Line loss ×', fmt(r.factor, 3), '', 'feed-calibration']].concat(r.cda == null ? [] : [['Orifice C<sub>d</sub>A', fmt(r.cda * 1e6, 2), 'mm²', 'feed-calibration']], [['Comes from flows of', fmt(r.flow[0], 3) + (r.flow[1] > 1.001 * r.flow[0] ? ' to ' + fmt(r.flow[1], 3) : ''), 'kg/s', 'feed-calibration'], ['A fire left out is predicted within', r.held_out == null ? 'not tested' : kd('P', r.held_out, 2), r.held_out == null ? '' : ku('P') + ' rms', 'feed-calibration-test', r.held_out == null ? 'need' : 'solve'], ['Line loss at the design flow', P(b.dp_line.before) + ' to ' + P(b.dp_line.after), ku('P'), 'feed-line'], ['Spare at the design flow', P(b.margin.before) + ' to ' + P(b.margin.after), ku('P'), 'feed-line', b.margin.after < 0 ? 'fail' : 'solve']])));
      }).join('') + (some && now ? '<div class="act"><button class="bt sm def" id="fcUse">Use in this feed system</button></div>' : '')
        + mx.table(['Check', 'Model', 'Check value', 'Ratio'], d.checks.map(k => ['<span title="' + H(k.method) + '">' + H(k.quantity) + '</span>', fmt(k.sim, 3), fmt(k.hand, 3), fmt(k.ratio, 3)])) + mx.flags(d.flags);
    },
    /* the entry boxes as one fire, or a message on what is missing */
    entry() {
      const d = D(), out = { name: d.name.trim() }; if (!out.name) return 'Name the test and the window';
      for (const s of S()) {
        const v = {}; F.forEach(f => { if (d[s[0]][f[0]] != null) v[f[0]] = d[s[0]][f[0]]; }); if (!Object.keys(v).length) continue;
        const gap = F.filter(f => f[3] && v[f[0]] == null).map(f => f[1].toLowerCase()); if (gap.length) return s[1] + ': enter ' + gap.join(', ');
        if ((v.p_orifice_in == null) !== (v.p_orifice_out == null)) return s[1] + ': enter both orifice pressures or none';
        if (v.p_orifice_in != null && v.p_orifice_in <= v.p_orifice_out) return s[1] + ': the pressure ahead of the orifice must be the higher one'; out[s[0]] = v;
      }
      return out.fuel || out.ox ? out : 'Enter the readings of one line at least';
    }
  };
  const put = l => { engine.edit('feed_system.fires', l); C.noteChange(); M.draw(); };
  document.addEventListener('change', e => {
    const k = e.target.dataset && e.target.dataset.fc; if (!k) return; if (k === 'name') { D().name = e.target.value; return; }
    const [s, f] = k.split('.'), u = F.find(x => x[0] === f)[2], v = e.target.value.trim(), x = num(v), ok = v === '' || (isNum(x) && (f.startsWith('err_') ? x >= 0 : kn(u).from(x) > 0)); e.target.classList.toggle('bad', !ok); D()[s][f] = v === '' || !ok ? null : kn(u).from(x);
  });
  const run = () => { C.task('feed-cal', 'feed_calibrate', {}, { run: true, label: 'Feed calibration', stage: 'feed' }); M.draw(); }, sys = () => engine.cfg.feed_system, fires = () => (sys() || {}).fires || [];
  C.branch('7.10', { act: C.actOr(sys, { label: 'Start from the demo system', run: async () => { try { const d = await engine.run('feed_example', {}); engine.edit('feed_system', d.system); C.noteChange(); C.pageRefresh(); } catch (er) { C.log(er.message, 'e'); } } },
    { label: 'Calibrate', doing: 'Running', run, busy: () => !!(A.tk['feed-cal'] && A.tk['feed-cal'].busy), off: () => (fires().length ? '' : 'No fire entered') }), key: () => { const d = sys() && fires().length && C.taskData('feed-cal'), f = d && S().map(s => (d.sides[s[0]] || {}).factor).filter(isNum); return f && f.length ? '×' + f.map(v => fmt(v, 2)).join(', ×') : fires().length ? fires().length + (fires().length === 1 ? ' fire' : ' fires') : ''; }, st: C.runState(['feed-cal'], () => fires().length) });
  document.addEventListener('click', async e => {
    const x = e.target.closest('[data-fcdel]'), L = () => ((engine.cfg.feed_system || {}).fires || []); if (x) put(L().filter((_, j) => j !== +x.dataset.fcdel));
    if (e.target.closest('#fcAdd')) { const f = M.entry(); if (typeof f === 'string') { q('#fcMsg').textContent = f + '.'; return; } A.feedCal = null; put(L().concat([f])); }
    if (e.target.closest('#fcEx')) { try { put((await engine.run('feed_fires_example', {})).fires); } catch (er) { q('#fcMsg').textContent = er.message; } }
    if (e.target.closest('#fcRun')) run();
    if (e.target.closest('#fcUse')) {
      const d = (A.tk['feed-cal'] || {}).d, ed = {}; if (!d) return;
      Object.keys(d.sides).forEach(s => { const r = d.sides[s], p = 'feed_system.' + s + '.'; if (r.factor == null) return; ed[p + 'line_factor'] = +r.factor.toPrecision(5); ed[p + 'line_factor_source'] = r.source; ed[p + 'line_factor_flow'] = r.flow; if (r.cda != null) { ed[p + 'line.' + r.orifice + '.cda'] = +r.cda.toPrecision(5); ed[p + 'line.' + r.orifice + '.source'] = r.source; } });
      engine.edit(ed); C.noteChange(); C.log('The feed system now uses the measured line loss.', 'k'); C.pageRefresh();
    }
  });
})(CAE);
