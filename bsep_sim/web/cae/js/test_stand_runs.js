// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE Test mode: further cards of T8 Stand, each with its own inputs and one task (bsep_sim/stand, docs/models/stand.md).
   A card is { html(), draw(): inputs, result(): last result }. Blank inputs are sent as blank: the server lists what they leave unchecked. */
(function (C) {
  const { q, H, GL, A } = C, TM = C.TM, cards = TM.standCards = [];
  const flags = TM.standFlags = l => (l && l.length ? '<ul class="flagl">' + l.map(f => '<li>' + H(C.unitText(f)) + '</li>').join('') + '</ul>' : '');
  const th = a => '<tr class="gh">' + a.map((x, i) => '<th' + (i ? ' style="text-align:right"' : '') + '>' + x + '</th>').join('') + '</tr>', td = a => '<tr>' + a.map((x, i) => '<td class="' + (i ? 'v' : 'sy') + '">' + x + '</td>').join('') + '</tr>';
  const table = TM.standTable = (head, rows) => '<div class="tm-scroll"><table class="q tm-chk">' + th(head) + rows.map(td).join('') + '</table></div>';
  const blank = o => { const r = {}; Object.keys(o).forEach(k => { if (o[k] != null && o[k] !== '') r[k] = o[k]; }); return r; };
  /* the headline of a result: ok only when nothing in it was left unchecked */
  const banner = TM.standBanner = (ok, text, l) => { const nc = (l || []).some(f => f.startsWith('NOT CHECKED')); return '<div class="banner' + (ok ? '' : ' bad') + '">' + (!ok ? GL.fail : nc ? GL.need : GL.pass) + '<span>' + text + (ok && nc ? '. Parts are not checked, see the list' : '') + '</span></div>'; };
  const checks = l => (l && l.length ? table(['Check', 'Model', 'Check value', 'Ratio'], l.map(k => ['<span title="' + H(k.method) + '">' + H(k.quantity) + '</span>', sig(k.sim, 4) + ' ' + k.unit, sig(k.hand, 4) + ' ' + k.unit, fmt(k.ratio, 3)])) : '');
  /* one card: key names the state TM.sr[key], rows() the inputs, show(result) the page of a result */
  const card = (key, sec, wiki, title, sub, task, param, o) => {
    const st = () => (TM.sr[key] = TM.sr[key] || { v: Object.assign({}, o.start), last: null }), id = 'sr' + key;
    const c = { key,
      html: () => TM.card(sec, wiki, title, sub, '<div id="' + id + 'In"></div><div class="act"><button class="bt sm def" id="' + id + 'Run">' + o.button + '</button>' + (o.demo === false ? '' : '<button class="bt sm" id="' + id + 'Ex">Fill in made-up values</button>') + '<span class="hint" id="' + id + 'Msg"></span></div><div id="' + id + 'Out"></div>'),
      draw() { const b = q('#' + id + 'In'); if (b) { const r = o.rows(st().v, () => this.draw()), h = Math.ceil(r.length / 2); b.innerHTML = '<div class="two"><div>' + TM.tbl('', r.slice(0, h)) + '</div><div>' + TM.tbl('', r.slice(h)) + '</div></div>'; } this.result(); },
      params: () => Object.assign({ [param]: o.pack ? o.pack(st().v) : blank(st().v) }, o.setting === false ? {} : { setting: TM.setting() }),
      go() { const m = q('#' + id + 'Msg'); const gap = o.rows(st().v).filter(r => r.opt === false && st().v[r.id.split('.').pop()] == null).map(r => r.lab); if (gap.length) { m.textContent = 'Enter ' + gap.join(', ').toLowerCase() + '.'; return; } let p; try { p = this.params(); } catch (e) { m.textContent = e.message; return; } m.textContent = ''; st().last = p; TM.run('t8' + key, task, p, title); this.result(); },
      result() {
        const b = q('#' + id + 'Out'); if (!b) return; const s = st(), t = s.last ? TM.get('t8' + key, s.last) : null, d = t && t.d; let old = false; try { old = !!(d && JSON.stringify(this.params()) !== JSON.stringify(s.last)); } catch (e) { old = true; }
        b.innerHTML = TM.taskBanner(old ? Object.assign({}, t, { old: true }) : t, '') + (d ? o.show(d) + checks(d.checks) + flags(d.flags) : '');
      },
      async fill() { const m = q('#' + id + 'Msg'); try { const d = await engine.run('stand_examples', {}); st().v = Object.assign({}, d[param + '_' + key]); this.draw(); } catch (e) { m.textContent = e.message; } } };
    cards.push(c); return c;
  };
  TM.standCard = card;
  const init0 = TM.fireInit; TM.fireInit = () => { init0(); TM.sr = {}; };
  document.addEventListener('click', e => { if (A.node !== 'T8' || A.mode !== 'test') return; const b = e.target.closest('button'); if (!b) return; cards.forEach(c => { if (b.id === 'sr' + c.key + 'Run') c.go(); if (b.id === 'sr' + c.key + 'Ex') c.fill(); }); });
  const F = (v, pre) => (k, lab, x) => Object.assign({ id: pre + k, lab, opt: true, ph: 'not known', zero: true, get: () => v[k], set: y => { v[k] = y; } }, x || {});

  /* ---------------- water in the jacket ---------------- */
  card('water', 'sec-stwater', 'stand-water', 'Water in the jacket', 'which flow measures the heat load of this fire', 'stand_water', 'run', {
    button: 'Plan the water run', start: { points: 6, T_in: 293.15 },
    rows: v => { const f = F(v, 'sw.'), W = { wk: 'stand-water' }, pc = { scale: 100, unit: '%' }; return [f('p_in', 'Water pressure at the inlet', Object.assign({ kind: 'P', basis: 'abs', opt: false, ph: 'needed' }, W)), f('T_in', 'Water temperature', { kind: 'T', opt: false }), f('flow_low', 'Lowest flow to try', { kind: 'M', opt: false, ph: 'needed' }), f('flow_high', 'Highest flow to try', { kind: 'M', opt: false, ph: 'needed' }), f('flow_max', 'Supply gives up to', { kind: 'M' }),
      f('p_drain', 'Pressure behind the jacket', { kind: 'P', basis: 'abs' }), f('err_mdot', 'Flow meter error', pc), f('err_dT', 'Error of the rise', { kind: 'dT', dp: 3 }), f('target', 'Heat load wanted within', pc), f('tau', 'Thermometer time constant', { unit: 's' })]; },
    show: d => {
      const k = d.pick, n = (v, f) => (v == null ? '-' : f(v));
      return banner(!!k, k ? 'Use ' + fmt(k.mdot, 3) + ' kg/s, ' + fmt(k.water_used, 1) + ' kg for the burn' : 'No flow in this range works', d.flags)
        + table(['kg/s', 'Heat, kW', 'Rise, ' + ku('dT'), 'Out, ' + ku('P'), 'Hot wall, ' + ku('T'), 'Wet wall below boiling, ' + ku('dT'), 'Error', 'Use'], d.rows.map((r, i) => [fmt(r.mdot, 3), n(r.Q, v => fmt(v / 1e3, 0)), n(r.rise, v => fmt(KIND.dT.to(v), 1)), n(r.p_out, v => kd('P', v, 1)), n(r.T_wg, v => kd('T', v, 0)), n(r.wall_margin, v => fmt(KIND.dT.to(v), 0)), r.error == null ? 'not checked' : '±' + fmt(100 * r.error, 2) + ' %', k && k.index === i ? '<b>this one</b>' : r.usable ? 'yes' : H(r.why.join(', '))]))
        + (k ? TM.ro('This run', [['Reading settles in', k.settle == null ? 'not checked' : fmt(k.settle, 1), k.settle == null ? '' : 's', 'stand-water', k.settle == null ? 'need' : 'solve'], ['Heat load factor known within', k.factor_error == null ? 'not checked' : fmt(100 * k.factor_error, 1), k.factor_error == null ? '' : '%', 'stand-water', k.factor_error == null ? 'need' : 'solve'], ['Same fire cooled by its fuel', n(d.fuel.Q, v => fmt(v / 1e3, 0)), 'kW', 'stand-water', 'solve'], ['Fuel injector drop / p<sub>c</sub>, this run and the other', fmt(k.dp_fuel_over_pc, 3) + ', ' + n(d.fuel.dp_fuel_over_pc, v => fmt(v, 3)), '', 'stand-water', 'solve']]) : '');
    }
  });
})(CAE);
