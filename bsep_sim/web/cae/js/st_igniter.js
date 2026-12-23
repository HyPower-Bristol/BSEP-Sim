// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stage 8 Igniter. The igniter block of the design, sized by the 'igniter' task and timed against the engine start by 'igniter_start'
   (bsep_sim/igniter, docs/models/igniter.md). */
(function (C) {
  const { q, H, GL, A, rTable, card, skeleton, inspector, T1_ } = C, ST = C.STAGE, mx = C.mx, { XK, at, inp, sel } = C.fsKit;
  Object.assign(XK, { gs: { to: v => v * 1e3, from: v => v / 1e3, u: () => 'g/s' }, mJ: { to: v => v * 1e3, from: v => v / 1e3, u: () => 'mJ' }, kJ: { to: v => v / 1e3, from: v => v * 1e3, u: () => 'kJ' }, g: { to: v => v * 1e3, from: v => v / 1e3, u: () => 'g' }, s: { to: v => v, from: v => v, u: () => 's' }, hz: { to: v => v, from: v => v, u: () => '1/s' } });
  const KINDS = { torch: 'Spark torch', pyrotechnic: 'Pyrotechnic', hypergolic: 'Hypergolic', spark: 'Spark in the chamber' }, D = 'igniter.device.';
  const FUEL = { IPA: 'IPA', ETHANOL: 'Ethanol', METHANE: 'Methane gas', H2: 'Hydrogen' };
  const chk = (k, v) => (k.unit === 'm2' ? fmt(v * 1e6, 3) + ' mm²' : fmt(v, 0) + ' ' + k.unit);
  const ms = v => (v == null ? '-' : fmt(v * 1e3, 1)), pc1 = v => (v == null ? '-' : fmt(v * 100, v < 0.01 ? 2 : 1));
  const two = (head, rows) => '<table class="q mt"><tr class="gh"><th>' + head + '</th><th class="n"></th></tr>' + rows.map(r => '<tr><td class="sy">' + r[0] + '</td><td class="n">' + r[1] + '</td></tr>').join('') + '</table>';

  /* the made-up torch lights 10 ms after full flow, over the limit of the demo engine: said in one line, so that it does not read as a fault of the page */
  const demoLine = (g, lim) => (g && g.device && g.device.kind === 'torch' && g.device.mdot === 0.018 && g.device.volume === 2e-6 && g.delay > lim ? '<div class="hint" id="igDemo">This is the made-up demo torch, set to show a hard start: the engine lights ' + ms(g.delay) + ' ms after full flow. A delay under ' + fmt(lim * 1e3, 2) + ' ms stays below the pressure limit.</div>' : '');
  const ig = {
    draw() {
      const o = q('#igIn'); if (!o) return; const g = engine.cfg.igniter; ['sec-igeng', 'sec-igstart'].forEach(i => C.needCard(i, !g));
      if (!g) {
        const box = (l, id) => mx.startBox('This design has no igniter. With one this page shows', l, '<button class="bt sm def mainact" ' + (id ? 'id="igAdd"' : 'data-igadd="1"') + '>Start from the demo torch</button>');
        o.innerHTML = box(['Type of igniter: spark torch, pyrotechnic, hypergolic or a spark in the chamber', 'Flow, orifices and throat of the torch', 'Whether the spark lights the cold mixture, and when the torch is ready'], 1);
        q('#igEng').innerHTML = box(['Heat of the igniter against the flow of the engine', 'The same share for igniters that lit an engine', 'Pressure if the engine lights late, and the longest safe delay']); q('#igSt').innerHTML = box(['Chamber pressure from the first valve to steady burning', 'When the igniter is ready against when each propellant arrives', 'Igniter times for the start on the Feed page']);
        q('#igOut').innerHTML = q('#igLate').innerHTML = ''; q('#ch-igst').hidden = true; q('#igRunB').hidden = true; return;
      }
      const r = mx.auto('igniter', 'igniter', {}, 'Igniter', 'igniter'), d = r.t && r.t.err ? null : r.d, tor = g.device.kind === 'torch', a = document.activeElement;
      if (!(a && a.closest('#igIn') && a.dataset.fp)) o.innerHTML = this.inputs(g, tor);
      if (!(a && a.closest('#igLate') && a.dataset.fp)) q('#igLate').innerHTML = '<div class="act"><label>Delay to burning ' + inp('igniter.delay', 'ms', { opt: 1, ph: 'none' }) + '</label><label>Pressure limit ' + inp('igniter.p_limit', 'P', { opt: 1, ph: 'steady' }) + '</label><label>Heat to ' + inp('igniter.T_ignite', 'T', { opt: 1, ph: 'auto' }) + '</label></div>';
      if (!d || d.kind !== g.device.kind) { q('#igOut').innerHTML = mx.note(Object.assign({}, r, { d: null })); q('#igEng').innerHTML = ''; } else { const dl = demoLine(g, d.delay.delay_limit); q('#igOut').innerHTML = dl + this.out(d); q('#igEng').innerHTML = dl + this.eng(d); this.pics(d); }
      this.start();
    },
    inputs(g, tor) {
      const kind = '<div class="act"><label>Type <select id="igKind">' + Object.keys(KINDS).map(k => '<option value="' + k + '"' + (k === g.device.kind ? ' selected' : '') + '>' + KINDS[k] + '</option>').join('') + '</select></label></div>';
      if (!tor) return kind + two('Igniter', [['Heat released', inp(D + 'energy', 'kJ')], ['Burn time', inp(D + 'duration', 's')], ['Charge mass', inp(D + 'mass', 'g', { opt: 1, ph: 'none' })], ['Fired at', inp(D + 'fire_at', 'ms')], ['Command to full output', inp(D + 'delay', 'ms')], ['Source of the heat', '<input class="txt" style="width:170px" data-fp="' + D + 'source" data-fk="s" value="' + H(g.device.source || '') + '" aria-label="Source">']]);
      return kind + '<div class="two"><div>' + two('Torch design', [['Fuel', sel(D + 'fuel', FUEL)], ['Flow', inp(D + 'mdot', 'gs')], ['O/F, all fuel', inp(D + 'of', '')], ['O/F at the spark', inp(D + 'of_core', '')], ['Cooling fuel joins', sel(D + 'coolant_joins', { chamber: 'Before the throat', outlet: 'At the outlet' })], ['Torch pressure', inp(D + 'pc', 'P')], ['c* efficiency', inp(D + 'eta_cstar', 'pct')], ['Chamber bore', inp(D + 'd_chamber', 'Lmm')], ['Chamber volume', inp(D + 'volume', 'mL')]])
        + '</div><div>' + two('Supply, spark and times', [['Oxygen supply', inp(D + 'p_ox', 'P')], ['Fuel supply', inp(D + 'p_fuel', 'P')], ['Spark energy', inp(D + 'spark_energy', 'mJ')], ['Spark rate', inp(D + 'spark_rate', 'hz')], ['Oxygen opens', inp(D + 'ox_open', 'ms')], ['Fuel opens', inp(D + 'fuel_open', 'ms')], ['Spark on', inp(D + 'spark_on', 'ms')], ['Torch off', inp(D + 'off', 'ms')], ['Oxygen line to fill', inp(D + 'fill_ox', 'mL', { opt: 1, ph: 'none' })], ['Fuel line to fill', inp(D + 'fill_fuel', 'mL', { opt: 1, ph: 'none' })]]) + '</div></div>';
    },
    pics(d) {
      const c = d.torch && d.torch.times, h = q('#igBars'), top = c && Math.max(c.mixed || 0, c.lights || 0, c.ready || 0) * 1.05; if (h && c) C.bars(h, [['Mixture at the spark', c.mixed, '--s1'], ['Lights', c.lights, '--s4'], ['Ready', c.ready, '--s2']].filter(x => isNum(x[1])).map(x => ({ n: x[0], v: x[1], max: top, c: x[2], text: ms(x[1]) + ' ms' })));
      const e = d.engine, R = d.published.map(x => [x.name, 100 * x.share_lo, 100 * Math.max(x.share_hi, x.share_lo), '--axis']), s = 100 * (e.flow_share || 0); if (R.length && s) C.spans(q('#igShare'), R, { lo: 0, hi: Math.max(s, ...R.map(x => x[2])) * 1.1, at: s, label: 'this igniter ' + pc1(e.flow_share) + ' %' });
    },
    out(d) {
      const t = d.torch; if (!t) return mx.flags(d.flags);
      const s = t.spark, c = t.times, u = [['oxygen', 'ox', 'Oxygen'], ['core', 'core', 'Fuel at the spark'], ['cool', 'coolant', 'Cooling fuel']];
      return '<div class="sub2">From the first valve command</div><div id="igBars"></div><div class="two"><div>' + mx.table(['Feed', 'g/s', 'Orifice ' + ku('Lmm')], u.map(x => [x[2], fmt(t.flows[x[1]] * 1e3, 2), kd('Lmm', t.d_orifice[x[1]], 2)]))
        + rTable('Torch', [['Throat', kd('Lmm', t.throat.d, 2), ku('Lmm'), 'igniter'], ['Core temperature', kd('T', t.T_core, 0), ku('T'), 'igniter'], ['Mixed temperature', kd('T', t.T_mix, 0), ku('T'), 'igniter'], ['Choked until p<sub>c</sub>', kd('P', t.p_unchoke, 1), ku('P') + '(abs)', 'igniter-start']])
        + '</div><div>' + rTable('At the spark', [['Pressure before it lights', kd('P', s.p_cold, 2), ku('P') + '(abs)', 'igniter-spark'], ['O/F before it lights', fmt(s.of_core, 1), '', 'igniter-spark'], ['Pressure × bore', fmt(s.pd, 0), 'Pa m', 'igniter-spark'], ['Published limit', s.limit == null ? 'no data' : fmt(s.limit, 0), 'Pa m', 'igniter-spark', 'limit'], ['Margin', s.margin == null ? 'none' : '×' + fmt(s.margin, 1), '', 'igniter-spark']])
        + rTable('Times', [['Mixture at the spark', ms(c.mixed), 'ms', 'igniter-start'], ['Lights', ms(c.lights), 'ms', 'igniter-start'], ['Ready', ms(c.ready), 'ms', 'igniter-start']]) + '</div></div>'
        + mx.table(['Check', 'Model', 'Check value', 'Ratio'], d.checks.map(k => ['<span title="' + H(k.method) + '">' + H(k.quantity) + '</span>', chk(k, k.sim), chk(k, k.hand), fmt(k.ratio, 3)])) + mx.flags(d.flags);
    },
    eng(d) {
      const e = d.engine, l = d.delay;
      return rTable('Igniter', [['Heat output', e.power == null ? '-' : fmt(e.power / 1e3, 1), 'kW', 'igniter-engine'], ['Share of the engine flow', pc1(e.flow_share), '%', 'igniter-engine'], ['Engine flow it can heat', pc1(e.heat_share), e.T_ignite ? '% to ' + kd('T', e.T_ignite, 0) + ' ' + ku('T') : '%', 'igniter-engine']])
        + rTable('Late ignition', (l.checked ? [['Collected in the delay', fmt(l.mass * 1e3, 1), 'g', 'igniter-delay'], ['Upper bound if it burns at once', kd('P', l.p_bound, 0), ku('P') + '(abs)', 'igniter-delay']] : [['Late-ignition check', 'not run', '', 'igniter-delay', 'need']]).concat([['Delay that stays at the limit', fmt(l.delay_limit * 1e3, 2), 'ms', 'igniter-delay', 'limit']]))
        + '<div class="sub2">Igniter flow, % of the engine flow</div><div id="igShare"></div>' + mx.table(['Igniters that lit an engine', '% of engine flow'], d.published.map(x => ['<span title="' + H(x.source) + '">' + H(x.name) + '</span>', pc1(x.share_lo) + (x.share_hi > x.share_lo ? ' to ' + pc1(x.share_hi) : '')]));
    },
    start() {
      const o = q('#igSt'), b = q('#igRun'), fs = engine.cfg.feed_system, t = A.tk['igniter-start'], ch = q('#ch-igst'); if (!o) return;
      const ok = !!(fs && fs.start); q('#igRunB').hidden = !ok; b.disabled = !ok; ch.hidden = !(ok && t && t.d && !t.busy && !t.err);
      if (!fs) { o.innerHTML = C.needFeed('sec-igstart'); return; }
      if (!ok) { o.innerHTML = mx.startBox('With valve times in the feed system this page shows', ['Chamber pressure from the first valve to steady burning', 'When the igniter is ready against when each propellant arrives'], '<button class="bt sm def mainact" data-fs="times">Add valve times</button>'); return; }
      if (t && t.busy) { o.innerHTML = C.progBox('igniter_start', 'Start'); return; } if (t && t.err) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
      if (!t || !t.d) { o.innerHTML = '<div class="hint">Not run. About 15 s.</div>'; return; }
      const d = t.d, w = d.times, x = d.t.map(v => v * 1e3);
      C.chart(ch, { series: [{ n: 'Chamber', c: '--s2', x, y: d.series.pc.map(v => KIND.P.to(v)) }], xlab: 'time, ms', xlo: 0, xhi: x[x.length - 1], tipTitle: v => fmt(v, 1) + ' ms', h: 180, unit: ku('P') + '(abs)', dec: 0, zero: true });
      const rows = [['Igniter ready', w.ready], [mx.prop().fuelName + ' in the chamber', w.arrives.fuel], [mx.prop().oxName + ' in the chamber', w.arrives.ox], ['Engine burns', w.t_ignition], ['Torch no longer choked', w.t_unchoke], ['90 % of steady p<sub>c</sub>', w.t_90], ['Igniter off', w.off]].filter(r => r[1] != null).sort((a, c) => a[1] - c[1]);
      o.innerHTML = (C.fresh('igniter-start', {}) ? '' : '<div class="hint">Inputs changed since this run</div>') + mx.table(['Event', 'ms'], rows.map(r => [r[0], ms(r[1])])) + '<div class="act"><button class="bt sm" id="igUse">Use these igniter times on the Feed page</button></div>' + mx.flags(d.flags);
    }
  };
  document.addEventListener('change', e => {
    const t = e.target; if (t.id === 'igKind') {
      const k = t.value; if (k === 'torch') { ig.add(true); return; }
      engine.edit('igniter.device', { kind: k, energy: 1000, duration: 0.5, source: '' }); C.noteChange(); ig.draw(); return;
    }
    if (t.dataset && t.dataset.fp && t.dataset.fp.startsWith('igniter.')) ig.draw();
  });
  ig.add = async dev => { try { const d = (await engine.run('igniter_example', {})).igniter; if (dev) engine.edit('igniter.device', d.device); else engine.edit('igniter', d); C.noteChange(); C.pageRefresh(); } catch (er) { C.log(er.message, 'e'); } };
  document.addEventListener('click', e => {
    if (e.target.closest('#igAdd,[data-igadd]')) ig.add();
    if (e.target.closest('#igUse')) { const w = (A.tk['igniter-start'] || {}).d; if (w) { engine.edit({ 'feed_system.start.ignition_at': w.times.ready, 'feed_system.start.ignition_delay': at('igniter.delay') }); C.noteChange(); C.log('Feed start now uses the igniter times.', 'k'); ig.start(); } }
    if (e.target.closest('#igRun')) run();
  });
  const run = () => { C.task('igniter-start', 'igniter_start', {}, { run: true, label: 'Start', stage: 'igniter' }); ig.start(); }, has = () => !!engine.cfg.igniter, res = () => has() && C.taskData('igniter') || null, fsys = () => engine.cfg.feed_system, first = { label: 'Start from the demo torch', run: () => ig.add() };
  const csv = () => { const d = res(), t = d.torch; saveText(csvOf(['quantity', 'value', 'unit'], [['oxygen flow', t.flows.ox, 'kg/s'], ['fuel flow at the spark', t.flows.core, 'kg/s'], ['cooling fuel flow', t.flows.coolant, 'kg/s'], ['oxygen orifice', t.d_orifice.oxygen, 'm'], ['core fuel orifice', t.d_orifice.core, 'm'], ['cooling fuel orifice', t.d_orifice.cool, 'm'], ['throat', t.throat.d, 'm']]), (engine.cfg.name || 'design') + '_igniter.csv'); };
  C.branch('8.1', { act: C.actOr(has, first, { label: 'Save the sizes, CSV', run: csv, off: () => (engine.cfg.igniter.device.kind !== 'torch' ? 'Only a torch has sizes' : res() ? '' : 'Calculating') }), key: () => (has() ? KINDS[engine.cfg.igniter.device.kind] : ''), st: C.runState(['igniter'], has) });
  const limit = () => { const d = res(), v = d && d.delay && d.delay.delay_limit; return isNum(v) ? Math.floor(v * 1e5) / 1e5 : null; };
  C.branch('8.2', { act: C.actOr(has, first, { label: 'Set the longest safe delay', run: () => { const v = limit(); engine.edit('igniter.delay', v); C.noteChange(); ig.draw(); C.log('Delay to burning ' + fmt(v * 1e3, 2) + ' ms: the upper bound of the pressure stays at the limit (one undoable edit).', 'k'); }, off: () => (limit() == null ? 'Calculating' : engine.cfg.igniter.delay != null && Math.abs(engine.cfg.igniter.delay - limit()) < 1e-6 ? 'The delay is the longest safe one' : '') }), key: () => { const d = res(), e = d && d.engine; return e && e.flow_share ? pc1(e.flow_share) + ' % of the flow' : ''; },
    st: () => { const l = (res() || {}).delay; return !l ? null : !l.checked ? ['warn', 'Not checked: no delay is entered'] : engine.cfg.igniter.delay > l.delay_limit * (1 + 1e-6) ? ['fail', 'A late start can pass the pressure limit'] : ['pass', 'The delay is within the limit']; } });
  C.branch('8.3', { act: C.actOr(() => has() && fsys() && fsys().start, { get label() { return !has() ? first.label : !fsys() ? 'Start from the demo feed system' : 'Add valve times'; }, run: () => (!has() ? ig.add() : C.addFeedPart(fsys() ? 'start' : '')) }, { label: 'Run the start', doing: 'Running', run, busy: () => !!(A.tk['igniter-start'] && A.tk['igniter-start'].busy) }), key: () => { const d = has() && C.taskData('igniter-start'); return d ? 'burns at ' + ms(d.times.t_ignition) + ' ms' : ''; }, st: C.runState(['igniter-start'], has) });
  ST.igniter = {
    html: () => skeleton(card('sec-ign', 'igniter', 'Igniter', 'type, flow and energy', '<div id="igIn"></div><div id="igOut"></div>')
      + card('sec-igeng', 'igniter-engine', 'Against the engine', 'heat for the engine flow and the cost of a late start', '<div id="igLate"></div><div id="igEng"></div>')
      + card('sec-igstart', 'igniter-start', 'Start sequence', 'on the feed system of this design', '<div class="act" id="igRunB"><button class="bt sm def mainact" id="igRun">Run the start</button></div><div id="ch-igst" hidden></div><div id="igSt"></div>'), inspector()),
    update() { q('#banner').innerHTML = C.banner(); C.fillInspector('igniter'); if (T1_()) ig.draw(); }
  };
})(CAE);
