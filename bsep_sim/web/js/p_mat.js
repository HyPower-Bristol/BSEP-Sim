// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* ============ Materials and propellants in the app: liner picker and badges, property spans, what-if table, N2O state, orifice injector ============ */
const WIRE = { mat: null, trade: null, err: null };
const isIN718 = l => /^IN718/.test(l || 'IN718');
const matOf = n => WIRE.mat && WIRE.mat.materials.find(m => m.name === n);
const PSYM = { k: sym('k'), rho: sym('ρ'), cp: sym('c', 'p'), E: sym('E'), nu: sym('ν'), thermal_strain: sym('ε', 'th'), yield: sym('σ', 'y'), uts: sym('σ', 'u'), elongation: sym('δ') };
const psy = p => PSYM[p] || esc(p);
async function loadMat() {
  if (WIRE.mat || WIRE.loading) return; WIRE.loading = true;
  try { WIRE.mat = await api('GET', '/api/materials'); for (const m of WIRE.mat.materials) CHOICE_WORDS[m.name] = m.description } catch (e) { WIRE.err = e.message }
  try { WIRE.trade = await api('GET', '/api/materials/trade') } catch (e) { WIRE.trade = { rows: [] } }
  WIRE.loading = false; const P = PAGES[S.page]; if (P && ['cooling', 'struct'].includes(S.page)) setPage(S.page)
}
function mountCard(pid, id, render, hostSel) {
  const P = PAGES[pid]; if (!P) return;
  const go = () => {
    if (S.page !== pid) return; let el = $(id);
    if (!el) { const host = (hostSel && document.querySelector(hostSel)) || document.querySelector('#pgbody .stack') || $('pgbody'); host.insertAdjacentHTML(hostSel ? 'afterbegin' : 'beforeend', '<div id="' + id + '"></div>'); el = $(id) }
    const h = render(); if (el._h !== h) { el._h = h; el.innerHTML = h }
  };
  for (const k of ['after', 'update']) { const f = P[k]; P[k] = function () { const r = f && f.apply(this, arguments); go(); return r } }
}
const chip = (cls, html, title, wk) => '<span class="bdg ' + cls + '"' + (title ? ' title="' + esc(title) + '"' : '') + (wk ? ' data-wk="' + wk + '"' : '') + '>' + html + '</span>';
const LT = k => k == null ? '-' : kd('T', k, 0) + ' ' + ku('T');

/* ---- liner card: picker and badges ---- */
function linerCard() {
  const c = engine.cfg; if (!c) return ''; const L = c.liner || 'IN718', m = matOf(L), s2 = T2() && T2().summary;
  if (!m) return '<div class="card"><div class="ch"><h2>Liner</h2></div>' + (WIRE.err ? '<div class="hint bad">' + esc(WIRE.err) + '</div>' : '<div class="cap">' + spinner + '</div>') + '</div>';
  const b = [], bor = Object.keys(m.borrowed);
  b.push(m.thermal_complete ? chip('ok', IC.ok + ' ' + sym('k') + ', ' + sym('ρ') + ', ' + sym('c', 'p'), 'Thermal data complete', 'liner-registry') : chip('bad', IC.err + ' no ' + m.thermal_missing.map(psy).join(', '), 'Thermal data missing', 'liner-registry'));
  b.push(m.legacy ? chip('ok', IC.ok + ' IN718 tables', 'Structures use the named IN718 tables', 'liner-registry') : m.structural_complete ? chip('ok', IC.ok + ' structural', 'Structural data complete', 'liner-registry') : chip('warn', IC.warn + ' no data for ' + m.structural_missing.map(psy).join(', '), 'Structures are not assessed for this condition. Nothing is taken from IN718.', 'liner-registry'));
  if (bor.length) b.push(chip('warn', IC.warn + ' borrowed ' + bor.map(psy).join(', '), bor.map(p => p + ': ' + m.borrowed[p]).join('\n'), 'liner-borrowed'));
  b.push(m.T_wg_limit != null ? chip('info', sym('T', 'wg,lim') + ' ' + LT(m.T_wg_limit), m.T_wg_limit_basis, 'liner-limit') : chip('warn', 'no source held for ' + sym('T', 'wg,lim'), m.T_wg_limit_basis, 'liner-limit'));
  if (m.T_wg_caution != null) b.push(chip('info', sym('T', 'caut') + ' ' + LT(m.T_wg_caution), 'End of the held data used as the caution', 'liner-limit'));
  if (m.T_melt != null) b.push(chip('info', sym('T', 'm') + ' ' + LT(m.T_melt) + ' ' + esc(m.T_melt_kind.split(/[ ,(]/)[0]), m.T_melt_kind, 'liner-limit'));
  if (m.oxygen_note) b.push(chip(m.aluminium ? 'warn' : 'info', 'O₂', m.oxygen_note, 'liner-oxygen'));
  if (m.k_room_only) b.push(chip('warn', sym('k') + ' at room T only', WIRE.mat.room_only_note, 'liner-registry'));
  if (s2 && s2.structures_ok === 0) b.push(chip('warn', IC.warn + ' structures not assessed', (s2.structures_missing || []).join(', '), 'liner-registry'));
  if (s2 && s2.structures_extrapolated_props > 0) b.push(chip('warn', IC.warn + ' ' + s2.structures_extrapolated_props + ' extrapolated', 'Properties used above their held span; strength and modulus fall with T, so the result is NON-CONSERVATIVE', 'liner-extrap'));
  return '<div class="card"><div class="ch"><h2 data-wk="liner-registry">Liner</h2><div class="chips"><button class="btn sm" id="matSpans">Property spans</button>' + (WIRE.trade && WIRE.trade.rows.length ? '<button class="btn sm" id="matTrade">E5 with each liner</button>' : '') + '</div></div>'
    + field('liner') + '<div class="bdgs">' + b.join('') + '</div>'
    + (m.aluminium ? '<div class="alert warn block">' + ic('warn') + '<span data-wk="liner-oxygen">Aluminium burns in oxygen. Do not wet it with LOx.</span></div>' : '')
    + (m.k_room_only || m.aluminium ? '<div class="hint">' + IC.info + ' ' + (m.aluminium ? 'Strength falls steeply with temperature; results are a screen.' : 'k is held at room temperature only.') + '</div>' : '') + '</div>'
}
function spansModal() {
  const m = matOf(engine.cfg.liner || 'IN718'); if (!m) return;
  modal('<h2>' + esc(m.name) + '</h2><div class="cap">' + esc(m.description) + '</div>' + tblHTML([['Property'], ['Unit'], ['T from, ' + ut(), 1], ['T to, ' + ut(), 1], ['n', 1], ['How'], ['Source']],
    m.props.map(p => [psy(p.prop) + (p.borrowed ? ' <span class="tag asm" title="' + esc(p.borrowed) + '">borrowed</span>' : ''), esc(p.unit), kd('T', p.T_lo, 0), kd('T', p.T_hi, 0), p.n, esc(p.how), '<span class="cap">' + esc(p.source) + '</span>']), 'dense')
    + (m.structural_missing.length ? '<div class="hint">' + IC.warn + ' No data for ' + m.structural_missing.map(psy).join(', ') + '</div>' : '') + '<div class="btnrow"><button class="btn" data-close="1">Close</button></div>')
}
function tradeModal() {
  const rows = WIRE.trade.rows, f = (r, k) => r[k] === '' || r[k] == null ? '-' : r[k];
  const N = (r, k, dp) => { const v = parseFloat(r[k]); return isFinite(v) ? fmt(v, dp) : '-' };
  modal('<h2 data-wk="liner-whatif">E5 with each liner</h2>' + tblHTML([['Liner'], [sym('T', 'wg,max') + ', K', 1], [sym('T', 'c,out') + ', K', 1], [sym('Δp', 'jacket') + ', bar', 1], ['Structures'], [sym('SF', 'y,min'), 1], [sym('T', 'wg') + ' / limit']],
    rows.map(r => ['<span title="' + esc(r.description) + '">' + esc(r.liner) + '</span>', N(r, 'T_wg_max_K', 0), N(r, 'T_coolant_out_K', 0), N(r, 'jacket_dp_bar', 1), esc(f(r, 'structures')), N(r, 'min_sf_yield', 2),
      r.T_wg_over_limit === 'NO' ? '<span class="t-ok">' + IC.ok + ' under</span>' : r.T_wg_over_limit === 'YES' ? '<span class="t-err">' + IC.err + ' over</span>' : '<span class="cap">no limit held</span>']), 'dense')
    + '<div class="hint">Temperatures in K, as computed.</div><div class="btnrow"><button class="btn" data-close="1">Close</button></div>')
}
document.addEventListener('click', e => { if (e.target.closest('#matSpans')) spansModal(); if (e.target.closest('#matTrade')) tradeModal() });

/* ---- the three IN718 condition selectors are not used for any other liner ---- */
{
  const f = PAGES.struct.fillIn;
  PAGES.struct.fillIn = function () {
    f.apply(this, arguments); if (!engine.cfg || isIN718(engine.cfg.liner)) return;
    for (const p of ['tensile', 'modulus', 'expansion']) { const row = document.querySelector('#stIn [data-fp="structures.' + p + '_condition"]'); if (row) row.outerHTML = '<div class="pr ro" data-fp="structures.' + p + '_condition"><span>' + esc(labelOf('structures.' + p + '_condition')) + '</span><span class="v cap">taken from liner</span></div>' }
    document.querySelectorAll('#stIn .hint[data-err^="structures.' + '"]').forEach(h => h.remove())
  }
}
mountCard('cooling', 'wireLiner', linerCard, '.clright');
mountCard('struct', 'wireLiner', linerCard);

/* ---- messages: flags in short words, and the notes that stay on screen ---- */
{
  const rules = [
    [/^STRUCTURES: no data for (.+?) for liner ([\w.-]+): structures not assessed/i, m => ['warn', 'Structures not assessed. No data for ' + m[1] + ' for ' + m[2] + '. The thermal result stands.']],
    [/^STRUCTURES: no data for reduction of area \/ LCF for liner ([\w.-]+)/i, m => ['info', 'Life not assessed: no reduction-of-area or LCF data for ' + m[1] + '. Yield and shakedown only.']],
    [/^STRUCTURES: ([\w.-]+) ([\w.-]+) used to (\d+) K, held data (\d+)-(\d+) K: end value held.*NON-CONSERVATIVE/i, m => ['warn', m[2] + ' used to ' + m[3] + ' K, held data ' + m[4] + ' to ' + m[5] + ' K. End value held: NON-CONSERVATIVE, strength and modulus fall with temperature.']],
    [/^STRUCTURES: ([\w.-]+) ([\w.-]+) used to (\d+) K, held data (\d+)-(\d+) K: end value held/i, m => ['warn', m[2] + ' used to ' + m[3] + ' K, held data ' + m[4] + ' to ' + m[5] + ' K. End value held.']],
    [/^STRUCTURES: ([\w.-]+) ([\w.-]+) is borrowed from another condition: (.*)/i, m => ['warn', m[2] + ' borrowed for ' + m[1] + ': ' + m[3]]],
    [/^STRUCTURES: hot wall (\d+) K above the ([\w.-]+) limit (\d+) K \((.*)\)/i, m => ['warn', 'Hot wall ' + m[1] + ' K is above the ' + m[2] + ' limit of ' + m[3] + ' K. Basis: ' + m[4]]],
    [/^STRUCTURES: creep, rupture and LCF data: none held for ([\w.-]+)/i, m => ['info', 'Creep, rupture and LCF data: none held for ' + m[1] + '.']],
    [/^STRUCTURES: material properties from the registry/i, () => ['info', 'Structural properties come from the liner entry. The IN718 condition selectors are not used.']],
    [/^transient: liner ([\w.-]+) ([\w.-]+) is a flagged proxy \((.*)\)/i, m => ['warn', 'Transient: ' + m[2] + ' of ' + m[1] + ' is a proxy (' + m[3] + ').']],
    [/^N2O DECOMPOSITION HAZARD/i, () => ['warn', 'N2O can decompose exothermically (+81.6 kJ/mol). Clean to oxygen standard, keep vapour out of the feed lines, avoid adiabatic compression of the ullage.']],
    [/^N2O tank ([\d.]+) K is within/i, m => ['warn', 'N2O tank at ' + m[1] + ' K is near the critical temperature. Vapour pressure and density change steeply.']],
    [/^N2O feed: self-pressurised/i, m => ['info', 'N2O is fed self-pressurised as saturated liquid. It is not offered as a coolant.']],
    [/^FEED: N2O injector inlet needs ([\d.]+) bar abs, above the vapour pressure ([\d.]+) bar/i, m => ['err', 'Self-pressurisation cannot deliver the injector inlet pressure: ' + m[1] + ' bar needed, p_sat ' + m[2] + ' bar.']],
    [/^FEED: p_ox_delivery ([\d.]+) bar exceeds p_sat ([\d.]+) bar/i, m => ['warn', 'Oxidiser delivery ' + m[1] + ' bar exceeds p_sat ' + m[2] + ' bar. The tank is supercharged.']],
    [/^Fuel is .* water by mass/i, () => ['info', 'Water in the fuel: performance, sizing and feed only. No cooling jacket or injector sizing.']],
    [/^RP1: CEA RP-1 card/i, () => ['warn', 'RP-1: coolant properties use n-dodecane as a surrogate. Unvalidated.']],
    [/^Methane: liquid card/i, () => ['info', 'Methane card from the Setzmann-Wagner EOS, checked against the CEA liquid card.']]];
  RULES.unshift(...rules);
  const m0 = messages;
  messages = function () {
    const out = m0(), c = engine.cfg; if (!c) return out; const m = matOf(c.liner || 'IN718');
    for (const x of out) if (typeof x.src === 'string' && /^structures:/i.test(x.src) && x.text === x.src) for (const [re, fn] of rules) { const g = x.src.match(re); if (g) { const [sev, text] = fn(g); x.sev = sev; x.text = text; break } }
    if (m && !m.legacy) {
      if (m.k_room_only) out.push({ sev: 'info', text: WIRE.mat.room_only_note, src: 'liner', title: 'conductivity' });
      if (m.aluminium) { out.push({ sev: 'info', text: WIRE.mat.alsi_note, src: 'liner', title: 'AlSi10Mg' }); if (c.operating.oxidizer === 'LOX') out.push({ sev: 'warn', text: WIRE.mat.aluminium_oxygen, src: 'liner', title: 'oxygen' }) }
    }
    return out
  }
}
CHOICE_WORDS.nhne = 'NHNE (Dyer)';
loadMat();

/* ---- N2O state card (Feed page) ---- */
function n2oCard() {
  const c = engine.cfg, p = T1() && T1().propellant; if (!c || c.operating.oxidizer !== 'N2O' || !p || p.n2o_p_sat == null) return '';
  const s2 = T2() && T2().summary, mg = p.n2o_p_sat_margin;
  return '<div class="card"><div class="ch"><h2 data-wk="n2o-feed">N2O at the tank</h2></div>' + roList([[sym('T', 'tank'), kv('T', p.n2o_T_tank, 1)], [sym('p', 'sat'), kv('P', p.n2o_p_sat, 1)], [sym('ρ', 'l'), fmt(p.n2o_rho_liquid, 0) + ' kg/m³'], [sym('T', 'r'), fmt(p.n2o_T_reduced, 3)], [sym('p', 'sat') + ' − ' + sym('p', 'inj'), mg == null ? '-' : '<span class="' + (mg < 0 ? 't-err' : 't-ok') + '">' + kv('P', mg, 1) + '</span>']]) + '</div>'
}
mountCard('feed', 'wireN2o', n2oCard);

/* ---- Injector page: orifice injector for N2O, methane, RP-1 and blends ---- */
const swirlOk = c => c.operating.oxidizer === 'LOX' && ['IPA', 'ETHANOL'].includes(c.operating.fuel || 'IPA') && !c.operating.fuel_water && !c.orifice_injector;
{
  const A = PAGES.injector.after, U = PAGES.injector.update;
  PAGES.injector.after = function () {
    if (swirlOk(engine.cfg)) return A.apply(this, arguments);
    const c = engine.cfg, blend = !!c.operating.fuel_water;
    $('ijIn').innerHTML = blend ? '<div class="hint">' + IC.info + ' No injector sizing with water in the fuel.</div>' : c.orifice_injector ? ['orifice_injector.n_holes_ox', 'orifice_injector.n_holes_fuel', 'orifice_injector.cd_ox', 'orifice_injector.cd_fuel'].concat(c.operating.oxidizer === 'N2O' ? ['orifice_injector.n2o_model'] : []).map(p => field(p, { dp: 3 })).join('') + field('feed.dp_inj_over_pc_ox') + field('feed.dp_inj_over_pc_fuel')
      : '<div class="hint">No orifice injector block.</div><div class="btnrow"><button class="btn prom" id="addOri">Add an orifice injector</button></div>'
  };
  PAGES.injector.update = function () {
    if (swirlOk(engine.cfg)) return U.apply(this, arguments);
    const c = engine.cfg; if (!$('ijEl')) return; if (!!$('addOri') !== !c.orifice_injector || !!$('ijIn').querySelector('[data-p^="injector."]')) this.after();
    $('ijRes').innerHTML = ''; if (c.operating.fuel_water) { $('ijBanner').innerHTML = ''; $('ijEl').innerHTML = $('ijFl').innerHTML = ''; return } if (!c.orifice_injector) { $('ijEl').innerHTML = $('ijFl').innerHTML = ''; return }
    autoTask('injector', {}, hasCooling()); $('ijBanner').innerHTML = tkBanner('injector'); const d = tkData('injector'), stale = tkStale('injector'); ['ijEl', 'ijFl'].forEach(i => $(i).classList.toggle('busy', stale)); if (!d || d.kind !== 'orifice') return;
    const fl = d.fluids; $('ijFl').innerHTML = roList([[sym('p', 'c'), kv('P', fl.pc, 1)], [sym('Δp', 'ox'), kv('P', fl.dp_ox, 2)], [sym('Δp', 'f'), kv('P', fl.dp_fuel, 2)], [sym('T', 'ox') + ', ' + sym('ρ', 'ox'), T(fl.T_ox, 1) + ' ' + ut() + ', ' + fmt(fl.rho_ox) + ' kg/m³'], [sym('T', 'f') + ', ' + sym('ρ', 'f'), T(fl.T_fuel, 1) + ' ' + ut() + ', ' + fmt(fl.rho_fuel) + ' kg/m³']]);
    $('ijCap').textContent = d.n_elements + ' holes per side';
    let h = '<h3 class="sub" data-wk="orifice">Orifices</h3>' + tblHTML([['Circuit'], ['Holes', 1], [sym('d', 'hole') + ', ' + ul(), 1], [sym('A', 'tot') + ', mm²', 1], [sym('C', 'd'), 1], [sym('G') + ', kg/(m² s)', 1], [sym('Δp') + ', ' + upr(), 1], [sym('ṁ') + ', ' + ku('M'), 1]],
      d.elements.map(e => [esc(e.circuit), e.n_holes, Lm(e.d_hole_mm * 1e-3, 3), fmt(e.A_total_mm2, 2), fmt(e.Cd, 2), fmt(e.G_kg_m2s, 0), kd('P', e.dp_design_bar * 1e5, 2), kd('M', e.mdot, 4)]), 'dense');
    if (d.n2o_models) { const o = d.n2o_models, st = d.n2o_state || {}; h += '<h3 class="sub" data-wk="n2o-eq">N2O flow models</h3>' + tblHTML([['Model'], [sym('G') + ', kg/(m² s)', 1], [sym('ṁ') + ', ' + ku('M'), 1], ['vs chosen', 1]], ['spi', 'hem', 'nhne'].map(k => [k.toUpperCase(), fmt(o[k].G, 0), kd('M', o[k].mdot_at_chosen_area, 4), (o[k].mdot_ratio_to_chosen >= 1 ? '+' : '−') + fmt(Math.abs(o[k].mdot_ratio_to_chosen - 1) * 100, 1) + ' %']), 'dense')
      + roList([[sym('p', 'sat'), kv('P', st.p_sat, 1)], [sym('p', '2') + ' / ' + sym('p', 'sat'), fmt(st.p2_over_psat, 2)], [sym('ρ', '1'), fmt(st.rho1, 0) + ' kg/m³'], ['Saturated inlet', st.inlet_saturated ? 'yes' : 'no']]) }
    $('ijEl').innerHTML = h + '<ul class="flags">' + d.flags.map(f => '<li>' + esc(f) + '</li>').join('') + '</ul>'
  };
  document.addEventListener('click', e => { if (e.target.closest('#addOri')) { const n2o = engine.cfg.operating.oxidizer === 'N2O'; engine.edit('orifice_injector', { n_holes_ox: 24, n_holes_fuel: 24, cd_ox: n2o ? 0.66 : 0.7, cd_fuel: 0.7, n2o_model: 'nhne' }) } })
}
