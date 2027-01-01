// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* ============ state, pages registry, navigation ============ */
const PAGES = {};
const NAV = [
  { g: 'Project', pages: ['designs', 'compare'] },
  { g: 'Design', pages: ['sizing', 'perf', 'chamber', 'nozzle', 'cooling', 'injector', 'feed', 'struct', 'stab'] },
  { g: 'Test day', pages: ['fire', 'envelope', 'plan', 'after', 'cold'] },
  { g: 'Simulate', pages: ['startup', 'throttle', 'flight'] },
  { g: 'Optimise', pages: ['optimise', 'sweep'] },
  { g: 'Results', pages: ['charts', 'heat', 'wall3d', 'cfd', 'report'] },
  { g: 'Trust', pages: ['hand', 'warnings', 'stationdata', 'verify'] },
  { g: 'Reference', pages: ['wiki'] }];
const S = {
  page: 'sizing', sideTab: 'nav', navOpen: (() => { try { return JSON.parse(ls.get('navOpen', '{}')) || {} } catch (e) { return {} } })(), side: true, drawer: null, filter: 'all', station: 0, hover: null, selNode: 'cooling', propNode: 'cooling', navQ: '', heat: [], heatLoaded: false,
  expand: { engine: true, results: false }
};
const live = id => PAGES[id] && !PAGES[id].coming;
const groupOf = id => (NAV.find(g => g.pages.includes(id)) || { g: 'Coming' }).g;
const COMING = () => Object.keys(PAGES).filter(id => PAGES[id].coming);

function setPage(id) {
  if (!PAGES[id]) return; if (id !== 'wiki' && typeof WK !== 'undefined' && !WK.back) WK.from = null; S.page = id; S.hover = null; setHash('page', id); popClose(); if (engine.cfg) renderBanner();
  const P = PAGES[id]; for (const k in CHARTS) delete CHARTS[k]; for (const k in ZOOM) delete ZOOM[k];
  $('pgbody').innerHTML = P.coming ? '<div class="empty">' + IC.info + '<span>' + esc(P.coming) + '</span></div>' : P.html();
  $('scroll').scrollTop = 0; renderPhead(); renderKpi(); renderChrome(); renderSide(); syncSegs();
  requestAnimationFrame(() => { if (S.page !== id) return; if (!P.coming) { P.after && P.after(); P.update && P.update(); P.redraw && P.redraw() } paintLegends(); syncSegs(); refreshFields() })
}
function renderPhead() {
  const P = PAGES[S.page], g = groupOf(S.page); let h = '<span class="crumb">' + g + ' › <h1 class="pgh" id="pgh" tabindex="-1">' + P.n + '</h1></span>';
  if (P.case && !P.coming) h += '<span class="grow"></span>' + heatSelectHTML();
  if (P.wiki && !P.coming) h += (P.case ? '' : '<span class="grow"></span>') + '<a class="lk wkl" href="#page=wiki" data-wiki="' + P.wiki + '" title="Open the wiki page for this model or method">Wiki: how this works</a>';
  $('phead').innerHTML = h
}
/* ---- heat-load cases come from the server ---- */
async function loadHeat() { try { S.heat = (await api('GET', '/api/heatloads')).heat_loads } catch (e) { S.heat = [] } S.heatLoaded = true }
function heatIndex() { const g = engine.cfg && engine.cfg.gas_side || {}; const i = S.heat.findIndex(h => (h.ratio_table || null) === (g.ratio_table || null) && Math.abs((h.scale || 1) - (g.scale == null ? 1 : g.scale)) < 1e-9); return i }
function heatSelectHTML() {
  const i = heatIndex(), opts = S.heat.map((h, j) => '<option value="' + j + '"' + (j === i ? ' selected' : '') + '>' + esc(h.label) + (h.withdrawn ? ' [withdrawn]' : '') + '</option>').join('');
  return '<label class="cap" for="heatSel">Heat load</label><select class="cmenu wide" id="heatSel" data-heat="1" aria-label="Heat-load case" title="' + esc(i >= 0 ? S.heat[i].label : 'Custom heat load') + '">' + (i < 0 ? '<option value="-1" selected>Custom</option>' : '') + opts + '</select>'
}
function setHeat(j) { const h = S.heat[j]; if (!h) return; engine.edit({ 'gas_side.scale': h.scale, 'gas_side.ratio_table': h.ratio_table || null }); log('info', 'Heat load: ' + h.label) }
document.addEventListener('change', e => { if (e.target.dataset && e.target.dataset.heat) { setHeat(+e.target.value); refresh() } });

/* ============ messages (warnings) ============ */
const RULES = [
  [/^GAS SIDE x([\d.]+) on Bartz/i, () => ['warn', 'Gas-side heat is assumed lower than the standard (Bartz) prediction, as on past engines. Not validated for this engine.']],
  [/^GAS SIDE from ratio table '(.*?)'/i, m => ['warn', 'Gas-side heat comes from the table "' + m[1] + '", carried to this engine by x / throat radius. Not validated off the engine it was measured on.']],
  [/^STRUCTURES: hot-face Melan ratio ([\d.]+)/i, m => ['warn', 'Hot-face Melan ratio ' + m[1] + ' is above 1: cyclic yielding at the hot face. Life needs a low-cycle-fatigue method.']],
  [/^IPA coking/i, () => ['warn', 'No source is held for the IPA coking limit: unvalidated.']],
  [/^T_wc above IPA EOS/i, () => ['warn', 'Coolant-side wall is above the IPA property range (600 K): values are extrapolated.']],
  [/^IPA bulk above 403 K: viscosity/i, () => ['warn', 'Coolant viscosity is unvalidated above 403 K.']],
  [/^IPA bulk above 323 K: conductivity/i, () => ['warn', 'Coolant conductivity is extrapolated above 323 K (validated 293 to 323 K).']],
  [/^IPA above its critical/i, () => ['info', 'Coolant stays above its critical pressure: no boiling.']],
  [/^Cf_amb/i, () => ['info', 'Thrust coefficient is 1-D equilibrium: no divergence, boundary-layer or separation loss.']],
  [/^T0 = Tc/i, () => ['info', 'Combustion efficiency below 0.95 extrapolates the source data (stated at 0.975).']],
  [/^nozzle: Schmucker/i, () => ['info', 'The nozzle separation estimate is an early bound (error 23 to 26 % on bell nozzles).']],
  [/^divergence lambda ([\d.]+)/i, m => ['info', 'Divergence factor ' + m[1] + ' is read from a chart; ' + (!engine.cfg.losses ? 'boundary-layer and kinetics losses are not included in this design.' : 'boundary-layer and kinetics losses are calculated separately.')]]];
function messages() {
  const out = [], t1 = engine.s.t1, t2 = engine.s.t2, push = (sev, text, src, title, chip, ns) => { if (sev !== 'skip') out.push({ sev, text, src, title, chip, ns }) };
  for (const k in BADIN) push('err', 'Not calculated, the value typed is not valid. ' + BADIN[k] + '. The results shown are for the last valid input.', 'input', 'input error', 'Not calculated: ' + BADIN[k]);
  const lims = [...(t1 ? t1.limits : []), ...(t2 ? t2.limits : [])].map(shownCheck);
  const chipOf = (name, v, lo, hi, unit) => { const k = unit === 'K' ? 'T' : unit === 'Pa' ? 'P' : unit === 'm' ? (name === 'l_star' ? 'Lm' : 'Lmm') : '', f = x => k ? kd(k, x, k === 'Lmm' ? 2 : undefined) : fmt(x, 2), u = k ? ' ' + ku(k) : ''; const W = { T_wg_max: 'Wall too hot', T_wg_melt: 'Wall above melting', rib_min: 'Rib too thin', liner_min: 'Liner too thin', channel_min: 'Channel too small', roof_min: 'Channel roof too flat to print, overhang', l_star: 'Chamber too short' }; if (name === 'fuel_p_margin') return 'Fuel pressure short by ' + kd('P', -v, 1) + ' ' + ku('P'); return (W[name] || name.replace(/_/g, ' ')) + ': ' + f(v) + ' of ' + f(hi != null ? hi : lo) + u };
  for (const l of lims) if (l.ok === null) push('warn', l.not_checked + '.', l.name, l.label.toLowerCase(), 'Fuel pressure not checked'); else if (!l.ok) { const k = l.unit === 'K' ? 'T' : l.unit === 'Pa' ? 'P' : l.unit === 'm' ? 'Lmm' : ''; push('err', l.label + ': ' + (k ? kv(k, l.value) : fmt(l.value, 2) + ' ' + l.unit) + ' is ' + (l.max != null && l.value > l.max ? 'above the limit of ' + (k ? kv(k, l.max) : l.max) : 'below the limit of ' + (k ? kv(k, l.min) : l.min)) + '. Source: ' + l.source + '.', l.name, l.label.toLowerCase(), chipOf(l.name, l.value, l.min, l.max, l.unit)) }
  if (t1) for (const c of t1.circuits) for (const k of c.printability.checks.map(shownCheck)) if (!k.ok) { const pv = v => k.unit === 'deg' ? fmt(v, 0) + ' deg' : kv('Lmm', v, 2); push('err', k.label + ' is ' + pv(k.value) + ', limit ' + pv(k.max != null ? k.max : k.min) + ' (circuit ' + (c.index + 1) + '). Source: ' + k.source + '.', k.name, k.label.toLowerCase(), chipOf(k.name, k.value, k.min, k.max, k.unit)) }
  if (t1) { const f = t1.feed || {}; for (const [side, nm] of [['fuel', 'Fuel'], ['ox', 'Oxidiser']]) if (f[side] && f[side].available_for_jacket < 0) push('err', nm + ' delivery pressure is short by ' + kv('P', -f[side].available_for_jacket) + ' before the jacket.', 'feed', nm.toLowerCase() + ' pressure', nm + ' pressure short by ' + kd('P', -f[side].available_for_jacket, 1) + ' ' + ku('P')) }
  const hand = engine.s.hand; if (hand) for (const r of hand.rows) if (r.status === 'does not line up') push('warn', 'Hand check "' + r.quantity + '" does not line up: ' + (r.note || ''), 'hand');
  for (const f of [...(t1 ? t1.flags : []), ...(t2 ? t2.flags : []), ...(engine.s.losses ? engine.s.losses.flags || [] : [])]) {
    let hit = false; for (const [re, fn] of RULES) { const m = f.match(re); if (m) { const [sev, text] = fn(m); push(sev, text, f); hit = true; break } }
    if (!hit) push(/UNVALIDATED|extrapolat|STRUCTURES|FEED|WALL SUPERHEAT|NOT_|not converged/i.test(f) ? 'warn' : 'info', f, f)
  }
  const st = tkData('stress'), stFresh = st && !tkStale('stress');
  if (hasCooling() && !engine.cfg.structures) push('info', 'Structures are not checked: this design has no structures block. Add one on the Structures page.', 'structures', 'structures', 'Structures not checked', true);
  if (stFresh && st.summary) {
    const q = st.summary;
    const req = st.conditions.required_sf_yield;
    if (isNum(q.min_sf_yield) && q.min_sf_yield < (req || 1)) { if (req) push('err', 'Yield safety factor ' + fmt(q.min_sf_yield, 2) + ' is below the required ' + req + ' (at x = ' + Lm(q.x_min_sf_yield, 1) + ' ' + ul() + ').', 'structures', 'yield safety factor', 'Yield factor ' + fmt(q.min_sf_yield, 2) + ' of ' + req + ' required');
      else if (q.max_melan_hot <= 1) push('warn', 'The hot face yields in the first fire (thermal-stress yield factor ' + fmt(q.min_sf_yield, 2) + ') and then stays elastic from fire to fire.', 'structures', 'thermal yielding', 'Hot face yields in the first fire, then stays elastic');
      else push('warn', 'The hot face yields on every fire (thermal-stress yield factor ' + fmt(q.min_sf_yield, 2) + '), as the hot face of a regeneratively cooled chamber does. Life decides, not this factor.', 'structures', 'thermal yielding', 'Hot face yields each fire. Life decides') }
    if (isNum(q.min_sf_rib) && q.min_sf_rib < 1) push('err', 'The ribs fail under the pressure load: factor ' + fmt(q.min_sf_rib, 2) + '.', 'structures', 'rib under pressure', 'Ribs fail under pressure: factor ' + fmt(q.min_sf_rib, 2))
    const ft = st.fatigue; if (ft && ft.status === 'FAIL') push('err', 'Estimated life ' + fmt(ft.value) + ' fires, wanted ' + ft.limit + '.', 'structures', 'fatigue life', 'Life ' + fmt(ft.value) + ' fires, ' + ft.limit);
    else if (ft && ft.status !== 'PASS' && isNum(q.min_life)) push('info', 'Fatigue life NOT CHECKED: ' + ft.why + '.', 'structures', 'fatigue life', 'Fatigue life not checked', true)
    if (isNum(q.max_melan_hot) && q.max_melan_hot > 1) push('warn', 'Hot-face Melan ratio ' + fmt(q.max_melan_hot, 2) + ' is above 1: cyclic yielding at the hot face. Life needs a low-cycle-fatigue method.', 'structures', 'cyclic yielding', 'Cyclic yielding (Melan ' + fmt(q.max_melan_hot, 2) + ')');
    if (isNum(q.max_shakedown_ratio) && q.max_shakedown_ratio > 1) push('warn', 'Shakedown ratio ' + fmt(q.max_shakedown_ratio, 2) + ' is above 1: plastic cycling.', 'structures', 'shakedown', 'No shakedown (ratio ' + fmt(q.max_shakedown_ratio, 2) + ')');
    if (!isNum(q.min_life)) push('info', 'Fatigue life is not shown: the tensile data for this material hold no reduction of area.', 'structures', 'fatigue life', 'Life not shown', true);
    for (const r of st.pressure || []) { const t = r.check + ': ' + (r.value === '-' ? '' : r.value + '. ') + 'Limit: ' + r.limit + '.'; if (r.status === 'FAIL') push('err', t, 'structures', r.check.toLowerCase(), r.check + ' check fails'); else if (r.status !== 'PASS') push('warn', r.check + ': not checked, ' + r.limit + '.', 'structures', r.check.toLowerCase(), r.check + ' not checked', true) }
    for (const f of st.flags || []) push(/Melan|NaN/.test(f) ? 'skip' : 'warn', f, f)
  }
  const w1 = engine.s.t2 && engine.s.t2.limits.find(l => l.name === 'T_wg_max'); if (w1 && w1.close) push('warn', 'Hot wall: ' + w1.note + '.', 'cooling', 'hot wall margin', 'Hot wall close to its limit');
  const cr = engine.s.t2 && engine.s.t2.summary; if (cr && cr.coolant_not_checked_stations > 0) push('warn', 'Coolant side not checked at ' + cr.coolant_not_checked_stations + ' of ' + cr.coolant_stations + ' stations: the Reynolds number falls to ' + fmt(cr.coolant_Re_min, 0) + ', below the range of the correlation.', 'cooling', 'coolant range', 'Coolant side not checked (Re ' + fmt(cr.coolant_Re_min, 0) + ')');
  const sb = tkData('stability'); if (sb && !tkStale('stability') && sb.gain_sum > 1 && !sb.unconditionally_stable) push('warn', 'Chug screen: the gain sum is ' + fmt(sb.gain_sum, 2) + ', above 1, so stability depends on dead times that are not held for LOx and IPA. This is only a screen.', 'stability', 'chug', 'Chug not shown stable (gain ' + fmt(sb.gain_sum, 1) + ')');
  const seen = new Set(), o = { err: 0, warn: 1, info: 2 }; return out.filter(m => { const k = m.sev + m.text; if (seen.has(k)) return false; seen.add(k); return true }).sort((a, b) => o[a.sev] - o[b.sev])
}
const worst = a => a.includes('err') ? 'err' : a.includes('warn') ? 'warn' : 'ok';

/* ============ sidebar ============ */
SEG.sidetab = v => { S.sideTab = v; renderSide(); syncSegs() };
for (const k of ['p', 't', 'l', 'f', 'm']) SEG['u-' + k] = v => { setUnit(k, v) };
SEG.den = v => setDensity(v);
function unitsBox() {
  return '<div class="card unitsbox"><h2>Units</h2>' + [['p', 'Pressure', [['bar', 'bar'], ['psi', 'psi'], ['atm', 'atm']]], ['t', 'Temperature', [['K', 'K'], ['C', '°C']]], ['l', 'Length', [['mm', 'mm'], ['in', 'in']]], ['f', 'Force', [['N', 'N'], ['lbf', 'lbf']]], ['m', 'Flow', [['kg/s', 'kg/s'], ['lb/s', 'lb/s']]]]
    .map(([k, l, o]) => '<div class="pr"><span>' + l + '</span>' + segHTML('u-' + k, o, U[k]) + '</div>').join('') + '</div>'
}
function saveNavOpen() { ls.set('navOpen', JSON.stringify(S.navOpen)) }
function renderSide() { if (S.sideTab === 'nav') renderNav(); else renderModel(); syncSegs() }
function renderNav() {
  const q = S.navQ.trim().toLowerCase(), cur = groupOf(S.page);
  if (cur !== 'Coming' && S.navOpen[cur] === undefined) { S.navOpen[cur] = true; saveNavOpen() }
  let h = '<label class="sfield"><svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg><input id="navQ" placeholder="Filter pages" value="' + esc(S.navQ) + '" aria-label="Filter pages"></label><div class="ng">';
  const groups = NAV.map(g => ({ g: g.g, pages: g.pages.filter(id => live(id)) })); const cm = COMING(); if (cm.length) groups.push({ g: 'Coming', pages: cm });
  for (const g of groups) {
    const pgs = g.pages.filter(id => !q || (PAGES[id].n + ' ' + g.g + ' ' + (PAGES[id].kw || '')).toLowerCase().includes(q)); if (!pgs.length) continue;
    const open = q ? true : (S.navOpen[g.g] !== undefined ? S.navOpen[g.g] : g.g === cur && g.g !== 'Coming');
    h += '<button class="nh" data-ng="' + g.g + '" aria-expanded="' + open + '"><svg class="car" viewBox="0 0 10 10" aria-hidden="true"><path d="M3 1.5L6.5 5L3 8.5"/></svg>' + g.g + (g.g === 'Coming' ? '<span class="tag">' + pgs.length + '</span>' : '') + '</button>';
    if (open) h += pgs.map(id => '<button class="np" data-pg="' + id + '"' + (S.page === id ? ' aria-current="true"' : '') + '>' + PAGES[id].n + '</button>').join('')
  }
  $('sideBody').innerHTML = h + '</div>';
  const qi = $('navQ'); qi.oninput = e => { S.navQ = e.target.value; const p = e.target.selectionStart; renderNav(); syncSegs(); const n = $('navQ'); n.focus(); n.setSelectionRange(p, p) };
  qi.onkeydown = e => { if (e.key === 'Enter') { const f = document.querySelector('.np'); if (f) setPage(f.dataset.pg) } }
}
document.addEventListener('click', e => {
  const g = e.target.closest('[data-ng]'); if (g) { const k = g.dataset.ng; S.navOpen[k] = !(S.navOpen[k] !== undefined ? S.navOpen[k] : k === groupOf(S.page)); saveNavOpen(); renderSide(); return }
  const p = e.target.closest('[data-pg]'); if (p) { setPage(p.dataset.pg); if (innerWidth <= 900 && S.side) { S.side = false; $('app').classList.add('noside') } }
});
/* ---- model tree and the key inputs of the selected part ---- */
function nodeMarks() {
  const m = messages(), err = engine.s.valid.errors.map(e => e.path), bad = pre => !engine.s.valid.ok && err.some(p => p.startsWith(pre)), busy = isBusy() ? 'stale' : null, has = (pre, sev) => m.some(x => x.sev === sev && pre.test(x.src || ''));
  const n = { chamber: bad('chamber') || bad('operating') ? 'err' : busy || 'ok', cooling: bad('cooling') || bad('gas_side') ? 'err' : busy || (m.some(x => x.sev === 'err' && /T_wg|rib|channel|liner/.test(x.src || '')) ? 'err' : 'ok'), injector: bad('injector') ? 'err' : busy || 'ok', feed: bad('feed') ? 'err' : busy || (m.some(x => x.src === 'feed' || x.src === 'fuel_p_margin') ? 'err' : 'ok'), results: worst(m.map(x => x.sev)) };
  n.engine = Object.values(n).includes('err') ? 'err' : Object.values(n).includes('warn') ? 'warn' : Object.values(n).includes('stale') ? 'stale' : 'ok'; return n
}
function renderTree() {
  const mk = nodeMarks(), m = messages(), nW = m.filter(x => x.sev !== 'info').length, c = engine.cfg, t1 = engine.s.t1;
  const rows = [{ id: 'engine', d: 0, l: c ? c.name : 'Engine', kids: 1 }, { id: 'chamber', d: 1, l: 'Chamber and nozzle', v: c ? kv('P', c.operating.pc, 0) : '' }, { id: 'cooling', d: 1, l: 'Cooling', v: hasCooling() ? c.cooling[0].n_channels + ' ch' : 'none' }, { id: 'injector', d: 1, l: 'Injector', v: c ? 'O/F ' + fmt(c.operating.of, 2) : '' }, { id: 'feed', d: 1, l: 'Feed', v: '' }, { id: 'results', d: 1, l: 'Results', v: nW + ' warnings', kids: 1 }];
  if (S.expand.results) rows.push({ id: 'r-key', d: 2, l: 'Charts' }, { id: 'r-heat', d: 2, l: 'Heatmaps' }, { id: 'r-hand', d: 2, l: 'Hand check' }, { id: 'r-warn', d: 2, l: 'Warnings', v: String(nW) });
  if (!S.expand.engine) rows.splice(1);
  return '<div class="card tree" role="tree" aria-label="Model tree">' + rows.map(r => '<button class="tn' + (S.selNode === r.id ? ' sel' : '') + '" data-tn="' + r.id + '" role="treeitem" style="--d:' + r.d + '"><span class="car" data-car="' + r.id + '">' + (r.kids ? (S.expand[r.id] ? '▾' : '▸') : '') + '</span>' + (mk[r.id] ? '<span class="t-' + mk[r.id] + '" title="' + mk[r.id] + '">' + IC[mk[r.id]] + '</span>' : '<svg class="ic"></svg>') + '<span>' + esc(r.l) + '</span><span class="val">' + esc(r.v || '') + '</span></button>').join('') + '</div>'
}
function selectNode(id) {
  S.selNode = id; if (['chamber', 'cooling', 'injector', 'feed', 'engine'].includes(id)) S.propNode = id; else if (id === 'results') S.expand.results = !S.expand.results;
  else if (id === 'r-key') setPage('charts'); else if (id === 'r-heat') setPage('heat'); else if (id === 'r-hand') openDrawer('hand'); else if (id === 'r-warn') openDrawer('warn');
  { const pg = { chamber: 'chamber', cooling: 'cooling', injector: 'injector', feed: 'feed', engine: 'sizing' }[id]; if (pg && S.page !== pg && live(pg)) setPage(pg) }
  if (S.sideTab === 'model') renderSide()
}
document.addEventListener('click', e => { const c = e.target.closest('[data-car]'); if (c) { e.stopPropagation(); const id = c.dataset.car; S.expand[id] = !S.expand[id]; renderSide(); return } const t = e.target.closest('[data-tn]'); if (t) selectNode(t.dataset.tn) }, true);
const PROPS = () => ({
  engine: { t: 'Engine', html: () => '<div class="pr"><label for="engName">Name</label><div class="fld"><input id="engName" data-name="1" value="' + esc(engine.cfg.name) + '"></div></div>' + field('operating.fuel') + field('operating.oxidizer') + field('liner') },
  chamber: { t: 'Chamber and nozzle', html: () => coreRow('pc') + coreRow('thrust') + coreRow('eps') + field('operating.eta_cstar', { assumed: 1, dp: 4 }) + coreRow('d_t', 1) + field('chamber.l_star') },
  injector: { t: 'Injector', html: () => coreRow('of') + coreRow('mdot', 1) + roRow('Fuel flow', T1() ? kv('M', T1().perf.mdot_fuel) : '-') + roRow('Oxidiser flow', T1() ? kv('M', T1().perf.mdot_ox) : '-') },
  cooling: { t: 'Cooling', html: () => hasCooling() ? field('cooling.0.helix_deg') + field('cooling.0.n_channels') + field('cooling.0.wall.throat') + '<div class="pr"><label>Heat load</label>' + heatSelectHTML().replace('class="cap"', 'class="cap hide"') + '</div>' + field('cooling.0.n_stations') + checkBlock() : '<p class="hint">No cooling circuit. Add one on the Cooling page.</p>' },
  feed: { t: 'Feed pressures', html: () => engine.cfg.feed ? field('feed.p_fuel_delivery') + field('feed.p_ox_delivery') + field('feed.dp_inj_over_pc_fuel') + field('feed.dp_inj_over_pc_ox') : '<p class="hint">No feed block. Add one on the Feed budget page.</p>' }
});
const roRow = (l, v) => '<div class="pr ro"><span>' + l + '</span><span class="v">' + v + '</span></div>';
/* a core quantity: shows the live value; edits make it fixed */
function coreRow(k, ro) {
  const q = CORE[k], st = engine.states[k], v = T1() ? engine.cur(k) : null, stt = st ? st.state : 'fixed';
  if (ro || (st && stt !== 'fixed' && stt !== 'target')) return '<div class="pr ro"><span>' + q.label + '<span class="stc on">' + (st ? stt : 'worked out') + '</span></span><span class="v' + (engine.stale1() ? ' dim' : '') + '">' + (v == null ? '-' : kd(q.kind, v) + '<small>' + (q.kind ? ku(q.kind) : '') + '</small>') + '</span></div>';
  const val = st && st.value != null ? st.value : v;
  return '<div class="pr"><label for="c-' + k + '">' + q.label + '</label><div class="fld"><input id="c-' + k + '" data-core="' + k + '" data-k="' + q.kind + '" inputmode="decimal" autocomplete="off" value="' + (val == null ? '' : sig(q.kind ? KIND[q.kind].to(val) : val, 5)) + '"><span class="u">' + (q.kind ? ku(q.kind) : '') + '</span></div></div>' + '<div class="hint bad" data-err="core:' + k + '" hidden></div>'
}
document.addEventListener('input', debounce(e => { const el = e.target; if (el.dataset && el.dataset.core) commitCore(el) }, 280));
document.addEventListener('change', e => { const el = e.target; if (el.dataset && el.dataset.core) commitCore(el); if (el.dataset && el.dataset.name) { engine.edit('name', el.value.trim() || 'engine'); } });
function commitCore(el) { const k = el.dataset.core, q = CORE[k], v = num(el.value); const h = document.querySelector('[data-err="core:' + k + '"]'); if (!isNum(v) || v <= 0) { if (h) { h.hidden = false; h.innerHTML = IC.err + ' Enter a positive number' } return } if (h) h.hidden = true; engine.setCore(k, q.kind ? KIND[q.kind].from(v) : v) }
function renderProps() { const g = PROPS()[S.propNode], mk = nodeMarks()[S.propNode] || nodeMarks().engine, words = { ok: 'No problems', warn: 'Needs attention', err: 'Over a limit or an input error', stale: 'Calculating' }; $('propHost').innerHTML = '<div class="card"><div class="ph"><h2>' + g.t + '</h2><span class="st t-' + mk + '">' + IC[mk] + words[mk] + '</span></div>' + g.html() + '</div>' }
function renderModel() { if (!engine.cfg) { $('sideBody').innerHTML = ''; return } $('sideBody').innerHTML = renderTree() + '<div id="propHost"></div>'; renderProps(); renderChk() }
/* ---- "check it's enough" (server convergence task) ---- */
const CHK = { res: null, key: null, busy: false, err: null };
function checkBlock() { return '<div class="btnrow"><button class="btn" id="chkBtn"' + (CHK.busy ? ' disabled' : '') + '>' + (CHK.busy ? spinner + 'Checking' : 'Check it’s enough') + '</button></div><div id="chkOut"></div><p class="hint">Solves the same engine again with twice the stations and shows how far peak wall temperature and coolant pressure drop move.</p>' }
async function doCheck() {
  const n = engine.cfg.cooling[0].n_stations, key = engine.key(); CHK.busy = true; CHK.err = null; renderChk(true); log('info', 'Station check: ' + n + ' and ' + 2 * n + ' stations');
  try { CHK.res = await engine.run('convergence', { n }); CHK.key = key; log(CHK.res.enough ? 'ok' : 'warn', CHK.res.message) } catch (e) { if (!e.superseded) { CHK.err = e.message; log('err', 'Station check failed: ' + e.message) } }
  CHK.busy = false; renderChk(true)
}
function renderChk(btn) {
  const b = $('chkBtn'); if (b && btn) { b.disabled = CHK.busy; b.innerHTML = CHK.busy ? spinner + 'Checking' : 'Check it’s enough' }
  const o = $('chkOut'); if (!o) return; const c = CHK.res;
  if (CHK.err) { o.innerHTML = '<div class="alert err">' + ic('err') + '<span>' + esc(CHK.err) + '</span></div>'; return }
  if (!c || CHK.key !== engine.key()) { o.innerHTML = c ? '<p class="hint">The last check no longer matches the inputs. Run it again.</p>' : ''; return }
  const ch = c.change, a = c.rows[0], bb = c.rows[1];
  o.innerHTML = '<div class="alert ' + (c.enough ? 'ok' : 'warn') + ' block"><b class="t-' + (c.enough ? 'ok' : 'warn') + '">' + IC[c.enough ? 'ok' : 'warn'] + ' ' + (c.enough ? 'Enough' : 'Not enough') + '</b><br>' + a.n_stations + ' to ' + bb.n_stations + ' stations: peak wall ' + sgn(KIND.dT.to(ch.dT_wg_max), 2) + ' ' + ut() + ' (' + T(a.T_wg_max, 1) + ' to ' + T(bb.T_wg_max, 1) + '), jacket pressure drop ' + sgn(ch.ddp_rel * 100, 2) + ' %.<br><span class="cap">Enough means under ' + c.tolerance.T_wg_max + ' K and ' + (c.tolerance.dp_rel * 100) + ' %.' + (c.enough ? '' : ' Use ' + bb.n_stations + ' or more.') + '</span></div>'
}
document.addEventListener('click', e => { if (e.target.closest('#chkBtn')) doCheck() });

/* ============ page head and KPI ============ */
function meterHTML(v, lim, melt) { const lo = 293, hi = Math.max(1600, (melt || 0) * 1.05, v * 1.04), sc = x => clamp((x - lo) / (hi - lo) * 100, 0, 100); return '<div class="meter"><i class="' + (v > lim ? 'err' : '') + '" style="--v:' + sc(v) + '%"></i><u style="--v:' + sc(lim) + '%"></u>' + (melt ? '<u class="m" style="--v:' + sc(melt) + '%"></u>' : '') + '</div>' }
const r10 = v => Math.round(v / 10) * 10;
function deliveredIsp() { const l = engine.s.losses; return l && l.delivered && isNum(l.delivered.isp_sl_delivered) && engine.s.vl === engine.s.v ? l.delivered.isp_sl_delivered : null }
/* the one thrust: delivered when the losses are evaluated, else with the divergence loss, else ideal; the basis is always named */
function thrustBasis() { const t = T1(); if (!t) return null; const p = t.perf, dl = deliveredIsp(); if (dl) return { v: dl * p.mdot * G0, basis: 'delivered', ideal: p.thrust, isp: dl }; if (p.isp_sl_div) return { v: p.isp_sl_div * p.mdot * G0, basis: engine.cfg.losses ? 'with divergence loss, delivered pending' : 'with divergence loss', ideal: p.thrust, isp: p.isp_sl_div }; return { v: p.thrust, basis: 'ideal 1-D', ideal: p.thrust, isp: p.isp_sl } }
function spreadInfo() {
  const d = tkData('heat_spread'); if (!d || tkStale('heat_spread')) return null; const ok = d.cases.filter(c => isNum(c.T_wg_max)), withS = ok.filter(c => c.silica), noS = ok.filter(c => !c.silica && /no silica/.test(c.label)), base = withS.length ? withS : ok;
  return { lo: base.length ? Math.min(...base.map(c => c.T_wg_max)) : null, hi: base.length ? Math.max(...base.map(c => c.T_wg_max)) : null, noSilica: noS.length ? noS[0] : null, n: base.length }
}
function renderKpi() {
  const k = $('kpi'), P = PAGES[S.page]; if (!P || !P.kpi || P.coming || !T1()) { k.innerHTML = ''; k.className = ''; return }
  const t1 = T1(), p = t1.perf, s2 = engine.s.t2 && engine.s.t2.summary, d1 = engine.stale1() || engine.blocked() ? ' dim' : '', d2 = (engine.stale2() || engine.blocked()) ? ' dim' : '', cell = (tit, lab, st, val, unit, det, meter, d) => '<div class="stat' + (d || '') + '" title="' + esc(tit) + '"><div class="lab"><span>' + lab + '</span>' + (st ? '<span class="t-' + st + '">' + IC[st] + '</span>' : '') + '</div><div class="val">' + val + '<small>' + unit + '</small></div>' + (meter || '') + '<div class="det">' + det + '</div></div>';
  let h = '', note = '';
  if (s2) {
    const lim = engine.s.t2.limits.find(l => l.name === 'T_wg_max'), melt = engine.s.t2.limits.find(l => l.name === 'T_wg_melt'), peak = s2.wall_judged_T_max != null ? s2.wall_judged_T_max : s2.T_wg_max, over = lim ? peak - lim.max : -1, above = melt && peak > melt.max, D = designState(), sp = spreadInfo();
    const st = above || over > 0 ? 'err' : lim ? (D.s === 'fail' ? 'warn' : D.s === 'ok' ? 'ok' : 'warn') : 'info';
    const mgn = v => kd('dT', Math.abs(v), 0) + ' ' + ut(), mtxt = melt ? (above ? '<b class="t-err">' + mgn(peak - melt.max) + ' above melting (' + LS(melt.max) + ').</b>' : 'Melts from ' + LS(melt.max) + '.') : 'No melting data held for this liner.';
    const rng = sp && sp.lo != null && sp.n > 1 ? ' Heat-load spread: ' + T(sp.lo) + ' to ' + T(sp.hi) + ' ' + ut() + '.' : '';
    const other = D.s === 'fail' && !above && !(over > 0) ? ' <b class="t-err">Another check fails: ' + esc(D.chip) + '.</b>' : '';
    h += cell('Highest wall temperature on the hot (gas) side of the liner, to the nearest kelvin, the same number as the state pill', 'Peak hot wall', st, T(peak), ut(), (D.sil ? '<b class="t-warn">' + esc(silicaChip(D.sil)) + '.</b> ' : '') + (!above && over > 0 ? '<b class="t-err">Over the strength limit. </b>' : '') + (lim ? mgn(over) + (over > 0 ? ' over' : ' under') + ' the ' + LS(lim.max) + ' strength limit. ' : 'No strength limit set. ') + mtxt + rng + other, lim || melt ? meterHTML(peak, lim ? lim.max : melt.max, lim && melt ? melt.max : null) : '', d2);
    const fm = s2.fuel_p_margin, lowP = fm >= 0 && s2.fuel_p_not_included, fs = fm == null ? null : lowP ? 'warn' : fm >= 0 ? 'ok' : 'err';
    h += cell('Fuel delivery pressure left after the injector, chamber and jacket', 'Spare fuel pressure', fs, fm == null ? '-' : P_(fm, 1), upr(), (fs === 'err' ? '<b class="t-err">Short. </b>' : lowP ? '<b class="t-warn">Not checked: losses are missing. </b>' : '') + 'Needs ' + P_(s2.fuel_p_required, 1) + ' ' + upr() + ' absolute. Jacket drop ' + P_(s2.jacket_dp, 1) + ' ' + upr() + '. Limit 0.', '', d2);
    h += cell('Coolant temperature leaving the jacket', 'Coolant outlet', null, T(s2.coolant_T_out), ut(), fmt(s2.Q_jacket / 1e3, 1) + ' kW into the fuel. No limit set.', '', d2);
    const c = engine.cfg, dep = c.deposit, hl = S.heat[heatIndex()];
    const hsT = TK.heat_spread; note = '<div class="kpinote">Assumed without proof: ' + [dep ? 'silica layer ' + fmt(dep.thickness * 1e6, 0) + ' µm' : null, 'heat load ' + (hl ? esc(hl.label) : 'custom'), 'c* efficiency ' + fmt(c.operating.eta_cstar, 3), c.gas_side && c.gas_side.radiation ? 'gas radiation (unvalidated)' : null].filter(Boolean).join('; ') + '.' + (dep && sp && sp.noSilica ? ' Without the layer: <b>' + T(sp.noSilica.T_wg_max) + ' ' + ut() + '</b>.' : dep && !sp ? (hsT && hsT.err ? ' <span class="t-warn">Could not work out the result without the layer: ' + esc(hsT.err) + '</span> <button class="btn sm gh" id="hsRetry">Try again</button>' : ' Working out the result without the layer' + (hsT && hsT.busy ? ' (' + Math.round((Date.now() - hsT.t0) / 1000) + ' s)' : '') + '.') : '') + (dep ? ' <button class="btn sm gh" id="noSilica">Remove the layer</button>' : '') + '</div>'
  } else if (hasCooling()) h += cell('The cooling march is running', 'Cooling', null, '-', '', 'Calculating', '', ' dim');
  const tb = thrustBasis();
  h += cell('Sea-level thrust, ' + tb.basis, 'Thrust, ' + (tb.basis === 'delivered' ? 'delivered' : 'sea level'), null, kd('F', tb.v), ku('F'), (Math.abs(tb.ideal - tb.v) / tb.ideal > .004 ? 'Sized for ' + kv('F', tb.ideal, 0) + ' ideal. ' : '') + 'Throat Ø' + kv('Lmm', t1.geometry.d_t, 2) + ', ' + kv('M', p.mdot, 3), '', d1);
  const dl = deliveredIsp(), pend = !!engine.cfg.losses && !dl;
  h += cell(dl ? 'Delivered sea-level specific impulse: boundary-layer and kinetics losses evaluated, with the assumed c* efficiency' : 'Sea-level specific impulse with the assumed c* efficiency', dl ? 'Delivered sea-level Isp' : 'Sea-level Isp', null, fmt(dl || p.isp_sl, 1), 's', (dl ? 'Before nozzle and wall losses: ' + fmt(p.isp_sl, 1) + ' s. ' : pend && engine.s.losses && engine.s.vl === engine.s.v ? 'No delivered value: one of the nozzle losses could not be worked out (see the warnings). This is the ideal value, so it reads high. ' : pend ? '1-D value. Delivered is being calculated. ' : '1-D value, before nozzle losses. ') + 'c* efficiency ' + fmt(p.eta_cstar, 3) + ' (assumed)' + (isNum(p.isp_sl) && p.eta_cstar > 0 && p.eta_cstar < 1 ? '. Perfect c* ' + fmt(p.isp_sl / p.eta_cstar, 1) + ' s' : ''), '', d1);
  k.className = 'kpi strip'; k.innerHTML = (s2 && engine.stale2() && !engine.blocked() && engine.s.conn === 'open' ? '<div class="stale-note" role="status" style="grid-column:1/-1">' + spinner + '<span>From the previous settings. The cooling calculation for what is entered now is running. The wall and pressure figures below are the old ones.</span></div>' : '') + h + note; if (s2 && engine.cfg.deposit && !spreadInfo() && !(TK.heat_spread && (TK.heat_spread.busy || TK.heat_spread.err))) debHeat();
  renderCalc()
}
document.addEventListener('click', e => { if (e.target.closest('#noSilica')) { engine.edit('deposit', null); log('ok', 'Silica layer removed (undo restores it)') } });
const P_ = (pa, dp) => kd('P', pa, dp);

/* ============ drawer and bottom bar ============ */
const DT = { hand: 'Quick calculations against the simulation. Ratio is simulation divided by hand.', warn: 'Everything the solver flagged for the current design.', stations: 'The solver table, circuit 1. Click a row to move the station cursor.', log: 'Messages from this session.' };
function openDrawer(d) { S.drawer = S.drawer === d ? null : d; renderDrawer() }
const unitFmt = (v, u) => { if (!isNum(v)) return '-'; if (u === '-') u = ''; const m = { Pa: 'P', K: 'T', N: 'F', 'kg/s': 'M', m: 'Lmm' }[u]; if (m) return kv(m, v); return fmt(v, dig(v)) + (u ? ' ' + u : '') };
const VERD = { 'lines up': ['ok', 'Lines up'], 'explained difference': ['warn', 'Explained difference'], 'does not line up': ['err', 'Does not line up'] };
const HANDWK = { Performance: 'hand-performance', Geometry: 'hand-geometry', Nozzle: 'hand-nozzle', Stability: 'hand-stability', 'Hot gas side': 'hand-gas', Cooling: 'hand-cooling', Structures: 'hand-structures', Feed: 'hand-feed', Injector: 'hand-injector', Transient: 'hand-transient' };
function handTable(rows) {
  if (!rows) return '<div class="empty">' + IC.info + '<span>Hand checks arrive after the cooling march finishes.</span></div>';
  return '<table class="tbl"><thead><tr><th>Quantity and method</th><th class="n">Hand calculation</th><th class="n">Simulation</th><th class="n">Ratio</th><th>Verdict</th></tr></thead><tbody>' + rows.map(r => { const v = VERD[r.status] || ['info', r.status]; return '<tr><td class="q"' + (HANDWK[r.sim] ? ' data-wk="' + HANDWK[r.sim] + '"' : '') + '><b>' + esc(r.quantity) + '</b><span>' + esc(r.formula) + '</span><span class="sub">' + esc(r.inputs || '') + '</span></td><td class="n"><b class="big">' + unitFmt(r.hand, r.unit) + '</b></td><td class="n"><b class="big">' + unitFmt(r.sim_value, r.unit) + '</b></td><td class="n"><b class="big">' + fmt(r.ratio, 3) + '</b></td><td><span class="vd t-' + v[0] + '">' + IC[v[0]] + v[1] + '</span><span class="sub">' + esc(r.expected || '') + '</span></td></tr>' }).join('') + '</tbody></table>'
}
function legRows() { const t2 = engine.s.t2; if (!t2) return null; const rows = []; for (const c of t2.circuits) for (const leg of c.legs) { const idx = leg.x_mm.map((_, i) => i).sort((a, b) => leg.x_mm[a] - leg.x_mm[b]); for (const i of idx) rows.push({ c: c.index + 1, leg: leg.leg, x: leg.x_mm[i], Twg: leg.T_wg[i], Twc: leg.T_wc[i], Tb: leg.T_b[i], q: leg.q_MW_m2[i], p: leg.p_bar[i], u: leg.velocity[i], h: leg.h_c[i] }) } return rows }
function renderDrawer() {
  const dr = $('drawer'), d = S.drawer; dr.hidden = !d; for (const b of document.querySelectorAll('.btab')) b.setAttribute('aria-selected', b.dataset.d === d);
  if (!d) { syncLayout(); return } $('dcap').textContent = DT[d]; const m = messages(), body = $('dbody'), tools = $('dtools');
  if (d === 'hand') { tools.innerHTML = ''; body.innerHTML = handTable(engine.s.hand && engine.s.hand.rows) }
  else if (d === 'warn') { tools.innerHTML = segHTML('filter', [['all', 'All'], ['warn', 'Warnings'], ['info', 'Notes']], S.filter); const list = m.filter(x => S.filter === 'all' || (S.filter === 'warn' ? x.sev !== 'info' : x.sev === 'info')); body.innerHTML = list.map(x => '<div class="msg"' + (x.src ? ' title="Solver flag: ' + esc(x.src) + '"' : '') + '><span class="t-' + x.sev + '">' + IC[x.sev] + '</span><div><b class="t-' + x.sev + '">' + SEVW[x.sev] + '</b>' + esc(x.text) + '</div></div>').join('') || '<p class="cap">Nothing to show.</p>' }
  else if (d === 'stations') { tools.innerHTML = '<button class="btn sm" data-csv="stations">Export CSV</button>'; const r = legRows(); body.innerHTML = r ? '<table class="tbl dense"><thead><tr><th class="n">x, ' + ul() + '</th><th class="n">Hot wall, ' + ut() + '</th><th class="n">Coolant-side wall, ' + ut() + '</th><th class="n">Coolant, ' + ut() + '</th><th class="n">Heat flux, MW/m²</th><th class="n">Pressure, ' + upr() + '</th><th class="n">Speed, m/s</th></tr></thead><tbody>' + r.map((q, i) => '<tr class="click" data-i="' + i + '"><td class="n">' + Lm(q.x * 1e-3, 1) + '</td><td class="n">' + T(q.Twg, 1) + '</td><td class="n">' + T(q.Twc, 1) + '</td><td class="n">' + T(q.Tb, 1) + '</td><td class="n">' + fmt(q.q, 3) + '</td><td class="n">' + kd('P', q.p * 1e5, 2) + '</td><td class="n">' + fmt(q.u, 1) + '</td></tr>').join('') + '</tbody></table>' : '<div class="empty">' + IC.info + '<span>No cooling result yet.</span></div>'; markStationRow(true) }
  else { tools.innerHTML = '<button class="btn sm" id="clrLog">Clear</button>'; body.innerHTML = '<div class="log">' + LOG.map(l => '<div><span class="t">' + l.t + '</span> <span class="t-' + ({ warn: 'warn', err: 'err', ok: 'ok' }[l.level] || 'info') + '">' + ({ info: 'INFO ', warn: 'WARN ', err: 'ERROR', ok: 'OK   ' }[l.level]) + '</span> ' + esc(l.msg) + '</div>').join('') + '</div>'; body.scrollTop = body.scrollHeight }
  syncSegs(); syncLayout()
}
SEG.filter = v => { S.filter = v; renderDrawer() };
function markStationRow(scroll) { if (S.drawer !== 'stations') return; const r = legRows(); if (!r) return; let bi = 0, bd = 1e9; r.forEach((q, i) => { const d = Math.abs(q.x - S.station); if (d < bd) { bd = d; bi = i } }); const rows = $('dbody').querySelectorAll('tbody tr'); rows.forEach((x, i) => x.classList.toggle('sel', i === bi)); const x = rows[bi], b = $('dbody'); if (x && scroll) b.scrollTop = Math.max(0, x.offsetTop - b.clientHeight / 2) }
document.addEventListener('click', e => {
  const t = e.target.closest('.btab'); if (t) { openDrawer(t.dataset.d); return } if (e.target.closest('#dclose')) { S.drawer = null; renderDrawer(); return }
  const r = e.target.closest('#dbody tr.click'); if (r) { const rows = legRows(); setStation(rows[+r.dataset.i].x) } if (e.target.id === 'clrLog') { LOG.length = 0; renderDrawer() }
  const c = e.target.closest('[data-csv=stations]'); if (c) exportStations(); const o = e.target.closest('[data-open]'); if (o) openDrawer(o.dataset.open)
});
function exportStations() { const r = legRows(); if (!r) return; saveText(csvOf(['circuit', 'leg', 'x_mm', 'T_hot_wall_K', 'T_coolant_wall_K', 'T_coolant_K', 'q_MW_per_m2', 'p_bar', 'speed_m_s', 'h_coolant_W_m2K'], r.map(q => [q.c, q.leg, q.x, q.Twg, q.Twc, q.Tb, q.q, q.p, q.u, q.h])), designName() + '_stations.csv'); log('ok', 'Exported ' + r.length + ' stations') }
function xRange() { const t = T1(); if (!t) return [-100, 50]; const x = t.geometry.contour_x_mm; return [x[0], x[x.length - 1]] }
function setStation(x) { const [a, b] = xRange(); S.station = clamp(x, a, b); for (const id in CHARTS) chartDyn(id); const P = PAGES[S.page]; P && P.station && P.station(); markStationRow(); $('sStn').textContent = 'Station x = ' + Lm(S.station * 1e-3, 1) + ' ' + ul() }
(() => { const g = $('grip'); let y0, h0; g.onpointerdown = e => { g.setPointerCapture(e.pointerId); y0 = e.clientY; h0 = $('drawer').offsetHeight }; g.onpointermove = e => { if (y0 === undefined) return; document.documentElement.style.setProperty('--dh', clamp(h0 - (e.clientY - y0), 140, innerHeight - 300) + 'px') }; g.onpointerup = () => { y0 = undefined; redrawCharts() } })();

/* ============ status, chrome, banner ============ */
const isBusy = () => engine.s.conn === 'open' && !engine.blocked() && !engine.s.serverError && (engine.stale1() || (hasCooling() && engine.stale2()));
/* a design that passes its wall limit only because of an assumed silica layer: the bare-wall result is over the limit. null when it does not apply, { pending } while the bare result is being worked out */
function silicaOnly() {
  const t2 = engine.s.t2, dep = engine.cfg && engine.cfg.deposit; if (!t2 || !dep || !t2.summary) return null;
  const lim = t2.limits.find(l => l.name === 'T_wg_max') || t2.limits.find(l => l.name === 'T_wg_melt'), sp = spreadInfo();
  return silicaVerdict(t2.summary.wall_judged_T_max != null ? t2.summary.wall_judged_T_max : t2.summary.T_wg_max, lim && lim.max, true, sp ? (sp.noSilica ? sp.noSilica.T_wg_max : null) : undefined)
}
/* pure: null when the silica layer does not decide the pass; { pending } while the bare-wall result is unknown (bare === undefined); else { w, wo } */
const silicaVerdict = (peak, limit, hasDeposit, bare) => { if (!hasDeposit || limit == null || peak > limit) return null; if (bare === undefined || bare === null) return { pending: true, w: peak }; return bare > limit ? { w: peak, wo: bare } : null };
const silicaChip = q => q.pending ? 'Within the wall limit only with the silica layer. The result without it is being worked out' : 'Passes only with the silica layer: ' + T(q.w) + ' ' + ut() + ' with, ' + T(q.wo) + ' ' + ut() + ' without';
function designState() {
  const m = messages(), E = engine.s, t2 = E.t2; if (!E.t1) return { s: 'stale', chip: 'Calculating', m };
  if (E.serverError && !inputBad()) return { s: 'fail', chip: 'Could not solve this design', m };
  const bad = m.find(x => x.sev === 'err'); if (bad) return { s: 'fail', chip: bad.chip || 'Over: ' + (bad.title || bad.src || 'a limit'), m };
  const lims = t2 ? t2.limits.filter(l => l.name === 'T_wg_max' || l.name === 'T_wg_melt') : [], part = lims.some(l => l.name === 'T_wg_max') ? 'Wall within limit' : lims.length ? 'Wall below melting' : null;
  const notes = m.filter(x => x.chip && (x.ns || x.sev === 'warn') && x.sev !== 'err').sort((a, b) => (b.ns ? 1 : 0) - (a.ns ? 1 : 0)), hasStruct = !!engine.cfg.structures, waiting = hasCooling() && hasStruct && (!tkData('stress') || tkStale('stress'));
  if (hasCooling() && !t2 && !bad) return { s: 'stale', chip: 'Calculating checks', m };
  const sil = silicaOnly(); if (sil) return { s: 'partial', chip: silicaChip(sil) + (notes.length ? '. ' + notes.slice(0, 2).map(x => x.chip).join('. ') : ''), m, notes, sil };
  if (hasCooling() && !part && !notes.length) return { s: 'neutral', chip: waiting ? 'Calculating checks' : 'No limit set', m };
  if (notes.length) return { s: 'partial', chip: (part ? part + '. ' : 'Passes what was set. ') + notes.slice(0, 2).map(x => x.chip).join('. '), m, notes };
  if (!hasCooling()) return { s: 'partial', chip: 'No cooling circuit: the wall is not checked' + (m.some(x => x.sev === 'warn') ? '. See the warnings' : ''), m };
  return { s: 'ok', chip: waiting ? 'Checking structures' : 'Within limits', m };
}
const BADIN = {};
const inputBad = () => Object.keys(BADIN).length > 0;
function setBad(key, msg) { if ((BADIN[key] || null) === (msg || null)) return; if (msg) BADIN[key] = msg; else delete BADIN[key]; const sc = $('scroll'); sc && sc.classList.toggle('badin', inputBad()); if (window.__booted) { renderChrome(); renderBanner() } }
function refining() { const E = engine.s, w = []; if (!E.t1 || E.conn !== 'open' || !engine.cfg) return ''; if (hasCooling() && E.t2 && engine.cfg.deposit && !spreadInfo() && !(TK.heat_spread && TK.heat_spread.err)) w.push('result without the silica layer'); if (engine.cfg.losses && !deliveredIsp() && !(E.losses && E.vl === E.v)) w.push('delivered Isp'); return w.join(' and ') }
const SILPAGES = ['plan', 'feed', 'injector', 'optimise', 'stab', 'fire', 'envelope', 'cold', 'struct', 'after'];
const DS_ICON = { fail: 'err', partial: 'warn', neutral: 'info', ok: 'ok', stale: 'stale' };
function renderChrome() {
  const c = engine.cfg; if (!c) return; const D = designState(), m = D.m, nW = m.filter(x => x.sev !== 'info').length, sev = DS_ICON[D.s], src = engine.s.src;
  $('dchip').innerHTML = (groupOf(S.page) === 'Test day' ? '<span class="lockw">' + IC.lock + '</span>' : '') + '<span class="dtxt"><span class="dn"><b title="' + esc(c.name) + '">' + esc(pretty(c.name)) + '</b>' + (engine.dirty() ? '<span class="dot-un" title="Changed since it was loaded or saved">unsaved</span>' : '') + (nW && D.s !== 'fail' && D.s !== 'partial' ? '<span class="cap">' + nW + ' warning' + (nW > 1 ? 's' : '') + '</span>' : '') + '</span><span class="vd t-' + sev + '" title="' + esc(D.chip) + '">' + IC[sev] + esc(D.chip) + '</span></span>';
  const b = $('wBadge'); b.textContent = nW; b.className = 'badge' + (m.some(x => x.sev === 'err') ? ' err' : nW ? ' warn' : '');
  $('sCase').textContent = 'Design: ' + c.name + (src && src.kind !== 'new' ? ' (' + src.kind + ' ' + src.name + ')' : ''); renderCalc();
  $('undoBtn').disabled = !engine.s.undo.length; $('redoBtn').disabled = !engine.s.redo.length; if (typeof renderFix === 'function') renderFix()
}
function renderCalc() {
  const E = engine.s, off = E.conn !== 'open', bl = engine.blocked() || inputBad(), er = !!E.serverError, bs = isBusy(), rf = !off && !bl && !er && !bs ? refining() : ''; let txt, ico;
  if (off) { txt = 'Server not connected'; ico = ic('err') } else if (bl) { txt = 'Not calculated: fix inputs'; ico = ic('err') } else if (er) { txt = 'Could not calculate this design'; ico = ic('err') } else if (bs) { txt = 'Calculating' + (E.frac && hasCooling() && E.stage ? ' ' + Math.round(E.frac * 100) + ' %' : ''); ico = spinner } else if (rf) { txt = 'Refining: ' + rf; ico = spinner } else { txt = 'Up to date' + (E.lat.t1 ? ' (' + fmt(E.lat.t1) + ' ms' + (E.lat.t2 ? ', cooling ' + fmt(E.lat.t2 / 1000, 1) + ' s' : '') + ')' : ''); ico = ic('ok') }
  $('calc').innerHTML = ico + '<span>' + txt + '</span>'; $('recalc').innerHTML = bs ? spinner + 'Calculating' : bl || off || er ? 'Recalculate' : 'Recalculate'; $('recalc').classList.toggle('calc-on', bs); $('sIc').innerHTML = ico; $('sState').textContent = off ? 'Server not connected' : bl ? 'Input error: nothing recalculated' + (inputBad() ? ' (' + Object.values(BADIN)[0] + ')' : '') : er ? 'Calculation failed' : rf ? 'Refining: ' + rf : bs ? (E.stage === 'preview' ? 'Coarse preview shown, refining' : 'Calculating') : 'Up to date' + (E.lat.t1 ? ' (' + fmt(E.lat.t1) + ' ms' + (E.lat.t2 ? ', cooling ' + fmt(E.lat.t2 / 1000, 1) + ' s' : '') + ')' : '');
  const sp = $('sProg'); sp.classList.toggle('on', bs && hasCooling()); sp.firstElementChild.style.setProperty('--v', (bs ? (E.frac || 0) * 100 : 0) + '%'); $('prog').style.setProperty('--v', (bs && hasCooling() ? (E.frac || 0) * 100 : 0) + '%'); $('prog').classList.toggle('on', bs && hasCooling())
}
function renderBanner() {
  const E = engine.s, el = $('banner'); let h = S.codeStale ? '<div class="alert warn block">' + ic('warn') + '<b class="t-warn">The server code changed after it started.</b> Restart the server so every page uses the same code.</div>' : '';
  if (E.conn !== 'open') h += '<div class="alert err">' + ic('err') + '<b class="t-err">Server not connected</b><span>The page keeps your edits and sends them when the connection returns.</span></div>';
  else if (inputBad()) h += '<div class="alert err block" role="alert">' + ic('err') + '<b class="t-err">Not calculated</b><span>' + Object.values(BADIN).map(esc).join('; ') + '. The numbers shown are from the last valid input and are dimmed.</span></div>';
  else if (engine.blocked()) { const e = E.valid.errors; h += '<div class="alert err block">' + ic('err') + '<b class="t-err">Not calculated</b><span>' + e.slice(0, 3).map(x => esc((x.path ? labelFor(x.path) + ': ' : '') + x.message)).join('; ') + (e.length > 3 ? ' and ' + (e.length - 3) + ' more' : '') + '. The numbers below are from the last good input and are dimmed.</span></div>' }
  else if (E.serverError) h += '<div class="alert err block">' + ic('err') + '<b class="t-err">' + (E.serverError.code === 'model' ? 'This design cannot be solved' : 'Error') + '</b><span>' + esc(E.serverError.message) + '</span></div>';
  { const P = PAGES[S.page], q = engine.cfg && SILPAGES.includes(S.page) && P && !P.kpi ? silicaOnly() : null; if (q) h += '<div class="alert warn block">' + ic('warn') + '<span><b class="t-warn">The wall figures on this page assume the silica layer.</b> ' + (q.pending ? 'The result without it is being worked out.' : 'Without the layer the peak hot wall is ' + T(q.wo) + ' ' + ut() + ', above the limit.') + ' <a class="lk" href="#" data-wiki="models/heat-survival-screens/">Why</a></span></div>' }
  if (typeof NE !== 'undefined' && NE.note && E.src && E.src.kind === 'new' && !engine.cfg.cooling) h += '<div class="alert info block">' + ic('info') + '<span>' + esc(NE.note) + '</span></div>';
  { const sc = $('scroll'); sc && sc.classList.toggle('solvefail', !!E.serverError && !inputBad()) }
  $('banner').innerHTML = h
}
const labelFor = p => { const m = meta(p); return m ? labelOf(p, m) : p };
function refresh() { renderChrome(); renderKpi(); renderBanner(); const P = PAGES[S.page]; if (P && !P.coming) { P.update && P.update() } if (S.sideTab === 'model') { const f = document.activeElement; if (f && (f.dataset.p || f.dataset.core)) { renderTree1() } else renderSide() } if (S.drawer) renderDrawer(); syncSegs() }
function renderTree1() { const t = document.querySelector('.tree'); if (t) t.outerHTML = renderTree(); renderChk() }
function syncLayout() { requestAnimationFrame(redrawCharts) }
function redrawCharts() { const P = PAGES[S.page]; P && !P.coming && P.redraw && P.redraw() }
function redrawAll() { readColors(); refresh(); refreshFields(); redrawCharts(); paintLegends() }
let rq = 0; const refreshSoon = () => { if (rq) return; rq = requestAnimationFrame(() => { rq = 0; refresh() }) };
for (const e of ['tier1', 'tier2', 'hand', 'losses', 'validation', 'progress', 'change', 'conn', 'servererror', 'saved']) engine.on(e, refreshSoon);
engine.on('load', () => { for (const k in BADIN) delete BADIN[k]; $('scroll').classList.remove('badin'); refreshSoon(); CHK.res = null; setStation(0) });
engine.on('edit', () => { refreshFields() });
engine.on('tier1', () => { const P = PAGES[S.page]; P && P.live && P.live(); if (!S.stationSet && T1()) { S.stationSet = 1; setStation(0) } });
engine.on('tier2', () => { const P = PAGES[S.page]; P && P.live2 && P.live2(); bgTasks() });
function bgTasks() { if (!engine.cfg || !hasCooling() || !engine.ready2()) return; if (engine.cfg.structures) autoTask('stress', {}, true); if (engine.cfg.feed) autoTask('stability', {}, false); const P = PAGES[S.page]; if ((P && P.kpi) || engine.cfg.deposit) debHeat() }
document.addEventListener('click', e => { if (e.target.closest('#hsRetry')) { TK.heat_spread = null; autoTask('heat_spread', {}, true); renderKpi() } });
const debHeat = debounce(() => { if (engine.ready2()) autoTask('heat_spread', {}, true) }, 1500);

/* ============ command palette ============ */
function paletteItems() {
  const it = []; for (const id of Object.keys(PAGES)) it.push({ l: PAGES[id].n, k: PAGES[id].kw || '', s: PAGES[id].coming ? 'Coming' : groupOf(id), f: () => setPage(id) });
  it.push({ l: 'Undo', s: 'Command', f: () => engine.undo() }, { l: 'Redo', s: 'Command', f: () => engine.redo() }, { l: 'Recalculate everything', s: 'Command', f: () => engine.recalc() }, { l: 'Save design', s: 'Command', f: () => setPage('designs') }, { l: 'Pressure in psi', s: 'Units', f: () => { setUnit('p', 'psi'); renderSide() } }, { l: 'Pressure in bar', s: 'Units', f: () => { setUnit('p', 'bar'); renderSide() } }, { l: 'Temperature in °C', s: 'Units', f: () => { setUnit('t', 'C'); renderSide() } }, { l: 'Temperature in K', s: 'Units', f: () => { setUnit('t', 'K'); renderSide() } });
  const PG = { operating: 'perf', chamber: 'chamber', cooling: 'cooling', feed: 'feed', structures: 'struct', injector: 'injector', transient: 'startup', deposit: 'cooling', gas_side: 'cooling', liner: 'cooling', losses: 'perf', film: 'cooling' };
  for (const [l, k, pg] of HEADLINES) it.push({ l, k, s: 'Headline number, ' + (PAGES[pg] ? PAGES[pg].n : ''), f: () => setPage(pg) });
  for (const k in CORE) it.push({ l: CORE[k].label, k: 'quantity sizing', s: 'Quantity', f: () => setPage('sizing') });
  for (const f of SCHEMA.fields) { if (f.kind === 'block' || /manifold|contour_xr|points|helix_points/.test(f.path)) continue; const top = f.path.split(/[.\[]/)[0], path = f.path.replace('[]', '.0'); if (!PG[top]) continue; it.push({ l: labelOf(path, f), k: path, s: 'Setting, ' + (PAGES[PG[top]] ? PAGES[PG[top]].n : ''), f: () => { setPage(PG[top]); setTimeout(() => { const el = document.querySelector('[data-p="' + path + '"]'); if (el) { el.scrollIntoView({ block: 'center' }); el.focus() } }, 400) } }) }
  for (const s of THEME.schemes) it.push({ l: 'Colours: ' + s[1], s: 'Colours', f: () => applyScheme(s[0]) }); return it
}
const HEADLINES = [['Peak hot wall temperature', 'peak wall hot wall highest wall temperature strength limit melting', 'charts'], ['Spare fuel pressure', 'pressure to spare margin delivery', 'feed'], ['Coolant outlet temperature', 'coolant out leaving jacket', 'cooling'], ['Thrust, delivered', 'delivered thrust sea level newtons', 'perf'], ['Sea-level Isp, delivered', 'specific impulse isp seconds delivered', 'perf'], ['Without the silica layer', 'bare wall silica layer assumed not proven', 'cooling'], ['Jacket pressure drop', 'dp pressure drop jacket', 'feed'], ['Hot-face yield and life', 'structures yield melan life safety factor', 'struct']];
let palSel = 0, palList = [];
function palOpen() { $('pal').hidden = false; $('palIn').value = ''; palFilter(); $('palIn').focus() }
function palFilter() { const q = $('palIn').value.trim().toLowerCase(); palList = paletteItems().filter(x => !q || (x.l + ' ' + (x.k || '') + ' ' + x.s).toLowerCase().includes(q)).slice(0, 40); palSel = 0; palDraw() }
function palDraw() { $('palList').innerHTML = palList.map((x, i) => '<li role="option" aria-selected="' + (i === palSel) + '" data-i="' + i + '">' + esc(x.l) + '<small>' + x.s + '</small></li>').join('') || '<li class="cap">No match</li>' }
function palGo(i) { const x = palList[i]; $('pal').hidden = true; if (x) { const pg = S.page; x.f(); requestAnimationFrame(() => { if (S.page !== pg || x.s === 'Command') { const h = $('pgh'); if (h && !/Units|Colours|Command/.test(x.s)) h.focus() } }) } }
$('palIn').oninput = palFilter;
$('palIn').onkeydown = e => { if (e.key === 'ArrowDown') { palSel = Math.min(palList.length - 1, palSel + 1); palDraw(); e.preventDefault() } else if (e.key === 'ArrowUp') { palSel = Math.max(0, palSel - 1); palDraw(); e.preventDefault() } else if (e.key === 'Enter') palGo(palSel); else if (e.key === 'Escape') $('pal').hidden = true };
$('palList').onclick = e => { const li = e.target.closest('li[data-i]'); if (li) palGo(+li.dataset.i) };
$('pal').onclick = e => { if (e.target === $('pal')) $('pal').hidden = true };
$('cmdBtn').onclick = palOpen;
document.addEventListener('keydown', e => {
  const mod = e.metaKey || e.ctrlKey, typing = /INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName);
  if (mod && e.key.toLowerCase() === 'k') { e.preventDefault(); palOpen() } else if (mod && e.key === 'Enter') { e.preventDefault(); engine.recalc() }
  else if (mod && e.key.toLowerCase() === 'z' && !typing) { e.preventDefault(); e.shiftKey ? engine.redo() : engine.undo() }
  else if (e.key === 'Escape') { if (!$('modal').hidden) { $('modal').hidden = true; modalFrom && modalFrom.focus && modalFrom.focus() } else if (S.drawer) { S.drawer = null; renderDrawer() } }
});
$('sideBtn').onclick = () => { S.side = !S.side; $('app').classList.toggle('noside', !S.side); setTimeout(redrawCharts, 320) };
$('dchip').onclick = () => openDrawer('warn');
$('undoBtn').onclick = () => engine.undo(); $('redoBtn').onclick = () => engine.redo(); $('recalc').onclick = () => { log('info', 'Recalculate requested'); engine.recalc() };
window.addEventListener('resize', debounce(() => { syncSegs(); redrawCharts() }, 120));
/* ---- modal ---- */
let modalFrom = null; function modal(html) { modalFrom = document.activeElement; $('modalBox').innerHTML = html; $('modal').hidden = false; const f = $('modalBox').querySelector('input,select,button'); f && f.focus() }
$('modal').onclick = e => { if (e.target === $('modal') || e.target.closest('[data-close]')) { $('modal').hidden = true; modalFrom && modalFrom.focus && modalFrom.focus() } };

/* ---- popovers: Units and View; shortcut list ---- */
let popFrom = null;
function popOpen(kind, btn) {
  popFrom = btn; const p = $('pop'); if (!p.hidden && p.dataset.kind === kind) { popClose(); return } p.dataset.kind = kind;
  p.innerHTML = kind === 'units' ? '<h2>Units</h2>' + [['p', 'Pressure', [['bar', 'bar'], ['psi', 'psi'], ['atm', 'atm']]], ['t', 'Temperature', [['K', 'K'], ['C', '\u00b0C']]], ['l', 'Length', [['mm', 'mm'], ['in', 'in']]], ['f', 'Force', [['N', 'N'], ['lbf', 'lbf']]], ['m', 'Flow', [['kg/s', 'kg/s'], ['lb/s', 'lb/s']]]].map(([k, l, o]) => '<div class="pr"><span>' + l + '</span>' + segHTML('u-' + k, o, U[k]) + '</div>').join('')
    : '<h2>View</h2><div class="pr"><label for="scheme">Colours</label><select class="cmenu" id="scheme" aria-label="Colour scheme">' + THEME.schemes.map(x => '<option value="' + x[0] + '"' + (x[0] === document.documentElement.dataset.scheme ? ' selected' : '') + '>' + x[1] + '</option>').join('') + '</select></div><div class="pr"><span>Density</span>' + segHTML('den', [['comfortable', 'Comfortable'], ['compact', 'Compact']], document.documentElement.dataset.density) + '</div>';
  const r = btn.getBoundingClientRect(); p.style.setProperty('--px', Math.max(8, Math.min(innerWidth - 330, r.right - 320)) + 'px'); p.style.setProperty('--py', r.bottom + 6 + 'px'); p.hidden = false; syncSegs(); const f = p.querySelector('select,button'); f && f.focus()
}
function popClose() { $('pop').hidden = true }
$('unitsBtn').onclick = e => popOpen('units', e.currentTarget); $('viewBtn').onclick = e => popOpen('view', e.currentTarget);
document.addEventListener('mousedown', e => { if (!$('pop').hidden && !e.target.closest('#pop,#unitsBtn,#viewBtn')) popClose() });
document.addEventListener('change', e => { if (e.target.id === 'scheme') { setHash('scheme', e.target.value); applyScheme(e.target.value); log('info', 'Colour scheme: ' + THEME.schemes.find(x => x[0] === e.target.value)[1]) } });
const MAC = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent), MODK = MAC ? '\u2318' : 'Ctrl+', SHORTCUTS = [[MODK + 'K', 'Search pages and commands'], [MODK + 'Enter', 'Recalculate everything'], [MODK + 'Z / ' + MODK + 'Shift+Z', 'Undo / redo an edit'], ['Left, Right', 'Move between the buttons of a switch'], ['Up, Down', 'Move between pages in the sidebar'], ['Esc', 'Close the search, a dialog, a menu or the bottom panel'], ['?', 'This list']];
function shortcuts() { modal('<h2>Keyboard shortcuts</h2>' + roList(SHORTCUTS.map(r => ['<kbd>' + r[0] + '</kbd>', r[1]])) + '<div class="btnrow"><button class="btn" data-close="1" id="scClose">Close</button></div>'); $('scClose').focus() }
document.addEventListener('keydown', e => { if (e.key === '?' && !/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); shortcuts() } if (e.key === 'Escape' && !$('pop').hidden) { popClose(); popFrom && popFrom.focus() } });

/* a table wider than its card scrolls inside the card; say so in words when it does */
function scrollCue() {
  document.querySelectorAll('.tblw').forEach(w => {
    const over = w.scrollWidth > w.clientWidth + 2; w.style.setProperty('--tw', w.clientWidth + 'px'); let c = w.nextElementSibling; const has = c && c.classList.contains('tblcue');
    if (over && !has) { c = document.createElement('p'); c.className = 'tblcue'; c.textContent = 'This table is wider than the page: scroll sideways for the columns on the right.'; w.after(c) } else if (!over && has) c.remove()
  })
}
{ let t = 0; const q = () => { clearTimeout(t); t = setTimeout(scrollCue, 120) }; window.addEventListener('resize', q); new MutationObserver(q).observe(document.getElementById('pgbody'), { childList: true, subtree: true }) }

engine.on('losses', () => { renderCalc() });
