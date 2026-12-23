// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: nozzle cut-back and swap on the frozen hardware, native, as item 2.7 of stage 2. The card is added to the Nozzle and chamber page by wrapping
   ST.nozzle.html / update once every script has loaded (so it survives a rewrite of the stage in another file). Runs the 'nozzle' task: thrust and I_sp against altitude, separation,
   separation for a cut-back, or the swapped nozzle on the same chamber. A bolt-on extension has its own stage (st_extension.js). */
(function (C) {
  const { q, qa, H, SY, GL, CHIPG, A, wk, cap, rTable, card, emptyMsg, T1_, T2_ } = C, ST = C.STAGE, mx = C.mx;
  const NZ = A.nz = Object.assign({ mode: 'cut', target: 'eps', val: 6, pc: null, of: null, sEps: 6, sDiv: 'cone', sAlpha: 15, sTn: 25, sTe: 10, sLf: 0.85 }, A.nz || {});
  const chip = (st, w) => '<td class="s s-' + st + '">' + CHIPG[st] + '<span>' + w + '</span></td>';

  /* NZ keeps an exit pressure in bar and a length in mm, the field shows the unit on the screen */
  const LENS = id => (id === 'val' && NZ.target === 'length' ? 'mm' : id === 'val' && NZ.target === 'pe' ? 'bar' : ''), shown = id => { const c = C.conv(LENS(id)); return c && isNum(+NZ[id]) ? sig(c.f(+NZ[id]), 5) : NZ[id]; };
  const row = (id, lab, val, unit, o) => { o = o || {}; const bad = o.need && String(val).trim() === ''; return '<tr' + (bad ? ' class="rowbad"' : '') + '><td class="sy">' + wk(o.wk || 'nozzle-ext', lab) + '</td><td class="v"><input data-nz="' + id + '" value="' + H(val) + '" inputmode="decimal"' + (o.ph ? ' placeholder="' + o.ph + '"' : '') + '><u>' + H(unit || '') + '</u></td>' + (bad ? chip('need', 'Needs input') : '<td></td>') + '</tr>'; };
  const sel = (id, lab, opts, cur, wkid) => '<tr><td class="sy">' + wk(wkid || 'nozzle-ext', lab) + '</td><td class="v"><select data-nzs="' + id + '">' + opts.map(o => '<option value="' + o[0] + '"' + (o[0] === cur ? ' selected' : '') + '>' + o[1] + '</option>').join('') + '</select></td><td></td></tr>';

  function formHTML() {
    const o = engine.cfg.operating; if (NZ.pc == null || NZ.forName !== engine.cfg.name) { NZ.pc = o.pc; NZ.of = o.of; if (!NZ.valSet && NZ.target === 'eps' && isNum(engine.cfg.chamber.eps)) NZ.val = sig(engine.cfg.chamber.eps * 0.8, 4); NZ.forName = engine.cfg.name; }
    let h = '<table class="q"><tr class="gh"><th colspan="3">Fire</th></tr>' + row('pc', 'Chamber pressure, ' + SY.pc, sig(KIND.P.to(NZ.pc), 5), ku('P') + '(abs)', { wk: 'perf' }) + row('of', 'Mixture ratio, ' + SY.of, sig(NZ.of, 4), '', { wk: 'perf' }) + '<tr class="gh"><th colspan="3">Change</th></tr>';
    if (NZ.mode === 'swap') h += sel('sDiv', 'New divergent part', [['cone', 'Cone'], ['parabola', 'Bell']], NZ.sDiv, 'nozzle-swap') + row('sEps', 'Area ratio, ' + SY.eps, NZ.sEps, '', { wk: 'nozzle-swap' }) + (NZ.sDiv === 'cone' ? row('sAlpha', 'Cone half-angle', NZ.sAlpha, '°', { wk: 'nozzle-swap' }) : row('sTn', 'Bell start angle', NZ.sTn, '°', { wk: 'nozzle-swap' }) + row('sTe', 'Bell exit angle', NZ.sTe, '°', { wk: 'nozzle-swap' }) + row('sLf', 'Bell length fraction', NZ.sLf, '', { wk: 'nozzle-swap' }));
    else {
      h += sel('target', 'Cut back to', [['eps', 'an area ratio'], ['pe', 'an exit pressure'], ['length', 'a length']], NZ.target) + row('val', NZ.target === 'eps' ? 'Area ratio, ' + SY.eps : NZ.target === 'pe' ? 'Exit pressure, ' + C.sub('p', 'e') : 'Throat to exit', shown('val'), NZ.target === 'pe' ? ku('P') + '(abs)' : NZ.target === 'length' ? ku('Lmm') : '');
    }
    return h + '</table>';
  }
  const change = () => {
    if (NZ.mode === 'swap') { const c = { eps: +NZ.sEps, divergent: NZ.sDiv }; if (NZ.sDiv === 'cone') c.alpha_deg = +NZ.sAlpha; else { c.theta_n_deg = +NZ.sTn; c.theta_e_deg = +NZ.sTe; c.l_frac = +NZ.sLf; } return c; }
    const v = num(String(NZ.val)), c = {}; c[NZ.target] = NZ.target === 'pe' ? v * 1e5 : NZ.target === 'length' ? v * 1e-3 : v;
    return c;
  };

  const EXT = {
    card: () => card('sec-ext', 'nozzle-ext', 'Cut-back and swap', 'thrust, I<sub>sp</sub> and separation on the frozen hardware',
      '<div class="act"><div class="seg" id="nzMode">' + [['cut', 'Cut back'], ['swap', 'Swap']].map(m => '<button data-nzm="' + m[0] + '" class="' + (NZ.mode === m[0] ? 'on' : '') + '">' + m[1] + '</button>').join('') + '</div><button class="bt sm def" id="nzRun">Work out the change</button><button class="bt sm" id="exGo">Open the extension stage</button><span class="hint" id="nzMsg">Separation and side loads are unvalidated.</span></div><div id="nzPic"></div><div class="two"><div id="nzForm"></div><div id="nzKpi"></div></div><div id="nzOut"></div>'),
    /* the wall of the design with the cut, or the new divergent part over it. An exit pressure is placed with the 1-D wall pressure */
    pic() {
      const h = q('#nzPic'), m = C.model; if (!h || !h.offsetParent || !C.nozzleDraw || !m) return; const t = A.tk.nzext, d = t && t.d && !t.busy && t.d.mode === NZ.mode && JSON.stringify((t.params || {}).change) === JSON.stringify(change()) ? t.d : null, v = +NZ.val, o = { part: 'cut', h: 200, over: [] };
      if (NZ.mode === 'cut') { const hit = NZ.target === 'length' ? v : NZ.target === 'eps' ? m.cx.find(x => x > m.xt && Math.pow(m.rAt(x) / m.rt, 2) >= v) : m.cx.find(x => x > m.xt && m.pwall(x) <= v); if (isNum(hit) && hit > m.xt && hit < m.xmax - 1e-3) o.cut = hit; }
      else if (d && d.contour_xr) { const w = d.contour_xr.filter((p, i, a) => p[0] >= 0 && (i % 6 === 0 || i === a.length - 1)); o.over = [{ n: 'New divergent part', c: '--s2', x: w.map(p => p[0] * 1e3), r: w.map(p => p[1] * 1e3) }]; }
      C.nozzleDraw(h, o); if (NZ.mode === 'cut' && o.cut == null && !h.querySelector('.hint')) h.insertAdjacentHTML('beforeend', '<div class="hint">The cut is outside this nozzle: it has to lie between the throat and the exit.</div>');
    },
    form() { const f = q('#nzForm'); if (f && !f.contains(document.activeElement)) f.innerHTML = formHTML(); },
    out() {
      const o = q('#nzOut'), k = q('#nzKpi'); if (!o) return; const t = A.tk.nzext; EXT.form(); EXT.pic();
      if (!t) { k.innerHTML = '<div class="hint">Not run. About 13 s.</div>'; o.innerHTML = ''; return; }
      if (t.busy) { k.innerHTML = emptyMsg('Solving the engine and the new nozzle'); o.innerHTML = ''; return; }
      const stale = !t.key.startsWith(engine.key()) ? '<div class="banner stl">' + GL.stale + '<span>The design has changed since this was worked out.</span></div>' : '';
      if (t.err) { k.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; o.innerHTML = ''; return; }
      const d = t.d; if (!d) return; if (d.mode !== NZ.mode) { k.innerHTML = '<div class="hint">The earlier ' + d.mode + ' result belongs to another change.</div>'; o.innerHTML = ''; return; }
      const sol = v => ['', 'solve'];
      if (d.mode === 'swap') {
        const sw = d.swapped || {}, pf = sw.performance || {}, dl = d.delta || {}, sp = d.separation || {}, a0 = (d.altitude || [])[0] || {};
        if (sw.ok === false) { k.innerHTML = '<div class="banner bad">' + GL.fail + '<span>The swapped nozzle does not give a working fire. ' + H(sw.infeasible || '') + '</span></div>'; o.innerHTML = ''; return; }
        k.innerHTML = stale + rTable('Swapped nozzle', [['Thrust, sea level', kd('F', a0.thrust, 0), ku('F'), 'delivered'], ['Change in thrust', isNum(dl.thrust) ? kd('F', dl.thrust, 0) : '-', ku('F'), 'delivered'], [SY.isp + ', sea level', fmt(a0.isp, 1), 's', 'delivered'], ['Change in ' + SY.isp, isNum(dl.isp_sl) ? fmt(dl.isp_sl, 1) : '-', 's', 'delivered'], [SY.pc, isNum(pf.pc_bar) ? kd('P', pf.pc_bar * 1e5, 1) : '-', ku('P') + '(abs)', 'perf'], ['Flow separates at sea level', sp.separated ? 'yes' : 'no', '', 'separation', sp.separated ? 'need' : 'solve'], ['Exit p / ambient', fmt(sp.pe_over_pa, 2), '', 'separation']]);
        o.innerHTML = '<div class="sub2">' + H((d.label || 'Swapped nozzle').replace(/^eps /, 'Area ratio ')) + ': thrust against altitude</div><div id="nzC1"></div><div class="sub2">' + SY.isp + ' against altitude</div><div id="nzC2"></div>' + mx.table(['Stays', 'Changes'], [[mx.flags(d.frozen), mx.flags(d.changed)]]) + mx.flags((d.flags || []).concat(sw.flags || []));
        EXT.chartsSwap(d); return;
      }
      const alt = d.altitude, s = d.sea_level, jt = d.joint || {}, cr = s.crossover, sp = d.separation || {}, gm = d.geometry || {};
      const spn = sp['cut-back'] || {}, spo = sp.existing || {};
      k.innerHTML = stale + rTable('Result', [['Thrust, sea level', kd('F', s.thrust_new, 0), ku('F'), 'delivered'], ['Was', kd('F', s.thrust_existing, 0), ku('F'), 'delivered'], ['Change', (s.penalty_pct >= 0 ? '+' : '') + fmt(s.penalty_pct, 1), '%', 'delivered'], [SY.isp + ', sea level', fmt(s.isp_new, 1), 's', 'delivered'], ['Was', fmt(s.isp_existing, 1), 's', 'delivered'], ['Vacuum thrust gain', (s.vacuum_gain_pct >= 0 ? '+' : '') + fmt(s.vacuum_gain_pct, 1), '%', 'delivered'],
          ['Better than the old nozzle above', cr && isNum(cr.z) ? fmt(cr.z / 1e3, 1) : '-', 'km', 'nozzle-ext']]);
      o.innerHTML = '<div class="sub2">Thrust against altitude</div><div id="nzC1"></div><div class="sub2">' + SY.isp + ' against altitude</div><div id="nzC2"></div>'
        + rTable('Separation and cut plane', [['Exit p / ambient, old, new', fmt(spo.pe_over_pa, 2) + ', ' + fmt(spn.pe_over_pa, 2), '', 'separation'], ['Exit p / separation p, old, new', fmt(spo.pe_over_psep, 2) + ', ' + fmt(spn.pe_over_psep, 2), '', 'separation'], ['Flow separates at sea level', spn.separated ? 'yes' : 'no', '', 'separation', spn.separated ? 'need' : 'solve'], ['Wall p at the cut', kd('P', jt.p_wall_1d, 2), ku('P') + '(abs)', 'nozzle-ext'], ['Removed length', kd('Lmm', gm.added_length, 0), ku('Lmm'), 'nozzle-ext'], ['New ' + SY.eps, fmt(gm.eps_new, 2), '', 'nozzle-ext']]) + mx.flags(d.flags);
      EXT.chartsCut(d);
    },
    chartsCut(d) {
      const al = d.altitude, mk = (id, key, f, unit) => { const ser = [['Existing', al.existing, '--s2'], ['Cut back', al['cut-back'], '--s1']].filter(a => a[1]).map(([n, r0, c]) => { const r = r0.filter(z => z.z != null); return { n, c, x: r.map(z => z.z / 1e3), y: r.map(z => f(z[key])) }; }); C.chart(q(id), { h: 150, series: ser, unit, xlab: 'altitude, km', dec: 0, tipTitle: x => fmt(x, 1) + ' km', right: 120, xlo: 0 }); };
      mk('#nzC1', 'thrust', v => KIND.F.to(v), ku('F')); mk('#nzC2', 'isp', v => v, 's');
    },
    chartsSwap(d) {
      const al = d.altitude, mk = (id, key, f, unit) => C.chart(q(id), { h: 150, series: [{ n: 'Swapped', c: '--s1', x: al.filter(z => z.z != null).map(z => z.z / 1e3), y: al.filter(z => z.z != null).map(z => f(z[key])) }], unit, xlab: 'altitude, km', dec: 0, tipTitle: x => fmt(x, 1) + ' km', right: 80, xlo: 0 });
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
    const m = e.target.closest('[data-nzm]'); if (m) { NZ.mode = m.dataset.nzm; qa('#nzMode button').forEach(b => b.classList.toggle('on', b === m)); EXT.form(); EXT.out(); }
    if (e.target.closest('#nzRun')) EXT.run();
  });
  EXT.run = () => {
      const msg = q('#nzMsg'); if (!NZ.pc || !NZ.of || NZ.pc <= 0 || NZ.of <= 0) { msg.textContent = 'Give the chamber pressure and O/F.'; return; }
      const ch = change(); if (Object.values(ch).some(v => typeof v === 'number' && !isFinite(v))) { msg.textContent = 'Every value needs to be a number.'; return; } msg.textContent = '';
      delete A.tk.nzext; const params = { mode: NZ.mode, change: ch, setting: mx.setting(NZ.pc, NZ.of) }; C.task('nzext', 'nozzle', params, { run: true, label: 'Nozzle ' + NZ.mode, stage: 'nozzle' }).params = params; EXT.out();
  };
  C.branch('2.7', { act: { label: 'Work out the change', doing: 'Working', run: () => EXT.run(), busy: () => !!(A.tk.nzext && A.tk.nzext.busy) }, 
    st: () => { const t = A.tk.nzext; if (!t || t.busy) return null; if (t.err) return ['fail', t.err]; if (t.d && !t.key.startsWith(engine.key())) return ['stale', 'The design has changed since this was worked out']; const s = t.d && (t.d.mode === 'swap' ? t.d.separation : (t.d.separation || {})['cut-back']); return s && s.separated ? ['fail', 'The changed nozzle separates at sea level'] : null; } });
  C.unitForms.push(() => { const f = q('#nzForm'); if (f) f.innerHTML = formHTML(); });
  document.addEventListener('change', e => { const el = e.target; if (el.dataset && el.dataset.nzs) { NZ[el.dataset.nzs] = el.value; el.blur(); EXT.form(); EXT.pic(); } });
  document.addEventListener('input', e => { const el = e.target, id = el.dataset && el.dataset.nz; if (!id) return; const v = num(el.value); if (isNum(v)) { NZ[id] = id === 'pc' ? KIND.P.from(v) : LENS(id) === 'bar' ? KIND.P.from(v) / 1e5 : LENS(id) === 'mm' ? KIND.Lmm.from(v) * 1e3 : v; if (id === 'val') NZ.valSet = true; el.classList.remove('bad'); EXT.pic(); } else el.classList.add('bad'); });
})(CAE);
