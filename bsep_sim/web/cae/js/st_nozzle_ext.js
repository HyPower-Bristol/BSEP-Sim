// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: nozzle extension, cut-back and swap on the frozen hardware, native, as item 2.7 of stage 2. The card is added to the Nozzle and chamber page by wrapping
   ST.nozzle.html / update once every script has loaded (so it survives a rewrite of the stage in another file). Runs the 'nozzle' task: thrust and I_sp against altitude, separation,
   joint, cooling and mass for an extension or a cut-back; the swapped nozzle on the same chamber. */
(function (C) {
  const { q, qa, H, SY, GL, CHIPG, A, wk, cap, rTable, card, emptyMsg, T1_, T2_ } = C, ST = C.STAGE, mx = C.mx;
  const NZ = A.nz = Object.assign({ mode: 'extend', target: 'eps', val: 15, shape: 'conical', alpha: '', thetaE: 10, cooling: 'radiation', emis: '', thick: 1.5, burn: 5, pc: null, of: null, sEps: 6, sDiv: 'cone', sAlpha: 15, sTn: 25, sTe: 10, sLf: 0.85 }, A.nz || {});
  const chip = (st, w) => '<td class="s s-' + st + '">' + CHIPG[st] + '<span>' + w + '</span></td>';

  /* NZ keeps an exit pressure in bar and a length in mm, the field shows the unit on the screen */
  const LENS = id => (id === 'thick' || id === 'val' && NZ.target === 'length' ? 'mm' : id === 'val' && NZ.target === 'pe' ? 'bar' : ''), shown = id => { const c = C.conv(LENS(id)); return c && isNum(+NZ[id]) ? sig(c.f(+NZ[id]), 5) : NZ[id]; };
  const row = (id, lab, val, unit, o) => { o = o || {}; const bad = o.need && String(val).trim() === ''; return '<tr' + (bad ? ' class="rowbad"' : '') + '><td class="sy">' + wk(o.wk || 'nozzle-ext', lab) + '</td><td class="v"><input data-nz="' + id + '" value="' + H(val) + '" inputmode="decimal"' + (o.ph ? ' placeholder="' + o.ph + '"' : '') + '><u>' + H(unit || '') + '</u></td>' + (bad ? chip('need', 'Needs input') : chip('fixed', 'Fixed')) + '</tr>'; };
  const sel = (id, lab, opts, cur, wkid) => '<tr><td class="sy">' + wk(wkid || 'nozzle-ext', lab) + '</td><td class="v"><select data-nzs="' + id + '">' + opts.map(o => '<option value="' + o[0] + '"' + (o[0] === cur ? ' selected' : '') + '>' + o[1] + '</option>').join('') + '</select></td>' + chip('fixed', 'Fixed') + '</tr>';

  function formHTML() {
    const o = engine.cfg.operating; if (NZ.pc == null || NZ.forName !== engine.cfg.name) { NZ.pc = o.pc; NZ.of = o.of; NZ.forName = engine.cfg.name; }
    let h = '<table class="q"><tr class="gh"><th colspan="3">Fire</th></tr>' + row('pc', SY.pc, sig(KIND.P.to(NZ.pc), 5), ku('P') + '(abs)', { wk: 'perf' }) + row('of', SY.of, sig(NZ.of, 4), '', { wk: 'perf' }) + '<tr class="gh"><th colspan="3">Change</th></tr>';
    if (NZ.mode === 'swap') h += sel('sDiv', 'New divergent part', [['cone', 'Cone'], ['parabola', 'Bell']], NZ.sDiv, 'nozzle-swap') + row('sEps', SY.eps, NZ.sEps, '', { wk: 'nozzle-swap' }) + (NZ.sDiv === 'cone' ? row('sAlpha', 'Cone half-angle', NZ.sAlpha, '°', { wk: 'nozzle-swap' }) : row('sTn', 'Bell start angle', NZ.sTn, '°', { wk: 'nozzle-swap' }) + row('sTe', 'Bell exit angle', NZ.sTe, '°', { wk: 'nozzle-swap' }) + row('sLf', 'Bell length fraction', NZ.sLf, '', { wk: 'nozzle-swap' }));
    else {
      h += sel('target', NZ.mode === 'cut' ? 'Cut back to' : 'Extend to', [['eps', 'an area ratio'], ['pe', 'an exit pressure'], ['length', 'a length']], NZ.target) + row('val', NZ.target === 'eps' ? SY.eps : NZ.target === 'pe' ? C.sub('p', 'e') : (NZ.mode === 'cut' ? 'Divergent length' : 'Added length'), shown('val'), NZ.target === 'pe' ? ku('P') + '(abs)' : NZ.target === 'length' ? ku('Lmm') : '');
      if (NZ.mode === 'extend') h += sel('shape', 'Extension shape', [['conical', 'Cone, tangent'], ['parabola', 'Continue the bell'], ['bell', 'New bell']], NZ.shape) + (NZ.shape === 'conical' ? row('alpha', 'Cone half-angle', NZ.alpha, '°', { ph: 'tangent' }) : '') + (NZ.shape === 'bell' ? row('thetaE', 'New exit angle', NZ.thetaE, '°') : '')
        + sel('cooling', 'Extension cooling', [['radiation', 'Radiation'], ['heat_sink', 'Heat sink'], ['regen', 'Jacket continued']], NZ.cooling) + (NZ.cooling === 'radiation' ? row('emis', 'Wall emissivity', NZ.emis, '', { need: 1, ph: 'required' }) : '') + row('thick', 'Extension wall', shown('thick'), ku('Lmm')) + (NZ.cooling === 'heat_sink' ? row('burn', 'Burn time', NZ.burn, 's') : '');
    }
    return h + '</table>';
  }
  const change = () => {
    if (NZ.mode === 'swap') { const c = { eps: +NZ.sEps, divergent: NZ.sDiv }; if (NZ.sDiv === 'cone') c.alpha_deg = +NZ.sAlpha; else { c.theta_n_deg = +NZ.sTn; c.theta_e_deg = +NZ.sTe; c.l_frac = +NZ.sLf; } return c; }
    const v = num(String(NZ.val)), c = {}; c[NZ.target] = NZ.target === 'pe' ? v * 1e5 : NZ.target === 'length' ? v * 1e-3 : v;
    if (NZ.mode === 'extend') { c.shape = NZ.shape; if (NZ.shape === 'conical' && NZ.alpha !== '') c.alpha_deg = +NZ.alpha; if (NZ.shape === 'bell') c.theta_e_deg = +NZ.thetaE; c.cooling = NZ.cooling; c.thickness = NZ.thick * 1e-3; if (NZ.cooling === 'radiation') c.emissivity = +NZ.emis; if (NZ.cooling === 'heat_sink') c.burn = +NZ.burn; }
    return c;
  };

  const EXT = {
    card: () => card('sec-ext', 'nozzle-ext', 'Extension, cut-back and swap', 'thrust, I<sub>sp</sub>, separation, joint and mass on the frozen hardware',
      '<div class="act"><div class="seg" id="nzMode">' + [['extend', 'Extend'], ['cut', 'Cut back'], ['swap', 'Swap']].map(m => '<button data-nzm="' + m[0] + '" class="' + (NZ.mode === m[0] ? 'on' : '') + '">' + m[1] + '</button>').join('') + '</div><button class="bt sm def" id="nzRun">Evaluate</button><span class="hint" id="nzMsg">About 13 s. Separation and side loads are unvalidated.</span></div><div class="two"><div id="nzForm"></div><div id="nzKpi"></div></div><div id="nzOut"></div>'),
    form() { const f = q('#nzForm'); if (f && !f.contains(document.activeElement)) f.innerHTML = formHTML(); },
    out() {
      const o = q('#nzOut'), k = q('#nzKpi'); if (!o) return; const t = A.tk.nzext; EXT.form();
      if (!t) { k.innerHTML = '<div class="hint">Not run. Press Evaluate.</div>'; o.innerHTML = ''; return; }
      if (t.busy) { k.innerHTML = emptyMsg('Solving the engine and the new nozzle'); o.innerHTML = ''; return; }
      if (t.err) { k.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; o.innerHTML = ''; return; }
      const d = t.d; if (!d) return; if (d.mode !== NZ.mode) { k.innerHTML = '<div class="hint">The earlier ' + d.mode + ' result belongs to another change. Press Evaluate.</div>'; o.innerHTML = ''; return; }
      const sol = v => ['', 'solve'];
      if (d.mode === 'swap') {
        const sw = d.swapped || {}, pf = sw.performance || {}, dl = d.delta || {}, sp = d.separation || {}, a0 = (d.altitude || [])[0] || {};
        if (sw.ok === false) { k.innerHTML = '<div class="banner bad">' + GL.fail + '<span>The swapped nozzle does not give a working fire. ' + H(sw.infeasible || '') + '</span></div>'; o.innerHTML = ''; return; }
        k.innerHTML = rTable('Swapped nozzle', [['Thrust, sea level', kd('F', a0.thrust, 0), ku('F'), 'delivered'], ['Change in thrust', isNum(dl.thrust) ? kd('F', dl.thrust, 0) : '-', ku('F'), 'delivered'], [SY.isp + ', sea level', fmt(a0.isp, 1), 's', 'delivered'], ['Change in ' + SY.isp, isNum(dl.isp_sl) ? fmt(dl.isp_sl, 1) : '-', 's', 'delivered'], [SY.pc, isNum(pf.pc_bar) ? kd('P', pf.pc_bar * 1e5, 1) : '-', ku('P') + '(abs)', 'perf'], ['Flow separates at sea level', sp.separated ? 'yes' : 'no', '', 'separation', sp.separated ? 'need' : 'solve'], ['Exit p / ambient', fmt(sp.pe_over_pa, 2), '', 'separation']]);
        o.innerHTML = '<div class="sub2">' + H(d.label || 'Swapped nozzle') + ': thrust against altitude</div><div id="nzC1"></div><div class="sub2">' + SY.isp + ' against altitude</div><div id="nzC2"></div>' + mx.table(['Stays', 'Changes'], [[mx.flags(d.frozen), mx.flags(d.changed)]]) + mx.flags((d.flags || []).concat(sw.flags || []));
        EXT.chartsSwap(d); return;
      }
      const alt = d.altitude, s = d.sea_level, jt = d.joint || {}, ms = d.mass, cl = d.cooling, cr = s.crossover, sp = d.separation || {}, gm = d.geometry || {};
      const melt = T2_() && T2_().limits && T2_().limits.find(l => l.name === 'T_wg_melt'), tw = cl && cl.T_w_max, hot = melt && isNum(tw) && tw > melt.max, spn = sp.extended || sp['cut-back'] || {}, spo = sp.existing || {};
      k.innerHTML = (hot ? '<div class="banner bad">' + GL.fail + '<span>The extension wall would melt: about ' + kd('T', tw, 0) + ' ' + ku('T') + ' against melting from ' + kd('T', melt.max, 0) + ' ' + ku('T') + '.</span></div>' : '')
        + rTable('Result', [['Thrust, sea level', kd('F', s.thrust_new, 0), ku('F'), 'delivered'], ['Was', kd('F', s.thrust_existing, 0), ku('F'), 'delivered'], ['Change', (s.penalty_pct >= 0 ? '+' : '') + fmt(s.penalty_pct, 1), '%', 'delivered'], [SY.isp + ', sea level', fmt(s.isp_new, 1), 's', 'delivered'], ['Was', fmt(s.isp_existing, 1), 's', 'delivered'], ['Vacuum thrust gain', (s.vacuum_gain_pct >= 0 ? '+' : '') + fmt(s.vacuum_gain_pct, 1), '%', 'delivered'],
          ['Better than the old nozzle above', cr && isNum(cr.z) ? fmt(cr.z / 1e3, 1) : '-', 'km', 'nozzle-ext'], ['Extension wall', cl && isNum(tw) ? kd('T', tw, 0) : '-', ku('T'), 'nozzle-ext', hot ? 'need' : 'solve'], ['Shell mass', ms && isNum(ms.mass_kg) ? fmt(ms.mass_kg * 1e3, 0) : '-', 'g', 'nozzle-ext']]);
      o.innerHTML = '<div class="sub2">Thrust against altitude</div><div id="nzC1"></div><div class="sub2">' + SY.isp + ' against altitude</div><div id="nzC2"></div>'
        + rTable('Separation and joint', [['Exit p / ambient, old, new', fmt(spo.pe_over_pa, 2) + ', ' + fmt(spn.pe_over_pa, 2), '', 'separation'], ['Exit p / separation p, old, new', fmt(spo.pe_over_psep, 2) + ', ' + fmt(spn.pe_over_psep, 2), '', 'separation'], ['Flow separates at sea level', spn.separated ? 'yes' : 'no', '', 'separation', spn.separated ? 'need' : 'solve'], ['Wall p at the joint', kd('P', jt.p_wall_1d, 2), ku('P') + '(abs)', 'nozzle-ext'], ['Wall angle mismatch', fmt(gm.mismatch_deg, 1), '°', 'nozzle-ext'], ['Added length', kd('Lmm', gm.added_length, 0), ku('Lmm'), 'nozzle-ext'], ['New ' + SY.eps, fmt(gm.eps_new, 2), '', 'nozzle-ext']]) + mx.flags(d.flags);
      EXT.chartsExt(d);
    },
    chartsExt(d) {
      const al = d.altitude, mk = (id, key, f, unit) => { const ser = [['Existing', al.existing, '--s2'], ['With the change', al.extended, '--s1'], ['New nozzle', al['new nozzle (same area ratio)'], '--s3']].filter(a => a[1]).map(([n, r, c]) => ({ n, c, x: r.map(z => z.z / 1e3), y: r.map(z => f(z[key])), dash: n === 'New nozzle' ? '5 4' : null })); C.chart(q(id), { h: 150, series: ser, unit, xlab: 'altitude, km', dec: 0, tipTitle: x => fmt(x, 1) + ' km', right: 120, xlo: 0 }); };
      mk('#nzC1', 'thrust', v => KIND.F.to(v), ku('F')); mk('#nzC2', 'isp', v => v, 's');
    },
    chartsSwap(d) {
      const al = d.altitude, mk = (id, key, f, unit) => C.chart(q(id), { h: 150, series: [{ n: 'Swapped', c: '--s1', x: al.map(z => z.z / 1e3), y: al.map(z => f(z[key])) }], unit, xlab: 'altitude, km', dec: 0, tipTitle: x => fmt(x, 1) + ' km', right: 80, xlo: 0 });
      mk('#nzC1', 'thrust', v => KIND.F.to(v), ku('F')); mk('#nzC2', 'isp', v => v, 's');
    }
  };

  const install = () => {
    const N = ST.nozzle; if (!N || N._ext) return; N._ext = 1; const h0 = N.html, u0 = N.update;
    N.html = function () {
      let h = h0.apply(this, arguments);
      return h.replace('</div><div class="side">', EXT.card() + '</div><div class="side">');
    };
    N.update = function () { const r = u0.apply(this, arguments); try { EXT.out(); } catch (e) { console.error(e); } return r; };
  };
  setTimeout(install, 0);

  document.addEventListener('click', e => {
    const m = e.target.closest('[data-nzm]'); if (m) { NZ.mode = m.dataset.nzm; if (NZ.mode === 'cut' && NZ.target === 'eps' && !NZ.valSet) { const ee = T1_() && T1_().geometry ? engine.cfg.chamber.eps : null; if (isNum(ee)) NZ.val = sig(ee * 0.8, 4); } else if (NZ.mode === 'extend' && !NZ.valSet) NZ.val = 15; qa('#nzMode button').forEach(b => b.classList.toggle('on', b === m)); EXT.form(); EXT.out(); }
    if (e.target.closest('#nzRun')) {
      const msg = q('#nzMsg'); if (!NZ.pc || !NZ.of || NZ.pc <= 0 || NZ.of <= 0) { msg.textContent = 'Give the chamber pressure and O/F.'; return; }
      if (NZ.mode === 'extend' && NZ.cooling === 'radiation' && String(NZ.emis).trim() === '') { msg.textContent = 'Radiation cooling needs the wall emissivity from you. No value is held for IN718, so none is assumed.'; return; }
      const ch = change(); if (Object.values(ch).some(v => typeof v === 'number' && !isFinite(v))) { msg.textContent = 'Every value needs to be a number.'; return; } msg.textContent = '';
      delete A.tk.nzext; C.task('nzext', 'nozzle', { mode: NZ.mode, change: ch, setting: mx.setting(NZ.pc, NZ.of) }, { run: true, label: 'Nozzle ' + NZ.mode, stage: 'nozzle' }); EXT.out();
    }
  });
  C.unitForms.push(() => { const f = q('#nzForm'); if (f) f.innerHTML = formHTML(); });
  document.addEventListener('change', e => { const el = e.target; if (el.dataset && el.dataset.nzs) { NZ[el.dataset.nzs] = el.value; EXT.form(); } });
  document.addEventListener('input', e => { const el = e.target, id = el.dataset && el.dataset.nz; if (!id) return; const v = num(el.value); if (id === 'alpha' || id === 'emis') NZ[id] = el.value.trim(); else if (isNum(v)) { NZ[id] = id === 'pc' ? KIND.P.from(v) : LENS(id) === 'bar' ? KIND.P.from(v) / 1e5 : LENS(id) === 'mm' ? KIND.Lmm.from(v) * 1e3 : v; if (id === 'val') NZ.valSet = true; el.classList.remove('bad'); } else el.classList.add('bad'); });
})(CAE);
