// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* ============ What-if sensitivity, presets, datasheet, as-built hardware, and the fire/envelope options the command line had ============ */
NAV.find(g => g.g === 'Optimise').pages.push('sens', 'presets');
NAV.find(g => g.g === 'Results').pages.push('datasheet');
NAV.find(g => g.g === 'Test day').pages.push('asbuilt');
const hasDlg = () => !!engine.dirty();
const openAsNew = (cfg, name) => {
  const go = () => { engine.load(cfg, { kind: 'new', name }); log('ok', 'Opened ' + name + ' as a new unsaved design'); setPage('sizing') };
  if (engine.dirty()) { modal('<h2>Discard unsaved changes?</h2><p>The current design has changes that are not saved.</p><div class="btnrow"><button class="btn prom" id="oanGo">Open anyway</button><button class="btn" data-close="1">Cancel</button></div>'); $('oanGo').onclick = () => { $('modal').hidden = true; go() } } else go()
};
const cbRow = (grp, id, label, on, wk) => '<label' + (wk ? ' data-wk="' + wk + '"' : '') + '><input type="checkbox" data-cb="' + grp + '" value="' + esc(id) + '"' + (on ? ' checked' : '') + '>' + label + '</label>';
document.addEventListener('change', e => { const g = e.target.dataset && e.target.dataset.cb; if (!g) return; const st = ({ sensIn: SN.inputs, sensOut: SN.outputs })[g]; if (st) { e.target.checked ? st.add(e.target.value) : st.delete(e.target.value) } });

/* ============ What-if sensitivity ============ */
const SN = { meta: null, inputs: new Set(['pc', 'of', 'eta_cstar']), outputs: null, step: 5, out: null, err: null };
const SN_SYM = { pc: sym('p', 'c'), of: 'O/F', eta_cstar: sym('η', 'c*'), thrust: sym('F'), channel_width: sym('w', 'ch'), channel_height: sym('h', 'ch'), n_channels: sym('N', 'ch'), liner_thickness: sym('t', 'liner'), roughness: 'Ra', coolant_T_in: sym('T', 'in'), gas_scale: sym('q', 'g') + ' scale', delivery_pressure: sym('p', 'f,del') };
const SN_OSYM = { isp_ideal_s: sym('I', 'sp,ideal'), isp_delivered_s: sym('I', 'sp,del'), thrust_delivered_N: sym('F', 'del'), thrust_N: sym('F'), T_wg_max_K: sym('T', 'wg,max'), T_coolant_out_K: sym('T', 'c,out'), jacket_dp_bar: sym('Δp', 'jacket'), pressure_margin_bar: sym('p', 'margin'), min_sf_yield: sym('SF', 'y,min') };
PAGES.sens = {
  n: 'What-if sensitivity', kw: 'sensitivity tornado derivative step input output what-if one at a time',
  html: () => '<div class="stack"><div class="card"><div class="ch"><h2 data-wk="sens">What-if sensitivity</h2><div class="chips"><button class="btn prom" id="snRun">Run</button></div></div><div id="snForm"></div></div><div id="snBanner"></div><div id="snOut" class="res"></div></div>',
  async after() { if (!SN.meta) { try { SN.meta = await api('GET', '/api/sensitivity/meta'); SN.outputs = new Set(SN.meta.default_outputs) } catch (e) { SN.err = e.message } } this.form(); this.update() },
  form() {
    const m = SN.meta; if (!$('snForm')) return; if (!m) { $('snForm').innerHTML = '<div class="hint bad">' + esc(SN.err || '') + '</div>'; return }
    const n = SN.inputs.size;
    $('snForm').innerHTML = '<div class="pr"><label>Inputs</label></div><div class="pick">' + m.inputs.map(i => cbRow('sensIn', i.name, (SN_SYM[i.name] || esc(i.label)) + ' <span class="cap">' + esc(i.label.replace(/ \(.*/, '')) + ', ' + esc(i.unit === '-' ? '' : i.unit) + '</span>', SN.inputs.has(i.name))).join('') + '</div>'
      + '<div class="pr"><label for="snStep">Step on each input</label><div class="fld"><input id="snStep" data-chk="pos" value="' + SN.step + '" inputmode="decimal"><span class="u">±%</span></div></div>'
      + '<div class="pr"><label>Outputs</label></div><div class="pick">' + m.outputs.map(o => cbRow('sensOut', o.name, (SN_OSYM[o.name] || '') + ' <span class="cap">' + esc(o.label) + '</span>', SN.outputs.has(o.name))).join('') + '</div>'
      + '<div class="hint">' + (2 * n + 1) + ' analyses, one input at a time. Each takes tens of seconds on a cooled design.</div>'
  },
  params() { const st = num($('snStep') ? $('snStep').value : SN.step); return { inputs: [...SN.inputs], step: isNum(st) ? st / 100 : 0.05, outputs: SN.outputs ? [...SN.outputs] : null } },
  progress() { const b = $('snBanner'); if (b) b.innerHTML = tkBanner('sensitivity') + (isNum((engine.s.tprog.sensitivity || {}).frac) ? '<div class="prog"><i style="width:' + Math.round(engine.s.tprog.sensitivity.frac * 100) + '%"></i></div>' : '') },
  update() {
    const o = $('snOut'); if (!o) return; this.progress(); const d = tkData('sensitivity'); markPrev(o, 'sensitivity'); if (!d) { o.innerHTML = ''; return }
    const outs = Object.keys(d.outputs); if (!SN.sel || !outs.includes(SN.sel)) SN.sel = outs[0];
    const rows = d.rows.filter(r => r.output === SN.sel && isNum(r.swing)).sort((a, b) => Math.abs(b.swing) - Math.abs(a.swing)), all = d.rows.filter(r => r.output === SN.sel);
    const ou = d.outputs[SN.sel] || {}, y0 = d.base[SN.sel], dev = Math.max(1e-12, ...rows.map(r => Math.max(Math.abs(r.y_lo - y0), Math.abs(r.y_hi - y0)))), dp = v => fmt(v, Math.abs(v) >= 100 ? 1 : Math.abs(v) >= 1 ? 2 : 3);
    const tor = rows.map(r => { const l = (r.y_lo - y0) / dev * 50, h = (r.y_hi - y0) / dev * 50, seg = (v, cls) => v >= 0 ? '<i class="tora ' + cls + '" style="left:50%;width:' + v + '%"></i>' : '<i class="tora ' + cls + '" style="left:' + (50 + v) + '%;width:' + -v + '%"></i>';
      return '<div class="torr"><span class="torl">' + (SN_SYM[r.input] || esc(r.input_label)) + ' <span class="cap">' + esc(r.step) + '</span></span><span class="tort" style="--c:50%">' + seg(l, 'lo') + seg(h, 'hi') + '</span><span class="torv">' + dp(r.y_lo) + ' … ' + dp(r.y_hi) + '</span></div>' }).join('');
    o.innerHTML = '<div class="card"><div class="ch"><h2 data-wk="sens-tornado">' + (SN_OSYM[SN.sel] || '') + ' ' + esc(ou.label || SN.sel) + '</h2><div class="chips"><select class="sel" id="snSel" aria-label="Output">' + outs.map(k => '<option value="' + esc(k) + '"' + (k === SN.sel ? ' selected' : '') + '>' + esc(d.outputs[k].label) + '</option>').join('') + '</select><button class="btn sm" id="snCsv">CSV</button></div></div>'
      + '<div class="rowf"><span class="cap">' + sym('y', '0') + ' = ' + dp(y0) + ' ' + esc(ou.unit === '-' ? '' : ou.unit || '') + '</span><span class="tkey"><span class="lo"><i></i>input −' + '</span><span class="hi"><i></i>input +</span></span></div><div class="tor">' + tor + '</div></div>'
      + '<div class="card"><div class="ch"><h2 data-wk="sens-table">Derivatives</h2></div>' + tblHTML([['Input'], [sym('x', '0'), 1], [sym('y', 'lo'), 1], [sym('y', '0'), 1], [sym('y', 'hi'), 1], ['∂y/∂x', 1], [sym('ε'), 1]], rows.map(r => [(SN_SYM[r.input] || esc(r.input_label)) + ' <span class="cap">' + esc(r.input_unit === '-' ? '' : r.input_unit) + '</span>', fmt(r.x0, Math.abs(r.x0) >= 100 ? 0 : 3), dp(r.y_lo), dp(r.y0), dp(r.y_hi), fmt(r.dydx, 4), isNum(r.elasticity) ? fmt(r.elasticity, 3) : '-']), 'dense')
      + (all.length > rows.length ? '<div class="hint">' + IC.warn + ' ' + (all.length - rows.length) + ' step(s) failed and are left out.</div>' : '') + (d.skipped.length ? '<div class="hint">Skipped: ' + d.skipped.map(s => esc(s[0] + ' (' + s[1] + ')')).join('; ') + '</div>' : '') + '</div>'
  },
  csv() { const d = tkData('sensitivity'); if (!d) return; saveText(csvOf(['input', 'unit', 'x0', 'x_lo', 'x_hi', 'step', 'output', 'unit', 'y0', 'y_lo', 'y_hi', 'dy_dx', 'elasticity'], d.rows.map(r => [r.input, r.input_unit, r.x0, r.x_lo, r.x_hi, r.step, r.output, r.output_unit, r.y0, r.y_lo, r.y_hi, r.dydx, r.elasticity])), designName() + '_what_if_sensitivity.csv') }
};
document.addEventListener('click', e => { if (e.target.closest('#snRun')) { if (!engine.ready2() && hasCooling()) { } if (!SN.inputs.size || !(SN.outputs && SN.outputs.size)) { $('snBanner').innerHTML = '<div class="alert err block">' + ic('err') + 'Choose at least one input and one output.</div>'; return } if (!chkAll($('snForm'))) return; runT('sensitivity', PAGES.sens.params()) } if (e.target.closest('#snCsv')) PAGES.sens.csv() });
document.addEventListener('change', e => { if (e.target.id === 'snSel') { SN.sel = e.target.value; PAGES.sens.update() } });

/* ============ Presets: resize, reuse the injector ============ */
const PR = { thrust: '', pc: '', rule: 'geometric', rs: null, fmode: 'c', pcv: '', ofv: '', pf: '', po: '', into: false, err: null };
const PR_SYM = r => /operating\.pc/.test(r) ? [sym('p', 'c'), 'P', 1e0] : /chamber\.thrust/.test(r) ? [sym('F'), 'F', 1] : /chamber\.r_t/.test(r) ? [sym('r', 't'), 'Lmm', 1] : /width/.test(r) ? [sym('w', 't'), 'Lmm', 1] : /height/.test(r) ? [sym('h', 't'), 'Lmm', 1] : /manifold/.test(r) ? ['manifold', '', 1] : [esc(r), '', 1];
PAGES.presets = {
  n: 'Resize and reuse', kw: 'preset resize thrust chamber pressure channel rule reuse injector cda fire',
  html: () => '<div class="stack"><div class="card"><div class="ch"><h2 data-wk="preset-resize">Resize</h2><div class="chips"><button class="btn prom" id="prRun">Resize</button></div></div><div id="prForm"></div></div><div id="prBanner"></div><div id="prOut" class="res"></div>'
    + '<div class="card"><div class="ch"><h2 data-wk="preset-reuse">Reuse the injector</h2><div class="chips"><button class="btn prom" id="ruRun">Predict the fire</button></div></div><div id="ruForm"></div></div><div id="ruBanner"></div><div id="ruOut" class="res"></div></div>',
  after() { this.form(); this.update() },
  form() {
    if (!$('prForm')) return; const c = engine.cfg, t = T1(), fld = (id, l, k, v, u) => '<div class="pr"><label for="pr-' + id + '">' + l + '</label><div class="fld"><input id="pr-' + id + '" data-pr="' + id + '" data-k="' + k + '" data-chk="pos?" placeholder="keep" value="' + esc(v) + '" inputmode="decimal"><span class="u">' + u + '</span></div></div>';
    $('prForm').innerHTML = '<div class="two">' + fld('thrust', sym('F') + ' new', 'F', PR.thrust, ku('F')) + fld('pc', sym('p', 'c') + ' new', 'P', PR.pc, upr()) + '</div><div class="pr"><label>Channel rule</label>' + segHTML('prrule', [['geometric', 'Geometric'], ['velocity', 'Velocity']], PR.rule) + '</div>'
    $('ruForm').innerHTML = '<div class="pr"><label>Fire setting</label>' + segHTML('rumode', [['c', 'p_c and O/F'], ['b', 'Delivery pressures']], PR.fmode) + '</div><div class="two">' + (PR.fmode === 'c' ? fld('pcv', sym('p', 'c'), 'P', PR.pcv, upr()).replace('data-pr="pcv"', 'data-pr="pcv"') + fld('ofv', 'O/F', '', PR.ofv, '') : fld('pf', sym('p', 'f,del'), 'P', PR.pf, upr()) + fld('po', sym('p', 'ox,del'), 'P', PR.po, upr())) + '</div>'
      + (PR.rs ? '<div class="pr"><label for="ruInto">Into the resized design</label><button class="sw" id="ruInto" role="switch" aria-checked="' + PR.into + '"></button></div>' : '')
    ruFill()
  },
  update() {
    const o = $('prOut'); if (!o) return; $('prBanner').innerHTML = tkBanner('resize'); const d = tkData('resize'); markPrev(o, 'resize'); PR.rs = d || null;
    if (d) { const f = (k, v) => k === 'P' ? kv('P', v, 1) : k === 'F' ? kv('F', v, 0) : k === 'Lmm' ? kv('Lmm', v, 3) : v == null ? '' : fmt(v, 4);
      o.innerHTML = '<div class="card"><div class="ch"><h2>' + sym('F') + ', ' + sym('p', 'c') + ', ' + sym('d', 't') + '</h2><div class="chips"><button class="btn prom" id="prOpen">Open as new design</button></div></div>'
        + tblHTML([['Quantity'], ['Old', 1], ['New', 1], ['Rule']], [[sym('F'), kv('F', d.thrust_old, 0), kv('F', d.thrust_new, 0), ''], [sym('p', 'c'), kv('P', d.pc_old, 1), kv('P', d.pc_new, 1), ''], [sym('d', 't'), kv('Lmm', d.d_t_old, 3), kv('Lmm', d.d_t_new, 3), '× ' + fmt(d.d_t_new / d.d_t_old, 4)], [sym('ṁ'), kv('M', d.mdot_old, 4), kv('M', d.mdot_new, 4), ''], ['Channels', '', '', '× ' + fmt(d.factor, 4) + ' (' + (PR.rule) + ')']], 'dense')
        + '<h3 class="sub" data-wk="preset-resize">Fields changed</h3>' + tblHTML([['Field'], ['Old', 1], ['New', 1], ['Rule']], d.rows.map(r => { const [s, k] = PR_SYM(r.field); return [s, r.old == null ? '' : f(k, r.old), r.new == null ? '' : f(k, r.new), esc(r.rule)] }), 'dense') + '</div>'
    } else o.innerHTML = '';
    const r = $('ruOut'); if (!r) return; $('ruBanner').innerHTML = tkBanner('reuse_injector'); const e = tkData('reuse_injector'); markPrev(r, 'reuse_injector');
    r.innerHTML = e ? (e.reuse ? '<div class="card"><div class="ch"><h2>' + sym('C', 'd') + sym('A') + '</h2></div>' + roList([['Fuel', fmt(e.reuse.cda_fuel * 1e6, 2) + ' mm²'], ['Oxidiser', fmt(e.reuse.cda_ox * 1e6, 2) + ' mm²']]) + '</div>' : '') + fireOutHTML(e) : ''
  }
};
function ruFill() { }
SEG.prrule = v => { PR.rule = v; syncSegs() };
SEG.rumode = v => { PR.fmode = v; PAGES.presets.form(); syncSegs() };
document.addEventListener('input', e => { const id = e.target.dataset && e.target.dataset.pr; if (!id) return; PR[id] = e.target.value });
document.addEventListener('click', e => {
  if (e.target.closest('#ruInto')) { PR.into = !PR.into; $('ruInto').setAttribute('aria-checked', PR.into); return }
  if (e.target.closest('#prRun')) { const k = id => { const v = num(PR[id]); return PR[id] === '' ? null : isNum(v) ? v : NaN }, th = k('thrust'), pc = k('pc'); if ((th !== null && !(th > 0)) || (pc !== null && !(pc > 0))) { $('prBanner').innerHTML = '<div class="alert err block">' + ic('err') + 'Give numbers above zero.</div>'; return } if (th === null && pc === null) { $('prBanner').innerHTML = '<div class="alert err block">' + ic('err') + 'Give a new thrust, a new chamber pressure, or both.</div>'; return } runT('resize', { thrust: th === null ? null : KIND.F.from(th), pc: pc === null ? null : KIND.P.from(pc), channel_rule: PR.rule }); return }
  if (e.target.closest('#prOpen')) { const d = tkData('resize'); if (d) openAsNew(d.config, d.config.name || designName() + '_resized'); return }
  if (e.target.closest('#ruRun')) { const g = id => { const v = num(PR[id]); return isNum(v) && v > 0 ? KIND.P.from(v) : null }, s = {};
    if (PR.fmode === 'c') { const pc = g('pcv'), of = num(PR.ofv); if (pc === null || !isNum(of) || of <= 0) { $('ruBanner').innerHTML = '<div class="alert err block">' + ic('err') + 'Give p_c and O/F as numbers above zero.</div>'; return } s.pc = pc; s.of = of } else { const f = g('pf'), o = g('po'); if (f === null || o === null) { $('ruBanner').innerHTML = '<div class="alert err block">' + ic('err') + 'Give both delivery pressures as numbers above zero.</div>'; return } s.p_fuel_delivery = f; s.p_ox_delivery = o }
    const p = { setting: s }; if (PR.into && PR.rs) p.into = PR.rs.config; runT('reuse_injector', p) }
});

/* ============ Datasheet ============ */
const DS = { rpt: null, busy: false, err: null };
PAGES.datasheet = {
  n: 'Datasheet', kw: 'datasheet one page pdf html report export status limit check source',
  html: () => '<div class="stack"><div class="card"><div class="ch"><h2 data-wk="datasheet">Datasheet</h2><div class="chips"><button class="btn prom" id="dsRun">Build</button><span id="dsLinks"></span><button class="btn" id="dsRpt">Report PDF</button><span id="dsRptL"></span></div></div></div><div id="dsBanner"></div><div id="dsOut" class="res"></div></div>',
  update() {
    const o = $('dsOut'); if (!o) return; $('dsBanner').innerHTML = tkBanner('datasheet') + (DS.err ? '<div class="alert err block">' + ic('err') + esc(DS.err) + '</div>' : DS.busy ? '<div class="alert info">' + spinner + '<span>Building the report PDF</span></div>' : ''); const d = tkData('datasheet'); markPrev(o, 'datasheet');
    $('dsRptL').innerHTML = DS.rpt ? '<a class="btn" href="/files/runs/' + esc(DS.rpt) + '" download>Download report PDF</a>' : '';
    if (!d) { $('dsLinks').innerHTML = ''; o.innerHTML = ''; return }
    $('dsLinks').innerHTML = d.files && d.files.pdf ? '<a class="btn" href="/files/runs/' + esc(d.files.pdf) + '" download>Datasheet PDF</a><a class="btn" href="/files/runs/' + esc(d.files.html) + '" download>Datasheet HTML</a>' : '';
    const sc = { input: 'dst-input', 'cross-checked': 'dst-cross', validated: 'dst-valid', UNVALIDATED: 'dst-unval' }, ck = c => { const w = c.split(' ')[0]; return w === 'OUTSIDE' ? 'dck-out' : w === 'inside' ? 'dck-in' : w === 'above' ? 'dck-above' : '' };
    let last = null, body = ''; for (const r of d.rows) { if (r.group !== last) { last = r.group; body += '<tr><td class="g" colspan="6">' + esc(r.group) + '</td></tr>' } body += '<tr><td>' + esc(r.quantity) + '</td><td class="n"><b>' + esc(r.value) + '</b></td><td class="' + (sc[r.status] || '') + '">' + esc(r.status) + '</td><td class="cap">' + esc(r.limit) + '</td><td class="' + ck(r.check) + '">' + (r.check === 'n/a' ? '' : esc(r.check)) + '</td><td class="cap">' + esc(r.source) + '</td></tr>' }
    o.innerHTML = '<div class="card"><div class="tblw"><table class="tbl dense dsg"><thead><tr><th>Quantity</th><th class="n">Value</th><th>Status</th><th>Limit</th><th>Check</th><th>Source</th></tr></thead><tbody>' + body + '</tbody></table></div><div class="hint">' + esc(d.legend) + '</div></div>'
      + '<div class="lgrid">' + ['contour', 'section', 'wall'].map(k => '<div class="card"><div class="dsfig">' + (d.figures[k] || '') + '</div></div>').join('') + '</div>'
  }
};
document.addEventListener('click', async e => {
  if (e.target.closest('#dsRun')) runT('datasheet', {});
  if (e.target.closest('#dsRpt')) { DS.busy = true; DS.err = null; PAGES.datasheet.update(); try { const r = await api('POST', '/api/export/report', Object.assign(engine.body(), { params: { pdf: true, band: false, transient: false } })); DS.rpt = r.files.pdf; if (!DS.rpt) throw new Error('The report has no PDF file.') } catch (x) { DS.err = x.message } DS.busy = false; PAGES.datasheet.update() }
});

/* ============ As-built hardware and contour import ============ */
const AB = { files: [], hw: [], sel: null, unit: 'mm', preview: null, name: '', edit: null, v: {}, msg: null, err: null, busy: false };
const ABF = [['throat_diameter', 'Throat diameter', 'mm', 1e-3, 'd_t'], ['wall_thickness', 'Liner wall', 'mm', 1e-3, 't_w'], ['channel_width', 'Channel width', 'mm', 1e-3, 'w_ch'], ['channel_height', 'Channel height', 'mm', 1e-3, 'h_ch'], ['roughness_ra', 'Surface finish', 'µm', 1e-6, 'Ra'], ['cda_fuel', 'Fuel injector', 'mm²', 1e-6, 'CdA_f'], ['cda_ox', 'Oxidiser injector', 'mm²', 1e-6, 'CdA_ox']];
async function abLoad() { try { AB.files = (await api('GET', '/api/uploads/contour')).files } catch (e) { AB.err = e.message } try { AB.hw = (await engine.run('hardware_files', {})).files.filter(f => f.startsWith('upload:')) } catch (e) { } PAGES.asbuilt.update() }
PAGES.asbuilt = {
  n: 'As-built hardware', kw: 'as-built hardware contour import dxf csv throat wall channel roughness injector cda measured save',
  html: () => '<div class="stack"><div class="card"><div class="ch"><h2 data-wk="contour-import">Contour</h2><div class="chips"><label class="btn" for="abFile">Upload CSV or DXF</label><input type="file" id="abFile" accept=".csv,.dxf" hidden></div></div><div id="abC"></div></div>'
    + '<div class="card"><div class="ch"><h2 data-wk="as-built-file">As-built record</h2><div class="chips"><button class="btn prom" id="abSave">Save hardware file</button></div></div><div id="abF"></div></div><div id="abBanner"></div><div class="card"><div class="ch"><h2>Saved hardware files</h2></div><div id="abL"></div></div></div>',
  after() { abLoad() },
  update() {
    if (!$('abC')) return; const act = document.activeElement && document.activeElement.id; if (/^ab-/.test(act || '')) return;
    $('abC').innerHTML = (AB.files.length ? '<div class="rowf"><select class="sel wide" id="abSel" aria-label="Contour file"><option value="">Choose a file</option>' + AB.files.map(f => '<option value="' + esc(f) + '"' + (f === AB.sel ? ' selected' : '') + '>' + esc(f) + '</option>').join('') + '</select>'
      + '<select class="sel" id="abUnit" aria-label="Unit">' + ['mm', 'm', 'in', 'auto'].map(u => '<option' + (u === AB.unit ? ' selected' : '') + '>' + u + '</option>').join('') + '</select><button class="btn" id="abRead">Read</button><button class="btn" id="abDel"' + (AB.sel ? '' : ' disabled') + '>Delete</button></div>' : '<div class="cap">No contour uploaded.</div>')
      + (AB.cerr ? '<div class="alert err block">' + ic('err') + esc(AB.cerr) + '</div>' : '') + (tkBusyTxt('contour_import')) + (AB.preview ? '<div class="chart" id="abChart"></div>' + roList([[sym('r', 't'), kv('Lmm', AB.preview.r_t, 3)], [sym('ε'), fmt(AB.preview.eps, 2)], [sym('ε', 'c'), fmt(AB.preview.contraction, 2)], [sym('L*'), kv('Lm', AB.preview.l_star, 3)], ['Points', AB.preview.n]]) + '<div class="rowf"><label class="chk"><input type="checkbox" id="abUse"' + (AB.useC ? ' checked' : '') + '>Use this contour in the record</label></div>' : '');
    $('abF').innerHTML = '<div class="pr"><label for="ab-name">Name</label><div class="fld"><input class="txt" id="ab-name" data-ab="name" value="' + esc(AB.name) + '" placeholder="my_engine_as_built"></div></div><div class="two">' + ABF.map(([k, l, u, sc, s]) => '<div class="pr"><label for="ab-' + k + '">' + l + ' ' + sym(s.split('_')[0], s.split('_')[1]) + '</label><div class="fld"><input id="ab-' + k + '" data-ab="' + k + '" data-chk="pos?" placeholder="design" value="' + esc(AB.v[k] || '') + '" inputmode="decimal"><span class="u">' + u + '</span></div></div>').join('') + '</div>'
      + (AB.edit ? '<div class="hint">' + IC.info + ' Editing ' + esc(AB.edit) + '. <button class="lk" id="abNew">Start a new record</button></div>' : '<div class="hint">Blank values come from the design.</div>');
    $('abBanner').innerHTML = tkBanner('hardware_save') + (AB.msg ? '<div class="alert ok block">' + ic('ok') + '<span>' + esc(AB.msg) + ' <button class="btn sm" id="abFire">Open Set up fire</button></span></div>' : '') + (AB.err ? '<div class="alert err block">' + ic('err') + esc(AB.err) + '</div>' : '') + (AB.flags || []).map(f => '<div class="alert warn block">' + ic('warn') + '<span>' + esc(f) + '</span></div>').join('');
    $('abL').innerHTML = AB.hw.length ? AB.hw.map(h => '<div class="lrow"><div><b>' + esc(h.slice(7)) + '</b>' + (HW.name === h ? '<span class="tag pv">in use on Test day</span>' : '') + '</div><div class="grp"><button data-abuse="' + esc(h) + '">Use</button><button data-abedit="' + esc(h) + '">Edit</button><button data-abdel="' + esc(h) + '">Delete</button></div></div>').join('') : '<div class="cap">None saved.</div>';
    if (AB.preview && $('abChart')) this.redraw()
  },
  redraw() { const p = AB.preview; if (!p || !$('abChart')) return; const x = p.x_mm.map(v => KIND.Lmm.to(v * 1e-3)), y = p.r_mm.map(v => KIND.Lmm.to(v * 1e-3)); chartCore('abChart', { aspect: .3, xlo: Math.min(...x), xhi: Math.max(...x), lo: 0, hi: Math.max(...y) * 1.1, series: [{ x, y, cls: 'k1', w: 'thick', label: 'r' }], xlab: 'x, ' + ul(), ylab: 'r, ' + ul(), xfmt: v => fmt(v, 0), yfmt: (v, d) => fmt(v, d), tip: xx => '<b>x = ' + fmt(xx, 1) + ' ' + ul() + '</b>' + tipRow('k1', 'r', fmt(lerpArr(x, y, xx), 2)) }) }
};
const tkBusyTxt = n => TK[n] && TK[n].busy ? '<div class="alert info">' + spinner + '<span>Working</span></div>' : '';
document.addEventListener('input', e => { const k = e.target.dataset && e.target.dataset.ab; if (!k) return; if (k === 'name') AB.name = e.target.value; else AB.v[k] = e.target.value });
document.addEventListener('change', async e => {
  if (e.target.id === 'abSel') { AB.sel = e.target.value || null; AB.preview = null; PAGES.asbuilt.update() }
  if (e.target.id === 'abUnit') AB.unit = e.target.value;
  if (e.target.id === 'abUse') AB.useC = e.target.checked;
  if (e.target.id === 'abFile' && e.target.files[0]) { const f = e.target.files[0]; AB.cerr = null; try { const r = await fetch('/api/upload/contour?name=' + encodeURIComponent(f.name), { method: 'POST', body: await f.arrayBuffer() }); const j = await r.json(); if (!r.ok) throw new Error(j.error ? j.error.message : 'Upload failed'); AB.sel = j.name; log('ok', 'Uploaded ' + j.path); await abLoad() } catch (x) { AB.cerr = x.message; PAGES.asbuilt.update() } e.target.value = '' }
});
document.addEventListener('click', async e => {
  const t = e.target;
  if (t.closest('#abRead')) { if (!AB.sel) return; AB.cerr = null; AB.preview = null; try { const p = { file: AB.sel, unit: AB.unit }; const d = await engine.run('contour_import', p); AB.preview = d; AB.useC = true } catch (x) { AB.cerr = x.message } PAGES.asbuilt.update(); return }
  if (t.closest('#abDel')) { try { await api('DELETE', '/api/uploads/contour/' + encodeURIComponent(AB.sel)); log('ok', 'Moved ' + AB.sel + ' to data/uploads/.trash'); AB.sel = null; AB.preview = null; await abLoad() } catch (x) { AB.cerr = x.message; PAGES.asbuilt.update() } return }
  if (t.closest('#abSave')) {
    AB.err = AB.msg = null; if (!nameOk(AB.name.trim())) { AB.err = NAME_HELP; PAGES.asbuilt.update(); return } if (!chkAll($('abF'))) return;
    const ab = {}; for (const [k, , , sc] of ABF) { const v = num(AB.v[k] || ''); if ((AB.v[k] || '').trim() !== '' && isNum(v)) ab[k] = v * sc * (['wall_thickness', 'channel_width', 'channel_height', 'throat_diameter'].includes(k) ? (U.l === 'in' ? 1 : 1) : 1) }
    const p = { name: AB.name.trim(), as_built: ab, update: !!AB.edit && AB.edit === 'upload:' + AB.name.trim(), overwrite: !!AB.edit };
    if (AB.useC && AB.preview && !p.update) p.contour = { file: AB.sel, unit: AB.unit };
    try { await runT('hardware_save', p); const d = tkData('hardware_save'), er = TK.hardware_save && TK.hardware_save.err; if (er) { AB.err = er } else if (d) { HW.name = d.name; HW.files = null; AB.edit = d.name; AB.flags = d.flags; AB.msg = 'Saved ' + d.path + '. It is now the hardware on the Test day pages.'; await abLoad() } } catch (x) { AB.err = x.message } PAGES.asbuilt.update(); return
  }
  const u = t.closest('[data-abuse]'); if (u) { HW.name = u.dataset.abuse; HW.files = null; log('ok', 'Test day pages now use ' + HW.name); PAGES.asbuilt.update(); return }
  const ed = t.closest('[data-abedit]'); if (ed) { try { const d = await engine.run('hardware_get', { name: ed.dataset.abedit }); AB.edit = ed.dataset.abedit; AB.name = ed.dataset.abedit.slice(7); AB.v = {}; const a = d.as_built; for (const [k, , , sc] of ABF) { const v = k.startsWith('cda_') ? a[k] && a[k].value : a[k]; if (isNum(v)) AB.v[k] = sig(v / sc, 5) } AB.flags = d.flags; AB.msg = null; AB.err = null } catch (x) { AB.err = x.message } PAGES.asbuilt.update(); return }
  const dl = t.closest('[data-abdel]'); if (dl) { try { await api('DELETE', '/api/uploads/hardware/' + encodeURIComponent(dl.dataset.abdel.slice(7) + '.hardware.yaml')); if (HW.name === dl.dataset.abdel) HW.name = ''; HW.files = null; log('ok', 'Moved ' + dl.dataset.abdel + ' to data/uploads/.trash'); await abLoad() } catch (x) { AB.err = x.message; PAGES.asbuilt.update() } return }
  if (t.closest('#abNew')) { AB.edit = null; AB.flags = []; AB.name = ''; AB.v = {}; PAGES.asbuilt.update(); return }
  if (t.closest('#abFire')) setPage('fire')
});

/* ============ The options the command line had: fire (coolant fraction, c* map, water jacket) and envelope grid size ============ */
const FXO = { cf: '', eta: '', water: false, wm: '', wp: '', wt: '', nPc: '', nOf: '' };
{
  const f = PAGES.fire.form, s = PAGES.fire.setting;
  PAGES.fire.form = function () {
    f.apply(this, arguments);
    $('fsForm').insertAdjacentHTML('beforeend', '<div class="fsec"><div class="two"><div class="pr"><label for="fx-cf">Share of the fuel through the jacket, ' + sym('f', 'c') + '</label><div class="fld"><input id="fx-cf" data-fx="cf" placeholder="all" value="' + esc(FXO.cf) + '" inputmode="decimal"><span class="u"></span></div></div>'
      + '<div class="pr"><label for="fx-eta">' + sym('η', 'c*') + ' against ' + sym('p', 'c') + '</label><div class="fld"><input id="fx-eta" data-fx="eta" placeholder="bar:value, bar:value" value="' + esc(FXO.eta) + '"><span class="u"></span></div></div></div>'
      + '<div class="pr"><label id="l-fxw">Water in the jacket</label><button class="sw" id="fxWater" role="switch" aria-checked="' + FXO.water + '" aria-labelledby="l-fxw"></button></div>'
      + (FXO.water ? '<div class="two"><div class="pr"><label for="fx-wm">' + sym('ṁ', 'w') + '</label><div class="fld"><input id="fx-wm" data-fx="wm" value="' + esc(FXO.wm) + '" inputmode="decimal"><span class="u">' + ku('M') + '</span></div></div><div class="pr"><label for="fx-wp">' + sym('p', 'w,in') + '</label><div class="fld"><input id="fx-wp" data-fx="wp" value="' + esc(FXO.wp) + '" inputmode="decimal"><span class="u">' + upr() + '</span></div></div><div class="pr"><label for="fx-wt">' + sym('T', 'w,in') + '</label><div class="fld"><input id="fx-wt" data-fx="wt" placeholder="293.15 K" value="' + esc(FXO.wt) + '" inputmode="decimal"><span class="u">' + ut() + '</span></div></div></div>' : '') + '</div>')
  };
  PAGES.fire.setting = function () {
    const o = s.apply(this, arguments), cf = num(FXO.cf); if (FXO.cf !== '' && isNum(cf)) o.coolant_fraction = cf;
    if (FXO.eta.trim()) { const pts = FXO.eta.split(/[;,]\s*(?=[\d.]+\s*:)/).map(t => t.split(':').map(num)).filter(a => a.length === 2 && isNum(a[0]) && isNum(a[1])).map(a => [KIND.P.from(a[0]), a[1]]); if (pts.length >= 2) { o.eta_cstar = pts } }
    if (FXO.water) { const m = num(FXO.wm), p = num(FXO.wp), t = num(FXO.wt); if (isNum(m) && isNum(p)) { o.coolant = 'WATER'; o.water_mdot = KIND.M.from(m); o.water_p_in = KIND.P.from(p); if (isNum(t)) o.water_T_in = KIND.T.from(t) } }
    return o
  }
  const ep = PAGES.envelope.params, ea = PAGES.envelope.after;
  PAGES.envelope.after = function () { ea.apply(this, arguments); const b = $('enRun'); if (b && !$('fx-npc')) b.insertAdjacentHTML('beforebegin', '<span class="cap">Grid nodes</span><input class="txt narrow" id="fx-npc" data-fx="nPc" placeholder="6" value="' + esc(FXO.nPc) + '" aria-label="Pressure or flow nodes"><span class="cap">by</span><input class="txt narrow" id="fx-nof" data-fx="nOf" placeholder="5" value="' + esc(FXO.nOf) + '" aria-label="O/F nodes">') };
  PAGES.envelope.params = function () { const p = ep.apply(this, arguments), a = parseInt(FXO.nPc, 10), b = parseInt(FXO.nOf, 10); if (a >= 2 && a <= 12) p.n_pc_nodes = a; if (b >= 2 && b <= 10) p.n_of_nodes = b; return p }
  document.addEventListener('input', e => { const k = e.target.dataset && e.target.dataset.fx; if (k) FXO[k] = e.target.value });
  document.addEventListener('click', e => { if (e.target.closest('#fxWater')) { FXO.water = !FXO.water; PAGES.fire.form() } });
}
