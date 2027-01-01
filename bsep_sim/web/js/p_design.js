// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* print a document that has its own print stylesheet (the report, the plan sheet) in a hidden frame, not the app page */
function printDoc(o) {
  const f = document.createElement('iframe'); f.className = 'printframe'; f.setAttribute('aria-hidden', 'true'); f.title = 'Print';
  f.onload = () => { try { f.contentWindow.focus(); f.contentWindow.print() } catch (e) { log('err', 'Could not open the print dialog: ' + e.message) } setTimeout(() => f.remove(), 60000) };
  document.body.appendChild(f); if (o.html) f.srcdoc = o.html; else f.src = o.url
}
/* ============ tier-3 task helper: results are tied to the inputs they were computed for ============ */
const TK = {};
const tkKey = (params) => engine.key() + JSON.stringify(params || {});
function tkFresh(name, params) { const t = TK[name]; return !!t && t.key === tkKey(params) && !t.busy && (t.data || t.err) }
async function runT(name, params, after) {
  const key = tkKey(params), prev = TK[name] || {}; TK[name] = { key, data: prev.data, dkey: prev.dkey, busy: true, err: null, params, t0: Date.now() };
  const P = PAGES[S.page]; P && P.update && P.update(); if (S.page === 'startup' || S.page === 'throttle') P && P.status && P.status();
  try { const d = await engine.run(name, params); if (TK[name] && TK[name].key === key) TK[name] = { key, data: d, dkey: key, busy: false, err: null, params } } catch (e) { if (e.superseded) return; if (TK[name] && TK[name].key === key) TK[name] = { key, data: prev.data, dkey: prev.dkey, busy: false, err: e.message, notAvail: e.body && e.body.code === 'not_available', params } }
  const P2 = PAGES[S.page]; P2 && P2.update && P2.update(); after && after(); if (name === 'heat_spread' && typeof renderKpi === 'function') { renderKpi(); renderCalc(); renderBanner() } if (['stress', 'stability', 'heat_spread'].includes(name)) refreshSoon()
}
/* cheap tasks follow every edit once the numbers they need exist */
function autoTask(name, params, needs2) {
  if (!engine.cfg || engine.blocked() || engine.s.conn !== 'open') return; if (needs2 && !engine.ready2()) return; if (!engine.s.t1 || engine.stale1()) return;
  const t = TK[name]; if (t && t.key === tkKey(params)) return; if (t && t.busy && t.key === tkKey(params)) return; runT(name, params)
}
const tkData = name => TK[name] && TK[name].data;
/* an old result stays on screen while its replacement is worked out: say so, so it is never read as the new answer */
function markPrev(o, name) {
  const t = TK[name], st = tkStale(name), has = !!tkData(name); o.classList.toggle('busy', st); let m = o.previousElementSibling; const ex = m && m.classList.contains('prevnote'), show = st && has;
  if (show && !ex) { m = document.createElement('div'); m.className = 'prevnote stale-note'; m.setAttribute('role', 'status'); o.before(m) }
  if (show) m.innerHTML = (t && t.busy ? spinner : IC.warn) + '<span>From the previous settings. ' + (t && t.busy ? 'The new result is being worked out. This is not the answer for what is entered now.' : 'The inputs have changed since this was calculated. Run it again for the current ones.') + '</span>'; else if (ex) m.remove()
}
const tkStale = name => { const t = TK[name]; return !t || t.busy || t.dkey !== tkKey(t.params) };
function tkBanner(name, hint) {
  const t = TK[name]; if (!t) return hint ? '<div class="empty">' + IC.info + '<span>' + hint + '</span></div>' : '';
  if (t.err === 'Cancelled.') return '<div class="alert info block">' + ic('info') + '<span>Cancelled. Nothing was calculated.</span></div>';
  if (t.err) return '<div class="alert ' + (t.notAvail ? 'warn' : 'err') + ' block">' + ic(t.notAvail ? 'warn' : 'err') + '<b class="t-' + (t.notAvail ? 'warn' : 'err') + '">' + (t.notAvail ? 'Not available in this build.' : 'Could not calculate.') + '</b> ' + esc(t.err) + '</div>';
  if (t.busy) { const p = engine.s.tprog[name] || {}; return '<div class="alert info">' + spinner + '<span>' + (t.data ? 'Out of date, recalculating' : 'Calculating') + (p.msg ? ': ' + esc(p.msg) : '') + (isNum(p.frac) && p.frac > 0 ? ' ' + Math.round(p.frac * 100) + ' %' : '') + ', ' + Math.round((Date.now() - (t.t0 || Date.now())) / 1000) + ' s so far</span><button class="lk" data-cancel="' + name + '">Cancel</button></div>' }
  return ''
}
document.addEventListener('click', e => { const c = e.target.closest('[data-cancel]'); if (c) { engine.cancel(c.dataset.cancel); const t = TK[c.dataset.cancel]; if (t) { t.busy = false; t.err = 'Cancelled.' } const P = PAGES[S.page]; P && P.update && P.update() } });
setInterval(() => { const hs = TK.heat_spread; if (hs && hs.busy && Date.now() - hs.t0 > 90000) { engine.cancel('heat_spread'); hs.busy = false; hs.err = 'It took longer than 90 seconds.'; if (typeof renderKpi === 'function') renderKpi() } if (Object.values(TK).some(t => t.busy)) { const P = PAGES[S.page]; P && !P.coming && P.update && document.activeElement && !/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName) && P.update() } }, 2000);
engine.on('taskprog', () => { const P = PAGES[S.page]; if (P && P.progress) P.progress() });
const needCool = () => !hasCooling() ? '<div class="empty">' + IC.info + '<span>This design has no cooling circuit. Add one on the Cooling page.</span></div>' : '';
const tblHTML = (heads, rows, cls) => '<div class="tblw"><table class="tbl ' + (cls || '') + '"><thead><tr>' + heads.map(h => '<th' + (h[1] ? ' class="n"' : '') + '>' + h[0] + '</th>').join('') + '</tr></thead><tbody>' + rows.map(r => '<tr>' + r.map((c, i) => '<td' + (heads[i] && heads[i][1] ? ' class="n"' : '') + '>' + c + '</td>').join('') + '</tr>').join('') + '</tbody></table></div>';
const roList = rows => rows.map(r => '<div class="pr ro"><span>' + r[0] + '</span><span class="v">' + r[1] + '</span></div>').join('');
const vdict = (ok, yes, no) => '<span class="vd t-' + (ok ? 'ok' : 'err') + '">' + IC[ok ? 'ok' : 'err'] + (ok ? yes : no) + '</span>';
/* column unit conversion for server sweep columns */
function colConv(unit) { return { bar: ['P', v => v * 1e5], K: ['T', v => v], N: ['F', v => v], 'kg/s': ['M', v => v], mm: ['Lmm', v => v * 1e-3] }[unit] }
function convCol(unit) { const c = colConv(unit); return c ? { u: ku(c[0]), f: v => KIND[c[0]].to(c[1](v)) } : { u: unit === '-' ? '' : unit, f: v => v } }
/* waterfall: items [{l, v, t: 'total'|'down'|'up'|'sub'}], horizontal bars */
function waterfallHTML(items, unitTxt, dp) {
  let run = 0, rows = items.map(it => { let a, b; if (it.t === 'total') { a = 0; b = it.v; run = it.v } else if (it.t === 'sub') { a = 0; b = run } else { a = run; b = run + it.v; run = b } return Object.assign({}, it, { a, b }) });
  const mx = Math.max(...rows.map(r => Math.max(r.a, r.b)), 1e-9), mn = Math.min(0, ...rows.map(r => Math.min(r.a, r.b))), span = mx - mn;
  return '<div class="wf">' + rows.map(r => { const lo = Math.min(r.a, r.b), hi = Math.max(r.a, r.b), cls = r.t === 'total' ? 'total' : r.t === 'sub' ? 'sub' : r.bad ? 'bad' : r.v < 0 ? 'down' : 'up'; return '<div class="wfr"><span class="wfl">' + r.l + '</span><span class="wft"><i class="wfb ' + cls + '" style="--a:' + (lo - mn) / span * 100 + '%;--w:' + Math.max(0.4, (hi - lo) / span * 100) + '%"></i></span><span class="wfv">' + (r.t === 'down' || (r.t === undefined) ? '' : '') + (r.t === 'total' || r.t === 'sub' ? '' : sgn(r.v, dp)) + (r.t === 'total' || r.t === 'sub' ? fmt(r.b, dp) : '') + ' ' + unitTxt + '</span></div>' }).join('') + '</div>'
}
/* ============ Design > Sizing: fixed / solve / range / target / limit ============ */
const QORDER = ['thrust', 'd_t', 'pc', 'of', 'mdot', 'eps', 'pe'];
const QWORDS = { fixed: 'Fixed', solve: 'Solve', range: 'Range', target: 'Target', limit: 'Limit' };
const QHELP = { fixed: 'A number you give. It is held.', solve: 'Worked out from the others. Shown, not typed.', range: 'Swept between a lowest and a highest value. The middle value is used for the live numbers.', target: 'Must reach this value. Another quantity set to Solve moves to meet it.', limit: 'Not an input: checked against a lowest and a highest value, with pass or fail.' };
function qEff(k) {
  const st = engine.states, s = st[k]; if (s) return { state: s.state, spec: s };
  const explicit = Object.keys(st).length > 0, cfg = engine.cfg, fam = SIZE_FAM.includes(k) ? SIZE_FAM : EPS_FAM.includes(k) ? EPS_FAM : null;
  if (fam) { const pinnedOther = fam.some(o => o !== k && st[o] && ['fixed', 'target', 'range'].includes(st[o].state)); if (pinnedOther) return { state: 'derived' }; if (explicit && !fam.some(o => st[o])) { } }
  const given = { thrust: cfg.chamber.thrust != null, d_t: cfg.chamber.r_t != null, pc: true, of: true, eps: true, mdot: false, pe: false }[k];
  return given ? { state: 'fixed', implicit: true } : { state: 'derived' }
}
const qVal = k => { const t = T1(); if (!t) return null; const q = t.quantities && t.quantities.values; return q && q[k] != null ? q[k] : engine.cur(k) };
const GS = { path: null, metric: null, value: '' };
let RANGE = { key: null, data: null, err: null, busy: false };
PAGES.sizing = {
  n: 'Sizing', kpi: 'main', kw: 'thrust throat area exit area fixed solve range target limit presets o/f mixture chamber pressure flow',
  html: () => '<div class="stack"><div id="qMsg"></div><div class="card"><div class="ch"><h2>Design quantities</h2>' + infoBtn('Every quantity is Fixed, Solve, Range, Target or Limit. Fixed and Solve fill the four degrees of freedom: chamber pressure, O/F, area ratio, engine size.') + '</div><div id="qTable" class="res"></div><div class="btnrow"><button class="btn" id="qReset">Clear the modes (keeps the current values)</button></div></div>'
    + '<div class="lgrid"><div class="card"><div class="ch"><h2>What it gives</h2></div><div id="szOut" class="res"></div></div><div class="card"><div class="ch"><h2>Assumed inputs</h2></div><div id="szAssumed"></div></div></div><div id="rangeBox"></div><div class="card"><div class="ch"><h2>Solve for any input</h2><span class="cap">Takes tens of seconds.</span>' + infoBtn('Any input can be the unknown, and any result the target. The solve runs the full analysis.') + '</div><div id="gsForm"></div><div id="gsBanner"></div><div id="gsOut" class="res"></div></div></div>',
  update() {
    if (!$('qTable')) return; this.goal(); const t = T1(), dim = engine.stale1() || engine.blocked(); $('qTable').classList.toggle('busy', dim); $('szOut') && $('szOut').classList.toggle('busy', dim);
    const v = engine.s.valid, stErr = !v.ok && v.code === 'states' && v.v === engine.s.v;
    $('qMsg').innerHTML = stErr ? '<div class="alert err block">' + ic('err') + '<b class="t-err">These values do not fit together</b><span>' + esc(v.errors[0] ? v.errors[0].message : '') + '</span></div>' : '';
    const act = document.activeElement; if (act && act.dataset && act.dataset.q && $('qTable').contains(act)) { this.fill(); return }
    let h = '<table class="tbl qt"><thead><tr><th>Quantity</th><th>How it is treated</th><th>Value</th></tr></thead><tbody>';
    for (const k of QORDER) {
      const q = CORE[k], e = qEff(k), sp = e.spec || {}, val = qVal(k), kd_ = q.kind, u = kd_ ? ku(kd_) : '', inField = (f, ph) => { const x = sp[f]; return '<input class="qin" data-q="' + k + '" data-f="' + f + '" data-k="' + kd_ + '" inputmode="decimal" autocomplete="off" placeholder="' + (ph || '') + '" value="' + (x != null ? sig(kd_ ? KIND[kd_].to(x) : x, 5) : '') + '"' + '>' };
      const incl = (v) => v === undefined ? '' : v;
      let cell;
      if (e.state === 'fixed' || e.state === 'target') cell = '<div class="fld"><input class="qin" data-q="' + k + '" data-f="value" data-k="' + kd_ + '" inputmode="decimal" autocomplete="off" value="' + (sp.value != null ? sig(kd_ ? KIND[kd_].to(sp.value) : sp.value, 5) : (val != null ? sig(kd_ ? KIND[kd_].to(val) : val, 5) : '')) + '"><span class="u">' + u + '</span></div>';
      else if (e.state === 'range') cell = '<div class="fld"><span class="cap">from</span>' + inField('min') + '<span class="cap">to</span>' + inField('max') + '<span class="u">' + u + '</span></div>';
      else if (e.state === 'limit') cell = '<div class="fld"><span class="cap">at least</span>' + inField('min', 'none') + '<span class="cap">at most</span>' + inField('max', 'none') + '<span class="u">' + u + '</span></div><div class="limres">' + limitResult(k) + '</div>';
      else cell = '<span class="v' + (dim ? ' dim' : '') + '" data-qv="' + k + '">' + (val == null ? '-' : kd(kd_, val) + '<small>' + u + '</small>') + '</span>';
      const hl = !v.ok && (v.fields || []).includes(k) ? ' hl-row' : '';
      h += '<tr class="' + hl + '"><td class="q"><b>' + q.label + '</b>' + '' + '</td><td>' + '<select class="sel" data-qmode="' + k + '" aria-label="How ' + esc(q.label) + ' is treated" title="' + esc(QHELP[e.state] || 'Worked out from the others.') + '">' + (e.state === 'derived' ? '<option value="" selected disabled>Worked out</option>' : '') + ['fixed', 'solve', 'range', 'target', 'limit'].map(m => '<option value="' + m + '" title="' + esc(QHELP[m]) + '"' + (m === e.state ? ' selected' : '') + '>' + QWORDS[m] + '</option>').join('') + '</select>' + '</td><td>' + cell + '</td></tr>'
    }
    { const fk = document.activeElement && document.activeElement.dataset && document.activeElement.dataset.qmode; $('qTable').innerHTML = h + '</tbody></table>'; if (fk) { const n = $('qTable').querySelector('[data-qmode="' + fk + '"]'); n && n.focus() } } syncSegs(); $('qReset').disabled = !Object.keys(engine.states).length; this.fill(); this.ranges()
  },

  goal() {
    const f = $('gsForm'); if (!f) return; if (!OP.metrics) { if (!GS.loading) { GS.loading = 1; optMetrics().then(() => { GS.loading = 0; if (f.isConnected) { f.dataset.ready = ''; this.goal() } }) } return } const M = OP.metrics || []; if (!GS.metric && M.length) GS.metric = (M.find(m => m.name === 'T_wg_max_K') || M[0]).name;
    if (!f.dataset.ready || f.dataset.eng !== engine.cfg.name) { const c = engine.cfg, cand = VARCAND.filter(v => v[5](c) != null); if (!GS.path || !cand.some(v => v[0] === GS.path)) GS.path = (cand.find(v => v[0] === 'cooling.0.helix_deg') || cand[0] || [])[0];
      f.dataset.ready = 1; f.dataset.eng = engine.cfg.name; const mo = M.filter(m => m.available !== false).map(m => '<option value="' + m.name + '"' + (m.name === GS.metric ? ' selected' : '') + '>' + esc(m.label) + (m.unit && m.unit !== '-' ? ' (' + esc(m.unit) + ')' : '') + '</option>').join('');
      f.innerHTML = '<div class="rowf"><span class="cap">Change</span><select class="sel" id="gsVar">' + cand.map(v => '<option value="' + v[0] + '"' + (v[0] === GS.path ? ' selected' : '') + '>' + esc(v[1]) + (v[2] ? ' (' + v[2] + ')' : '') + '</option>').join('') + '</select><span class="cap">between</span><input class="qin" id="gsLo"><span class="cap">and</span><input class="qin" id="gsHi"></div><div class="rowf"><span class="cap">until</span><select class="sel wide" id="gsMet">' + mo + '</select><span class="cap">equals</span><input class="qin" id="gsVal" value="' + (GS.value || '') + '"><button class="btn prom" id="gsRun">Solve</button></div><div class="hint bad" id="gsErr" hidden></div>'; this.gsBounds() }
    $('gsBanner').innerHTML = tkBanner('problem'); const t = TK.problem, d = t && t.data; $('gsOut').classList.toggle('busy', !!t && tkStale('problem')); if (!d) { $('gsOut').innerHTML = ''; return }
    const cand = VARCAND.find(v => v[0] === GS.path) || [], sol = d.solved || {}, rows = Object.entries(sol).map(([k, v]) => { const vc = VARCAND.find(x => x[0] === k); return [esc(vc ? vc[1] : k), vc ? fmt(v / vc[3] * (vc[3] === 1 ? 1 : 1), dig(v)) + ' ' + (vc[2] || '') : fmt(v, dig(v))] }), vals = Object.entries(d.values || {}).map(([k, v]) => { const m = ((OP && OP.metrics) || []).find(x => x.name === k); return [esc(m ? m.label : k), fmt(v, dig(v)) + (m && m.unit && m.unit !== '-' ? ' ' + m.unit : '')] });
    $('gsOut').innerHTML = '<div class="alert ok block">' + ic('ok') + '<b>Solved.</b> ' + esc(d.mode || '') + '</div>' + roList(rows.concat(vals)) + '<div class="btnrow"><button class="btn prom" id="gsApply">Apply to this design</button><span class="cap">One undoable edit.</span></div>'
  },
  gsBounds() { const c = engine.cfg, v = VARCAND.find(x => x[0] === GS.path); if (!v || !$('gsLo')) return; const cur = v[5](c); $('gsLo').value = sig(cur * v[6], 4); $('gsHi').value = sig(cur * v[7], 4) },
  fill() {
    const t = T1(); if (!t || !$('szOut')) return; const p = t.perf, g = t.geometry;
    const tb = thrustBasis(), diffT = Math.abs(tb.ideal - tb.v) / tb.ideal > .004;
    $('szOut').innerHTML = (diffT ? '<div class="alert info block">' + ic('info') + '<span>Sized for <b>' + kv('F', tb.ideal, 0) + '</b> ideal. It delivers about <b>' + kv('F', tb.v, 0) + '</b> (' + esc(tb.basis) + ').' + (engine.cfg.chamber.thrust != null && !Object.keys(engine.states).length ? ' <button class="btn sm" id="sizeDel">Size for delivered thrust</button>' : '') + '</span></div>' : '') + [['Thrust, delivered basis: ' + tb.basis, kv('F', tb.v, 0)], ['Throat diameter', kv('Lmm', g.d_t, 3)], ['Throat area', fmt(g.A_t * 1e4, 3) + ' cm²'], ['Exit diameter', kv('Lmm', g.d_e, 2)], ['Exit area', fmt(g.A_e * 1e4, 2) + ' cm²'], ['Chamber diameter', kv('Lmm', g.d_c, 2)],
      ['Fuel flow', kv('M', p.mdot_fuel, 4)], ['Oxidiser flow', kv('M', p.mdot_ox, 4)], ['Total flow', kv('M', p.mdot, 4)], ['Sea-level Isp, ' + tb.basis, fmt(tb.isp, 1) + ' s'], ['Sea-level Isp, 1-D with the assumed c* efficiency, before nozzle losses', fmt(p.isp_sl, 1) + ' s'], ['Vacuum Isp, ideal', fmt(p.isp_vac_ideal, 1) + ' s'], ['Delivered c*', fmt(p.cstar) + ' m/s'], ['Thrust coefficient at sea level', fmt(p.cf_amb, 3)],
      ['Ideal chamber temperature', T(p.tc) + ' ' + ut()], ['Exit pressure', kv('P', p.pe, 3) + ' (' + fmt(p.pe_over_pamb, 2) + ' of ambient)'], ['Exit pressure / separation pressure', fmt(p.pe_over_psep, 2) + (p.separated ? ' - flow separates' : ' - above 1: no separation')]]
      .map(r => '<div class="pr ro"><span>' + r[0] + '</span><span class="v">' + r[1] + '</span></div>').join('');
    $('szAssumed').innerHTML = field('operating.eta_cstar', { assumed: 1, dp: 4, showHelp: 1 }) + field('operating.p_amb', { assumed: 1 }) + field('operating.fuel_T') + field('operating.fuel_p', { showHelp: 1 }) + '<div class="hint">c* efficiency is an input. The program does not predict it. ' + infoBtn('It scales delivered c*, so flow and throat size follow from it.') + '</div>';
    document.querySelectorAll('[data-qv]').forEach(el => { const k = el.dataset.qv, val = qVal(k); el.innerHTML = val == null ? '-' : kd(CORE[k].kind, val) + '<small>' + (CORE[k].kind ? ku(CORE[k].kind) : '') + '</small>' })
  },
  async ranges() {
    const rq = Object.entries(engine.states).filter(([k, s]) => s.state === 'range'); const box = $('rangeBox'); if (!box) return; if (!rq.length) { box.innerHTML = ''; return }
    const key = engine.key(); if (RANGE.key === key && RANGE.data) return this.drawRange(); if (RANGE.busy && RANGE.key === key) return; RANGE.key = key; RANGE.busy = true; box.innerHTML = '<div class="card"><div class="ch"><h2>Range results</h2></div><div class="empty">' + spinner + '<span>Working through the range</span></div></div>';
    try { const r = await api('POST', '/api/ranges', engine.body()); if (RANGE.key === key) { RANGE.data = r.sweeps; RANGE.err = null } } catch (e) { RANGE.err = e.message; RANGE.data = null } RANGE.busy = false; if (RANGE.key === engine.key()) this.drawRange()
  },
  drawRange() {
    const box = $('rangeBox'); if (!box) return; if (RANGE.err) { box.innerHTML = '<div class="card"><div class="alert err">' + ic('err') + esc(RANGE.err) + '</div></div>'; return }
    box.innerHTML = '<div class="card"><div class="ch"><h2>Range results</h2><span class="cap">One quantity at a time, the others as stated. Each point solved live.</span></div>' + (RANGE.data || []).map((sw, i) => '<h3 class="sub">' + esc(sw.label) + '</h3><div class="chart" id="rg' + i + '"></div>').join('') + '</div>';
    (RANGE.data || []).forEach((sw, i) => { const rows = sw.rows.filter(r => r.ok), kd_ = (Object.values(CORE).find(c => c.label === sw.label) || {}).kind || ''; const f = v => kd_ ? KIND[kd_].to(v) : v; if (!rows.length) { $('rg' + i).innerHTML = '<div class="empty">' + IC.warn + '<span>' + esc((sw.rows.find(r => !r.ok) || {}).error || 'No solution in this range') + '</span></div>'; return }
      const xs = rows.map(r => f(r.x)), ys = rows.map(r => r.isp_sl), lo = Math.min(...ys), hi = Math.max(...ys), pd = (hi - lo) * .15 || 1;
      chartCore('rg' + i, { aspect: .28, minH: 220, xlo: Math.min(...xs), xhi: Math.max(...xs), lo: lo - pd, hi: hi + pd, series: [{ x: xs, y: ys, cls: 's1' }], xlab: sw.label + ', ' + (kd_ ? ku(kd_) : sw.unit), ylab: 'Sea-level Isp, s', yfmt: v => fmt(v, 1), xfmt: (v, dp) => fmt(v, dp === undefined ? dig(v) : dp), tip: x => '<b>' + esc(sw.label) + ' ' + fmt(x, dig(x)) + '</b>' + tipRow('s1', 'Sea-level Isp', fmt(lerpArr(xs, ys, x), 1) + ' s') }) })
  },
  redraw() { if (RANGE.data) this.drawRange() }
};
function limitResult(k) { const t = T1(), l = t && t.quantities && (t.quantities.limits || []).find(x => x.quantity === k); if (!l) return ''; const kd_ = CORE[k].kind; return '<span class="vd t-' + (l.ok ? 'ok' : 'err') + '">' + IC[l.ok ? 'ok' : 'err'] + (l.ok ? 'Within the limit' : 'Outside the limit') + '</span> <span class="cap">value ' + (kd_ ? kv(kd_, l.value) : fmt(l.value, 3)) + '</span>' }
for (const k of QORDER) SEG['qs-' + k] = v => {
  const cur = qVal(k), e = qEff(k), sp = e.spec || {}; let spec;
  if (v === 'fixed') spec = { state: 'fixed', value: sp.value != null ? sp.value : cur };
  else if (v === 'solve') spec = { state: 'solve' };
  else if (v === 'target') spec = { state: 'target', value: sp.value != null ? sp.value : cur };
  else if (v === 'range') spec = { state: 'range', min: sp.min != null ? sp.min : cur * 0.8, max: sp.max != null ? sp.max : cur * 1.2, n: 15 };
  else spec = { state: 'limit', min: sp.min, max: sp.max };
  if (spec.state === 'fixed') { engine.setQ(k, spec) } else engine.setQ(k, spec); PAGES.sizing.update()
};
const qCommit = debounce(el => {
  const k = el.dataset.q, f = el.dataset.f, kd_ = el.dataset.k, txt = el.value.trim(), spec = Object.assign({}, qEff(k).spec || { state: 'fixed' });
  if (txt === '' && (f === 'min' || f === 'max') && spec.state === 'limit') { delete spec[f]; return engine.setQ(k, spec) }
  const v = num(txt); if (!isNum(v) || v <= 0) { el.classList.add('bad'); el.setAttribute('aria-invalid', 'true'); setBad('q.' + k + f, CORE[k].label + ': enter a positive number'); return } el.classList.remove('bad'); el.removeAttribute('aria-invalid'); setBad('q.' + k + f, null); const si = kd_ ? KIND[kd_].from(v) : v;
  if (spec.state === 'fixed') return engine.setCore(k, si); spec[f] = si; engine.setQ(k, spec)
}, 300);
document.addEventListener('input', e => { if (e.target.dataset && e.target.dataset.q) qCommit(e.target) });
document.addEventListener('click', e => { if (e.target.closest('#qReset')) { engine.clearStates(); PAGES.sizing.update() } });

/* ============ sweeps: shared by Performance and Sweep ============ */
const AXROW = { pc: 'pc_bar', r_t: 'r_t_mm' };
const rk = k => AXROW[k] || k;
function sweepGroups(d) {
  const ax = d.axes, rest = ax.slice(1); let combos = [{}]; for (const a of rest) { const nx = []; for (const c of combos) for (const v of a.values) nx.push(Object.assign({}, c, { [rk(a.key)]: v })); combos = nx }
  return combos
}
const near = (a, b) => typeof a === 'boolean' || typeof b === 'boolean' ? !!a === !!b : Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(a), Math.abs(b));
function groupLabel(d, g) { return d.axes.slice(1).map(a => { const v = g[rk(a.key)]; if (a.key === 'frozen') return v ? 'frozen nozzle' : 'shifting nozzle'; if (a.key === 'pc') return fmt(KIND.P.to(v * 1e5), 0) + ' ' + upr(); return a.label + ' ' + fmt(v, dig(v)) + (a.unit && a.unit !== '-' ? ' ' + a.unit : '') }).join(', ') || 'this design' }
function drawSweep(id, d, ycol, opt) {
  opt = opt || {}; if (!$(id)) return; const col = d.columns.find(c => c.key === ycol) || d.columns[0], cv = convCol(col.unit), a0 = d.axes[0], k0 = rk(a0.key), xc = a0.unit === 'bar' ? { u: upr(), f: v => KIND.P.to(v * 1e5) } : a0.unit === 'm' && a0.key === 'alt' ? { u: 'km', f: v => v / 1e3 } : convCol(a0.unit);
  const gs = sweepGroups(d), series = [], marks = []; let lo = 1e99, hi = -1e99;
  gs.forEach((g, gi) => { const rows = d.rows.filter(r => Object.keys(g).every(k => near(r[k], g[k]))), xs = rows.map(r => xc.f(r[k0])), ys = rows.map(r => isNum(r[ycol]) ? cv.f(r[ycol]) : NaN); ys.forEach(y => { if (isNum(y)) { lo = Math.min(lo, y); hi = Math.max(hi, y) } });
    const two = d.axes.length === 3 && d.axes.some(a => a.key === 'frozen'), num = two ? d.axes.slice(1).find(a => a.key !== 'frozen') : null, ni = num ? num.values.findIndex(v => near(v, g[rk(num.key)])) : 0;
    series.push({ x: xs, y: ys, cls: two ? figQ(ni, num.values.length) : THEME.palette[gi % 3], dash: two ? (g[rk('frozen')] ? 'd1' : '') : THEME.dashes[Math.floor(gi / 3) % THEME.dashes.length], label: gs.length > 1 ? groupLabel(d, g) : '', endLabel: gs.length > 1 ? 1 : 0, endOut: 1, endText: two ? (num.key === 'pc' ? fmt(KIND.P.to(g[rk(num.key)] * 1e5), 0) + ' ' + upr() : groupLabel(d, g).split(',')[0]) + (g[rk('frozen')] ? ' frozen' : '') : groupLabel(d, g), _g: g });
    for (const o of gs.length > 2 ? [] : d.optimum || []) if (o.column === ycol && Object.keys(g).every(k => { const gk = Object.keys(o.group || {}).find(q => rk(q) === k || q === k); return gk === undefined || near(o.group[gk], g[k]) })) { const ox = o.x_refined != null ? o.x_refined : o.x, oy = o.value_refined != null ? o.value_refined : o.value; marks.push({ x: xc.f(ox), y: cv.f(oy), kind: 'diamond', cls: THEME.palette[gi % 3], label: gs.length === 1 ? (o.sense === 'max' ? 'Best ' : 'Lowest ') + fmt(cv.f(oy), dig(cv.f(oy))) : '' }) } });
  if (d.current && isNum(d.current[k0]) && isNum(d.current[ycol])) marks.push({ x: xc.f(d.current[k0]), y: cv.f(d.current[ycol]), cls: 'cB', label: 'This design', tcls: 'cB', sel: 1 });
  if (!isFinite(lo)) { $(id).innerHTML = '<div class="empty">' + IC.info + '<span>No values for this column.</span></div>'; return }
  const pd = (hi - lo) * .12 || Math.abs(hi) * .05 || 1, all = series.flatMap(s => s.x).filter(isNum);
  chartCore(id, { aspect: .36, xlo: Math.min(...all), xhi: Math.max(...all), lo: lo - pd, hi: hi + pd, series, marks, xlab: a0.label + (xc.u ? ', ' + xc.u : ''), ylab: col.label.split(',')[0] + (cv.u ? ', ' + cv.u : ''), yfmt: (v, dp) => fmt(v, dp === undefined ? dig(v) : dp), xfmt: (v, dp) => fmt(v, dp === undefined ? dig(v) : dp), ml: 70, mr: series.length > 1 ? 112 : undefined,
    tip: x => '<b>' + a0.label + ' ' + fmt(x, dig(x)) + ' ' + xc.u + '</b>' + series.map(s => tipRow(s.cls + ' ' + s.dash, s.label || col.label, isNum(lerpArr(s.x, s.y, x)) ? fmt(lerpArr(s.x, s.y, x), dig(lerpArr(s.x, s.y, x))) + ' ' + cv.u : '-')).join('') });
  const bo = $(id + 'Best'); if (bo) bo.innerHTML = (d.optimum || []).filter(o => o.column === ycol).map(o => { const ox = o.x_refined != null ? o.x_refined : o.x, oy = o.value_refined != null ? o.value_refined : o.value, g = Object.keys(o.group || {}).map(k => k === 'pc' ? fmt(KIND.P.to(o.group[k] * 1e5), 0) + ' ' + upr() : k === 'frozen' ? (o.group[k] ? 'frozen nozzle' : 'shifting nozzle') : k + ' ' + fmt(o.group[k], 2)).join(', '); return '<div class="pr ro"><span>Best ' + esc(a0.label.toLowerCase()) + (g ? ' at ' + g : '') + '</span><span class="v">' + fmt(xc.f(ox), dig(xc.f(ox)) + 1) + ' ' + xc.u + ' <small>(' + (o.sense === 'max' ? 'highest ' : 'lowest ') + esc(col.label.split(',')[0].toLowerCase()) + ' ' + fmt(cv.f(oy), dig(cv.f(oy)) + 1) + ' ' + cv.u + ')</small></span></div>' }).join('') + (bo.innerHTML ? '<p class="cap">Best point of the ideal performance only. Wall and feed are not considered. Values are before nozzle losses.</p>' : '');
  const lg = $(id + 'Leg'); if (lg) lg.innerHTML = series.length > 1 ? series.map(s => '<span class="chipb leg"><span class="swl ' + s.cls + ' ' + s.dash + '"></span>' + esc(s.label) + '</span>').join('') : ''
}
const SWCOLS = { of: [['isp_amb_eff', 'Sea-level Isp, with c* efficiency'], ['isp_vac_eff', 'Vacuum Isp, with c* efficiency'], ['cstar_eff', 'c*'], ['tc_K', 'Chamber temperature'], ['gamma', 'Gamma'], ['mw', 'Molar mass'], ['thrust_N', 'Thrust'], ['mdot', 'Total flow']], pc: [['isp_amb_eff', 'Sea-level Isp, with c* efficiency'], ['isp_vac_eff', 'Vacuum Isp, with c* efficiency'], ['cstar_eff', 'c*'], ['tc_K', 'Chamber temperature'], ['pe_bar', 'Exit pressure'], ['mdot', 'Total flow'], ['d_t_mm', 'Throat diameter']], eps: [['isp_amb_eff', 'Sea-level Isp, with c* efficiency'], ['isp_vac_eff', 'Vacuum Isp, with c* efficiency'], ['cf_amb', 'Thrust coefficient'], ['pe_bar', 'Exit pressure'], ['pe_over_pa', 'Exit / ambient pressure']], altitude: [['thrust_N', 'Thrust'], ['isp_amb_eff', 'Isp'], ['pe_over_pa', 'Exit / ambient pressure'], ['p_amb_bar', 'Ambient pressure'], ['mdot', 'Total flow']] };
const SWTITLE = { of: 'Mixture ratio', pc: 'Chamber pressure', eps: 'Expansion (area ratio)', altitude: 'Altitude' };

/* ============ Design > Performance ============ */
const PF = { sw: 'of', col: { of: 'isp_amb_eff', pc: 'isp_amb_eff', eps: 'isp_amb_eff', altitude: 'thrust_N' } };
PAGES.perf = {
  n: 'Performance', kw: 'o/f sweep isp c* expansion ratio altitude efficiency cea propellants mixture pressure loss', kpi: 'main',
  html: () => '<div class="stack"><div class="lgrid"><div class="card"><div class="ch"><h2>Operating point</h2></div>' + '<div id="pfIn"></div></div><div class="card"><div class="ch"><h2>Result at this point</h2><span class="cap">CEA equilibrium, 1-D</span></div><div id="pfOut" class="res"></div></div></div>'
    + '<div class="card"><div class="ch"><h2>Where the Isp goes</h2><span class="cap">Sea level, from the ideal value to what is delivered</span></div><div id="pfWf"></div></div>'
    + '<div class="card"><div class="ch"><h2>Sweeps for these propellants</h2>' + segHTML('pfsw', Object.keys(SWTITLE).map(k => [k, SWTITLE[k]]), PF.sw) + '</div><div id="swBanner"></div><div class="toolbar2"><label class="cap" for="pfCol">Show</label><select class="cmenu" id="pfCol"></select><button class="btn sm" id="pfCsv">Export CSV</button></div><div class="res" id="pfBox"><div class="chart" id="pfChart"></div><div class="chips" id="pfChartLeg"></div><div id="pfChartBest"></div><p class="cap" id="pfNote"></p></div></div></div>',
  after() { $('pfIn').innerHTML = field('operating.pc') + field('operating.of', { dp: 4 }) + field('chamber.eps') + field('operating.eta_cstar', { assumed: 1, dp: 4 }) + field('operating.p_amb') + field('operating.frozen') + field('operating.fuel') + field('operating.oxidizer'); $('pfCol').onchange = e => { PF.col[PF.sw] = e.target.value; this.drawSw() }; $('pfCsv').onclick = () => { const d = tkData('sweep'); if (d) saveText(csvOf(Object.keys(d.rows[0]), d.rows.map(r => Object.values(r))), designName() + '_sweep_' + PF.sw + '.csv') } },
  params() { return { name: PF.sw } },
  update() {
    const t = T1(); if (!t || !$('pfOut')) return; const p = t.perf; $('pfOut').classList.toggle('busy', engine.stale1()); const d = engine.s.losses && engine.s.vl === engine.s.v ? engine.s.losses.delivered : null;
    $('pfOut').innerHTML = roList([['Chamber temperature (ideal)', T(p.tc) + ' ' + ut()], ['Chamber gamma, molar mass', fmt(p.gamma, 3) + ', ' + fmt(p.mw, 2) + ' g/mol'], ['c*, ideal', fmt(p.cstar_ideal) + ' m/s'], ['c*, delivered (assumed efficiency)', fmt(p.cstar) + ' m/s'], ['Sea-level Isp', fmt(p.isp_sl, 1) + ' s'], ['Sea-level Isp with divergence loss', p.isp_sl_div ? fmt(p.isp_sl_div, 1) + ' s' : '-'], ['Vacuum Isp, ideal', fmt(p.isp_vac_ideal, 1) + ' s'], ['Thrust coefficient (sea level, vacuum)', fmt(p.cf_amb, 3) + ', ' + fmt(p.cf_vac, 3)], ['Exit pressure', kv('P', p.pe, 3)], ['Throat discharge coefficient', fmt(p.cd_throat, 4)]]);
    const it = [], ideal = p.isp_sl / p.eta_cstar; it.push({ l: 'Ideal (CEA, 1-D, ideal c*)', v: ideal, t: 'total' }); if (p.eta_cstar < 1) it.push({ l: 'c* efficiency (assumed ' + fmt(p.eta_cstar, 3) + ')', v: p.isp_sl - ideal });
    if (p.isp_sl_div) it.push({ l: 'Nozzle divergence', v: p.isp_sl_div - p.isp_sl }); if (d && isNum(d.d_isp_bl)) it.push({ l: 'Boundary layer', v: -Math.abs(d.d_isp_bl) }); if (d && isNum(d.d_isp_kin)) it.push({ l: 'Reaction rates (kinetics)', v: -Math.abs(d.d_isp_kin) });
    const fin = d && isNum(d.isp_sl_delivered) ? d.isp_sl_delivered : p.isp_sl_div || p.isp_sl; it.push({ l: d && isNum(d.isp_sl_delivered) ? 'Delivered' : 'With the losses modelled so far', v: fin, t: 'total' });
    $('pfWf').innerHTML = waterfallHTML(it, 's', 1) + '<p class="cap">' + (engine.cfg.losses && !d ? 'Boundary-layer and kinetics losses are being calculated.' : !engine.cfg.losses ? 'Boundary-layer and kinetics losses are not part of this design (no losses block), so they are not in the chain.' : '') + ' Separation: ' + (p.separated ? 'the nozzle flow separates at sea level' : 'no separation expected (exit pressure / separation pressure ' + fmt(p.pe_over_psep, 2) + ')') + '.</p>';
    $('pfCol').innerHTML = SWCOLS[PF.sw].map(c => '<option value="' + c[0] + '"' + (c[0] === PF.col[PF.sw] ? ' selected' : '') + '>' + c[1] + '</option>').join(''); autoTask('sweep', this.params()); const tk = TK.sweep; $('swBanner').innerHTML = tkBanner('sweep'); markPrev($('pfBox'), 'sweep'); this.drawSw()
  },
  drawSw() { const d = tkData('sweep'); if (!d || d.kind !== PF.sw) return; drawSweep('pfChart', d, PF.col[PF.sw]); const lg = $('pfChartLeg'); if (lg) lg.innerHTML = ($('pfChartLeg').innerHTML) ; $('pfNote').textContent = (d.notes || []).join('. ') },
  redraw() { this.drawSw() }, live() { }
};
SEG.pfsw = v => { PF.sw = v; const P = PAGES.perf; P.update(); syncSegs() };

/* ============ Design > Chamber and nozzle ============ */
const EXP = (fmtn, what, label) => async () => { try { await download('/api/export/' + fmtn, Object.assign(engine.body(), { what }), designName() + '_' + (what || 'engine') + '.' + (fmtn === 'yaml' ? 'yaml' : fmtn)); log('ok', 'Exported ' + label) } catch (e) { log('err', 'Export failed: ' + e.message); const b = $('expErr'); if (b) { b.hidden = false; b.textContent = e.message } } };
PAGES.chamber = {
  n: 'Chamber and nozzle', kw: 'contour dimensions dxf csv export l* chamber volume throat exit area bell cone angle',
  html: () => '<div class="stack"><div class="card"><div class="ch"><h2>Contour, true scale</h2><div class="chips"><button class="btn sm" id="exCsv">Contour CSV</button><button class="btn sm" id="exCh">Channels CSV</button><button class="btn sm" id="exSt">Stations CSV</button><button class="btn sm" id="exDxf">DXF</button></div></div><div class="hint bad" id="expErr" hidden></div><div class="chart" id="chContour"></div><p class="cap">Radius drawn at the same scale as length. Mirrored about the axis.</p></div>'
    + '<div class="lgrid"><div class="card"><div class="ch"><h2>Shape inputs</h2></div><div id="chIn"></div></div><div class="card"><div class="ch"><h2>Dimensions</h2></div><div id="chDim" class="res"></div></div></div><div class="card"><div class="ch"><h2>Contour segments</h2></div><div id="chSeg" class="res"></div></div></div>',
  after() { const c = engine.cfg.chamber; let h = field('chamber.eps') + field('chamber.contraction') + field('chamber.l_star') + field('chamber.theta_conv_deg') + field('chamber.divergent');
    h += c.divergent === 'cone' ? field('chamber.alpha_deg', { opt: 1 }) : field('chamber.theta_n_deg', { opt: 1 }) + field('chamber.theta_e_deg', { opt: 1 }) + field('chamber.l_frac', { opt: 1 }); h += field('chamber.r_cu_over_rt') + field('chamber.r1_over_rt') + field('chamber.r2_over_rt') + '<p class="hint">Thrust, throat size and pressure are set on the Sizing page.</p>'; $('chIn').innerHTML = h;
    $('exCsv').onclick = EXP('csv', 'contour', 'contour CSV'); $('exCh').onclick = EXP('csv', 'channels', 'channels CSV'); $('exSt').onclick = EXP('csv', 'stations', 'stations CSV'); $('exDxf').onclick = EXP('dxf', 'contour', 'DXF') },
  update() {
    const t = T1(); if (!t || !$('chDim')) return; const g = t.geometry, dim = engine.stale1();
    if (document.querySelector('[data-p="chamber.divergent"]') && ($('chIn').dataset.div !== engine.cfg.chamber.divergent)) { $('chIn').dataset.div = engine.cfg.chamber.divergent; if (!$('chIn').contains(document.activeElement) || true) this.after() }
    $('chDim').classList.toggle('busy', dim); $('chSeg').classList.toggle('busy', dim);
    $('chDim').innerHTML = roList([['Throat diameter', kv('Lmm', g.d_t, 3)], ['Throat area', fmt(g.A_t * 1e4, 3) + ' cm²'], ['Exit diameter', kv('Lmm', g.d_e, 2)], ['Exit area', fmt(g.A_e * 1e4, 2) + ' cm²'], ['Chamber diameter', kv('Lmm', g.d_c, 2)], ['Chamber area', fmt(g.A_c * 1e4, 2) + ' cm²'], ['Injector face to exit', kv('Lmm', g.length, 1)], ['Injector face to throat', kv('Lmm', -g.x_injector, 1)], ['Throat to exit', kv('Lmm', g.x_exit, 1)], ['Characteristic length L*', kv('Lm', g.l_star, 3)], ['Chamber volume to the throat', fmt(g.v_chamber * 1e6, 1) + ' cm³']]);
    const names = { cylinder: 'Cylinder', convergent: 'Convergent cone', 'convergent arc': 'Chamber corner arc', arc: 'Arc', throat: 'Throat arcs', divergent: 'Divergent (bell or cone)' };
    $('chSeg').innerHTML = tblHTML([['Segment'], ['From x, ' + ul(), 1], ['To x, ' + ul(), 1], ['Length, ' + ul(), 1]], g.segments.map(s => [esc(names[s.name] || s.name), Lm(s.x0_mm * 1e-3, 2), Lm(s.x1_mm * 1e-3, 2), Lm((s.x1_mm - s.x0_mm) * 1e-3, 2)]), 'dense'); this.redraw()
  },
  redraw() {
    const t = T1(); if (!t || !$('chContour')) return; const g = t.geometry, x = g.contour_x_mm, r = g.contour_r_mm, W = $('chContour').clientWidth; if (W < 120) return; const xr = [x[0], x[x.length - 1]], rm = Math.max(...r) * 1.25, sx = (W - 82) / (xr[1] - xr[0]), H = 2 * rm * sx + 136;
    const f = v => KIND.Lmm.to(v * 1e-3), xt = x.map(f);
    chartCore('chContour', { aspect: H / W, minH: 120, maxH: 520, xlo: f(xr[0]), xhi: f(xr[1]), lo: -f(rm), hi: f(rm), series: [{ x: xt, y: r.map(f), cls: 's2', w: 'thick' }, { x: xt, y: r.map(v => -f(v)), cls: 's2', w: 'thick' }], xlab: 'x from the throat, ' + ul(), ylab: 'radius, ' + ul(), nty: 4, mb: 112, yfmt: (v, dp) => fmt(Math.abs(v), dp),
      extra: c => { const rc = f(g.d_c * 500), rt = f(g.d_t * 500), re = f(g.d_e * 500), yl = c.end + 52, xe = f(g.contour_x_mm[g.contour_x_mm.length - 1]), items = [[xt[0], rc, 'Chamber \u00d8' + Lm(g.d_c, 1) + ' ' + ul(), 'start'], [0, rt, 'Throat \u00d8' + Lm(g.d_t, 2) + ' ' + ul(), 'middle'], [xe, re, 'Exit \u00d8' + Lm(g.d_e, 1) + ' ' + ul(), 'end']]; const wd = l => l.length * 7.6, tA = c.X(0) + wd(items[1][2]) / 2, eA = c.X(xe) - wd(items[2][2]) - 10, cA = c.X(xt[0]) + wd(items[0][2]) + 10, lower = tA > eA || c.X(0) - wd(items[1][2]) / 2 < cA; return items.map(([x, r_, lab, anc], i) => { const yy = i === 1 && lower ? yl + 18 : yl; return '<line class="dimline" x1="' + c.X(x) + '" x2="' + c.X(x) + '" y1="' + c.Y(r_) + '" y2="' + c.Y(-r_) + '"/><line class="leader" x1="' + c.X(x) + '" x2="' + c.X(x) + '" y1="' + c.Y(-r_) + '" y2="' + (yy - 14) + '"/><text class="strong" x="' + (anc === 'start' ? c.X(x) + 2 : anc === 'end' ? c.X(x) - 2 : c.X(x)) + '" y="' + yy + '" text-anchor="' + anc + '">' + lab + '</text>' }).join('') },
      tip: xx => { const xm = xx / KIND.Lmm.to(1e-3); return '<b>x = ' + fmt(xx, 1) + ' ' + ul() + '</b>' + tipRow('s2', 'Radius', fmt(f(lerpArr(x, r, xm)), 2) + ' ' + ul()) + tipRow('s2', 'Area ratio', fmt((lerpArr(x, r, xm) / (g.r_t * 1e3)) ** 2, 2)) } })
  }
};

/* ============ Design > Feed budget ============ */
PAGES.feed = {
  n: 'Feed budget', kw: 'pressure drop budget feed manifold injector jacket delivery waterfall tank lines orifice',
  html: () => '<div class="stack"><div id="fdMsg"></div><div class="lgrid"><div class="card"><div class="ch"><h2>Fuel side</h2><span class="cap">Delivery pressure down to the spare</span></div><div id="fdFuel" class="res"></div></div><div class="card"><div class="ch"><h2>Oxidiser side</h2></div><div id="fdOx" class="res"></div></div></div><div class="card"><div class="ch"><h2>Feed inputs</h2></div><div id="fdIn" class="two"></div></div></div>',
  after() { if (!engine.cfg.feed) { $('fdIn').innerHTML = '<div class="empty">' + IC.info + '<span>This design has no feed block, so there is no pressure budget.</span></div><div class="btnrow"><button class="btn prom" id="addFeed">Add a feed block</button></div>'; return } $('fdIn').innerHTML = ['feed.p_fuel_delivery', 'feed.p_ox_delivery', 'feed.dp_inj_over_pc_fuel', 'feed.dp_inj_over_pc_ox', 'feed.dp_lines_fuel', 'feed.dp_lines_ox', 'feed.dp_orifice_fuel', 'feed.dp_orifice_ox', 'feed.mdot_fuel_max', 'feed.mdot_ox_max'].map(p => field(p, { opt: p.includes('max') })).join('') },
  update() {
    const t = T1(); if (!t || !$('fdFuel')) return; if (!engine.cfg.feed !== !!$('addFeed')) this.after(); const f = t.feed, s2 = engine.s.t2 && engine.s.t2.summary, pc = engine.cfg.operating.pc, dim = engine.stale1() || (engine.stale2() && hasCooling());
    $('fdFuel').classList.toggle('busy', dim); $('fdOx').classList.toggle('busy', dim);
    if (!f || !f.fuel) { $('fdFuel').innerHTML = '<div class="empty">' + IC.info + '<span>No feed block.</span></div>'; $('fdOx').innerHTML = ''; return }
    const side = (x, jac, nm, flowMax, flow) => { const it = [{ l: 'Delivery pressure (absolute)', v: x.delivery, t: 'total' }, { l: 'Line losses', v: -x.lines }, { l: 'Orifice', v: -x.orifice }, { l: 'Injector pressure drop', v: -x.injector_dp }, { l: 'Chamber pressure', v: -pc }]; const av = x.delivery - x.lines - x.orifice - x.injector_dp - pc;
      if (jac != null) { it.push({ l: 'Jacket and manifold drop', v: -jac }); it.push({ l: 'Left over', v: av - jac, t: 'total' }) } else it.push({ l: 'Available for the jacket', v: av, t: 'total' });
      const lo = (jac != null ? av - jac : av), ok = lo >= 0, over = flowMax != null && flow > flowMax;
      return waterfallHTML(it, upr(), 1).replace(/>(\d[\d,.]*|[+−][\d,.]+) bar|>(\d[\d,.]*|[+−][\d,.]+) psi/g, m => m) + '<div class="stack-s">' + roList([[nm + ' to spare', '<span class="vd t-' + (ok ? 'ok' : 'err') + '">' + IC[ok ? 'ok' : 'err'] + kv('P', lo, 2) + (ok ? ' above 0' : ' short') + '</span>'], ['Flow, stand limit', kv('M', flow, 3) + (flowMax != null ? ' of ' + kv('M', flowMax, 3) + (over ? ' ' + IC.err + ' over' : '') : ' (no limit set)')]]) + '</div>' };
    const fu = Object.assign({}, f.fuel); const scale = v => KIND.P.to(v) / v;
    $('fdFuel').innerHTML = waterfallConv(f.fuel, s2 ? s2.jacket_dp : null, pc, 'Fuel', f.fuel.mdot_max, f.fuel.mdot, hasCooling() && !s2, budgetOf('fuel')); $('fdOx').innerHTML = waterfallConv(f.ox, null, pc, 'Oxidiser', f.ox.mdot_max, f.ox.mdot, false, budgetOf('ox'))
  }
};
const budgetOf = s => { const b = (engine.s.t2 && engine.s.t2.feed_budget) || (T1() && T1().feed && T1().feed.budget); return b ? b[s] : null };
function waterfallConv(x, jac, pc, nm, flowMax, flow, waiting, b) {
  const D = v => KIND.P.to(v), it = [{ l: 'Delivery pressure (absolute)', v: D(x.delivery), t: 'total' }, { l: 'Line losses', v: -D(x.lines) }, { l: 'Orifice', v: -D(x.orifice) }, { l: 'Injector pressure drop', v: -D(x.injector_dp) }, { l: 'Chamber pressure', v: -D(pc) }], av = x.available_for_jacket;
  let lo = av; if (b) { b.rows.forEach(r => { if (r.included && !['pc', 'injector', 'orifice', 'lines'].includes(r.key)) it.push({ l: r.label, v: -D(r.dp) }) }); lo = b.margin; it.push({ l: 'Left over', v: D(lo), t: 'total' }) } else if (jac != null) { it.push({ l: 'Jacket and manifold drop', v: -D(jac) }); lo = av - jac; it.push({ l: 'Left over', v: D(lo), t: 'total' }) } else it.push({ l: 'Available for the jacket', v: D(av), t: 'total' });
  const ok = lo >= 0, over = flowMax != null && flow > flowMax, gap = b && b.missing.length;
  return waterfallHTML(it.map(i => i.t === 'total' && i.l === 'Left over' && !ok ? Object.assign({}, i, { bad: 1 }) : i), upr(), 1) + '<div class="stack-s">' + roList([[nm + (jac != null || b ? ' pressure to spare' : ' pressure left for the jacket'), '<span class="vd t-' + (!ok ? 'err' : gap ? 'warn' : 'ok') + '">' + IC[!ok ? 'err' : gap ? 'warn' : 'ok'] + kv('P', lo, 2) + (!ok ? ' short' : gap ? ', not checked' : ' above 0') + '</span>'], ...(gap ? [['Not included', b.missing.join(', ')]] : []), ['Flow against the stand limit', kv('M', flow, 3) + (flowMax != null ? ' of ' + kv('M', flowMax, 3) + (over ? ' - over the limit' : '') : ' (no limit set)')]]) + (waiting ? '<p class="cap">Jacket drop is being calculated.</p>' : '') + '</div>'
}
document.addEventListener('click', e => { if (e.target.closest('#addFeed')) { engine.edit('feed', { p_fuel_delivery: engine.cfg.operating.pc * 1.5, p_ox_delivery: engine.cfg.operating.pc * 1.5, dp_inj_over_pc_fuel: 0.2, dp_inj_over_pc_ox: 0.2 }); PAGES.feed.after() } });

/* ============ Design > Injector ============ */
PAGES.injector = {
  n: 'Injector', kw: 'swirl coaxial elements lox post cd friction chug element count',
  html: () => '<div class="stack"><div id="ijBanner"></div><div class="lgrid"><div class="card"><div class="ch"><h2>Injector inputs</h2></div><div id="ijIn"></div></div><div class="card"><div class="ch"><h2>Fluids at the injector</h2></div><div id="ijFl" class="res"></div></div></div><div class="card"><div class="ch"><h2>Elements at the design point</h2><span class="cap" id="ijCap"></span></div><div id="ijEl" class="res"></div></div><div class="card"><div class="ch"><h2>Element count</h2><span class="cap">Re-sizes the injector for each count</span></div><div class="rowf"><label class="cap" for="ijCounts">Counts</label><input class="txt narrow" id="ijCounts" value="2, 3, 4, 6, 8"><button class="btn" id="ijScan">Compare counts</button></div><div id="ijScanOut"></div></div><div class="card"><div class="ch"><h2>Held cold-flow residuals</h2></div><div id="ijRes" class="res"></div></div></div>',
  after() { if (!engine.cfg.injector) { $('ijIn').innerHTML = '<div class="empty">' + IC.info + '<span>This design has no injector block.</span></div><div class="btnrow"><button class="btn prom" id="addInj">Add an injector block</button></div>'; return } $('ijIn').innerHTML = ['injector.n_elements', 'injector.t_post', 'injector.cone_ox_deg', 'injector.n_inlets_ox', 'injector.n_inlets_fuel', 'injector.rbar_in_ox', 'injector.rbar_in_fuel', 'injector.resize_to_friction'].map(p => field(p)).join('') + field('feed.dp_inj_over_pc_ox') + field('feed.dp_inj_over_pc_fuel') },
  params() { return {} },
  update() {
    if (!$('ijEl')) return; if (!engine.cfg.injector !== !!$('addInj')) this.after(); if (!engine.cfg.injector) { $('ijEl').innerHTML = $('ijFl').innerHTML = $('ijRes').innerHTML = ''; return } if (!hasCooling()) { $('ijBanner').innerHTML = ''; }
    autoTask('injector', this.params(), hasCooling()); $('ijBanner').innerHTML = tkBanner('injector'); const d = tkData('injector'), stale = tkStale('injector'); ['ijEl', 'ijFl', 'ijRes'].forEach(i => $(i).classList.toggle('busy', stale)); if (!d) return;
    const fl = d.fluids; $('ijFl').innerHTML = roList([['Chamber pressure', kv('P', fl.pc, 1)], ['LOx pressure drop', kv('P', fl.dp_ox, 2)], ['Fuel pressure drop', kv('P', fl.dp_fuel, 2)], ['LOx temperature, density', T(fl.T_ox, 1) + ' ' + ut() + ', ' + fmt(fl.rho_ox) + ' kg/m³'], ['Fuel temperature, density', T(fl.T_fuel, 1) + ' ' + ut() + ', ' + fmt(fl.rho_fuel) + ' kg/m³'], ['Fuel temperature comes from', esc(fl.T_fuel_source)]]);
    if (d.kind) { $('ijCap').textContent = d.n_elements + ' x ' + (d.name || d.kind); $('ijRes').innerHTML = ''; $('ijEl').innerHTML = tblHTML([['Circuit'], ['Passage'], ['Total area, mm²', 1], ['Cd', 1], ['Drop, ' + upr(), 1]], d.elements.map(e => [esc(e.circuit), esc(e.passage || 'round'), fmt(e.A_total_mm2, 2), fmt(e.Cd, 3), kd('P', (e.dp_bar || e.dp_design_bar) * 1e5, 2)])) + '<ul class="flags">' + d.flags.map(f => '<li>' + esc(f) + '</li>').join('') + '</ul>'; return }
    $('ijCap').textContent = d.n_elements + ' elements. Flow per element ' + kv('M', d.elements[0].mdot_element * 0 + (T1() ? T1().perf.mdot_ox / d.n_elements : 0), 4) + ' LOx';
    const cols = [['Circuit'], ['Nozzle radius, ' + ul(), 1], ['Inlet radius, ' + ul(), 1], ['Inlets', 1], ['Cd, inviscid', 1], ['Cd, with friction', 1], ['Design drop, ' + upr(), 1], ['Drop with friction, ' + upr(), 1], ['Spray cone, deg', 1]];
    const row = e => [esc(e.circuit), Lm(e.R_n_mm * 1e-3, 3), Lm(e.r_in_mm * 1e-3, 3), e.n_inlets, fmt(e.Cd_inviscid, 3), fmt(e.Cd_friction, 3), kd('P', e.dp_design_bar * 1e5, 2), kd('P', e.dp_friction_bar * 1e5, 2), fmt(e.full_cone_deg, 1)];
    $('ijEl').innerHTML = tblHTML(cols, d.elements.map(row)) + (d.resized.length ? '<h3 class="sub">' + (d.source ? 'Finished injector, source: ' + esc(d.source) : 'Re-sized to the friction model') + '</h3>' + tblHTML(d.source ? cols : cols.slice(0, 8), d.resized.map(row)) + (d.source ? '' : '<p class="cap">Outer air core minus the LOx post: ' + fmt(d.resized[0].outer_air_core_minus_post_mm, 2) + ' ' + 'mm (negative means the fuel air core would touch the post).</p>') : '') + '<h3 class="sub">Chug screen</h3>' + roList([['Gain sum |A_o| + |B_f|', fmt(d.chug.gain_sum, 2)], ['Unconditionally stable (sum below 1)', vdict(d.chug.unconditionally_stable, 'Yes', 'No: depends on dead times, not held for LOx/IPA')]]) + '<ul class="flags">' + d.flags.map(f => '<li>' + esc(f) + '</li>').join('') + '</ul>';
    $('ijRes').innerHTML = tblHTML([['Held residual'], ['Cd above the model, %', 1], ['LOx drop, ' + upr(), 1], ['Fuel drop, ' + upr(), 1], ['Fuel pressure to spare then, ' + upr(), 1]], d.residuals.map(r => [esc(r.residual), fmt(r.cd_over_pct, 2), kd('P', r.dp_ox_bar * 1e5, 2), kd('P', r.dp_fuel_bar * 1e5, 2), r.fuel_margin_bar != null ? kd('P', r.fuel_margin_bar * 1e5, 2) : '-']), 'dense')
  }
};
document.addEventListener('click', async e => {
  if (e.target.closest('#addInj')) { engine.edit('injector', { n_elements: 4, t_post: 0.0005 }); PAGES.injector.after(); return }
  if (e.target.closest('#ijScan')) { const counts = $('ijCounts').value.split(/[,\s]+/).filter(Boolean).map(Number); const o = $('ijScanOut'); if (!counts.length || counts.some(n => !Number.isInteger(n) || n < 1 || n > 200) || counts.length > 8) { o.innerHTML = '<div class="alert err">' + ic('err') + 'Give up to 8 whole numbers, for example 2, 3, 4, 6.</div>'; return } o.innerHTML = '<div class="empty">' + spinner + '<span>Sizing each count</span></div>';
    try { const d = await engine.run('injector', { elements: counts }); o.innerHTML = tblHTML([['Elements', 1], ['LOx nozzle radius, ' + ul(), 1], ['Fuel nozzle radius, ' + ul(), 1], ['LOx Cd, friction', 1], ['Fuel Cd, friction', 1], ['Air core clearance, ' + ul(), 1], ['Gain sum', 1]], Object.entries(d.scan).map(([n, x]) => { const a = (x.resized[0] || x.elements[0]), b = (x.resized[1] || x.elements[1]); return [n, Lm(a.R_n_mm * 1e-3, 3), Lm(b.R_n_mm * 1e-3, 3), fmt(a.Cd_friction, 3), fmt(b.Cd_friction, 3), x.resized[0] ? Lm(x.resized[0].outer_air_core_minus_post_mm * 1e-3, 3) : '-', fmt(x.chug.gain_sum, 2)] })) } catch (er) { if (!er.superseded) o.innerHTML = '<div class="alert err">' + ic('err') + esc(er.message) + '</div>' } }
});

/* ============ Design > Structures ============ */
PAGES.struct = {
  n: 'Structures', kw: 'wall stress yield safety factor shakedown melan life cycles fatigue in718 margin',
  html: () => '<div class="stack"><div id="stBanner"></div><div id="stKpi" class="kpi strip res"></div><div class="card"><div class="ch"><h2>Thermal-stress yield factor along the engine</h2></div><div class="kv" id="stRd"></div><div class="chart" id="stChart"></div><p class="cap">Below 1 the hot face yields, in each fire if the Melan ratio is above 1 too. <a class="lk" href="#" data-wiki="models/structures-chamber/#stress-screen">Why</a></p></div><div class="lgrid"><div class="card"><div class="ch"><h2>Cyclic ratios along the engine</h2></div><div class="chart" id="stChart2"></div><p class="cap">Above 1 the wall cycles plastically. <a class="lk" href="#" data-wiki="models/structures-chamber/#stress-screen">How</a></p></div><div class="card"><div class="ch"><h2>Inputs</h2></div><div id="stIn"></div></div></div><div class="card"><div class="ch"><h2>Flags</h2></div><div id="stFlags"></div></div><div class="card"><div class="ch"><h2>Three-fire check</h2><span class="cap">Cyclic elastic-plastic slice of the IN718 wall, three fires of 5 s</span></div><p class="lead">Five failure modes, each yes, no or cannot say. About 2 minutes per case. A 2-D slice misses the 3-D hot spot.</p><div class="rowf"><label class="cap" for="tfCase">Heat-load case</label><select class="cmenu" id="tfCase">' + [['asis', 'As in this design'], ['gas2.3x', '2.3x less heat'], ['JPLmed', 'JPL measured, median'], ['JPLhigh', 'JPL measured, highest'], ['JPLmed+PDMS', 'JPL median with silica layer'], ['JPLhigh+PDMS', 'JPL highest with silica layer']].map(c => '<option value="' + c[0] + '">' + c[1] + '</option>').join('') + '</select><button class="btn prom" id="tfRun">Run the three-fire check</button></div><div id="tfOut"></div></div></div>',
  after() { this.fillIn() },
  fillIn() { const st = engine.cfg.structures; $('stIn').innerHTML = st ? ['structures.closeout_thickness', 'structures.T_start', 'structures.required_sf_yield', 'structures.required_cycles', 'structures.tensile_condition', 'structures.modulus_condition', 'structures.expansion_condition', 'structures.skip_life_without_ra', 'cooling.0.ra'].map(p => field(p, { opt: p.includes('required') || p.includes('closeout') || p.endsWith('.ra') })).join('') + field('liner') : '<div class="empty">' + IC.info + '<span>This design has no structures block.</span></div><div class="btnrow"><button class="btn prom" id="addSt">Add a structures check</button></div>' },
  params() { return {} },
  update() {
    if (!$('stKpi')) return; this.tf(); if (!engine.cfg.structures !== !!$('addSt')) this.fillIn(); if (!hasCooling()) { $('stBanner').innerHTML = needCool(); return } if (!engine.cfg.structures) { $('stBanner').innerHTML = '<div class="empty">' + IC.info + '<span>Add a structures block to see wall margins.</span></div>'; return }
    autoTask('stress', this.params(), true); $('stBanner').innerHTML = tkBanner('stress'); const d = tkData('stress'), stale = tkStale('stress'); $('stKpi').classList.toggle('busy', stale); if (!d) return; const s = d.summary, c = d.conditions;
    const card = (lab, val, unit, ok, okTxt, badTxt, det) => '<div class="card stat"><div class="stt t-' + ok + '">' + IC[ok] + (ok === 'ok' ? okTxt : badTxt) + '</div><div class="lab">' + lab + '</div><div class="val">' + val + '<small>' + unit + '</small></div><div class="det">' + det + '</div></div>';
    const stn = (arr, pick) => { const st_ = d.stations; if (!st_ || !st_.x_mm || !arr) return ''; let bi = -1; arr.forEach((v, i) => { if (isNum(v) && (bi < 0 || (pick === 'min' ? v < arr[bi] : v > arr[bi]))) bi = i }); return bi < 0 ? '' : 'x ' + Lm(st_.x_mm[bi] * 1e-3, 0) + ' ' + ul() + ', ' + T(st_.T_wg[bi]) + ' ' + ut() }, stt = d.stations || {};
    const stT = (arr, pick) => { const st_ = d.stations; if (!st_ || !st_.T_wg || !arr) return null; let bi = -1; arr.forEach((v, i) => { if (isNum(v) && (bi < 0 || (pick === 'min' ? v < arr[bi] : v > arr[bi]))) bi = i }); return bi < 0 ? null : st_.T_wg[bi] }, tl = T1() && T1().limit_defs && T1().limit_defs.T_wg_max, endS = tl && isNum(tl.v) ? tl.v : 1255, mC = (d.flags.join(' ').match(/above (\d+) K \(/) || [])[1], endC = mC ? +mC : 1033;
    const cav = (ok, Tk, cyc) => { if (ok !== 'ok' || !isNum(Tk)) return null; if (Tk > endS) return 'Strength held flat above ' + T(endS, 0) + ' ' + ut(); if (cyc && Tk > endC) return 'Past the ' + T(endC, 0) + ' ' + ut() + ' fatigue data'; return null };
    const cc = (lab, val, unit, ok, okTxt, badTxt, det, Tk, cyc) => { const w = cav(ok, Tk, cyc); return w ? card(lab, val, unit, 'warn', okTxt, w, det) : card(lab, val, unit, ok, okTxt, badTxt, det) };
    $('stKpi').innerHTML = cc('Thermal-stress yield factor, hot face', fmt(s.min_sf_yield, 2), '', s.min_sf_yield >= (c.required_sf_yield || 1) ? 'ok' : c.required_sf_yield ? 'err' : 'warn', 'Elastic', c.required_sf_yield ? 'Below ' + c.required_sf_yield : s.max_melan_hot <= 1 ? 'Yields in the first fire' : 'Yields each fire', 'x ' + Lm(s.x_min_sf_yield, 0) + ' ' + ul() + (stt.x_mm ? ', ' + T(lerpArr(stt.x_mm, stt.T_wg, s.x_min_sf_yield * 1e3)) + ' ' + ut() : ''), stT(stt.sf_yield, 'min'), 0)
      + cc('Ribs under the pressure load', fmt(s.min_sf_rib, 1), '', s.min_sf_rib >= 1 ? 'ok' : 'err', 'Holds', 'Ribs fail', stn(stt.sf_rib, 'min'), stT(stt.sf_rib, 'min'), 0)
      + cc('Peak hot-face Melan ratio', fmt(s.max_melan_hot, 2), '', s.max_melan_hot <= 1 ? 'ok' : 'warn', 'Shakes down', 'Cycles plastically', stn(stt.melan_hot, 'max'), stT(stt.melan_hot, 'max'), 1)
      + cc('Peak shakedown ratio', fmt(s.max_shakedown_ratio, 2), '', s.max_shakedown_ratio <= 1 ? 'ok' : 'warn', 'Shakes down', 'Cycles plastically', stn(stt.shakedown_ratio, 'max'), stT(stt.shakedown_ratio, 'max'), 1)
      + cc('Lowest life estimate', isNum(s.min_life) ? fmt(s.min_life) : 'not assessed', isNum(s.min_life) ? 'fires' : '', { PASS: 'ok', FAIL: 'err' }[d.fatigue.status] || 'warn', 'Meets it', d.fatigue.status === 'FAIL' ? 'Short of it' : 'NOT CHECKED', isNum(s.min_life) ? (d.fatigue.why || d.fatigue.limit) + ', ' + stn(stt.life_cycles, 'min') : 'No reduction-of-area data', stT(stt.life_cycles, 'min'), 1);
    $('stFlags').innerHTML = '<ul class="flags">' + d.flags.map(f => '<li>' + esc(f) + '</li>').join('') + '<li>Data conditions: tensile ' + esc(c.tensile) + ', modulus ' + esc(c.modulus) + ', expansion ' + esc(c.expansion) + '</li></ul>'; this.redraw(); this.cursor()
  },
  redraw() {
    const d = tkData('stress'); if (!d || !d.stations || !d.stations.x_mm || !$('stChart')) return; const st = d.stations, x = st.x_mm.map(v => KIND.Lmm.to(v * 1e-3)), t = T1(), g = t.geometry, xr = [KIND.Lmm.to(g.contour_x_mm[0] * 1e-3), KIND.Lmm.to(g.contour_x_mm[g.contour_x_mm.length - 1] * 1e-3)], strip = { x: g.contour_x_mm.map(v => KIND.Lmm.to(v * 1e-3)), r: g.contour_r_mm.map(v => KIND.Lmm.to(v * 1e-3)), throat: 0 };
    const sf = st.sf_yield, hi = Math.min(Math.max(...sf) * 1.1, 6), lim = 1;
    chartCore('stChart', { aspect: .36, xlo: xr[0], xhi: xr[1], lo: 0, hi: Math.max(hi, 1.5), strip, series: [{ x, y: sf, cls: 's1', w: 'thick' }, { x, y: st.sf_yield_tube, cls: 's3', dash: 'd1' }], limits: [{ y: 1, cls: 'lim-warn', label: 'Factor 1: below it the hot face yields', tcls: 't-warn' }], bands: [{ y0: 0, y1: 1, cls: 'band-warn' }], station: 1, onclick: v => setStation(v / KIND.Lmm.to(1e-3)), xfmt: v => fmt(v, 0), yfmt: v => fmt(v, 1), xlab: 'x, ' + ul(), ylab: 'Yield safety factor',
      tip: xx => '<b>x = ' + fmt(xx, 1) + ' ' + ul() + '</b>' + tipRow('s1', 'Yield safety factor', fmt(lerpArr(x, sf, xx), 2)) + tipRow('s3 d1', 'Tube model', fmt(lerpArr(x, st.sf_yield_tube, xx), 2)) });
    const m = Math.max(...st.melan_hot, ...st.shakedown_ratio, 1.2) * 1.1;
    chartCore('stChart2', { aspect: .5, xlo: xr[0], xhi: xr[1], lo: 0, hi: m, series: [{ x, y: st.melan_hot, cls: 's1', w: 'thick' }, { x, y: st.shakedown_ratio, cls: 's3', dash: 'd1' }], limits: [{ y: 1, cls: 'lim-warn', label: 'Ratio 1', tcls: 't-warn' }], bands: [{ y0: 1, y1: m, cls: 'band-warn' }], xfmt: v => fmt(v, 0), yfmt: v => fmt(v, 1), xlab: 'x, ' + ul(), ylab: 'Ratio', station: 1, onclick: v => setStation(v / KIND.Lmm.to(1e-3)),
      tip: xx => '<b>x = ' + fmt(xx, 1) + ' ' + ul() + '</b>' + tipRow('s1', 'Hot-face Melan ratio', fmt(lerpArr(x, st.melan_hot, xx), 2)) + tipRow('s3 d1', 'Shakedown ratio', fmt(lerpArr(x, st.shakedown_ratio, xx), 2)) })
  },
  tf() { const o = $('tfOut'); if (!o) return; const gone = noTask('three_fires'); if (gone) { const c = o.closest('.card'); c.innerHTML = '<div class="ch"><h2>Three-fire check</h2></div><div class="alert info block">' + IC.info + '<span><b>Not checked.</b> ' + esc(gone) + '</span></div><div id="tfOut" hidden></div>'; return } const t = TK.three_fires; if (!t) { o.innerHTML = ''; return } if (t.busy) { o.innerHTML = tkBanner('three_fires'); return } if (t.err) { o.innerHTML = tkBanner('three_fires'); return } const d = t.data; if (!d) return; const V = { yes: 'ok', no: 'err', 'cannot say': 'warn' }; const vd = v => '<span class="vd t-' + (V[v] || 'info') + '">' + IC[V[v] || 'info'] + esc(v == null ? '-' : v) + '</span>'; o.innerHTML = '<div class="' + (t.dkey !== tkKey(t.params) ? 'res busy' : '') + '">' + tblHTML([['Station'], ['Bracket'], ['Hot face steady, ' + ut(), 1], ['Peak, ' + ut(), 1], ['Limit load'], ['Creep'], ['Fatigue'], ['Ratchet, ductility'], ['Melting, as built'], ['Overall, as built'], ['Overall, homogenised']], d.rows.map(r => [esc(r.station) + ' <span class="cap">x ' + Lm(r.x_mm * 1e-3, 1) + ' ' + ul() + '</span>', esc(r.bracket), T(r.T_hot_face_steady_K), T(r.T_peak_K), vd(r.a_verdict), vd(r.b_verdict), vd(r.c_verdict), vd(r.d_verdict), vd(r.e_verdict_asbuilt), vd(r.overall_asbuilt), vd(r.overall_homog)]), 'dense') + '<p class="cap">' + d.limits.map(esc).join('. ') + ' File: ' + esc(d.file) + '</p></div>' },
  cursor() { const d = tkData('stress'); if (!d || !d.stations || !d.stations.x_mm || !$('stRd')) return; const st = d.stations, x = S.station, h = S.hover && (S.hover.src === 'stChart' || S.hover.src === 'stChart2'), xx = h ? S.hover.x / KIND.Lmm.to(1e-3) : x, xs = st.x_mm; $('stRd').innerHTML = kvi('Station', 'x ' + Lm(xx * 1e-3, 1), ul()) + kvi('Hot wall', T(lerpArr(xs, st.T_wg, xx)), ut()) + kvi('Thermal-stress yield factor', fmt(lerpArr(xs, st.sf_yield, xx), 2), '') + kvi('Hot-face Melan ratio', fmt(lerpArr(xs, st.melan_hot, xx), 2), '') + kvi('Coolant over gas pressure', kd('P', lerpArr(xs, st.dp_bar, xx) * 1e5, 1), upr()) }, station() { this.cursor() }
};
document.addEventListener('click', e => { if (e.target.closest('#tfRun')) { runT('three_fires', { case: $('tfCase').value }, () => PAGES.struct.tf()); PAGES.struct.tf() } if (e.target.closest('#addSt')) { engine.edit('structures', { closeout_thickness: 0.001, tensile_condition: 'wrought_Haynes_plate', modulus_condition: 'wrought_SM_T4', expansion_condition: 'wrought_Haynes' }); PAGES.struct.fillIn() } });

/* ============ Design > Stability ============ */
PAGES.stab = {
  n: 'Stability', kw: 'chug acoustic modes gain dead time wenzel szuch injector dp frequency',
  html: () => '<div class="stack"><div id="sbBanner"></div><div id="sbKpi" class="kpi c4 res"></div><div class="card"><div class="ch"><h2>Chug gain against injector pressure drop</h2><span class="cap">Same drop on both propellants. The dot is this design</span></div><div class="chart" id="sbChart"></div><p class="cap">The sum of the two gains below 1 is stable for every dead time. Above 1, stability depends on dead times that are not held for LOx and IPA, so this is only a screen.</p></div><div class="lgrid"><div class="card"><div class="ch"><h2>Inputs</h2></div><div id="sbIn"></div></div><div class="card"><div class="ch"><h2>Acoustic modes of the chamber</h2></div><div id="sbAc" class="res"></div></div></div></div>',
  after() { $('sbIn').innerHTML = engine.cfg.feed ? field('feed.dp_inj_over_pc_ox', { dp: 4 }) + field('feed.dp_inj_over_pc_fuel', { dp: 4 }) + field('operating.of', { dp: 4 }) + field('chamber.l_star') : '<div class="empty">' + IC.info + '<span>This design has no feed block, which sets the injector pressure drops.</span></div>' },
  params() { return {} },
  update() {
    if (!$('sbKpi')) return; if (!engine.cfg.feed) { $('sbBanner').innerHTML = '<div class="empty">' + IC.info + '<span>Stability needs the injector pressure drops from a feed block.</span></div>'; return } autoTask('stability', this.params(), false); $('sbBanner').innerHTML = tkBanner('stability'); const d = tkData('stability'); markPrev($('sbKpi'), 'stability'); if (!d) return;
    const card = (lab, val, ok, okt, badt, det) => '<div class="card stat"><div class="stt t-' + ok + '">' + IC[ok] + (ok === 'ok' ? okt : badt) + '</div><div class="lab">' + lab + '</div><div class="val">' + val + '</div><div class="det">' + det + '</div></div>';
    $('sbKpi').innerHTML = card('Gain sum |A_o| + |B_f|', fmt(d.gain_sum, 2), d.gain_sum < 1 ? 'ok' : 'warn', 'Unconditionally stable', 'Above 1: depends on dead times', 'Limit 1. Oxidiser ' + fmt(d.A_o, 2) + ', fuel ' + fmt(d.B_f, 2))
      + card('Injector drop / chamber pressure', fmt(d.dp_ox_over_pc, 3) + ' and ' + fmt(d.dp_fuel_over_pc, 3), d.dp_ox_over_pc >= .5 && d.dp_fuel_over_pc >= .5 ? 'ok' : 'info', 'At least 0.5 on both', 'LOx and fuel', 'Equal drops of 0.5 or more are stable in this model')
      + card('Gas residence time', fmt(d.theta_g_ms, 2) + '<small>ms</small>', 'info', '', 'No limit set', 'From L* and c*')
      + card('Combustion lag check', d.lag ? (!d.lag.stable ? 'Unstable' : d.lag.applies ? 'Stable' : 'Unvalidated') : d.unconditionally_stable ? 'Not needed' : 'No data', d.lag ? (!d.lag.stable ? 'err' : d.lag.applies ? 'ok' : 'warn') : d.unconditionally_stable ? 'ok' : 'warn', 'Passes', d.lag ? (d.lag.stable ? 'Another propellant or injector' : 'Fails') : 'No data: not checked', d.lag ? 'Total lag ' + fmt(d.lag.tau_ms, 2) + ' ms against ' + (d.lag.tau_crit_ms == null ? 'no limit' : fmt(d.lag.tau_crit_ms, 2) + ' ms') + '. ' + esc(d.lag.source) : d.unconditionally_stable ? 'Gains are below 1' : 'Pressure is outside the held LOx/ethanol lag data (21 to 41 bar), so no lag check');
    const ac = d.acoustics, nm = { '1L': 'First longitudinal', '2L': 'Second longitudinal', '1T': 'First transverse', '2T': 'Second transverse', '3T': 'Third transverse', '1R': 'First radial' };
    $('sbAc').innerHTML = roList([['Speed of sound, with the c* efficiency', fmt(ac.c) + ' m/s'], ['Chamber diameter, length to throat', kv('Lmm', ac.D_mm * 1e-3, 1) + ', ' + kv('Lmm', ac.L_mm * 1e-3, 1)]]) + tblHTML([['Mode'], ['Frequency, Hz', 1]], Object.entries(ac.modes).map(([k, v]) => [nm[k] || k, fmt(v)]), 'dense') + '<p class="cap">' + esc(ac.note) + '. Compare with the frequencies of tank, feed line and structure modes before a test.</p>'; this.redraw()
  },
  redraw() { const d = tkData('stability'); if (!d || !$('sbChart')) return; const x = d.gain_map.map(r => r.dp_over_pc), y = d.gain_map.map(r => r.gain_sum); chartCore('sbChart', { aspect: .32, xlo: x[0], xhi: x[x.length - 1], lo: 0, hi: Math.min(Math.max(...y), 12), series: [{ x, y, cls: 's1', w: 'thick' }], marks: [{ x: (d.dp_ox_over_pc + d.dp_fuel_over_pc) / 2, y: Math.min(d.gain_sum, 12), cls: 'cB', sel: 1, label: 'This design ' + fmt(d.gain_sum, 2), tcls: 'cB' }], limits: [{ y: 1, cls: 'lim-warn', label: 'Gain sum 1: unconditionally stable below', tcls: 't-ok' }], bands: [{ y0: 0, y1: 1, cls: 'band-ok' }], xlab: 'Injector pressure drop / chamber pressure (equal on both sides)', ylab: 'Gain sum', xfmt: v => fmt(v, 2), yfmt: v => fmt(v, 1), tip: xx => '<b>dP / Pc ' + fmt(xx, 2) + '</b>' + tipRow('s1', 'Gain sum', fmt(lerpArr(x, y, xx), 2)) }) }
};

document.addEventListener('change', e => { if (e.target.id === 'gsVar') { GS.path = e.target.value; PAGES.sizing.gsBounds() } if (e.target.id === 'gsMet') GS.metric = e.target.value; });
document.addEventListener('input', e => { if (e.target.id === 'gsVal') GS.value = e.target.value });
document.addEventListener('click', e => {
  if (e.target.closest('#gsRun')) { const v = VARCAND.find(x => x[0] === GS.path), lo = num($('gsLo').value), hi = num($('gsHi').value), val = num($('gsVal').value), er = $('gsErr'); if (!isNum(lo) || !isNum(hi) || !(hi > lo) || !isNum(val)) { er.hidden = false; er.textContent = 'Give a lower and a higher bound (higher above lower) and the target value.'; return } er.hidden = true;
    runT('problem', { quantities: { [GS.path]: { state: 'solve', min: lo * v[3], max: hi * v[3] }, [GS.metric]: { state: 'target', value: val } } }, () => PAGES.sizing.goal()) }
  if (e.target.closest('#gsApply')) { const d = tkData('problem'); if (!d) return; const ch = Object.assign({}, d.design || {}, d.config_patch || {}); if (Object.keys(ch).length) { engine.edit(ch); log('ok', 'Applied the solved values to the design (undo restores them)') } }
});

document.addEventListener('click', e => { if (e.target.closest('#sizeDel')) { const tb = thrustBasis(), c = engine.cfg.chamber.thrust; if (tb && c) { engine.setCore('thrust', c * c / tb.v); log('ok', 'Sized for delivered thrust: ideal thrust set to ' + kv('F', c * c / tb.v, 0)) } } });

document.addEventListener('change', e => { const el = e.target, k = el.dataset && el.dataset.qmode; if (k && el.value) SEG['qs-' + k](el.value) });
/* right-click on a quantity row: copy, clear mode, return to the file value, set as limit, hand calculation */
function ctxClose() { const m = document.getElementById('ctx'); if (m) m.remove() }
document.addEventListener('contextmenu', e => {
  const row = e.target.closest('#qTable tr'), sel = row && row.querySelector('[data-qmode]'); if (!sel) return; e.preventDefault(); ctxClose();
  const k = sel.dataset.qmode, q = CORE[k], base = engine.base, bp = q.path && base ? getPath(base, q.path) : null, fileOk = isNum(bp) && k !== 'd_t' && k !== 'thrust';
  const items = [['Copy value', () => { const v = qVal(k); const t = v == null ? '' : sig(q.kind ? KIND[q.kind].to(v) : v, 6); navigator.clipboard && navigator.clipboard.writeText(t).then(() => log('ok', 'Copied ' + q.label + ': ' + t), () => log('err', 'Could not copy')) }, true],
    ['Clear this mode', () => { engine.setQ(k, null); PAGES.sizing.update() }, !!qEff(k).spec],
    ['Return to the value in the file', () => { engine.setQ(k, null); engine.edit(q.path, bp); PAGES.sizing.update() }, fileOk],
    ['Set as a limit', () => SEG['qs-' + k]('limit'), true],
    ['Show the hand calculation', () => openDrawer('hand'), true]];
  const m = document.createElement('div'); m.id = 'ctx'; m.className = 'ctx'; m.setAttribute('role', 'menu');
  items.forEach(([l, f, on]) => { const b = document.createElement('button'); b.type = 'button'; b.setAttribute('role', 'menuitem'); b.textContent = l; b.disabled = !on; b.onclick = () => { ctxClose(); f() }; m.appendChild(b) });
  document.body.appendChild(m); m.style.left = Math.min(e.clientX, innerWidth - m.offsetWidth - 6) + 'px'; m.style.top = Math.min(e.clientY, innerHeight - m.offsetHeight - 6) + 'px'; m.querySelector('button:not(:disabled)').focus();
});
document.addEventListener('click', e => { if (!e.target.closest('#ctx')) ctxClose() });
document.addEventListener('keydown', e => { if (e.key === 'Escape') ctxClose() });
