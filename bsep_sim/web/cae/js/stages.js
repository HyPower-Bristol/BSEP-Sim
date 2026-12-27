// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stage pages. Each stage is html() (static skeleton with sections that tree items scroll to) and update() (fills tables and charts from the live
   results). Tasks go through engine.run (the existing tier-3 task protocol); results are cached against the inputs they were computed for. */
(function (C) {
  const { q, qa, H, SY, GL, CHIPG, CHIPW, A, wk, cap, rTable } = C;
  const ST = C.STAGE = {};
  const T1_ = () => engine.s.t1, T2_ = () => engine.s.t2;
  A.tk = {}; A.fig = {};
  const tkey = () => engine.key();

  /* ---- tasks: one at a time per task name, cached against the inputs, progress shown in the job manager ---- */
  const chain = {};
  C.task = (id, name, params, o) => {
    o = o || {}; const key = tkey() + JSON.stringify(params || {}); let t = A.tk[id];
    if (t && t.key === key && (t.busy || t.d || t.err)) return t;
    if (!o.run) return t && t.key === key ? t : (t ? Object.assign({}, t, { old: true }) : null);
    const base = tkey(), mine = A.tk[id] = { key, busy: true, d: null, err: null, name, id, label: o.label || name, stage: o.stage || A.stage, t0: Date.now(), prev: t && t.d };
    const job = C.jobStart(mine.label, mine.stage, () => engine.cancel(name), name);
    const prior = chain[name] || Promise.resolve();
    const go = prior.catch(() => { }).then(() => {
      if (A.tk[id] !== mine) { mine.busy = false; C.jobEnd(job, 'Aborted'); return; }
      return engine.run(name, params || {}).then(d => { mine.d = d; mine.busy = false; C.jobEnd(job, 'Completed'); }, e => { mine.busy = false; if (e && e.superseded) { mine.superseded = true; C.jobEnd(job, 'Aborted'); } else { mine.err = CAE_FIX.plain(e.message); C.jobEnd(job, 'Aborted', mine.err); C.log('Job "' + mine.label + '" did not finish: ' + mine.err, 'e'); } });
    }).then(() => { if (!mine.superseded) C.keepVerdict(id, base, mine, params); if (A.tk[id] === mine) { if (mine.d && o.done) o.done(mine.d); C.afterTask(id); } });
    chain[name] = go;
    return mine;
  };
  C.taskData = id => { const t = A.tk[id]; return t && t.key === tkey() + JSON.stringify(t.params || {}) ? t.d : (t && t.d && t.key.startsWith(tkey()) ? t.d : null); };
  const fresh = (id, params) => { const t = A.tk[id]; return t && t.key === tkey() + JSON.stringify(params || {}) ? t : null; };
  C.fresh = fresh;
  /* The last finished verdict of every task, for the inputs it ran on. A repeat that is running, stopped or lost leaves it in place. Only the same run can replace it */
  C.keepVerdict = (id, base, t, params) => { if (t.d || t.err) (A.verdicts = A.verdicts || {})[id] = { base, burn: (params || {}).burn_s, err: t.err, verdict: t.d && t.d.verdict, why: t.d && t.d.why }; };
  /* results of the checks the feed and igniter blocks run on themselves, for the stage badges: ST.ownRuns lists them */
  C.ownRuns = () => C.STATE.ownRuns(engine.cfg || {}, A.verdicts || {}, tkey(), +A.feedBurn || 5);

  /* ---- layout helpers ---- */
  const card = (id, wkid, title, subt, body, right) => '<div class="xyt" id="' + id + '">' + cap(wkid, title, subt, right) + '<div class="cbd">' + body + '</div></div>';
  const chartCard = (id, wkid, title, subt, hid, right) => card(id, wkid, title, subt, '<div id="' + hid + '"></div>', right);
  const busyNote = t => t && t.busy ? C.progBox(t.name, 'Calculating') : '';
  const emptyMsg = m => '<div class="empty">' + m + '</div>';
  const banner = () => {
    const st = C.state && C.state.stages[A.stage]; if (!st) return ''; let h = '';
    if (st.status === 'need') h += '<div class="banner bad">' + GL.need + '<span>Needs input: ' + H(st.why.replace(/^Needs /, '')) + '. Set the value in the table on the right.</span></div>';
    else if (st.cause && st.status === 'stale') h += '<div class="banner stl">' + GL.stale + '<span>Stale. Cause: ' + H(st.cause.label) + '.</span><button class="bt sm" data-act="run">Run</button></div>';
    else if (st.status === 'fail') h += '<div class="banner bad">' + GL.fail + '<span>' + H(st.why) + '.</span></div>';
    const v = engine.s.valid; if (!v.ok && v.v === engine.s.v) h += '<div class="banner bad">' + GL.fail + '<span>' + H((v.errors[0] || {}).message || 'These values do not fit together') + '</span></div>';
    const er = C.serverMessage(); if (er) h += '<div class="banner bad" id="serverr">' + GL.fail + '<span>Not calculated: ' + H(er) + '. The figures below are from the last valid values.</span></div>';
    return h;
  };
  C.banner = banner;
  const skeleton = (lcol, side) => '<div id="banner"></div><div class="xy"><div class="lcol">' + lcol + '</div><div class="side">' + side + '</div></div>';
  const inspector = () => '<div class="panelbox" id="sec-inputs"><div id="inspector"></div></div>';

  const tsv = (rows, f) => rows.map(f);
  const posX = a => a.map(v => (v == null ? NaN : v));
  const uP = () => ku('P'), uT = () => ku('T'), uL = () => ku('Lmm');
  const lim = () => { const l = T1_() && T1_().limit_defs && T1_().limit_defs.T_wg_max; return l && isNum(l.max) ? l.max : null; };
  C.limitK = lim;

  /* sweep rows -> series grouped by the first other axis; frozen = 1 rows are left out */
  function sweepSeries(d, xk, yk, cols, grp) {
    const rows = d.rows.filter(r => !r.frozen), g = grp || 'pc_bar', groups = {};
    rows.forEach(r => { (groups[r[g]] = groups[r[g]] || []).push(r); });
    return Object.keys(groups).sort((a, b) => a - b).map((k, i) => ({ k: +k, x: groups[k].map(r => r[xk]), y: groups[k].map(r => r[yk]), c: cols[i % cols.length] }));
  }
  C.sweepSeries = sweepSeries;
  const SCOL = ['--s1', '--s2', '--s3', '--s7', '--s5', '--s4'];

  /* ===================================================== 1 Combustion ===================================================== */
  ST.combustion = {
    html: () => skeleton(
      chartCard('sec-sweeps', 'sweep', SY.isp + ', O/F sweep', 'sea level, c* efficiency ' + (engine.cfg.operating.eta_cstar || ''), 'ch-isp', '<span id="isp-leg"></span>')
      + card('sec-window', 'optimise', 'With this cooling jacket', 'hardware fixed, O/F varied. Wall limit shaded',
        '<div class="act"><button class="bt sm def" id="winrun">Run the jacket curves</button><button class="bt sm" id="winapply" disabled>Apply best point</button><span id="winmsg" class="hint"></span></div><div id="ch-win-w"></div><div id="ch-win-c"></div><div id="ch-win-s"></div>')
      + card('sec-gas', 'perf', 'Propellant flow and gas', '', '<div id="gasTbl"></div>'),
      inspector() + '<div class="panelbox" id="sec-prop"><div id="results"></div></div>'),
    update() {
      const t = T1_(); q('#banner').innerHTML = banner(); C.fillInspector('combustion'); if (!t) return;
      const p = t.perf, eta = p.eta_cstar, tb = C.deliveredIsp(), wm = C.wallMargin && C.wallMargin();
      q('#results').innerHTML = rTable('Results', [
        tb.full ? [SY.isp + ' delivered, sea level', fmt(tb.v, 1), 's', 'delivered'] : [SY.isp + ' delivered, sea level', tb.pending ? 'calculating' : 'not stated', '', 'delivered'], [SY.isp + ' ideal, sea level', fmt(p.isp_sl / eta, 1), 's', 'perf'], [SY.isp + ' with c* eff. ' + fmt(eta, 2) + ', 1-D', fmt(p.isp_sl, 1), 's', 'perf'],
        [SY.cs + ' delivered', fmt(p.cstar, 0), 'm/s', 'perf'], [SY.Tc + ' ideal', kd('T', p.tc, 0), ku('T'), 'perf'], [SY.md, fmt(p.mdot, 4), 'kg/s', 'perf'], ['Fuel ' + SY.md.toLowerCase(), fmt(p.mdot_fuel, 4), 'kg/s', 'perf'], ['LOx ' + SY.md.toLowerCase(), fmt(p.mdot_ox, 4), 'kg/s', 'perf'], ['Thrust delivered, sea level', tb.full && isNum(p.mdot) ? kd('F', tb.v * p.mdot * 9.80665, 0) : tb.pending ? 'calculating' : 'not stated', tb.full ? ku('F') : '', 'delivered']].concat(wm ? [C.wallMarginRow(wm)] : []))
        + '<div class="sub2">' + wk('delivered', SY.isp + ', where it goes') + '</div>' + C.ispHTML();
      q('#gasTbl').innerHTML = '<table class="q"><tr class="gh"><th>Quantity</th><th></th><th></th></tr>' + [['Chamber ' + SY.Tc, kd('T', p.tc, 0), ku('T')], ['Chamber γ', fmt(p.gamma, 3), ''], ['Molar mass', fmt(p.mw, 2), 'g/mol'], ['Ideal ' + SY.cs, fmt(p.cstar_ideal, 0), 'm/s'], ['Throat Cd', fmt(p.cd_throat, 4), ''], ['Vacuum ' + SY.isp + ', ideal', fmt(p.isp_vac_ideal, 1), 's'], ['Exit pressure', kd('P', p.pe, 3), uP() + '(abs)']].map(r => '<tr><td class="sy">' + wk('perf', r[0]) + '</td><td class="v"><b>' + r[1] + '</b><u>' + r[2] + '</u></td><td></td></tr>').join('') + '</table>';
      this.sweep(); this.win();
    },
    sweep() {
      const id = 'sw-of', t = C.task(id, 'sweep', { name: 'of' }, { run: true, label: 'O/F sweep', stage: 'combustion' }), host = q('#ch-isp'); if (!host) return;
      if (!t || !t.d) { host.innerHTML = emptyMsg(t && t.err ? H(t.err) : 'Calculating') + busyNote(t); return; }
      const d = t.d, ps = engine.cfg.operating.pc / 1e5, ser = sweepSeries(d, 'of', 'isp_amb_eff', SCOL).map(s => ({ n: kd('P', s.k * 1e5, 0) + ' ' + ku('P') + '(abs)', c: s.c, x: s.x, y: s.y, w: Math.abs(s.k - ps) < 0.5 ? 2.4 : 1.4 }));
      const idl = sweepSeries(d, 'of', 'isp_amb_ideal', SCOL).filter(s => Math.abs(s.k - ps) < 0.5).map(s => ({ n: 'ideal', c: '--ink2', x: s.x, y: s.y, dash: '5 4', w: 1.3 }));
      const o = engine.cfg.operating, p = T1_().perf, marks = [{ x: p.of, y: p.isp_sl, label: engine.cfg.name || 'design', dy: -10 }];
      const w = A.win && A.win.key === tkey() ? A.win : null, extra = [];
      let shade = null, vline = null;
      if (w && w.pts.length) { const f = w.pts.filter(x => x.ok); const first = w.pts.find(x => !x.ok && x.wall); if (w.limitOf != null) { vline = { x: w.limitOf, label: 'Wall limit, this jacket' }; shade = { x0: w.limitOf, c: '--crit', op: 0.07 }; } if (w.best) marks.push({ x: w.best.of, y: w.best.isp, label: 'Best feasible', fill: '--ink', dy: 16 }); if (w.opt) marks.push({ x: w.opt.of, y: w.opt.isp, label: 'I_sp optimum', dy: -10 }); }
      C.chart(host, { h: 168, series: ser.concat(idl), xlo: 0.9, xhi: 2.4, unit: 's', xlab: 'O/F', dec: 0, marks, vline, shade, sync: false, tipTitle: x => 'O/F ' + fmt(x, 2), xticks: [1, 1.25, 1.5, 1.75, 2, 2.25] });
      q('#isp-leg').innerHTML = 'solid: with c* efficiency. Dashed: ideal';
    },
    win() {
      const w = A.win && A.win.key === tkey() ? A.win : null, msg = q('#winmsg'), ap = q('#winapply'), rn = q('#winrun'); if (!rn) return; if (!(A.win && A.win.busy)) delete C.extProg.win;
      rn.disabled = !!(A.win && A.win.busy); ap.disabled = !(w && w.best && !w.busy);
      const hc = !(T1_().circuits || []).length;
      if (hc) { msg.textContent = 'No cooling circuit'; }
      else if (A.win && A.win.busy) { const w_ = A.win; C.extProg.win = { frac: w_.done / w_.n, msg: w_.done + ' of ' + w_.n + ' points', t0: w_.t0, cancel: () => w_.ctl.abort() }; if (!msg.querySelector('.pbx')) msg.innerHTML = C.progBox('win', 'Jacket curves'); }
      else if (w && w.cancelled) { msg.textContent = 'Cancelled after ' + w.pts.length + ' of ' + w.n + ' points'; }
      else if (w) { msg.textContent = w.best ? 'Best feasible O/F ' + fmt(w.best.of, 2) + ', Isp (divergence only) ' + fmt(w.best.isp, 1) + ' s' + (w.opt ? ', ' + fmt(w.opt.isp - w.best.isp, 1) + ' s below the optimum' : '') : 'No point meets the wall limit'; }
      else msg.textContent = A.win ? 'Out of date, run again' : 'Not run';
      const L = lim();
      const host = ['#ch-win-w', '#ch-win-c', '#ch-win-s'].map(s => q(s));
      if (!w || !w.pts.length) { host.forEach((h, i) => { h.innerHTML = i === 0 ? emptyMsg('Runs a cooling march at each O/F with the throat and channels held. About 15 s.') : ''; }); return; }
      const pts = w.pts.filter(p => p.T_wg != null), xs = pts.map(p => p.of);
      C.chart(host[0], { h: 140, series: [{ n: 'Hot wall', c: '--s2', x: xs, y: pts.map(p => p.T_wg), dy: -8 }], xlo: 0.9, xhi: 2.1, unit: uT(), limit: L ? { y: L, label: 'Limit ' + fmt(KIND.T.to(L), 0) + ' ' + uT() } : null, vline: w.limitOf != null ? { x: w.limitOf, label: '' } : null, shade: w.limitOf != null ? { x0: w.limitOf, c: '--crit' } : null, dec: 0, tipTitle: x => 'O/F ' + fmt(x, 2) });
      C.chart(host[1], { h: 110, series: [{ n: 'Coolant out', c: '--s1', x: xs, y: pts.map(p => p.T_out) }], xlo: 0.9, xhi: 2.1, unit: uT(), dec: 0, tipTitle: x => 'O/F ' + fmt(x, 2) });
      C.chart(host[2], { h: 128, series: [{ n: 'Spare fuel', c: '--s7', x: xs, y: pts.map(p => p.spare) }], xlo: 0.9, xhi: 2.1, unit: 'bar', zero: 1, dec: 1, xlab: 'O/F', tipTitle: x => 'O/F ' + fmt(x, 2), shade: { y0: -100, y1: 0, c: '--crit' } });
    }
  };

  /* C.deliveredIsp, the Isp loss chain and its waterfall are in fix5.js (delivered = the full chain including boundary layer and kinetics) */

  /* O/F window with this jacket: a fast tier-1 and a cooling march at each point, throat and channels held */
  C.runWindow = async () => {
    const t = T1_(); if (!t || A.win && A.win.busy) return; const key = tkey(), rt = t.geometry.r_t, ofs = []; for (let x = 1.0; x <= 2.0001; x += 0.1) ofs.push(+x.toFixed(2));
    const w = A.win = { key, busy: true, t0: Date.now(), done: 0, n: ofs.length, pts: [], ctl: new AbortController() };
    const job = C.jobStart('Jacket curves vs O/F', 'combustion', () => w.ctl.abort(), 'window', () => w.done / w.n); C.log('The job "Jacket curves vs O/F" has been submitted for analysis.');
    const body = of => ({ config: engine.cfg, states: {}, patch: { 'operating.of': of, 'chamber.thrust': null, 'chamber.r_t': rt }, options: { hand_checks: false } });
    const post = (u, b) => fetch(u, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(b), signal: w.ctl.signal }).then(r => r.json().then(j => { if (!r.ok) throw new Error((j.error || {}).message || 'error'); return j; }));
    const L = lim(), one = async of => {
      const p = { of, ok: false };
      try { const [a, b] = await Promise.all([post('/api/tier1', body(of)), post('/api/tier2', body(of))]); p.isp = a.perf.isp_sl_div || a.perf.isp_sl; p.T_wg = b.summary.T_wg_max; p.T_out = b.summary.coolant_T_out; p.spare = b.summary.fuel_p_margin / 1e5; p.ok = (L == null || p.T_wg <= L) && p.spare >= 0; p.wall = L != null && p.T_wg > L; }
      catch (e) { if (e.name === 'AbortError') throw e; p.err = CAE_FIX.plain(e.message); }
      return p;
    };
    try {
      const q_ = ofs.slice(); const workers = [0, 1].map(async () => { while (q_.length && A.win === w) { const of = q_.shift(); const p = await one(of); w.pts.push(p); w.done++; w.pts.sort((x, y) => x.of - y.of); C.pageRefresh(); } });
      await Promise.all(workers);
      const ok = w.pts.filter(p => p.ok); w.best = ok.reduce((b, p) => (!b || p.isp > b.isp ? p : b), null);
      const all = w.pts.filter(p => p.isp != null); w.opt = all.reduce((b, p) => (!b || p.isp > b.isp ? p : b), null);
      const lo = w.pts.filter(p => p.T_wg != null); w.limitOf = null; if (L != null) for (let i = 1; i < lo.length; i++) if (lo[i - 1].T_wg <= L && lo[i].T_wg > L) { w.limitOf = lo[i - 1].of + (L - lo[i - 1].T_wg) / (lo[i].T_wg - lo[i - 1].T_wg) * (lo[i].of - lo[i - 1].of); break; }
      w.busy = false; C.jobEnd(job, 'Completed'); C.log('The job "Jacket curves vs O/F" has completed successfully.', 'k');
    } catch (e) { w.busy = false; w.cancelled = true; C.jobEnd(job, 'Aborted'); C.log('The job "Jacket curves vs O/F" was cancelled.', 'w'); }
    C.pageRefresh();
  };
  C.applyBest = () => {
    const w = A.win; if (!w || !w.best || w.key !== tkey()) return; const of = +w.best.of.toFixed(3);
    if (Math.abs(of - engine.cfg.operating.of) < 5e-4 && !Object.keys(engine.states).length) { C.log('O/F ' + fmt(of, 2) + ' is already the best feasible point. Nothing changed.', 'k'); return; }
    if (Object.keys(engine.states).length) engine.setCore('of', of); else engine.edit('operating.of', of);
    C.log('Applied O/F ' + fmt(of, 2) + ' from the jacket curves (one undoable edit).', 'k'); C.noteChange();
  };

  /* ===================================================== 2 Nozzle and chamber ===================================================== */
  ST.nozzle = {
    html: () => skeleton(
      card('sec-contour', 'contour', 'Contour', 'chamber and nozzle, gas side', '<div class="act" id="bellAct"></div><div class="act"><button class="bt sm" id="ctUp">Contour from a file</button><button class="bt sm" id="ctBack" hidden>Remove the file contour</button><span class="hint" id="ctMsg"></span>' + wk('contour-file', '') + '<select id="ctUnit" aria-label="Unit of the file"><option value="">Unit from the file</option><option value="mm">mm</option><option value="in">inch</option><option value="m">m</option></select><input type="file" id="ctIn" accept=".csv,.dxf" hidden></div><div id="ch-contour"></div>')
      + card('sec-size', 'size-limits', 'Size limits', 'what can be made or measured', '<div id="szForm"></div><div class="act"><button class="bt sm" id="szFit">What would fit</button></div><div id="szOut2"></div>')
      + C.bellCard.html()
      + chartCard('sec-mach', 'perf', 'Mach number', '1-D isentropic from the area ratio', 'ch-mach')
      + chartCard('sec-wallp', 'separation', 'Wall pressure', '1-D isentropic, against ambient', 'ch-wallp')
      + card('sec-side', 'side-load', 'Side load at start', 'separated flow, unvalidated', '<div class="act"><button class="bt sm" id="sdRun">Work out the side load</button></div><div id="sdOut"></div><div id="ch-side"></div>')
      + card('sec-exhaust', 'exhaust-loads', 'Exhaust on the stand', 'deflector and plume radiation, unvalidated', '<div id="xhForm"></div><div class="act"><button class="bt sm" id="xhRun">Work out the loads</button></div><div id="xhOut"></div>')
      + card('sec-losses', 'delivered', 'Performance and losses', '', '<div id="lossTbl"></div>')
      + chartCard('sec-alt', 'sweep', SY.isp + ' against altitude', 'sea level to vacuum', 'ch-alt')
      + chartCard('sec-sweeps', 'sweep', SY.isp + ', area-ratio sweep', 'c* efficiency applied', 'ch-eps')
      + card('sec-flow', 'contour', 'Flow field', '2-D Euler, inviscid', '<div class="act"><button class="bt sm" data-open-emb="r:heat">Open in Results</button></div>'),
      inspector() + '<div class="panelbox"><div id="results"></div></div>'),
    update() {
      const t = T1_(); q('#banner').innerHTML = banner(); C.fillInspector('nozzle'); if (!t) return;
      const g = t.geometry, p = t.perf, m = C.model || C.buildModel(); if (!m) return;
      q('#results').innerHTML = rTable('Geometry', [['Throat ' + SY.Dt.replace('D', 'Ø'), fmt(g.d_t * 1e3, 3), 'mm', 'discharge'], ['Throat area', fmt(g.A_t * 1e4, 3), 'cm²', 'discharge'], ['Exit Ø', fmt(g.d_e * 1e3, 2), 'mm', 'contour'], ['Exit area', fmt(g.A_e * 1e4, 2), 'cm²', 'contour'], ['Chamber Ø', fmt(g.d_c * 1e3, 2), 'mm', 'contour'], ['Chamber volume', fmt(g.v_chamber * 1e6, 1), 'cm³', 'contour'], ['Length', fmt(g.length * 1e3, 1), 'mm', 'contour'], [SY.Ls, fmt(g.l_star, 2), 'm', 'contour']])
        + rTable('Performance', [['Thrust coefficient, sea level', fmt(p.cf_amb, 3), '', 'perf'], ['Exit p / ambient', fmt(p.pe_over_pamb, 2), '', 'separation'], ['Exit p / separation p', fmt(p.pe_over_psep, 2), '', 'separation'], ['Divergence loss λ', fmt(p.lambda_div, 4), '', 'delivered']]) + (C.lamFromChart(engine.cfg.chamber, p) ? '<div class="hint">' + H(C.SP125) + '</div>' : '');
      const dl = engine.s.losses && engine.s.vl === engine.s.v ? engine.s.losses.delivered || {} : {}, ch = engine.cfg.chamber;
      q('#lossTbl').innerHTML = C.ispHTML() + (dl.eps_effective != null ? rTable('Boundary layer', [['Effective area ratio', fmt(dl.eps_effective, 3), '', 'bl-displacement'], ['Displacement at the exit', kd('Lmm', dl.bl_delta_star_exit_mm / 1e3, 3), ku('Lmm'), 'bl-displacement'], ['Displacement at the throat', kd('Lmm', dl.bl_delta_star_throat_mm / 1e3, 3), ku('Lmm'), 'bl-displacement']]) : '');
      const bell = ch.divergent === 'parabola' && !ch.contour_xr, chart = bell && ch.theta_n_deg == null, ba = q('#bellAct');
      ba.innerHTML = !bell ? '' : '<button class="bt sm" id="bellAng">' + (chart ? 'Set the angles by hand' : "Take the angles from Rao's chart") + '</button>';
      if (bell) q('#bellAng').onclick = () => { engine.edit(chart ? { 'chamber.theta_n_deg': +fmt(p.bell_theta_n_deg, 1), 'chamber.theta_e_deg': +fmt(p.bell_theta_e_deg, 1) } : { 'chamber.theta_n_deg': null, 'chamber.theta_e_deg': null }); C.noteChange(); };
      C.sizeCard(g); C.bellCard.draw(); C.contourFileRow(); C.sideCard(); C.exhaustCard();
      const xr = [m.xmin, m.xmax];
      C.chart(q('#ch-contour'), { h: 150, series: [{ n: 'Radius', c: '--s1', x: m.cx, y: m.cr }], xlo: xr[0], xhi: xr[1], unit: 'mm', xlab: 'x, mm from throat', ylo: 0, dec: 0, sync: true, marks: [{ x: 0, y: m.rt, label: 'Throat Ø' + fmt(2 * m.rt, 2) }], tipTitle: x => 'x ' + C.mmT(x, 1) });
      const gx = m.gxs; C.chart(q('#ch-mach'), { h: 130, series: [{ n: 'Mach', c: '--s2', x: gx, y: gx.map(m.mach) }], xlo: xr[0], xhi: xr[1], dec: 2, ylo: 0, sync: true, tipTitle: x => 'x ' + C.mmT(x, 1), xlab: 'x, mm from throat' });
      const pa = (engine.cfg.operating.p_amb || 101325) / 1e5; C.chart(q('#ch-wallp'), { h: 130, series: [{ n: 'Wall p', c: '--s1', x: gx, y: gx.map(m.pwall) }, { n: 'Ambient', c: '--ink2', x: xr, y: [pa, pa], dash: '5 4', w: 1.2 }], xlo: xr[0], xhi: xr[1], unit: 'bar(abs)', dec: 1, ylo: 0, sync: true, tipTitle: x => 'x ' + C.mmT(x, 1), xlab: 'x, mm from throat' });
      const ta = C.task('sw-alt', 'sweep', { name: 'altitude' }, { run: true, label: 'Altitude sweep', stage: 'nozzle' }), te = C.task('sw-eps', 'sweep', { name: 'eps' }, { run: true, label: 'Area-ratio sweep', stage: 'nozzle' });
      this.swc('#ch-alt', ta, 1e-3, ['alt'], 'isp_amb_eff', 'altitude, km');
      this.swc('#ch-eps', te, 1, ['eps'], 'isp_amb_eff', 'area ratio ε');
    },
    swc(sel, t, xs, xkeys, yk, xl) { // xs: chart unit over the unit of the sweep, 1e-3 for m to km
      const host = q(sel); if (!host) return; if (!t || !t.d) { host.innerHTML = emptyMsg(t && t.err ? H(t.err) : 'Calculating') + busyNote(t); return; }
      const d = t.d, xk = xkeys.find(k => d.rows[0] && k in d.rows[0]) || (d.axes[0] || {}).key, g = (d.axes.find(a => a.key !== xk && a.key !== 'frozen') || {}).key || 'pc_bar';
      const gk = g === 'pc' ? 'pc_bar' : g, ser = sweepSeries(d, xk, yk, SCOL, gk in d.rows[0] ? gk : 'pc_bar').map(s => ({ n: gk === 'pc_bar' ? kd('P', s.k * 1e5, 0) + ' ' + ku('P') + '(abs)' : fmt(s.k, 0), c: s.c, x: s.x.map(v => v * xs), y: s.y }));
      const cur = d.current || {}; const marks = isNum(cur[xk]) ? [{ x: cur[xk] * xs, y: cur[yk], label: engine.cfg.name || 'design' }] : [];
      C.chart(host, { h: 150, series: ser, unit: 's', xlab: xl, dec: 0, marks, tipTitle: x => fmt(x, 2) });
    }
  };

  /* ---- size limits and a contour from a file ---- */
  const SZ = [['throat_diameter', 'min', 'Throat Ø, at least', 'd_t', 'Throat diameter'], ['exit_diameter', 'max', 'Exit Ø, at most', 'd_e', 'Exit diameter'], ['length', 'max', 'Injector face to exit, at most', 'length', 'Injector face to exit']];
  C.sizeCard = g => {
    const f = q('#szForm'), o = q('#szOut2'), L = engine.cfg.limits || {}; if (!f) return;
    if (!f.contains(document.activeElement)) f.innerHTML = '<table class="q mt"><tr class="gh"><th>Limit, ' + ku('Lmm') + '</th><th class="n">Now</th><th class="n">Limit</th><th class="n">Result</th></tr>' + SZ.map(([k, side, lab, gk]) => {
      const v = (L[k] || {})[side], ok = v == null ? null : side === 'min' ? g[gk] >= v * (1 - 1e-9) : g[gk] <= v * (1 + 1e-9);
      return '<tr><td class="sy">' + wk('size-limits', lab) + '</td><td class="n">' + kd('Lmm', g[gk], 2) + '</td><td class="n"><input data-sz="' + k + '" size="7" inputmode="decimal" aria-label="' + lab + '" placeholder="none" value="' + (v == null ? '' : sig(KIND.Lmm.to(v), 6)) + '"></td><td class="n">' + (ok == null ? '-' : '<span class="st-pill">' + GL[ok ? 'pass' : 'fail'] + (ok ? 'Fits' : 'Too ' + (side === 'min' ? 'small' : 'large')) + '</span>') + '</td></tr>'; }).join('') + '</table>';
    const t = A.szFit; q('#szFit').disabled = !SZ.some(z => (L[z[0]] || {})[z[1]] != null) || !!(t && t.busy);
    o.innerHTML = !t ? '' : t.busy ? emptyMsg('Working out what fits') : t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : t.v !== engine.s.v ? '<div class="hint">The design changed. Press What would fit.</div>' : '<ul class="flags">' + t.d.advice.map(x => '<li>' + H(x) + '</li>').join('') + '</ul>';
  };
  /* ---- print limits of the channels: the values come with every fast result, the fit is a server task ---- */
  const PL = [['rib_min', 'Rib between channels', 'Lmm'], ['liner_min', 'Liner thickness', 'Lmm'], ['channel_min', 'Smallest channel dimension', 'Lmm'], ['roof_min', 'Roof angle from horizontal', ''], ['closeout_min', 'Closeout thickness', 'Lmm']];
  const PLV = { rib_min: p => Math.min(p.min_rib, p.min_rib_tip), liner_min: p => p.min_liner, channel_min: p => p.min_channel, roof_min: p => p.min_roof_deg, closeout_min: () => (engine.cfg.structures || {}).closeout_thickness || (engine.cfg.transient || {}).closeout_thickness };
  C.print3d = () => { const t = engine.s.t2; return t && !engine.stale2() && t.print_3d ? Object.fromEntries(t.print_3d.map(r => [r.limit_name, r.unit === 'mm' && r.value != null ? r.value * 1e-3 : r.value])) : null; };
  C.printCard = t1 => {
    const f = q('#plForm'), o = q('#plOut'), p = ((t1.circuits || [])[0] || {}).printability, D = t1.limit_defs || {}; if (!f) return;
    if (!p || p.min_rib == null) { f.innerHTML = emptyMsg('No channels to check'); return; }
    const show = (k, v, d) => v == null ? '-' : k ? kd(k, v, d) : fmt(v, 1);
    const at = f.contains(document.activeElement) ? document.activeElement : null, typed = at && at.value !== at.defaultValue, p3 = C.print3d();
    if (!typed) f.innerHTML = '<table class="q mt"><tr class="gh"><th>Limit, ' + ku('Lmm') + ' or \u00b0</th><th class="n">Now</th><th class="n">At least</th><th class="n">Result</th></tr>' + PL.map(([k, lab, kind]) => {
      const l = (D[k] || {}).min, v0 = PLV[k](p), v3 = (p3 || {})[k], v = v3 == null || v0 == null ? v0 : Math.min(v0, v3), wait = l != null && v0 != null && v3 == null && k !== 'liner_min', ok = l == null || v == null || (wait && v >= l) ? null : v >= l * (1 - 1e-9);
      return '<tr><td class="sy">' + wk('print-limits', lab) + '</td><td class="n">' + show(kind, v, 2) + '</td><td class="n"><input data-pl="' + k + '" size="7" inputmode="decimal" aria-label="' + lab + ', at least" placeholder="none" value="' + (l == null ? '' : sig(kind ? KIND[kind].to(l) : l, 6)) + '"></td><td class="n">' + (ok == null ? (wait ? 'Waits for the march' : 'Not checked') : '<span class="st-pill">' + GL[ok ? 'pass' : 'fail'] + (ok ? 'Met' : 'Not met') + '</span>') + '</td></tr>'; }).join('') + '</table>';
    if (at && !typed) { const a2 = q('[data-pl="' + at.dataset.pl + '"]', f); if (a2) a2.focus(); }
    const t = A.plFit; q('#plFit').disabled = !PL.some(z => (D[z[0]] || {}).min != null) || !!(t && t.busy); q('#plTyp').disabled = !!engine.cfg.limits_profile;
    o.innerHTML = !t ? '' : t.busy ? emptyMsg('Fitting the channels') : t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : t.v !== engine.s.v ? '<div class="hint">The design changed. Press Fit the channels.</div>'
      : !t.d.changes.length ? '<div class="hint">' + (t.d.ok === false ? 'No change of the channels meets the limits.' : 'Nothing to change.') + '</div>' : '<ul class="flags">' + t.d.changes.map(c => '<li>' + H(c.text) + '</li>').join('') + '</ul>' + (t.d.note ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.d.note) + '</span></div>' : '') + '<div class="act"><button class="bt sm pr" id="plUse">Use these channels</button></div>';
  };
  const XH = [['distance', 'Exit to plate, along the jet', 'Lm', '0.5'], ['angle_deg', 'Angle between jet and plate', '', '30', '°'], ['target', 'Surface seeing the plume, from the axis', 'Lm', ''],
    ['thickness', 'Plate thickness', 'Lmm', ''], ['k', 'Plate conductivity', '', '', 'W/(m K)'], ['rho', 'Plate density', '', '', 'kg/m³'], ['cp', 'Plate specific heat', '', '', 'J/(kg K)'], ['T_limit', 'Highest plate temperature', 'T', '']];
  C.exhaustKind = k => { const x = XH.find(s => s[0] === k); return x ? x[2] : null; };
  C.exhaustCard = () => {
    const f = q('#xhForm'), o = q('#xhOut'), t = A.exh, V = A.xhV = A.xhV || { distance: 0.5, angle_deg: 30, shape: 'plate' }; if (!f) return;
    if (!f.contains(document.activeElement)) f.innerHTML = '<table class="q mt">' + '<tr><td class="sy">Deflector</td><td class="n"><select data-xh="shape">' + [['plate', 'Flat plate'], ['bucket', 'Plate and curve, one way'], ['wedge', 'Wedge, two ways']].map(s => '<option value="' + s[0] + '"' + (V.shape === s[0] ? ' selected' : '') + '>' + s[1] + '</option>').join('') + '</select></td><td></td></tr>'
      + XH.map(([k, lab, kind, , u]) => '<tr><td class="sy">' + lab + '</td><td class="n"><input data-xh="' + k + '" size="7" inputmode="decimal" aria-label="' + lab + '" placeholder="' + (k === 'distance' || k === 'angle_deg' ? 'required' : 'optional') + '" value="' + (V[k] == null ? '' : sig(kind ? KIND[kind].to(V[k]) : V[k], 5)) + '"></td><td>' + (u || (kind ? ku(kind) : '')) + '</td></tr>').join('') + '</table>';
    if (!t || t.busy || t.err || t.v !== engine.s.v || t.key !== JSON.stringify(V)) { o.innerHTML = !t ? '' : t.busy ? emptyMsg('Working out the loads') : t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : '<div class="hint">The inputs changed. Work it out again.</div>'; return; }
    const d = t.d, h = d.heat, r = d.radiation, W = 'exhaust-loads', to = (a, b, f) => f(a) + ' to ' + f(b), kw = v => fmt(v / 1e3, 2), tm = v => v == null ? 'never' : fmt(v, 1);
    o.innerHTML = rTable('On the plate', [['Distance', fmt(d.x_over_d, 1), 'exit Ø', W], ['Force along the jet', kd('F', d.force.along, 0), ku('F'), W], ['Force across the jet', kd('F', d.force.side, 0), ku('F'), W], ['Pressure on the plate', kd('P', d.p_peak, 2), ku('P') + '(abs)', W]].concat(h ? [['Film coefficient', to(h.h_low, h.h_max, v => fmt(v / 1e3, 1)), 'kW/(m² K)', W], ['Gas temperature at the wall', kd('T', h.T_recovery, 0), ku('T'), W], ['Heat flux, wall at 300 K', to(h.q_low, h.q_max, v => fmt(v / 1e6, 1)), 'MW/m²', W]].concat(h.times ? [['Time to the highest temperature', tm(h.times[0]) + ' to ' + tm(h.times[1]), 's', W]] : []) : [['Heat transfer', 'not checked', '', W]]))
      + (r ? rTable('Plume radiation', [['Beside the plume', to(r.low.beside, r.high.beside, kw), 'kW/m²', W], ['In the exit plane', to(r.low.base, r.high.base, kw), 'kW/m²', W]]) : '') + (d.notes.length ? '<ul class="flags">' + d.notes.map(n => '<li>' + H(n) + '</li>').join('') + '</ul>' : '');
  };
  C.lamFromChart = (c, p) => c.divergent === 'parabola' && !c.contour_xr && c.lambda_div == null && p.lambda_div != null;      // a value given by the user is not the chart's
  C.SP125 = 'λ from SP-125 Fig 4-12, unvalidated. Against the 2-D Euler solver it reads 0.004 high at 85 % length and ε 6, 0.002 low at ε 20, 0.003 to 0.004 low at 100 % length, and at 60 % length equal at ε 10 and 0.002 low at ε 20.';
  C.sideCard = () => {
    const o = q('#sdOut'), h = q('#ch-side'), t = A.side; if (!o) return; h.innerHTML = '';
    if (!t || t.busy || t.err || t.v !== engine.s.v) { o.innerHTML = !t ? '' : t.busy ? emptyMsg('Working out the side load') : t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : '<div class="hint">The design changed. Work it out again.</div>'; return; }
    const d = t.d, F = r => kd('F', r, 0), sc = d.rows.filter(r => r.screen != null);
    o.innerHTML = rTable('Over the start', [['Largest ceiling within the range', F(d.ceiling_peak.ceiling), ku('F'), 'side-load'], ['Largest load within the range, published screen', d.screen_peak ? F(d.screen_peak.screen) : '-', ku('F'), 'side-load'], ['Ceiling at this ' + SY.pc, d.at_pc ? F(d.at_pc.ceiling) : 'NOT CHECKED', d.at_pc ? ku('F') : '', 'side-load'], ['Below ' + kd('P', d.from_pc, 1) + ' ' + ku('P'), 'NOT CHECKED', '', 'side-load'], ['Flows full from', d.full_flow_pc ? kd('P', d.full_flow_pc, 1) : 'not checked', d.full_flow_pc ? ku('P') : '', 'separation']]) + '<div class="hint">The ceiling still rises towards lower pressures. The published screen failed its comparison: up to 20 times below the loads measured on three small nozzles.</div>';
    C.chart(h, { h: 150, series: [{ n: 'Ceiling', c: '--s2', x: d.rows.map(r => KIND.P.to(r.pc)), y: d.rows.map(r => KIND.F.to(r.ceiling)) }, { n: 'Screen', c: '--s1', x: sc.map(r => KIND.P.to(r.pc)), y: sc.map(r => KIND.F.to(r.screen)) }], unit: ku('F'), ylo: 0, dec: 0, xlab: 'chamber pressure, ' + ku('P'), tipTitle: x => fmt(x, 1) + ' ' + ku('P') });
  };
  C.contourFileRow = () => {
    const c = engine.cfg.chamber, m = q('#ctMsg'), b = q('#ctBack'); if (!m) return; b.hidden = !(c.contour_xr && A.drawn);
    if (A.ctErr) m.textContent = A.ctErr; else m.textContent = c.contour_xr ? 'From ' + (c.contour_file || 'a file') + ', ' + c.contour_xr.length + ' points. Throat, area ratio, contraction and L* are read from it.' : 'CSV with x and r (mm unless a unit is picked), or DXF';
  };
  document.addEventListener('change', async e => {
    const el = e.target; if (el.dataset && el.dataset.sz) {
      const z = SZ.find(s => s[0] === el.dataset.sz), s = el.value.trim(), n = num(s); if (s !== '' && !(isNum(n) && n > 0)) { el.classList.add('bad'); return; }
      const L = JSON.parse(JSON.stringify(engine.cfg.limits || {})); if (s === '') delete L[z[0]]; else L[z[0]] = { [z[1]]: KIND.Lmm.from(n), unit: 'm', label: z[4], source: 'entered for this design' };
      el.blur(); engine.edit('limits', Object.keys(L).length ? L : null); C.noteChange(); return;
    }
    if (el.dataset && el.dataset.pl) {
      const z = PL.find(s => s[0] === el.dataset.pl), s = el.value.trim(), n = num(s); if (s !== '' && !(isNum(n) && n > 0 && (z[2] || n < 80))) { el.classList.add('bad'); return; }
      const L = JSON.parse(JSON.stringify(engine.cfg.limits || {})); if (s === '') L[z[0]] = null; else L[z[0]] = { min: z[2] ? KIND[z[2]].from(n) : n, unit: z[2] ? 'm' : 'deg', label: z[1], source: 'entered for this design' };
      if (s === '' && !engine.cfg.limits_profile) delete L[z[0]];
      el.blur(); engine.edit('limits', Object.keys(L).length ? L : null); C.noteChange(); return;
    }
    if (el.dataset && el.dataset.xh) {
      const x = XH.find(s => s[0] === el.dataset.xh), s = el.value.trim(), V = A.xhV; if (!x) { V.shape = el.value; el.blur(); C.exhaustCard(); return; }
      const n = num(s); if (s !== '' && !(isNum(n) && n > 0)) { el.classList.add('bad'); return; } if (s === '') delete V[x[0]]; else V[x[0]] = x[2] ? KIND[x[2]].from(n) : n; el.classList.remove('bad'); C.exhaustCard(); return;
    }
    if (el.id !== 'ctIn') return; const f = el.files[0]; if (!f) return; el.value = ''; A.ctErr = null; q('#ctMsg').textContent = 'Reading ' + f.name;
    try {
      const r = await fetch('/api/upload/contour?name=' + encodeURIComponent(f.name), { method: 'POST', body: f }), j = await r.json(); if (!r.ok) throw new Error((j.error || {}).message || 'upload failed');
      const d = await engine.run('contour_import', Object.assign({ file: j.name }, q('#ctUnit').value ? { unit: q('#ctUnit').value } : {}));
      if (!engine.cfg.chamber.contour_xr) A.drawn = JSON.parse(JSON.stringify(engine.cfg.chamber));
      if (Object.keys(engine.states).length) engine.clearStates();
      engine.edit('chamber', d.chamber); C.noteChange(); C.log('Contour read from ' + d.file + ', ' + d.n + ' points.');
    } catch (er) { A.ctErr = er.message; C.log('Contour: ' + er.message, 'e'); }
    C.pageRefresh(true);
  });
  document.addEventListener('click', async e => {
    if (e.target.closest('#xhRun')) { const v = engine.s.v, key = JSON.stringify(A.xhV); A.exh = { busy: true }; C.pageRefresh(true); try { A.exh = { d: await engine.run('exhaust', A.xhV), v, key }; } catch (er) { A.exh = { err: er.message }; } C.pageRefresh(true); }
    if (e.target.closest('#sdRun')) { const v = engine.s.v; A.side = { busy: true }; C.pageRefresh(true); try { A.side = { d: await engine.run('side_load', {}), v }; } catch (er) { A.side = { err: er.message }; } C.pageRefresh(true); }
    if (e.target.closest('#ctUp')) q('#ctIn').click();
    if (e.target.closest('#ctBack') && A.drawn) { engine.edit('chamber', A.drawn); A.drawn = null; C.noteChange(); }
    if (e.target.closest('#plFit')) { const v = engine.s.v; A.plFit = { busy: true }; C.pageRefresh(true); try { A.plFit = { d: await engine.run('print_fit', { fit: true }), v }; } catch (er) { A.plFit = { err: er.message }; } C.pageRefresh(true); }
    if (e.target.closest('#plTyp')) { engine.edit('limits_profile', 'lpbf_in718'); C.noteChange(); }
    if (e.target.closest('#plUse') && A.plFit && A.plFit.d) { const n = A.plFit.d.changes.length; engine.edit(Object.fromEntries(A.plFit.d.changes.map(c => [c.path, c.to]))); A.plFit = null; C.noteChange(); C.log('Channels fitted to the print limits, ' + n + ' inputs changed.'); }
    if (e.target.closest('#szFit')) { const v = engine.s.v; A.szFit = { busy: true }; C.pageRefresh(true); try { A.szFit = { d: await engine.run('size_fit', {}), v }; } catch (er) { A.szFit = { err: er.message }; } C.pageRefresh(true); }
  });

  document.addEventListener('click', e => {
    const b = e.target.closest('[data-act]'); if (b && b.dataset.act === 'run') C.runStale();
    if (e.target.closest('#winrun')) C.runWindow(); if (e.target.closest('#winapply')) C.applyBest();
    const o = e.target.closest('[data-open-emb]'); if (o) C.openEmbed(o.dataset.openEmb, o.dataset.node || null);
    const cb = e.target.closest('[data-case]'); if (cb && C.cases) C.cases.pick(cb.dataset.case);
  });
  Object.assign(C, { card, chartCard, skeleton, inspector, emptyMsg, busyNote, posX, SCOL, sweepSeries, uP, uT, uL, T1_, T2_ });
})(CAE);
