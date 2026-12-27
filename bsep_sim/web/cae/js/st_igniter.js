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

  const torch = () => (engine.cfg.igniter || { device: {} }).device.kind === 'torch';
  /* the part of the stage a flag of the 'igniter' task belongs to. The app writes the first word of a flag in small letters. The rest, such as the torch wall, stays with 8.1 */
  const PART = [['late', /ignition delay|^hard start/i], ['heat', /engine flow|main flow|igniters that lit/], ['spark', /spark/i], ['time', /^timing:|volume is entered/i], ['size', /orifice|^torch:|c\* efficiency/i]];
  const partOf = f => { const p = (PART.find(x => x[1].test(f)) || ['own'])[0]; return !torch() && /spark|time|size/.test(p) ? 'own' : p; }, flagsOf = (d, p) => d.flags.filter(f => partOf(f) === p);
  const CARDS = { 'sec-igsize': ['igSize', 'Diameter of the throat and of each orifice', 'Gas temperatures and the pressure that keeps the throat choked'], 'sec-igspark': ['igSpark', 'Pressure and mixture at the spark before the torch lights', 'Margin over the published ignition limit'], 'sec-igtime': ['igTime', 'When the mixture reaches the spark, lights and is ready'],
    'sec-igeng': ['igEng', 'Heat of the igniter against the flow of the engine', 'The same share for igniters that lit an engine'], 'sec-iglate': ['igLateOut', 'Pressure if the engine lights late, and the longest safe delay'], 'sec-igstart': ['igSt', 'Chamber pressure from the first valve to steady burning', 'When the igniter is ready against when each propellant arrives', 'Igniter times for the start on the Feed page'] };
  /* the boxes of a card stay as they are while one of them is being typed in */
  const fill = (id, html) => { const o = q(id), a = document.activeElement; if (!(o.contains(a) && a.dataset.fp)) o.innerHTML = html; };

  const ig = {
    draw() {
      const o = q('#igIn'); if (!o) return; const g = engine.cfg.igniter; Object.keys(CARDS).forEach(i => C.needCard(i, !g));
      if (!g) {
        const box = (l, id) => mx.startBox('This design has no igniter. With one this page shows', l, '<button class="bt sm def mainact" ' + (id ? 'id="igAdd"' : 'data-igadd="1"') + '>Start from the demo torch</button>');
        o.innerHTML = box(['Type of igniter: spark torch, pyrotechnic, hypergolic or a spark in the chamber', 'Flow, orifices and throat of the torch', 'Whether the spark lights the cold mixture, and when the torch is ready'], 1);
        for (const id in CARDS) q('#' + CARDS[id][0]).innerHTML = box(CARDS[id].slice(1));
        ['#igOut', '#igSizeIn', '#igSparkIn', '#igTimeIn', '#igLate', '#igHeat'].forEach(i => { q(i).innerHTML = ''; }); q('#ch-igst').hidden = true; q('#igRunB').hidden = true; return;
      }
      const r = mx.auto('igniter', 'igniter', {}, 'Igniter', 'igniter'), d = r.t && r.t.err || !r.d || r.d.kind !== g.device.kind ? null : r.d, tor = g.device.kind === 'torch', note = d ? '' : mx.note(Object.assign({}, r, { d: null }));
      fill('#igIn', this.inputs(g, tor));
      fill('#igSizeIn', tor ? '<div class="two"><div>' + two('Supply', [['Oxygen pressure', inp(D + 'p_ox', 'P')], ['Fuel pressure', inp(D + 'p_fuel', 'P')], ['Orifice C<sub>d</sub>', inp(D + 'cd', '')]]) + '</div><div>' + two('Supply temperature', [['Oxygen', inp(D + 'T_ox', 'T')], ['Fuel', inp(D + 'T_fuel', 'T')]]) + '</div></div>' : '');
      fill('#igSparkIn', tor ? '<div class="act"><label>Spark energy ' + inp(D + 'spark_energy', 'mJ') + '</label><label>Chamber bore ' + inp(D + 'd_chamber', 'Lmm') + '</label></div>' : '');
      fill('#igTimeIn', tor ? '<div class="two"><div>' + two('From the command', [['Oxygen opens', inp(D + 'ox_open', 'ms')], ['Fuel opens', inp(D + 'fuel_open', 'ms')], ['Spark on', inp(D + 'spark_on', 'ms')], ['Torch off', inp(D + 'off', 'ms')]]) + '</div><div>' + two('To fill and light', [['Chamber volume', inp(D + 'volume', 'mL')], ['Oxygen line to fill', inp(D + 'fill_ox', 'mL', { opt: 1, ph: 'none' })], ['Fuel line to fill', inp(D + 'fill_fuel', 'mL', { opt: 1, ph: 'none' })], ['Spark rate', inp(D + 'spark_rate', 'hz')]]) + '</div></div>' : '');
      fill('#igLate', '<div class="act"><label>Delay to burning ' + inp('igniter.delay', 'ms', { opt: 1, ph: 'none' }) + '</label><label>Pressure limit ' + inp('igniter.p_limit', 'P', { opt: 1, ph: 'steady' }) + '</label></div>');
      fill('#igHeat', '<div class="act"><label>Heat to ' + inp('igniter.T_ignite', 'T', { opt: 1, ph: 'auto' }) + '</label></div>');
      const only = '<div class="hint">Only a spark torch has this. A ' + (KINDS[g.device.kind] || '').toLowerCase().replace('spark in the chamber', 'spark in the engine chamber') + ' igniter is described by its heat and times on 8.1.</div>';
      q('#igOut').innerHTML = note || this.pic(d) + mx.flags(d.flags); q('#igSize').innerHTML = tor ? note || this.size(d) : only; q('#igSpark').innerHTML = tor ? note || this.spark(d) : only; q('#igTime').innerHTML = tor ? note || this.time(d) : only;
      q('#igEng').innerHTML = note || this.heat(d); q('#igLateOut').innerHTML = note || this.late(d); if (d) this.charts(d);
      this.start();
    },
    inputs(g, tor) {
      const kind = '<div class="act"><label>Type <select id="igKind">' + Object.keys(KINDS).map(k => '<option value="' + k + '"' + (k === g.device.kind ? ' selected' : '') + '>' + KINDS[k] + '</option>').join('') + '</select></label></div>';
      if (!tor) return kind + two('Igniter', [['Heat released', inp(D + 'energy', 'kJ')], ['Burn time', inp(D + 'duration', 's')], ['Charge mass', inp(D + 'mass', 'g', { opt: 1, ph: 'none' })], ['Fired at', inp(D + 'fire_at', 'ms')], ['Command to full output', inp(D + 'delay', 'ms')], ['Source of the heat', '<input class="txt" style="width:170px" data-fp="' + D + 'source" data-fk="s" value="' + H(g.device.source || '') + '" aria-label="Source">']]);
      return kind + '<div class="two"><div>' + two('Mixture', [['Fuel', sel(D + 'fuel', FUEL)], ['O/F, all fuel', inp(D + 'of', '')], ['O/F at the spark', inp(D + 'of_core', '')], ['Cooling fuel joins', sel(D + 'coolant_joins', { chamber: 'Before the throat', outlet: 'At the outlet' })]])
        + '</div><div>' + two('Size', [['Flow', inp(D + 'mdot', 'gs')], ['Torch pressure', inp(D + 'pc', 'P')], ['c* efficiency', inp(D + 'eta_cstar', 'pct')]]) + '</div></div>';
    },
    /* the inside of the torch, bore, length and throat to one scale. The length is the volume over the area of the bore */
    pic(d) {
      const t = d.torch; if (!t) return ''; const v = engine.cfg.igniter.device, L = 4 * v.volume / Math.PI / v.d_chamber ** 2, W = 640, hh = 170, k = Math.min(330 / L, 84 / v.d_chamber), x0 = 150, x1 = x0 + L * k, y = 84, b = v.d_chamber * k / 2, r = t.throat.d * k / 2, xe = x1 + 34, ink = 'var(--ink)', two_ = t.flows.coolant > 0, xc = v.coolant_joins === 'chamber' ? x1 - Math.min(16, L * k / 4) : xe + 12;
      const txt = (x, yy, s, a) => '<text x="' + x.toFixed(1) + '" y="' + yy.toFixed(1) + '" text-anchor="' + (a || 'middle') + '" class="tick" fill="' + ink + '">' + s + '</text>', arrow = (x, yy, x2, y2, c) => '<line x1="' + x.toFixed(1) + '" y1="' + yy.toFixed(1) + '" x2="' + x2.toFixed(1) + '" y2="' + y2.toFixed(1) + '" stroke="var(' + c + ')" stroke-width="3"/><circle cx="' + x2.toFixed(1) + '" cy="' + y2.toFixed(1) + '" r="3.5" fill="var(' + c + ')"/>', mm = s => kd('Lmm', s, 2) + ' ' + ku('Lmm');
      const wall = s => '<path d="M' + x0 + ' ' + (y + s * (b + 8)) + 'V' + (y + s * b) + 'H' + x1.toFixed(1) + 'V' + (y + s * r) + 'H' + xe.toFixed(1) + 'V' + (y + s * (b + 8)) + 'Z" fill="var(--axis)" stroke="' + ink + '"/>';
      return '<div class="sub2">Inside of the torch: bore, length and throat to scale</div><div id="igPic">' + mx.svg(W, hh, wall(1) + wall(-1) + '<line x1="' + x0 + '" y1="' + (y - b - 8) + '" x2="' + x0 + '" y2="' + (y + b + 8) + '" stroke="' + ink + '" stroke-width="3"/>'
        + arrow(x0 - 30, y - b * 0.55, x0 + 4, y - b * 0.55, '--s3') + txt(x0 - 36, y - b * 0.55 - 2, 'Oxygen Ø' + mm(t.d_orifice.ox), 'end') + arrow(x0 - 30, y + b * 0.55, x0 + 4, y + b * 0.55, '--s1') + txt(x0 - 36, y + b * 0.55 + 8, 'Fuel Ø' + mm(t.d_orifice.core), 'end')
        + (two_ ? arrow(xc, y - b - 24, xc, y - Math.min(b, xc > x1 ? r : b) + 3, '--s1') + txt(xc, 12, 'Cooling fuel Ø' + mm(t.d_orifice.coolant)) : '') + txt((x0 + x1) / 2, y + 4, 'Ø' + mm(v.d_chamber) + ' × ' + mm(L)) + txt(xe + (xc > xe ? 22 : 8), y + 4, 'Throat Ø' + mm(t.throat.d), 'start')).replace('display:block', 'display:block;max-width:100%;height:auto') + '</div><div class="hint">The length is the chamber volume over the area of the bore. The wall and the length of the throat are not sized.</div>';
    },
    charts(d) {
      const t = d.torch, c = t && t.times, e = d.engine, R = d.published.map(x => [x.name, 100 * x.share_lo, 100 * Math.max(x.share_hi, x.share_lo), '--axis']), s = 100 * (e.flow_share || 0); if (R.length && s) C.spans(q('#igShare'), R, { lo: 0, hi: Math.max(s, ...R.map(x => x[2])) * 1.1, at: s, label: 'this igniter ' + pc1(e.flow_share) + ' %' });
      if (!t) return; const top = Math.max(c.mixed || 0, c.lights || 0, c.ready || 0) * 1.05; C.bars(q('#igBars'), [['Mixture at the spark', c.mixed, '--s1'], ['Lights', c.lights, '--s4'], ['Ready', c.ready, '--s2']].map(x => ({ n: x[0], v: x[1], max: top, c: x[2], text: ms(x[1]) + ' ms' })));
      const k = t.spark, v = k.curve, h = q('#ch-igq'); if (!v) return; const hi = Math.max(1.4 * k.pd, isNum(k.limit) ? 2.2 * k.limit : 0), cut = m => v[1].map(y => (y * m <= hi ? y * m : null));
      C.chart(h, { h: 200, series: [{ n: 'Limit', c: '--crit', x: v[0], y: cut(1) }, { n: '×' + k.scatter, c: '--s4', x: v[0], y: cut(k.scatter), dash: '4 3' }], xlo: 0, xhi: Math.max(v[0][v[0].length - 1], k.of_core * 1.05), ylo: 0, yhi: hi, unit: 'Pa m', dec: 0, xlab: 'O/F at the spark', tipTitle: x => 'O/F ' + fmt(x, 1), mark: { x: k.of_core, y: k.pd, label: 'This torch' }, sync: false });
    },
    size(d) {
      const t = d.torch, u = [['ox', 'Oxygen'], ['core', 'Fuel at the spark'], ['coolant', 'Cooling fuel']];
      return '<div class="two"><div>' + mx.table(['Feed', 'g/s', 'Orifice ' + ku('Lmm')], u.map(x => [x[1], fmt(t.flows[x[0]] * 1e3, 2), kd('Lmm', t.d_orifice[x[0]], 2)]))
        + '</div><div>' + rTable('Torch', [['Throat', kd('Lmm', t.throat.d, 2), ku('Lmm'), 'igniter'], ['Core temperature', kd('T', t.T_core, 0), ku('T'), 'igniter'], ['Mixed temperature', kd('T', t.T_mix, 0), ku('T'), 'igniter'], ['Choked until p<sub>c</sub>', kd('P', t.p_unchoke, 1), ku('P') + '(abs)', 'igniter-start']]) + '</div></div>'
        + mx.table(['Check', 'Model', 'Check value', 'Ratio'], d.checks.map(k => ['<span title="' + H(k.method) + '">' + H(k.quantity) + '</span>', chk(k, k.sim), chk(k, k.hand), fmt(k.ratio, 3)])) + mx.flags(flagsOf(d, 'size'));
    },
    spark(d) {
      const s = d.torch.spark;
      return (s.curve ? '<div class="sub2">Pressure × bore against the mixture at the spark</div><div id="ch-igq"></div>' : '') + rTable('At the spark', [['Pressure before it lights', kd('P', s.p_cold, 2), ku('P') + '(abs)', 'igniter-spark'], ['O/F before it lights', fmt(s.of_core, 1), '', 'igniter-spark'], ['Pressure × bore', fmt(s.pd, 0), 'Pa m', 'igniter-spark'], ['Published limit', s.limit == null ? 'no data' : fmt(s.limit, 0), 'Pa m', 'igniter-spark', 'limit'], ['Margin', s.margin == null ? 'none' : '×' + fmt(s.margin, 1), '', 'igniter-spark']]) + mx.flags(flagsOf(d, 'spark'));
    },
    time(d) {
      const c = d.torch.times;
      return '<div class="sub2">From the first valve command</div><div id="igBars"></div>' + rTable('Times', [['Oxygen at the torch', ms(c.arrive_ox), 'ms', 'igniter-start'], ['Fuel at the torch', ms(c.arrive_fuel), 'ms', 'igniter-start'], ['Mixture at the spark', ms(c.mixed), 'ms', 'igniter-start'], ['Lights', ms(c.lights), 'ms', 'igniter-start'], ['Ready', ms(c.ready), 'ms', 'igniter-start']]) + mx.flags(flagsOf(d, 'time'));
    },
    heat(d) {
      const e = d.engine;
      return rTable('Igniter', [['Heat output', e.power == null ? '-' : fmt(e.power / 1e3, 1), 'kW', 'igniter-engine'], ['Share of the engine flow', pc1(e.flow_share), '%', 'igniter-engine'], ['Engine flow it can heat', pc1(e.heat_share), e.T_ignite ? '% to ' + kd('T', e.T_ignite, 0) + ' ' + ku('T') : '%', 'igniter-engine']])
        + '<div class="sub2">Igniter flow, % of the engine flow</div><div id="igShare"></div>' + mx.table(['Igniters that lit an engine', '% of engine flow'], d.published.map(x => ['<span title="' + H(x.source) + '">' + H(x.name) + '</span>', pc1(x.share_lo) + (x.share_hi > x.share_lo ? ' to ' + pc1(x.share_hi) : '')])) + mx.flags(flagsOf(d, 'heat').concat(d.flags.filter(f => /^Whether/.test(f))));
    },
    late(d) {
      const l = d.delay;
      return rTable('Late ignition', (l.checked ? [['Collected in the delay', fmt(l.mass * 1e3, 1), 'g', 'igniter-delay'], ['Upper bound if it burns at once', kd('P', l.p_bound, 0), ku('P') + '(abs)', 'igniter-delay']] : [['Late-ignition check', 'not run', '', 'igniter-delay', 'need']]).concat([['Delay that stays at the limit', fmt(l.delay_limit * 1e3, 2), 'ms', 'igniter-delay', 'limit']])) + mx.flags(flagsOf(d, 'late'));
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
      const end = 1e3 * Math.max(w.off, w.t_90 || 0) * 1.03, span = (n, from, to, c) => (from == null ? [] : [[n, from * 1e3, to, c]]);
      const on = w.t_unchoke != null && w.t_ignition != null && w.off > w.t_unchoke ? '<div class="hint" id="igOn">The engine passes ' + fmt(KIND.P.to(w.p_unchoke), 1) + ' ' + ku('P') + '(abs) ' + ms(w.t_unchoke - w.t_ignition) + ' ms after it lights. By then the torch has to be off, purged, or at a pressure that stays above the engine.</div>' : '';
      o.innerHTML = (C.fresh('igniter-start', {}) ? '' : '<div class="hint">Inputs changed since this run</div>') + on + '<div class="sub2">When each is on, ms</div><div id="igWin"></div>' + mx.table(['Event', 'ms'], rows.map(r => [r[0], ms(r[1])])) + '<div class="act"><button class="bt sm" id="igUse">Use these igniter times on the Feed page</button></div>' + mx.flags(d.flags);
      C.spans(q('#igWin'), [].concat(span('Igniter', w.ready, w.off * 1e3, '--s4'), span(mx.prop().fuelName + ' in the chamber', w.arrives.fuel, end, '--s1'), span(mx.prop().oxName + ' in the chamber', w.arrives.ox, end, '--s3'), span('Engine burns', w.t_ignition, end, '--s2')), { lo: 0, hi: end, at: 1e3 * (w.t_unchoke != null ? w.t_unchoke : w.ready), label: w.t_unchoke != null ? 'torch no longer choked' : 'igniter ready', dec: 0 });
    }
  };
  document.addEventListener('change', e => {
    const t = e.target; if (t.id === 'igKind') {
      const k = t.value; if (k === 'torch') { ig.add(true); return; }
      engine.edit('igniter.device', { kind: k, energy: 1000, duration: 0.5, fire_at: 0, delay: 0, source: '' }); C.noteChange(); ig.draw(); return;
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
  const csv = () => { const d = res(), t = d.torch; saveText(csvOf(['quantity', 'value', 'unit'], [['oxygen flow', t.flows.ox, 'kg/s'], ['fuel flow at the spark', t.flows.core, 'kg/s'], ['cooling fuel flow', t.flows.coolant, 'kg/s'], ['oxygen orifice', t.d_orifice.ox, 'm'], ['core fuel orifice', t.d_orifice.core, 'm'], ['cooling fuel orifice', t.d_orifice.coolant, 'm'], ['throat', t.throat.d, 'm']]), (engine.cfg.name || 'design') + '_igniter.csv'); };
  /* the state of a part from its own flags: a failed check, then anything the calculation warns about. ok is what a part without flags says */
  const base = C.runState(['igniter'], has), partSt = (p, ok) => () => { const b = base(), d = res(); if (!b || !['fail', 'warn', 'pass'].includes(b[0]) || !d || (A.verdicts.igniter || {}).err) return b; const f = flagsOf(d, p), x = f.find(t => /^(spark|timing|torch|hard start):/i.test(t)); return x ? ['fail', x] : f.length ? ['warn', f[0]] : ok ? ['pass', ok] : null; };
  const part = (p, ok) => { const f = partSt(p, ok); return () => (torch() ? f() : null); }, t_ = () => { const d = res(); return torch() && d && d.torch || null; }, wait = () => (!torch() ? 'Only a torch has this' : t_() ? '' : none()), none = () => ((A.verdicts.igniter || {}).err && !((A.tk.igniter || {}).busy) ? 'No result for these inputs' : 'Calculating');
  const set = (path, v, say) => { engine.edit(path, v); C.noteChange(); ig.draw(); C.log(say + ' (one undoable edit).', 'k'); }, sizes = { label: 'Save the sizes, CSV', run: csv, off: wait };
  C.branch('8.1', { act: C.actOr(has, first, { get label() { return torch() ? sizes.label : 'Compare it with the engine'; }, run: () => (torch() ? csv() : C.selectNode('8.2')), off: () => (torch() ? wait() : '') }), key: () => (has() ? KINDS[engine.cfg.igniter.device.kind] : ''), st: partSt('own', 'Checked') });
  C.branch('8.1/size', { act: C.actOr(has, first, sizes), key: () => { const t = t_(); return t ? 'throat ' + kd('Lmm', t.throat.d, 2) + ' ' + ku('Lmm') : ''; }, st: part('size', 'The orifices are choked and the throat fits') });
  /* the pressure before it lights does not depend on the bore, so the margin goes with it */
  const bore = () => { const s = (t_() || {}).spark; return s && s.margin ? Math.ceil(engine.cfg.igniter.device.d_chamber * s.scatter / s.margin * 1e4) / 1e4 : null; };
  C.branch('8.1/spark', { act: C.actOr(has, first, { label: 'Widen the bore to the tested margin', run: () => { const v = bore(); set(D + 'd_chamber', v, 'Chamber bore ' + kd('Lmm', v, 1) + ' ' + ku('Lmm') + ': the margin is at the value above which every published test lit'); }, off: () => wait() || (bore() == null ? 'No published limit here' : bore() <= engine.cfg.igniter.device.d_chamber ? 'The margin is above it' : '') }), key: () => { const s = (t_() || {}).spark; return s && s.margin ? 'margin ×' + fmt(s.margin, 1) : ''; }, st: part('spark', 'Above the margin at which every test lit') });
  C.branch('8.1/time', { act: C.actOr(has, first, { label: 'Compare with the engine start', run: () => C.selectNode('8.3') }), key: () => { const t = t_(); return t ? 'ready at ' + ms(t.times.ready) + ' ms' : ''; }, st: part('time', 'It reaches its pressure before it shuts') });
  const limit = () => { const d = res(), v = d && d.delay && d.delay.delay_limit; return isNum(v) ? Math.floor(v * 1e5) / 1e5 : null; };
  const late = C.actOr(has, first, { label: 'Set the limit at full flow', run: () => { const v = limit(); set('igniter.delay', v, 'Delay to burning ' + fmt(v * 1e3, 2) + ' ms: the pressure bound is at the limit at full flow. More flows into an empty chamber, so run the start as well'); }, off: () => (limit() == null ? none() : engine.cfg.igniter.delay != null && Math.abs(engine.cfg.igniter.delay - limit()) < 1e-6 ? 'The delay is at the limit' : '') });
  /* the smallest flow share of the published torch, for a torch below it */
  const least = () => { const d = res(), p = d && d.published[d.published.length - 1]; return p ? Math.ceil(p.share_lo * d.engine.mdot * 1e5) / 1e5 : null; };
  const share = () => { const d = res(), e = d && d.engine; return e && e.flow_share ? pc1(e.flow_share) + ' % of the flow' : ''; };
  C.branch('8.2', { act: late, key: share });
  C.branch('8.2/heat', { act: C.actOr(has, first, { label: 'Set the flow of the published torch', run: () => { const v = least(); set(D + 'mdot', v, 'Torch flow ' + fmt(v * 1e3, 1) + ' g/s: the smallest share of the engine flow of the torch that lit a 2.8 kN thruster'); }, off: () => wait() || (engine.cfg.igniter.device.mdot >= least() ? 'The flow share is at or above it' : '') }), key: share, st: partSt('heat') });
  C.branch('8.2/late', { act: late, key: () => { const l = (res() || {}).delay; return l && l.checked ? 'up to ' + kd('P', l.p_bound, 0) + ' ' + ku('P') : ''; }, st: partSt('late', 'The delay is within the limit') });
  C.branch('8.3', { act: C.actOr(() => has() && fsys() && fsys().start, { get label() { return !has() ? first.label : !fsys() ? 'Start from the demo feed system' : 'Add valve times'; }, run: () => (!has() ? ig.add() : C.addFeedPart(fsys() ? 'start' : '')) }, { label: 'Run the start', doing: 'Running', run, busy: () => !!(A.tk['igniter-start'] && A.tk['igniter-start'].busy) }), key: () => { const d = has() && C.taskData('igniter-start'); return d ? 'burns at ' + ms(d.times.t_ignition) + ' ms' : ''; }, st: C.runState(['igniter-start'], has) });
  ST.igniter = {
    html: () => skeleton(card('sec-ign', 'igniter', 'Igniter', 'type, mixture and flow', '<div id="igIn"></div><div id="igOut"></div>')
      + card('sec-igsize', 'igniter', 'Throat and orifices', 'sizes that pass the flow at the supply pressures', '<div id="igSizeIn"></div><div id="igSize"></div>')
      + card('sec-igspark', 'igniter-spark', 'Spark', 'whether the spark lights the cold mixture', '<div id="igSparkIn"></div><div id="igSpark"></div>')
      + card('sec-igtime', 'igniter-start', 'Time to ready', 'from the valve command to full torch pressure', '<div id="igTimeIn"></div><div id="igTime"></div>')
      + card('sec-igeng', 'igniter-engine', 'Heat and flow', 'against the engine flow', '<div id="igHeat"></div><div id="igEng"></div>')
      + card('sec-iglate', 'igniter-delay', 'Late ignition', 'the cost of a late start', '<div id="igLate"></div><div id="igLateOut"></div>')
      + card('sec-igstart', 'igniter-start', 'Start sequence', 'on the feed system of this design', '<div class="act" id="igRunB"><button class="bt sm def mainact" id="igRun">Run the start</button></div><div id="ch-igst" hidden></div><div id="igSt"></div>'), inspector()),
    update() { q('#banner').innerHTML = C.banner(); C.fillInspector('igniter'); if (T1_()) ig.draw(); }
  };
})(CAE);
