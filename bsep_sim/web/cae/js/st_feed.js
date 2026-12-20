// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stage 7 Feed, native. Pressure waterfall for each side (delivery, lines, jacket, orifice, injector, p_c, spare) from tier 1 and 2, the AEL stand
   limits and tank sizing from the 'fire' task on the frozen design, and the N2O self-pressurisation state when the oxidiser is N2O. */
(function (C) {
  const { q, qa, H, SY, GL, A, wk, cap, rTable, card, chartCard, skeleton, inspector, emptyMsg, T1_, T2_, el, cv } = C, ST = C.STAGE, mx = C.mx;
  const J1 = { p0: 92, m0: 1.41 };                         // AEL J1 IPA line: available bar(g) = 92 (1 - (flow / 1.41 kg/s)^2)

  /* more inspector rows, always listed (empty limits stay blank) */
  const addRows = () => {
    const rows = C.ROWS && C.ROWS.feed; if (!rows || rows.some(r => r.k === 'lo')) return;
    const R = (k, lab, path, o) => Object.assign({ k, lab, path, kind: 'P', opt: 1, wk: 'feed' }, o);
    rows.splice(rows.findIndex(r => r.k === 'lf') + 1, 0, R('lo', 'LOx line ' + SY.dp, 'feed.dp_lines_ox'), R('of', 'Fuel orifice ' + SY.dp, 'feed.dp_orifice_fuel'), R('oo', 'LOx orifice ' + SY.dp, 'feed.dp_orifice_ox'));
    rows.splice(rows.findIndex(r => r.k === 'mf') + 1, 0, R('mo', 'LOx flow limit', 'feed.mdot_ox_max', { kind: 'M' }));
  };
  addRows();

  /* ---------- waterfall: columns are bars; totals stand on zero, drops hang from the running level ---------- */
  function waterfall(host, items, o) {
    const W = Math.max(260, host.clientWidth || 520), Hh = o.h || 190, m = { l: 48, r: 10, t: 22, b: 36 }, n = items.length, bw = (W - m.l - m.r) / n;
    const top = Math.max(...items.map(i => Math.max(i.lo, i.hi))) * 1.08, bot = Math.min(0, ...items.map(i => Math.min(i.lo, i.hi))) * 1.1;
    const Y = v => m.t + (1 - (v - bot) / (top - bot)) * (Hh - m.t - m.b), ink = cv('--ink'), ink2 = cv('--ink2'), grid = cv('--grid'), axis = cv('--axis');
    let s = '';
    niceTicks(bot, top, 4).forEach(t => { s += '<line x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + Y(t) + '" y2="' + Y(t) + '" stroke="' + (t === 0 ? axis : grid) + '"/><text x="' + (m.l - 6) + '" y="' + (Y(t) + 4) + '" text-anchor="end" class="tick" fill="' + ink2 + '">' + fmt(t, 0) + '</text>'; });
    s += '<text x="' + (m.l - 6) + '" y="11" text-anchor="end" class="unit" fill="' + ink2 + '">' + o.unit + '</text>';
    items.forEach((it, i) => {
      const x = m.l + i * bw + bw * 0.14, w = bw * 0.72, y0 = Y(Math.max(it.lo, it.hi)), y1 = Y(Math.min(it.lo, it.hi));
      s += '<rect x="' + x.toFixed(1) + '" y="' + y0.toFixed(1) + '" width="' + w.toFixed(1) + '" height="' + Math.max(1.5, y1 - y0).toFixed(1) + '" fill="' + cv(it.c) + '"' + (it.neg ? ' fill-opacity=".85"' : '') + '/>';
      s += '<text x="' + (x + w / 2).toFixed(1) + '" y="' + (y0 - 5).toFixed(1) + '" text-anchor="middle" class="lab strong" fill="' + ink + '">' + it.t + '</text>';
      s += '<text x="' + (x + w / 2).toFixed(1) + '" y="' + (Hh - 18) + '" text-anchor="middle" class="tick" fill="' + ink2 + '">' + (bw < 58 ? ({ Delivery: 'Deliv.', Orifice: 'Orif.', Injector: 'Inj.', Jacket: 'Jkt.' }[it.n] || it.n) : it.n) + '</text>';
      if (i < n - 1 && it.lvl != null) s += '<line x1="' + (x + w).toFixed(1) + '" x2="' + (x + bw * 1.14).toFixed(1) + '" y1="' + Y(it.lvl).toFixed(1) + '" y2="' + Y(it.lvl).toFixed(1) + '" stroke="' + axis + '" stroke-dasharray="3 3"/>';
    });
    host.innerHTML = ''; host.classList.add('chart'); host.insertAdjacentHTML('beforeend', '<svg width="' + W + '" height="' + Hh + '" viewBox="0 0 ' + W + ' ' + Hh + '" style="display:block">' + s + '</svg>');
  }
  const bar = v => KIND.P.to(v);
  function budgetItems(x, jdp, pc, name) {
    const lines = [['Delivery', x.delivery, '--s1', 'tot'], ['Lines', x.lines, '--axis', 'drop']];
    if (jdp != null) lines.push(['Jacket', jdp, '--s2', 'drop']);
    lines.push(['Orifice', x.orifice, '--s4', 'drop'], ['Injector', x.injector_dp, '--s5', 'drop']);
    const items = []; let lvl = 0;
    lines.forEach(l => { if (l[3] === 'tot') { lvl = l[1]; items.push({ n: l[0], lo: 0, hi: bar(l[1]), c: l[2], t: fmt(bar(l[1]), bar(l[1]) >= 100 ? 0 : 1), lvl: bar(lvl) }); } else { const hi = lvl; lvl -= l[1]; items.push({ n: l[0], lo: bar(lvl), hi: bar(hi), c: l[2], t: Math.abs(bar(l[1])) < 0.05 ? '0' : '-' + fmt(bar(l[1]), 1), lvl: bar(lvl) }); } });
    const spare = lvl - pc; items.push({ n: jdp != null ? 'Spare' : 'Left', lo: bar(Math.min(pc, lvl)), hi: bar(Math.max(pc, lvl)), c: spare < 0 ? '--crit' : '--s3', t: (spare >= 0 ? '+' : '-') + fmt(Math.abs(bar(spare)), 1), neg: spare < 0, lvl: null });
    items.push({ n: 'pc', lo: 0, hi: bar(pc), c: '--s7', t: fmt(bar(pc), 0) });
    return { items, spare, sum: [x.delivery, x.lines].concat(jdp != null ? [jdp] : [], [x.orifice, x.injector_dp, pc]) };
  }
  const handCalc = (b, jdp) => 'Hand calc, ' + ku('P') + ': ' + fmt(bar(b.sum[0]), 2) + b.sum.slice(1).map(v => ' - ' + fmt(bar(v), 2)).join('') + ' = ' + (b.spare >= 0 ? '' : '') + fmt(bar(b.spare), 2) + (b.spare < 0 ? ' (short)' : ' spare');

  /* ---------- N2O state ---------- */
  async function n2oCurve() {
    if (A.n2oCurve) return A.n2oCurve; if (A.n2oBusy) return null; A.n2oBusy = true; const Ts = []; for (let T = 250; T <= 306; T += 4) Ts.push(T);
    try { const r = await Promise.all(Ts.map(T => api('GET', '/api/n2o?T=' + T))); A.n2oCurve = { T: Ts, p: r.map(x => x.p_sat) }; } catch (e) { A.n2oCurve = { err: e.message }; }
    A.n2oBusy = false; C.pageRefresh(); return A.n2oCurve;
  }

  ST.feed = {
    html() {
      addRows(); const ox = mx.prop().ox;
      return skeleton(
        card('sec-budget', 'feed', 'Pressure budget', 'delivery down to the spare, absolute pressure', '<div class="two"><div><div class="sub2">Fuel side</div><div id="wfFuel"></div><div class="hint" id="wfFuelH"></div></div><div><div class="sub2">' + mx.prop().oxName + ' side</div><div id="wfOx"></div><div class="hint" id="wfOxH"></div></div></div>')
        + (ox === 'N2O' ? card('sec-n2o', 'n2o-feed', 'N2O at the tank', 'self-pressurised: the tank pressure is the vapour pressure', '<div id="ch-n2o"></div><div id="n2oTbl"></div>') : '')
        + card('sec-stand', 'feed', 'Stand limits', 'AEL J1, ICD AEDN-1904 issue 2', '<div id="ch-stand"></div><div id="standTbl"></div>')
        + card('sec-tanks', 'feed', 'Tanks', 'stand tank against the fire you want', '<div class="act"><label>Fire time <input id="feedBurn" class="txt" value="' + (A.feedBurn || 5) + '" style="width:52px;text-align:right"> s</label><span class="hint" id="tankMsg"></span></div><div id="tankTbl"></div>')
        + card('sec-lines', 'feed', 'Lines, valves, regulators', 'not built', '<div class="coming" style="padding:10px 12px">Line losses are one input (Δp in the table). Valve, regulator and filter models are reserved for item 7.3.</div>'),
        '<div id="feedBanner"></div>' + inspector() + '<div class="panelbox"><div id="results"></div></div>');
    },
    update() {
      addRows(); q('#banner').innerHTML = C.banner(); C.fillInspector('feed'); const t = T1_(), t2 = T2_(); if (!t) return;
      if (!engine.cfg.feed || !t.feed || !t.feed.fuel) { q('#wfFuel').innerHTML = '<div class="empty">This design has no feed block.</div><div class="act"><button class="bt sm def" id="addFeedB">Add a feed block</button></div>'; return; }
      const f = t.feed, pc = t.perf.pc, jdp = t2 && t2.summary ? t2.summary.jacket_dp : null, ox = mx.prop();
      const bf = budgetItems(f.fuel, jdp, pc), bo = budgetItems(f.ox, null, pc);
      waterfall(q('#wfFuel'), bf.items, { unit: ku('P') + '(abs)' }); waterfall(q('#wfOx'), bo.items, { unit: ku('P') + '(abs)' });
      q('#wfFuelH').textContent = (jdp == null ? 'Jacket drop is still being calculated. ' : '') + handCalc(bf); q('#wfOxH').textContent = handCalc(bo);
      const flowRow = (nm, x) => [nm + ' flow', fmt(x.mdot, 4), 'kg/s', 'feed'];
      q('#results').innerHTML = rTable('Fuel side', [['Delivery', kd('P', f.fuel.delivery, 1), ku('P') + '(abs)', 'feed', 'fixed'], ['Pressure needed', kd('P', f.fuel.delivery - bf.spare, 1), ku('P') + '(abs)', 'feed'], ['Spare', kd('P', bf.spare, 2), ku('P'), 'feed', bf.spare < 0 ? 'need' : 'solve'], flowRow('Fuel', f.fuel), ['Stand flow limit', f.fuel.mdot_max != null ? fmt(f.fuel.mdot_max, 2) : 'none', 'kg/s', 'feed', 'limit']])
        + rTable(ox.oxName + ' side', [['Delivery', kd('P', f.ox.delivery, 1), ku('P') + '(abs)', 'feed', 'fixed'], ['Spare', kd('P', bo.spare, 2), ku('P'), 'feed', bo.spare < 0 ? 'need' : 'solve'], flowRow(ox.oxName, f.ox), ['Stand flow limit', f.ox.mdot_max != null ? fmt(f.ox.mdot_max, 2) : 'none', 'kg/s', 'feed', 'limit']]);
      q('#feedBanner').innerHTML = (bf.spare < 0 ? '<div class="banner bad">' + GL.fail + '<span>No spare fuel pressure: short by ' + kd('P', -bf.spare, 2) + ' ' + ku('P') + '.</span></div>' : '') + (bo.spare < 0 ? '<div class="banner bad">' + GL.fail + '<span>' + ox.oxName + ' side is short by ' + kd('P', -bo.spare, 2) + ' ' + ku('P') + '.</span></div>' : '');
      if (ox.ox === 'N2O') this.n2o(t, f); this.stand(t, f, bf); this.tanks(t);
    },
    n2o(t, f) {
      const p = t.propellant, h = q('#n2oTbl'); if (!h || !p || p.n2o_p_sat == null) return; const mg = p.n2o_p_sat_margin;
      h.innerHTML = rTable('State', [['Tank T', kd('T', p.n2o_T_tank, 1), ku('T'), 'n2o-feed', 'fixed'], [C.sub('p', 'sat'), kd('P', p.n2o_p_sat, 1), ku('P'), 'n2o-feed'], [C.sub('ρ', 'liquid'), fmt(p.n2o_rho_liquid, 0), 'kg/m³', 'n2o-feed'], [C.sub('T', 'r'), fmt(p.n2o_T_reduced, 3), '', 'n2o-hazard'], [C.sub('p', 'sat') + ' - ' + C.sub('p', 'inj'), mg == null ? '-' : kd('P', mg, 1), ku('P'), 'n2o-feed', mg != null && mg < 0 ? 'need' : 'solve']]);
      n2oCurve(); const cur = A.n2oCurve; if (!cur || cur.err) { q('#ch-n2o').innerHTML = emptyMsg(cur && cur.err ? H(cur.err) : 'Calculating'); return; }
      C.chart(q('#ch-n2o'), { h: 150, series: [{ n: 'Vapour p', c: '--s1', x: cur.T.map(T => KIND.T.to(T)), y: cur.p.map(v => KIND.P.to(v)) }], unit: ku('P') + '(abs)', xlab: 'tank T, ' + ku('T'), dec: 0, limit: { y: KIND.P.to(f.ox.delivery), label: 'Delivery ' + kd('P', f.ox.delivery, 1) }, mark: { x: KIND.T.to(p.n2o_T_tank), y: KIND.P.to(p.n2o_p_sat), label: 'Tank' }, tipTitle: x => fmt(x, 1) + ' ' + ku('T'), right: 24 });
    },
    stand(t, f, bf) {
      const host = q('#ch-stand'), tbl = q('#standTbl'); if (!host) return; const r = mx.auto('fire-feed', 'fire', { setting: mx.setting(t.perf.pc, t.perf.of) }, 'Predicted fire (stand limits, tanks)', 'feed'), d = r.d, mf = f.fuel.mdot, ipa = mx.prop().fuel === 'IPA';
      const fe = d && d.feed;
      if (ipa) {
        const xs = [], ys = []; for (let m = 0; m <= J1.m0 * 0.999; m += 0.02) { xs.push(m); ys.push(KIND.P.to(J1.p0 * (1 - Math.pow(m / J1.m0, 2)) * 1e5)); }
        const need = fe ? fe.p_fuel_required : f.fuel.delivery - bf.spare;
        C.chart(host, { h: 160, series: [{ n: 'J1 limit', c: '--s1', x: xs, y: ys }], xlo: 0, xhi: J1.m0, unit: ku('P') + '(g)', xlab: 'IPA flow, kg/s', dec: 0, marks: [{ x: mf, y: KIND.P.to(need - 101325), label: 'Needed', dy: 18 }, { x: mf, y: KIND.P.to(f.fuel.delivery - 101325), label: 'Set', dy: -9 }], tipTitle: x => fmt(x, 2) + ' kg/s', right: 24 });
      } else host.innerHTML = '<div class="hint">The J1 delivery line is held for IPA. This fuel has no stand curve.</div>';
      if (!d) { tbl.innerHTML = mx.note(r, 'about 15 s'); return; }
      const fd = d.feed, st = d.propellant || {};
      tbl.innerHTML = rTable('Limits in force', [['Fuel delivery, stand limit', kd('P', fd.p_fuel_limit - 101325, 1), ku('P') + '(g)', 'feed', 'limit'], ['Fuel pressure needed', kd('P', fd.p_fuel_required - 101325, 1), ku('P') + '(g)', 'feed'], ['Fuel margin to the stand', kd('P', fd.p_fuel_margin, 2), ku('P'), 'feed', fd.p_fuel_margin < 0 ? 'need' : 'solve'],
        [mx.prop().oxName + ' delivery, stand limit', kd('P', fd.p_ox_limit - 101325, 1), ku('P') + '(g)', 'feed', 'limit'], [mx.prop().oxName + ' margin to the stand', kd('P', fd.p_ox_margin, 2), ku('P'), 'feed', fd.p_ox_margin < 0 ? 'need' : 'solve']])
        + mx.flags([].concat((d.checks || []).filter(c => /pressure|flow|stand|burn/i.test(c.name) && c.status !== 'ok').map(c => c.name + ': ' + c.status)));
      A.feedStand = d;
    },
    tanks(t) {
      const host = q('#tankTbl'); if (!host) return; const d = A.feedStand, pr = d && d.propellant; if (!pr) { host.innerHTML = '<div class="hint">Waiting for the predicted fire.</div>'; return; }
      const b = +A.feedBurn || 5, mf = t.perf.mdot_fuel, mo = t.perf.mdot_ox, st = pr.fuel_start_stop_kg, fuelL = 11.5;        // usable fuel tank, ICD AEDN-1904 p9
      const Lf = (mf * b + st) / pr.fuel_tank_kg * fuelL;
      host.innerHTML = mx.table(['', 'Stand tank', 'This fire', 'Longest fire'], [['Fuel, usable kg', fmt(pr.fuel_tank_kg, 2), fmt(mf * b + st, 2), fmt(pr.burn_fuel_s, 1) + ' s'], ['Fuel volume, L', fmt(fuelL, 1), fmt(Lf, 1), ''], [mx.prop().oxName + ', kg', fmt(pr.ox_tank_kg, 1), fmt(mo * b, 2), fmt(pr.burn_ox_s, 0) + ' s']])
        + '<div class="hint">Fuel includes ' + fmt(st, 1) + ' kg for start, stop and purge. Longest fire is the shorter of the two tanks: ' + fmt(pr.burn_available_s, 1) + ' s.</div>';
      const m = q('#tankMsg'); if (m) m.textContent = Lf > fuelL ? 'This fire needs more fuel than the stand tank holds.' : '';
    }
  };
  function sub_(a, b) { return a + '<sub>' + b + '</sub>'; }

  document.addEventListener('input', e => { if (e.target.id === 'feedBurn') { const v = num(e.target.value); if (isNum(v) && v > 0 && v < 600) { A.feedBurn = v; e.target.classList.remove('bad'); ST.feed.tanks(T1_()); } else e.target.classList.add('bad'); } });
  document.addEventListener('click', e => { if (e.target.closest('#addFeedB')) { engine.edit('feed', { p_fuel_delivery: engine.cfg.operating.pc * 1.5, p_ox_delivery: engine.cfg.operating.pc * 1.5, dp_inj_over_pc_fuel: 0.2, dp_inj_over_pc_ox: 0.2 }); C.noteChange(); } });
  C.feedViz = { waterfall, budgetItems };
})(CAE);
