// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* ============ schema-driven fields ============ */
const SCHEMA = { fields: [], map: {}, groups: [] };
const norm = p => p.replace(/\.(\d+)(?=\.|$)/g, '[]');
const meta = p => SCHEMA.map[norm(p)];
const LABELS = {
  'operating.pc': 'Chamber pressure', 'operating.of': 'Mixture ratio (O/F)', 'operating.eta_cstar': 'c* efficiency (assumed)', 'operating.p_amb': 'Ambient pressure',
  'operating.fuel': 'Fuel', 'operating.oxidizer': 'Oxidiser', 'operating.fuel_T': 'Fuel injection temperature', 'operating.ox_T': 'Oxidiser injection temperature',
  'operating.frozen': 'Frozen nozzle flow (no reactions after the throat)', 'operating.ipa_dfh_source': 'IPA heat-of-formation source',
  'chamber.eps': 'Area ratio (exit / throat)', 'chamber.contraction': 'Contraction ratio (chamber / throat area)', 'chamber.l_star': 'Characteristic length L*',
  'chamber.divergent': 'Divergent section shape', 'chamber.theta_conv_deg': 'Convergent half-angle', 'chamber.alpha_deg': 'Cone half-angle', 'chamber.theta_n_deg': 'Bell start angle', 'chamber.theta_e_deg': 'Bell exit angle', 'chamber.l_frac': 'Bell length (fraction of a 15 degree cone)',
  'chamber.r_cu_over_rt': 'Chamber corner radius / throat radius', 'chamber.r1_over_rt': 'Throat approach radius / throat radius', 'chamber.r2_over_rt': 'Throat exit radius / throat radius',
  'cooling.0.coolant': 'Coolant', 'cooling.0.layout': 'Circuit layout', 'cooling.0.passes': 'Number of passes', 'cooling.0.direction': 'Flow direction', 'cooling.0.n_channels': 'Number of channels', 'cooling.0.helix_deg': 'Channel angle to the engine axis',
  'cooling.0.ra': 'Measured surface finish Ra', 'cooling.0.ra_kind': 'That Ra was measured as', 'cooling.0.roughness': 'Assumed roughness (sand-grain)', 'cooling.0.roof_gable_deg': 'Roof lean angle (printed teardrop)', 'cooling.0.roof_overhang_deg': 'Keep channel roofs steeper than', 'cooling.0.build': 'Print direction', 'cooling.0.corner_fillet': 'Channel corner radius',
  'cooling.0.p_in': 'Coolant inlet pressure (blank: solved)', 'cooling.0.T_in': 'Coolant inlet temperature', 'cooling.0.flow_fraction': 'Share of the fuel flow through the jacket', 'cooling.0.n_stations': 'Number of stations along the engine',
  'cooling.0.correlation': 'Coolant-side heat-transfer correlation', 'cooling.0.mdot': 'Coolant flow (blank: from the engine flow)',
  'feed.p_fuel_delivery': 'Fuel delivery pressure (absolute)', 'feed.p_ox_delivery': 'Oxidiser delivery pressure (absolute)', 'feed.dp_inj_over_pc_fuel': 'Fuel injector pressure drop / chamber pressure', 'feed.dp_inj_over_pc_ox': 'Oxidiser injector pressure drop / chamber pressure',
  'feed.dp_lines_fuel': 'Fuel line pressure losses', 'feed.dp_lines_ox': 'Oxidiser line pressure losses', 'feed.dp_orifice_fuel': 'Fuel orifice pressure drop', 'feed.dp_orifice_ox': 'Oxidiser orifice pressure drop', 'feed.mdot_fuel_max': 'Fuel flow limit of the stand', 'feed.mdot_ox_max': 'Oxidiser flow limit of the stand',
  'structures.closeout_thickness': 'Channel closeout thickness', 'structures.T_start': 'Wall temperature before the fire', 'structures.required_sf_yield': 'Required yield safety factor', 'structures.required_cycles': 'Required number of fires',
  'structures.tensile_condition': 'Tensile data condition', 'structures.modulus_condition': 'Modulus data condition', 'structures.expansion_condition': 'Expansion data condition', 'structures.skip_life_without_ra': 'Skip the life estimate when reduction of area is not held',
  'liner': 'Liner material and condition', 'gas_side.radiation': 'Include gas radiation', 'gas_side.scale': 'Heat-load multiplier on the standard (Bartz) prediction',
  'deposit.thickness': 'Silica layer thickness', 'deposit.conductivity': 'Silica layer conductivity',
  'injector.n_elements': 'Number of injector elements', 'injector.t_post': 'LOx post wall plus clearance', 'injector.cone_ox_deg': 'LOx spray cone angle', 'injector.n_inlets_ox': 'LOx tangential inlets per element', 'injector.n_inlets_fuel': 'Fuel tangential inlets per element',
  'injector.type': 'Injector element type', 'injector.rbar_in_ox': 'LOx inlet radius ratio', 'injector.rbar_in_fuel': 'Fuel inlet radius ratio', 'injector.resize_to_friction': 'Re-size to the friction model',
  'transient.profile': 'Profile', 'transient.ox_lead': 'Oxidiser lead time', 'transient.pc_ramp': 'Chamber pressure and flow ramp time', 'transient.burn': 'Burn time', 'transient.shutdown_ramp': 'Shutdown ramp time', 'transient.fuel_lag': 'Fuel lag behind oxidiser', 'transient.p_hold': 'Coolant back pressure after cut-off', 'transient.t_after': 'Time simulated after cut-off', 'transient.n_stations': 'Stations for the transient', 'transient.n_liner': 'Layers through the liner',
  'operating.fuel_water': 'Water in the fuel (mass fraction)', 'orifice_injector.n_holes_ox': 'Oxidiser holes', 'orifice_injector.n_holes_fuel': 'Fuel holes',
  'orifice_injector.cd_ox': 'Oxidiser discharge coefficient', 'orifice_injector.cd_fuel': 'Fuel discharge coefficient', 'orifice_injector.n2o_model': 'N2O flow model',
  'losses.boundary_layer': 'Boundary-layer loss', 'losses.kinetics': 'Reaction-rate (kinetics) loss'
};
const CHOICE_WORDS = { dittus_boelter: 'Dittus-Boelter', spencer_rousar: 'Spencer-Rousar', counter: 'Counter-flow (coolant enters at the exit)', co: 'Co-flow (enters at the injector)', single: 'Single pass', up_and_back: 'Up and back', multi_pass: 'Several passes', parabola: 'Bell (parabola)', tic: 'Bell (ideal contour, MOC)', toc: 'Bell (thrust-optimised, Rao)', transonic: 'Transonic flow of the throat', uniform: 'Uniform at Mach 1.01', cone: 'Cone', ramp: 'Ramp', ael: 'Measured (AEL test file)', IPA: 'IPA (isopropanol)', ETHANOL: 'Ethanol', METHANE: 'Methane (liquid)', RP1: 'RP-1 (n-dodecane surrogate, cooling unvalidated)', ox: 'Oxidiser', fuel: 'Fuel', slot: 'Slots', hole: 'Round holes', nhne: 'NHNE (Dyer)', spi: 'SPI', hem: 'HEM', LOX: 'LOx (liquid oxygen)', N2O: 'Nitrous oxide', WATER: 'Water', gas: 'Gas', liquid: 'Liquid' };
async function loadSchema() { const d = await api('GET', '/api/schema'); SCHEMA.fields = d.fields; SCHEMA.groups = d.groups; SCHEMA.map = {}; for (const f of d.fields) SCHEMA.map[f.path] = f }
const FERR = {};       // path -> message (client or server)
/* the entry range of server/schema.py, in the unit on the screen */
/* the ends read with four figures in the unit on the screen, so an end typed as it is shown is inside */
function rangeError(m, si) { const R = m.range, e_ = m.k ? 5e-4 : 1e-9, in_ = (x, y) => x - y >= -e_ * Math.abs(y); if (!R || (in_(si, R[0]) && in_(R[1], si))) return ''; const f = v => sig(m.k ? KIND[m.k].to(v) : v, 4); const e = m.k && KIND[m.k].flip ? [R[1], R[0]] : R; return 'Between ' + f(e[0]) + ' and ' + f(e[1]) + (m.unitTxt ? ' ' + m.unitTxt : ''); }
function limitError(m, si) { const L = m.limits || {}, K = KIND[m.k || 'x']; if (K && K.flip) { const t = v => (v === undefined ? undefined : K.to(v)); return limitError({ unitTxt: m.unitTxt, limits: { gt: t(L.lt), ge: t(L.le), lt: t(L.gt), le: t(L.ge) } }, K.to(si)); } if (L.gt !== undefined && !(si > L.gt)) return 'Must be above ' + sig(KIND[m.k || 'x'] ? KIND[m.k].to(L.gt) : L.gt) + (m.unitTxt ? ' ' + m.unitTxt : ''); if (L.ge !== undefined && !(si >= L.ge)) return 'Must be at least ' + sig(m.k ? KIND[m.k].to(L.ge) : L.ge) + (m.unitTxt ? ' ' + m.unitTxt : ''); if (L.lt !== undefined && !(si < L.lt)) return 'Must be below ' + sig(m.k ? KIND[m.k].to(L.lt) : L.lt) + (m.unitTxt ? ' ' + m.unitTxt : ''); if (L.le !== undefined && !(si <= L.le)) return 'Must be at most ' + sig(m.k ? KIND[m.k].to(L.le) : L.le) + (m.unitTxt ? ' ' + m.unitTxt : ''); return null }
const HELPS = { 'structures.skip_life_without_ra': 'When the material data hold no reduction of area, skip the fatigue-life estimate and report yield and shakedown only.', 'operating.frozen': 'Off: the exhaust gas stays in chemical equilibrium through the nozzle. On: composition is frozen at the chamber value.' };
const labelOf = (path, m) => LABELS[path] || LABELS[norm(path)] || (m && m.label) || path;
const cfgVal = path => { const v = getPath(engine.cfg, path); if (v !== undefined) return v; const m = meta(path); return m && m.default != null ? m.default : undefined };
const baseVal = path => engine.s.base ? getPath(engine.s.base, path) : undefined;
const isEdited = path => engine.s.base && !same(cfgVal(path) === undefined ? null : cfgVal(path), baseVal(path) !== undefined ? baseVal(path) : ((meta(path) || {}).default == null ? null : meta(path).default));
const edTag = path => isEdited(path) ? '<span class="ed">edited</span>' : '';
/* o: label, kind (override), dp, assumed, help, opt (allow blank), choices words */
const KEEPHELP = /unvalidated|assum|limit|withdrawn|must not|surviv|fail|not predicted|warning|not validated|never/i;
function field(path, o = {}) {
  const m = meta(path); if (!m) return '<div class="pr"><span class="cap">Unknown field ' + esc(path) + '</span></div>';
  const lab = o.label || labelOf(path, m), v = cfgVal(path), id = 'f-' + path.replace(/\./g, '-'), asm = o.assumed ? '<span class="tag asm" title="An input you choose, not a result of the model">assumed</span>' : '';
  const help = o.help || HELPS[path] || (m.help || '').replace(/\(NaN\)/g, '(not available)');
  let ctl;
  if (m.kind === 'choice') {
    const ch = m.choices || o.choices || []; ctl = '<div class="fld"><select id="' + id + '" data-p="' + path + '">' + (v == null && m.nullable ? '<option value="">(none)</option>' : '') + ch.map(c => '<option value="' + esc(c) + '"' + (c === v ? ' selected' : '') + '>' + esc(CHOICE_WORDS[c] || c) + '</option>').join('') + '</select></div>'
  } else if (m.kind === 'boolean') {
    return '<div class="pr" data-fp="' + path + '"><label id="l-' + id + '">' + lab + edTag(path) + (help && !KEEPHELP.test(help) && help.length >= 60 ? ' ' + infoBtn(help) : '') + '</label><button class="sw" data-p="' + path + '" data-sw="1" role="switch" aria-checked="' + !!v + '" aria-labelledby="l-' + id + '"></button></div>' + (help && (KEEPHELP.test(help) || help.length < 60) ? '<div class="hint">' + esc(help) + '</div>' : '')
  } else {
    const k = o.kind !== undefined ? o.kind : unitOfSchema(m), un = k ? ku(k) : (m.display_unit || ''), val = v == null ? '' : typeof v === 'string' ? v : sig(k ? KIND[k].to(v) : v, o.dp || 5);
    ctl = '<div class="fld"><input id="' + id + '" data-p="' + path + '" data-k="' + k + '" data-int="' + (m.kind === 'integer' ? 1 : '') + '" data-opt="' + (m.nullable || o.opt ? 1 : '') + '" inputmode="decimal" autocomplete="off" spellcheck="false" value="' + esc(val) + '"' + (o.disabled ? ' disabled' : '') + (m.nullable || o.opt ? ' placeholder="blank"' : '') + '><span class="u">' + esc(un) + '</span></div>'
  }
  return '<div class="pr" data-fp="' + path + '"><label for="' + id + '">' + lab + asm + edTag(path) + '</label>' + ctl + '</div>' + (help && o.showHelp ? '<div class="hint">' + esc(help) + '</div>' : '') + '<div class="hint bad" data-err="' + path + '"' + (FERR[path] ? '' : ' hidden') + '>' + (FERR[path] ? IC.err + ' ' + esc(FERR[path]) : '') + '</div>'
}
function commitField(el) {
  const path = el.dataset.p, m = meta(path); if (!m) return;
  if (el.tagName === 'SELECT') return engine.edit(path, el.value === '' ? null : m.words && !m.words.includes(el.value) ? +el.value : el.value);
  const k = el.dataset.k || '', txt = el.value.trim();
  if (txt === '') { if (el.dataset.opt) { setErr(path, null); return engine.edit(path, null) } setErr(path, 'Enter a number'); return }
  if (m.words && m.words.includes(txt.toLowerCase())) { setErr(path, null); return engine.edit(path, txt.toLowerCase()) }
  let v = num(txt); if (!isNum(v)) return setErr(path, 'Enter a number, for example 1.5');
  if (el.dataset.int && !Number.isInteger(v)) return setErr(path, 'Enter a whole number');
  const si = k ? KIND[k].from(v) : v, w = { limits: m.limits, range: m.range, k, unitTxt: k ? ku(k) : '' }, e = limitError(w, si) || rangeError(w, si);
  if (e) { setErr(path, e); return }
  setErr(path, null);
  if (path === 'cooling.0.helix_deg' && typeof helixEdit === 'function') return helixEdit(si);
  const core = { 'operating.pc': 'pc', 'operating.of': 'of', 'chamber.eps': 'eps' }[path];
  if (core && Object.keys(engine.states).length) return engine.setCore(core, si);
  engine.edit(path, si)
}
function setErr(path, msg) { if (msg) FERR[path] = msg; else delete FERR[path]; paintErrors(); if (typeof setBad === 'function') setBad('f.' + path, msg ? (typeof labelFor === 'function' ? labelFor(path) : path) + ': ' + msg : null) }
function paintErrors() {
  document.querySelectorAll('[data-err]').forEach(h => { const m = FERR[h.dataset.err]; h.hidden = !m; h.innerHTML = m ? IC.err + ' ' + esc(m) : '' });
  document.querySelectorAll('input[data-p]').forEach(i => i.classList.toggle('bad', !!FERR[i.dataset.p]))
}
const debCommit = debounce(commitField, 260);
document.addEventListener('input', e => { const el = e.target; if (el.dataset && el.dataset.p && el.tagName === 'INPUT') debCommit(el) });
document.addEventListener('change', e => { const el = e.target; if (el.dataset && el.dataset.p && (el.tagName === 'SELECT' || el.tagName === 'INPUT')) commitField(el) });
document.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.tagName === 'INPUT' && e.target.dataset.p) e.target.blur() });
document.addEventListener('click', e => { const s = e.target.closest('[data-sw]'); if (s && s.dataset.p) { engine.edit(s.dataset.p, s.getAttribute('aria-checked') !== 'true'); refreshFields() } });
function refreshFields(root) {
  (root || document).querySelectorAll('[data-p]').forEach(el => {
    if (el === document.activeElement) return; const p = el.dataset.p, v = cfgVal(p);
    if (el.dataset.sw) el.setAttribute('aria-checked', !!v);
    else if (el.tagName === 'SELECT') el.value = v == null ? '' : v;
    else { const k = el.dataset.k; el.value = v == null ? '' : typeof v === 'string' ? v : sig(k ? KIND[k].to(v) : v, 5); const u = el.parentElement.querySelector('.u'); if (u && k) u.textContent = ku(k) }
    const row = el.closest('.pr'); if (row) { const lab = row.querySelector('label'); if (lab) { const e = lab.querySelector('.ed'), ed = isEdited(p); if (ed && !e) lab.insertAdjacentHTML('beforeend', '<span class="ed">edited</span>'); else if (!ed && e) e.remove() } }
  })
}
/* server validation errors are tied to field paths */
engine.on('validation', () => {
  const v = engine.s.valid; for (const k in FERR) if (FERR[k] && FERR[k].server) delete FERR[k];
  if (!v.ok) for (const e of v.errors) if (e.path) FERR[e.path] = Object.assign(new String(e.message), { server: true });
  paintErrors()
});
engine.on('tier1', () => { for (const k in FERR) if (FERR[k].server) delete FERR[k]; paintErrors() });

/* ============ refuse meaningless input next to the field, before anything runs ============
   An input opts in with data-chk="kind". The limits are the engine's own where it has them: O/F 0.7 to 3.6 is the range of its combustion
   (c*) table (engine/offdesign.py), c* efficiency up to 1.05 and an area ratio above 1 are its configuration limits, everything that must be above zero
   is above zero in its schema. Where the engine states no range, only what is physically meaningless is refused, and the message says why. */
const OF_LO = 0.7, OF_HI = 3.6;
function chkMsg(kind, raw) {
  const opt = kind.endsWith('?'), k = opt ? kind.slice(0, -1) : kind, t = String(raw == null ? '' : raw).trim();
  if (t === '') return opt ? '' : k === 'emis' ? 'No emissivity is held for IN718, so none is assumed. Give one to use radiation cooling, or choose another way to cool the extension.' : 'Give a number.';
  const v = num(t); if (!isNum(v)) return '"' + t + '" is not a number.';
  if (k === 'of') return v >= OF_LO && v <= OF_HI ? '' : 'O/F ' + fmt(v, 2) + ' is outside ' + OF_LO + ' to ' + OF_HI + ', the range of the engine\'s combustion table. The engine does not solve fires outside it.';
  if (k === 'burn') return v > 0 ? '' : 'A burn time must be above zero: a fire cannot last zero or negative seconds.';
  if (k === 'pos') return v > 0 ? '' : 'Must be above zero: a zero or negative value has no physical meaning here.';
  if (k === 'gt1') return v > 1 ? '' : 'Must be above 1: an area ratio of 1 or less is no nozzle.';
  if (k === 'eta') return v > 0 && v <= 1.05 ? '' : 'c* efficiency must be above 0 and at most 1.05, the range the engine accepts.';
  if (k === 'temp') return KIND.T.from(v) > 0 ? '' : 'A temperature cannot be at or below absolute zero.';
  if (k === 'emis') return v > 0 && v <= 1 ? '' : 'Emissivity must be above 0 and at most 1.';
  if (k === 'angle') return v > 0 && v < 90 ? '' : 'An angle here must be above 0 and below 90 degrees.';
  return ''
}
let FID = 0;
function fieldCheck(el, msg) {
  const host = el.closest('.pr, .oprow, .rowf'); if (!host) return !msg;
  const id = el.dataset.fid || (el.dataset.fid = 'f' + ++FID); let h = host.querySelector('.ferr[data-for="' + id + '"]');
  if (msg) { if (!h) { h = document.createElement('div'); h.className = 'hint bad ferr'; h.dataset.for = id; h.setAttribute('role', 'alert'); host.append(h) } h.innerHTML = IC.err + ' ' + esc(msg); host.classList.add('fe'); el.classList.add('bad'); el.setAttribute('aria-invalid', 'true') }
  else { if (h) h.remove(); if (!host.querySelector('.ferr')) host.classList.remove('fe'); el.classList.remove('bad'); el.removeAttribute('aria-invalid') }
  return !msg
}
const chkEl = el => el.dataset.chk ? fieldCheck(el, chkMsg(el.dataset.chk, el.value)) : true;
function chkAll(root, quiet) { let ok = true, first = null; (root || document).querySelectorAll('[data-chk]').forEach(el => { if (quiet && el.value.trim() === '') return; if (!chkEl(el)) { ok = false; first = first || el } }); if (first && !quiet) first.focus(); return ok }
document.addEventListener('input', e => { if (e.target.dataset && e.target.dataset.chk) chkEl(e.target) });
