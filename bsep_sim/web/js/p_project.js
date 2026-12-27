// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* ============ Project > Designs ============ */
const LIST = { presets: [], designs: [], loaded: false, err: null };
async function loadLists() { try { LIST.presets = (await api('GET', '/api/presets')).presets; LIST.designs = (await api('GET', '/api/designs')).designs; LIST.err = null } catch (e) { LIST.err = e.message } try { LIST.liners = (await api('GET', '/api/liners')).liners } catch (e) { LIST.err = e.message } LIST.loaded = true }
const nameOk = n => /^[A-Za-z0-9][A-Za-z0-9._ -]{0,79}$/.test(n) && !/[. ]$/.test(n);
const NAME_HELP = 'Use letters, digits, spaces, dot, dash and underscore. Start with a letter or digit.';
const agoTxt = t => { const d = (Date.now() / 1000 - t); return d < 90 ? 'just now' : d < 5400 ? Math.round(d / 60) + ' min ago' : d < 172800 ? Math.round(d / 3600) + ' h ago' : Math.round(d / 86400) + ' days ago' };
PAGES.designs = {
  n: 'Designs', kw: 'open save duplicate rename presets saved engine undo history',
  html: () => '<div class="stack"><div class="card"><div class="ch"><h2>Current design</h2></div><div id="curDesign"></div></div><div class="card"><div class="ch"><h2>New engine</h2></div><div id="newEng"></div></div><div id="limCard"></div><div class="lgrid"><div class="card"><div class="ch"><h2>Saved designs</h2>' + infoBtn('Stored on this computer in designs/. Delete moves a file to designs/.trash.') + '</div><div id="savedList"></div></div><div class="card"><div class="ch"><h2>Example engines</h2><span class="cap">Read only</span>' + infoBtn('Open one, then Save as to keep your changes.') + '</div><div id="presetList"></div></div></div></div>',
  async after() { await loadLists(); this.update() },
  update() {
    if (!$('curDesign')) return; const c = engine.cfg, src = engine.s.src || {}, t1 = T1(), d = engine.dirty();
    $('curDesign').innerHTML = '<div class="pr ro"><span>Name</span><span class="v">' + esc(pretty(c.name)) + '</span></div><div class="pr ro"><span>Opened from</span><span class="v">' + (src.kind === 'preset' ? 'example engine ' : src.kind === 'design' ? 'saved design ' : '') + esc(src.name || 'new') + '</span></div>'
      + '<div class="pr ro"><span>State</span><span class="v ' + (d ? 't-warn' : 't-ok') + '">' + (d ? IC.warn + ' Unsaved changes' : IC.ok + ' Same as when opened or saved') + '</span></div>'
      + (t1 ? '<div class="pr ro"><span>Engine</span><span class="v">' + kv('F', t1.perf.thrust, 0) + ', ' + kv('P', c.operating.pc, 0) + ', O/F ' + fmt(c.operating.of, 2) + ', ' + esc(c.operating.fuel || 'IPA') + ' / ' + esc(c.operating.oxidizer || 'LOX') + '</span></div>' : '')
      + '<div class="pr stack"><div class="rowf">' + (src.kind === 'design' ? '<button class="btn prom" id="saveBtn"' + (d ? '' : ' disabled') + '>Save</button>' : '') + '<button class="btn' + (src.kind === 'design' ? '' : ' prom') + '" id="saveAsBtn">Save as\u2026</button><button class="btn" id="yamlBtn" title="Download the engine file">Download YAML</button></div><div class="hint bad" id="saveErr" hidden></div><div class="hint">' + (src.kind === 'design' ? 'Save writes ' + esc(src.name) + '. Save as makes a copy under a new name and keeps working on the copy.' : 'Save as makes a design file with a name you choose.') + ' ' + infoBtn('Quantity states are resolved into plain values when you save.') + '</div></div>'
      + '<div class="btnrow"><button class="btn" id="undoBtn2"' + (engine.s.undo.length ? '' : ' disabled') + '>Undo (' + engine.s.undo.length + ')</button><button class="btn" id="redoBtn2"' + (engine.s.redo.length ? '' : ' disabled') + '>Redo (' + engine.s.redo.length + ')</button></div>';
    if ($('limCard') && !$('limCard').contains(document.activeElement)) $('limCard').innerHTML = limitsCard();
    if ($('newEng') && !$('newEng').dataset.ready) { $('newEng').dataset.ready = 1; $('newEng').innerHTML = newEngineHTML() }
    const REC = { demo_3kN_40bar: 'Demo engine: 3 kN LOx/IPA at 40 bar, with a regen jacket and a silica layer. Open it to try the tool.' };
    const row = (kind, x) => '<div class="lrow"><div><b>' + esc(pretty(kind === 'design' ? x.name : (x.title || x.name))) + '</b>' + (REC[x.name] ? '<span class="tag pv">start here</span>' : '') + (REC[x.name] ? '<span class="cap block">' + REC[x.name] + '</span>' : '') + '<span class="cap block">' + (kind === 'design' ? 'saved ' + agoTxt(x.modified) : 'example') + (engine.s.src && engine.s.src.kind === kind && engine.s.src.name === x.name ? ' - open now' : '') + '</span></div><div class="grp"><button data-open-d="' + kind + ':' + esc(x.name) + '">Open</button>' + (kind === 'design' ? '<button data-dup="' + esc(x.name) + '">Duplicate</button><button data-ren="' + esc(x.name) + '">Rename</button><button data-del="' + esc(x.name) + '">Delete</button>' : '') + '</div></div>';
    $('savedList').innerHTML = (LASTDEL ? '<div class="alert info" role="status">' + ic('info') + '<span>' + esc(LASTDEL.name) + ' moved to designs/.trash.</span><button class="lk" id="delUndo">Undo</button></div>' : '') + (LIST.err ? '<div class="alert err">' + ic('err') + esc(LIST.err) + '</div>' : LIST.designs.length ? LIST.designs.map(x => row('design', x)).join('') : '<div class="empty">' + IC.info + '<span>Nothing saved yet. Use Save above.</span></div>');
    $('presetList').innerHTML = LIST.presets.map(x => row('preset', x)).join('')
  }
};
const LIMDEFS = [['T_wg_max', 'Hot wall, end of strength data', 'T', 'max'], ['T_wg_melt', 'Hot wall, start of melting', 'T', 'max'], ['fuel_p_margin', 'Fuel pressure to spare', 'P', 'min'], ['rib_min', 'Rib between channels', 'Lmm', 'min'], ['liner_min', 'Liner thickness', 'Lmm', 'min'], ['channel_min', 'Smallest channel dimension', 'Lmm', 'min'], ['l_star', 'Characteristic length L*', 'Lm', 'min']];
const effLim = k => { const t = T1(), d = t && t.limit_defs && t.limit_defs[k]; return d || null };
function limitsCard() {
  const c = engine.cfg, prof = c.limits_profile;
  return '<div class="card"><div class="ch"><h2>Limits of this design</h2><span class="cap">' + (prof ? 'Profile ' + esc(prof) + ' travels with this design. ' : 'No profile: ') + 'A blank limit is no limit set.</span></div>' + tblHTML([['Limit'], ['Lowest allowed', 1], ['Highest allowed', 1], ['Source']], LIMDEFS.map(([k, l, kd_, side]) => { const e = effLim(k) || {}, f = s => '<div class="fld"><input class="qin" data-lim="' + k + '" data-side="' + s + '" data-k="' + kd_ + '" value="' + (e[s] != null ? sig(KIND[kd_].to(e[s]), 5) : '') + '" placeholder="none" inputmode="decimal"><span class="u">' + ku(kd_) + '</span></div>'; return [esc(l), f('min'), f('max'), '<span class="cap">' + esc(e.source || '') + '</span>'] })) + '<div class="hint">Limits you set here are saved with the design. They are project values, not model results.</div></div>'
}
document.addEventListener('change', e => { const el = e.target, k = el.dataset && el.dataset.lim; if (!k) return; const side = el.dataset.side, kd_ = el.dataset.k, v = el.value.trim() === '' ? null : num(el.value); if (v !== null && !isNum(v)) { el.classList.add('bad'); return } el.classList.remove('bad'); const d = LIMDEFS.find(x => x[0] === k), cur = Object.assign({}, effLim(k) || {}), ent = { unit: kd_ === 'T' ? 'K' : kd_ === 'P' ? 'Pa' : 'm', label: d[1], source: 'set for this design' }; if (k === 'T_wg_max') ent.material = engine.cfg.liner; if (cur.min != null) ent.min = cur.min; if (cur.max != null) ent.max = cur.max; if (v === null) delete ent[side]; else ent[side] = KIND[kd_].from(v); const lims = Object.assign({}, engine.cfg.limits || {}); lims[k] = (ent.min == null && ent.max == null) ? null : ent; engine.edit('limits', lims); });
let LASTDEL = null;
function askDelete(name) {
  modal('<h2>Delete ' + esc(name) + '?</h2><div class="hint">The file designs/' + esc(name) + '.yaml moves to designs/.trash. It is not erased, and Undo brings it back. Example engines cannot be deleted.</div><div class="btnrow"><button class="btn prom" id="delOk">Delete ' + esc(name) + '</button><button class="btn" data-close="1">Cancel</button></div><div class="hint bad" id="delErr" hidden></div>');
  $('delOk').onclick = async () => { try { const r = await api('DELETE', '/api/designs/' + encodeURIComponent(name)); LASTDEL = { name, token: r.token }; $('modal').hidden = true; log('ok', 'Moved ' + name + ' to designs/.trash'); await loadLists(); PAGES.designs.update() } catch (e) { $('delErr').hidden = false; $('delErr').textContent = e.message } }
}
document.addEventListener('click', async e => {
  const dl = e.target.closest('[data-del]'); if (dl) { askDelete(dl.dataset.del); return }
  if (e.target.closest('#delUndo') && LASTDEL) { const L = LASTDEL; try { await api('POST', '/api/designs-trash/restore', { token: L.token }); LASTDEL = null; log('ok', 'Restored ' + L.name); await loadLists(); PAGES.designs.update() } catch (x) { log('err', x.message) } }
});
function askName(title, initial, ok) {
  modal('<h2>' + esc(title) + '</h2><div class="pr stack"><input id="nmIn" class="txt" value="' + esc(initial) + '" autocomplete="off" spellcheck="false"><div class="hint bad" id="nmErr" hidden></div><div class="hint">' + NAME_HELP + '</div></div><div class="btnrow"><button class="btn prom" id="nmOk">OK</button><button class="btn" data-close="1">Cancel</button></div>');
  const go = async () => { const n = $('nmIn').value.trim(); if (!nameOk(n)) { $('nmErr').hidden = false; $('nmErr').textContent = NAME_HELP; return } try { await ok(n); $('modal').hidden = true } catch (e) { $('nmErr').hidden = false; $('nmErr').textContent = e.message } };
  $('nmOk').onclick = go; $('nmIn').onkeydown = e => { if (e.key === 'Enter') go() }; $('nmIn').focus(); $('nmIn').select()
}
document.addEventListener('click', async e => {
  const t = e.target;
  if (t.closest('#undoBtn2')) { engine.undo(); PAGES.designs.update(); return } if (t.closest('#redoBtn2')) { engine.redo(); PAGES.designs.update(); return }
  const o = t.closest('[data-open-d]');
  if (o) { const [kind, name] = o.dataset.openD.split(/:(.*)/s), go = async () => { try { await openDesign(kind, name); PAGES.designs.update() } catch (er) { log('err', er.message) } };
    if (engine.dirty()) modal('<h2>Discard unsaved changes?</h2><p>The current design has changes that are not saved. Opening ' + esc(name) + ' replaces it. You can undo only inside one design.</p><div class="btnrow"><button class="btn prom" id="dsc">Open anyway</button><button class="btn" data-close="1">Cancel</button></div>'), $('dsc').onclick = () => { $('modal').hidden = true; go() }; else go(); return }
  if (t.closest('#saveBtn') || t.closest('#saveAsBtn')) {
    const src = engine.s.src || {}, er = $('saveErr'), isAs = !!t.closest('#saveAsBtn') || src.kind !== 'design';
    const doSave = async n => { try { await engine.save(n) } catch (x) { if (x.status !== 409 || !confirm(x.message + '.\n\nPress OK to save yours on top as the newest version. The other one stays in the list of versions. Press Cancel to keep it as it is, and use Save as to save yours under another name.')) throw x; await engine.save(n, true) } log('ok', 'Saved design ' + n); await loadLists(); PAGES.designs.update() };
    if (!isAs) { er.hidden = true; try { await doSave(src.name) } catch (x) { er.hidden = false; er.textContent = x.message; log('err', 'Save failed: ' + x.message) } return }
    askName('Save as', src.kind === 'design' ? src.name + '_copy' : (engine.cfg.name || 'design').replace(/[^A-Za-z0-9._-]/g, '_'), async n => { await loadLists(); if (LIST.designs.some(d => d.name === n)) throw new Error('A saved design called ' + n + ' already exists. Pick another name.'); await doSave(n) }); return }
  if (t.closest('#yamlBtn')) { try { await download('/api/export/yaml', engine.body()) } catch (x) { log('err', x.message) } return }
  const d = t.closest('[data-dup]'); if (d) { askName('Duplicate ' + d.dataset.dup + ' as', d.dataset.dup + '_copy', async n => { await api('POST', '/api/designs/' + encodeURIComponent(d.dataset.dup) + '/duplicate', { to: n }); log('ok', 'Duplicated ' + d.dataset.dup + ' to ' + n); await loadLists(); PAGES.designs.update() }); return }
  const r = t.closest('[data-ren]'); if (r) { askName('Rename ' + r.dataset.ren + ' to', r.dataset.ren, async n => { await api('POST', '/api/designs/' + encodeURIComponent(r.dataset.ren) + '/rename', { to: n }); if (engine.s.src && engine.s.src.name === r.dataset.ren && engine.s.src.kind === 'design') engine.markSaved({ kind: 'design', name: n }); log('ok', 'Renamed ' + r.dataset.ren + ' to ' + n); await loadLists(); PAGES.designs.update() }) }
});

/* ============ Project > Compare ============ */
const CMP = { sel: new Set(['current']), res: {}, busy: false, q: 'T_wg', err: null };
const cmpLabel = k => k === 'current' ? 'This design (' + (engine.cfg ? pretty(engine.cfg.name) : '') + ')' : pretty(k.replace(/^(preset|design):/, '')) + (k.startsWith('preset') ? ' (example)' : ' (saved)');
/* difference = this design minus the other (or the second minus the first when this design is not among them) */
function diffHead(ok) { const sw = ok[1] === 'current', x = sw ? ok[1] : ok[0], y = sw ? ok[0] : ok[1]; return (x === 'current' ? 'This design' : cmpLabel(x)) + ' minus ' + cmpLabel(y) }
async function cmpCompute() {
  CMP.busy = true; CMP.err = null; PAGES.compare.update();
  for (const k of CMP.sel) {
    const cur = k === 'current'; if (!cur && CMP.res[k]) continue; if (cur) delete CMP.res.current;
    try { const body = cur ? engine.body() : (([kind, n]) => api('GET', '/api/' + (kind === 'preset' ? 'presets' : 'designs') + '/' + encodeURIComponent(n)).then(d => ({ config: d.config })))(k.split(/:(.*)/s)); const b = await body; const t1 = await api('POST', '/api/tier1', b); let t2 = null; if (t1.circuits.length) t2 = await api('POST', '/api/tier2', Object.assign({}, b, { options: { hand_checks: false } })); let dl = null, dlErr = null; if (b.config.losses) try { dl = (await api('POST', '/api/task/delivered', { config: b.config, params: {} })).delivered.isp_sl_delivered } catch (e) { dlErr = e.message } CMP.res[k] = { t1, t2, dl, dlErr, cfg: b.config } } catch (e) { CMP.res[k] = { err: e.message } }
    PAGES.compare.update()
  }
  CMP.busy = false; PAGES.compare.update()
}
PAGES.compare = {
  n: 'Compare', kw: 'compare designs side by side difference overlay saved presets', 
  html: () => '<div class="stack"><div class="card"><div class="ch"><h2>Choose two or more designs</h2><button class="btn prom" id="cmpGo">Compare</button></div><div id="cmpPick" class="cmppick"></div><div class="hint bad" id="cmpErr" hidden></div></div><div id="cmpOut"></div></div>',
  async after() { if (!LIST.loaded) await loadLists(); this.pick(); this.update() },
  pick() { const items = ['current', ...LIST.designs.map(d => 'design:' + d.name), ...LIST.presets.map(d => 'preset:' + d.name)]; $('cmpPick').innerHTML = items.map(k => '<label class="chk"><input type="checkbox" data-cmpk="' + esc(k) + '"' + (CMP.sel.has(k) ? ' checked' : '') + '>' + esc(cmpLabel(k)) + '</label>').join('') },
  update() {
    const o = $('cmpOut'); if (!o) return; const keys = [...CMP.sel].filter(k => CMP.res[k]); if (!keys.length) { o.innerHTML = CMP.busy ? '<div class="empty">' + spinner + '<span>Solving</span></div>' : ''; return }
    const R = k => CMP.res[k], ok = keys.filter(k => !R(k).err), g = (k, f) => { try { return f(R(k)) } catch (e) { return null } }, S2 = k => R(k).t2 && R(k).t2.summary;
    const rows = [['Thrust at sea level, with the losses named below', k => g(k, r => (r.dl || r.t1.perf.isp_sl_div || r.t1.perf.isp_sl) * r.t1.perf.mdot * G0), 'F', 0], ['Thrust the throat is sized for (ideal 1-D)', k => g(k, r => r.t1.perf.thrust), 'F', 0], ['Chamber pressure', k => g(k, r => r.t1.perf.pc), 'P', 1], ['O/F', k => g(k, r => r.t1.perf.of), '', 2], ['Area ratio', k => g(k, r => r.t1.perf.eps), '', 2], ['Throat diameter', k => g(k, r => r.t1.geometry.d_t), 'Lmm', 2], ['Sea-level Isp, s, same basis as the thrust above', k => g(k, r => r.dl || r.t1.perf.isp_sl_div || r.t1.perf.isp_sl), '', 1], ['Losses included', k => g(k, r => r.dl ? 2 : r.t1.perf.isp_sl_div ? 1 : 0), 'B', 0], ['Total flow', k => g(k, r => r.t1.perf.mdot), 'M', 4], ['Channels (throat)', k => g(k, r => r.cfg.cooling && r.cfg.cooling[0].n_channels), '', 0], ['Smallest rib', k => g(k, r => r.t1.circuits[0].printability.min_rib), 'Lmm', 2],
      ['Peak hot wall', k => g(k, r => r.t2.summary.T_wg_max), 'T', 0], ['Hot-wall margin to the strength limit', k => g(k, r => { const l = r.t2.limits.find(x => x.name === 'T_wg_max'); return l ? l.max - l.value : null }), 'dT', 0], ['Peak coolant-side wall', k => g(k, r => r.t2.summary.T_wc_max), 'T', 0], ['Peak heat flux, MW/m²', k => g(k, r => r.t2.summary.q_max / 1e6), '', 2], ['Heat into the coolant, kW', k => g(k, r => r.t2.summary.Q_jacket / 1e3), '', 1], ['Coolant outlet', k => g(k, r => r.t2.summary.coolant_T_out), 'T', 0], ['Jacket pressure drop', k => g(k, r => r.t2.summary.jacket_dp), 'P', 2], ['Fuel pressure to spare', k => g(k, r => r.t2.summary.fuel_p_margin), 'P', 2]];
    const fv = (v, kd_, dp, base) => kd_ === 'B' ? (v === 2 ? 'delivered: divergence, boundary layer, kinetics' : v ? 'divergence only' : 'none (ideal 1-D)') : v == null ? '<span class="cap">-</span>' : (kd_ ? kd(kd_, v, dp) : fmt(v, dp)) + (kd_ ? ' <span class="cap">' + ku(kd_) + '</span>' : '');
    const head = '<tr><th>Quantity</th>' + keys.map((k, i) => '<th class="n">' + esc(cmpLabel(k)) + (R(k).err ? ' ' + IC.err : '') + '</th>').join('') + (ok.length === 2 ? '<th class="n">' + esc(diffHead(ok)) + '</th>' : '') + '</tr>';
    const body = rows.map(r => '<tr><td><b>' + r[0] + '</b></td>' + keys.map(k => '<td class="n">' + (R(k).err ? '-' : fv(r[1](k), r[2], r[3])) + '</td>').join('') + (ok.length === 2 ? (() => { const xk = ok[1] === 'current' ? ok[1] : ok[0], yk = xk === ok[0] ? ok[1] : ok[0], a = r[1](yk), b = r[1](xk); return '<td class="n">' + (a == null || b == null || r[2] === 'B' ? '-' : sgn(r[2] && r[2] !== 'dT' ? KIND[r[2]].to(b) - KIND[r[2]].to(a) : b - a, r[3])) + '</td>' })() : '') + '</tr>').join('');
    const lowDp = keys.filter(k => S2(k) && S2(k).fuel_jacket_dp_add_max != null), errs = (lowDp.length ? '<div class="alert warn block">' + ic('warn') + '<span>' + esc((R(lowDp[0]).t2.flags || []).find(f => /^jacket pressure drop/i.test(f)).split('. Circuit ')[0]) + '. This holds for ' + esc(lowDp.map(cmpLabel).join(', ')) + '.</span></div>' : '') + keys.filter(k => R(k).err).map(k => '<div class="alert err block">' + ic('err') + '<b>' + esc(cmpLabel(k)) + ':</b> ' + esc(R(k).err) + '</div>').join('');
    o.innerHTML = errs + '<div class="card"><div class="ch"><h2>Side by side</h2><div class="chips">' + (CMP.busy ? spinner : '') + '<button class="btn sm" id="cmpCsv">Export CSV</button></div></div><div class="tblw"><table class="tbl">' + head + body + '</table></div></div><div class="card"><div class="ch"><h2>Along the engine</h2>' + segHTML('cmpq', [['T_wg', 'Hot wall'], ['T_wc', 'Coolant-side wall'], ['T_b', 'Coolant'], ['q_MW_m2', 'Heat flux'], ['p_bar', 'Pressure']], CMP.q) + '</div><div class="chart" id="cmpChart"></div><div class="chips" id="cmpLeg"></div></div>'; syncSegs(); this.redraw()
  },
  redraw() {
    const keys = [...CMP.sel].filter(k => CMP.res[k] && CMP.res[k].t2); if (!keys.length || !$('cmpChart')) return; const q = CMP.q, cv = v => q.startsWith('T_') ? KIND.T.to(v) : q === 'p_bar' ? KIND.P.to(v * 1e5) : v, ser = []; let lo = 1e99, hi = -1e99, xa = 1e99, xb = -1e99;
    keys.forEach((k, i) => { const leg = CMP.res[k].t2.circuits[0].legs[0], idx = leg.x_mm.map((_, j) => j).sort((a, b) => leg.x_mm[a] - leg.x_mm[b]), x = idx.map(j => KIND.Lmm.to(leg.x_mm[j] * 1e-3)), y = idx.map(j => cv(leg[q][j])); y.forEach(v => { lo = Math.min(lo, v); hi = Math.max(hi, v) }); xa = Math.min(xa, x[0]); xb = Math.max(xb, x[x.length - 1]); ser.push({ x, y, cls: THEME.palette[i % 5], dash: THEME.dashes[Math.floor(i / 5) % 4], w: 'thick', label: cmpLabel(k) }) });
    const pd = (hi - lo) * .08 || 1; chartCore('cmpChart', { fit: 1, aspect: .4, xlo: xa, xhi: xb, lo: lo - pd, hi: hi + pd, series: ser, xlab: 'x, ' + ul(), ylab: { T_wg: 'Hot wall, ' + ut(), T_wc: 'Coolant-side wall, ' + ut(), T_b: 'Coolant, ' + ut(), q_MW_m2: 'Heat flux, MW/m²', p_bar: 'Pressure, ' + upr() }[q], xfmt: v => fmt(v, 0), yfmt: (v, dp) => fmt(v, dp === undefined ? dig(v) : dp), tip: xx => '<b>x = ' + fmt(xx, 1) + ' ' + ul() + '</b>' + ser.map(s => tipRow(s.cls + ' ' + s.dash, s.label, fmt(lerpArr(s.x, s.y, xx), 1))).join('') });
    $('cmpLeg').innerHTML = ser.map(s => '<span class="chipb leg"><span class="swl ' + s.cls + ' ' + s.dash + '"></span>' + esc(s.label) + '</span>').join('')
  }
};
SEG.cmpq = v => { CMP.q = v; PAGES.compare.update(); syncSegs() };
document.addEventListener('change', e => { const k = e.target.dataset && e.target.dataset.cmpk; if (k) { e.target.checked ? CMP.sel.add(k) : CMP.sel.delete(k) } });
document.addEventListener('click', e => { if (e.target.closest('#cmpGo')) { if (CMP.sel.size < 2) { const er = $('cmpErr'); er.hidden = false; er.textContent = 'Tick at least two designs.'; return } $('cmpErr').hidden = true; cmpCompute() } if (e.target.closest('#cmpCsv')) { const t = $('cmpOut').querySelector('table'); if (t) saveText([...t.rows].map(r => [...r.cells].map(c => '"' + c.textContent.replace(/"/g, '""') + '"').join(',')).join('\n'), 'compare.csv') } });


/* ============ Designs > New engine ============ */
const NE = { name: 'my_engine', thrust: 1000, pc: 30, of: 1.5, fuel: 'IPA', ox: 'LOX', cool: true, water: 0, oxT: 288.15, psat: null, dpOx: 0.2 };
const NE_FUELS = [['IPA', 'IPA (isopropanol)'], ['ETHANOL', 'Ethanol'], ['METHANE', 'Methane (liquid)'], ['RP1', 'RP-1 (n-dodecane surrogate, cooling unvalidated)']];
const NE_OXS = [['LOX', 'LOx (liquid oxygen)'], ['N2O', 'Nitrous oxide (self-pressurised)']];
const neWater = () => (NE.fuel === 'IPA' || NE.fuel === 'ETHANOL') && NE.water > 0;
const neOrifice = () => NE.ox === 'N2O' || NE.fuel === 'METHANE' || NE.fuel === 'RP1' || neWater();
async function neN2o() { if (NE.ox !== 'N2O') return; try { const r = await api('GET', '/api/n2o?T=' + NE.oxT); NE.psat = r; NE.psatErr = null } catch (e) { NE.psat = null; NE.psatErr = e.message } if ($('neN2o')) $('neN2o').innerHTML = neN2oHTML() }
function neN2oHTML() {
  if (NE.ox !== 'N2O') return '';
  const ps = NE.psat, warn = ps && NE.pc * 1e5 * (1 + NE.dpOx) > ps.p_sat;
  return (NE.psatErr ? '<div class="hint bad">' + IC.err + ' ' + esc(NE.psatErr) + '</div>' : '') + (ps ? roList([[sym('p', 'sat'), kv('P', ps.p_sat, 1)], [sym('ρ', 'l'), fmt(ps.rho_liquid, 0) + ' kg/m³'], [sym('T', 'r'), fmt(ps.T_reduced, 3)]]) : '')
    + (warn ? '<div class="hint bad">' + IC.warn + ' ' + sym('p', 'c') + '(1 + ' + sym('Δp', 'inj') + '/' + sym('p', 'c') + ') = ' + kv('P', NE.pc * 1e5 * (1 + NE.dpOx), 1) + ' is above ' + sym('p', 'sat') + '. Self-pressurisation cannot deliver it.</div>' : '')
}
function newEngineHTML() {
  const f = (id, l, v, u) => '<div class="pr"><label' + ({ water: ' data-wk="prop-blend"', oxT: ' data-wk="n2o-feed"', dpOx: ' data-wk="n2o-feed"' }[id] || '') + ' for="ne-' + id + '">' + l + '</label><div class="fld"><input id="ne-' + id + '" data-ne="' + id + '" value="' + esc(v) + '" inputmode="decimal"><span class="u">' + u + '</span></div></div>';
  const sel = (id, l, o, v) => '<div class="pr"><label data-wk="prop-cards" for="ne-' + id + '">' + l + '</label><div class="fld"><select data-nes="' + id + '" id="ne-' + id + '">' + o.map(x => '<option value="' + x[0] + '"' + (x[0] === v ? ' selected' : '') + '>' + x[1] + '</option>').join('') + '</select></div></div>';
  const canWater = NE.fuel === 'IPA' || NE.fuel === 'ETHANOL', blend = neWater();
  return '<div class="two"><div class="pr"><label for="ne-name">Name</label><div class="fld"><input class="txt" id="ne-name" data-ne="name" value="' + esc(NE.name) + '"></div></div>' + f('thrust', 'Thrust at sea level', sig(KIND.F.to(NE.thrust), 5), ku('F')) + f('pc', 'Chamber pressure', sig(KIND.P.to(NE.pc * 1e5), 5), upr()) + f('of', 'Mixture ratio (O/F)', NE.of, '')
    + sel('fuel', 'Fuel', NE_FUELS, NE.fuel) + sel('ox', 'Oxidiser', NE_OXS, NE.ox)
    + (canWater ? f('water', 'Water in the fuel, mass %', sig(NE.water * 100, 4), '%') : '') + (NE.ox === 'N2O' ? f('oxT', 'N2O tank temperature', sig(KIND.T.to(NE.oxT), 5), ku('T')) + f('dpOx', 'Oxidiser injector ' + sym('Δp', 'inj') + '/' + sym('p', 'c'), NE.dpOx, '') : '') + '</div>'
    + '<div id="neN2o">' + neN2oHTML() + '</div>'
    + (NE.fuel === 'RP1' ? '<div class="hint">' + IC.warn + ' RP-1 uses n-dodecane as a surrogate. Cooling is unvalidated.</div>' : '')
    + '<div class="pr"><label id="l-necool">Add a fuel-cooled jacket as a starting layout</label>' + (blend ? '<span class="cap">Not available with water in the fuel</span>' : '<button class="sw" id="neCool" role="switch" aria-checked="' + NE.cool + '" aria-labelledby="l-necool"></button>') + '</div>'
    + '<p class="hint">' + sym('η', 'c*') + ' = 0.94. ' + (neOrifice() ? 'Orifice injector: 24 holes per side, ' + sym('C', 'd') + ' 0.66 (N2O, Dyer) or 0.7. ' : '') + infoBtn('The sizing uses the ideal chamber model. Every number is yours to change. The jacket layout is scaled from the 1 kN example and needs tuning (Cooling page). The new design starts with a hot-wall limit' + (LIST.liners && LIST.liners.IN718 && LIST.liners.IN718.strength_end ? ' of ' + kv('T', LIST.liners.IN718.strength_end.value, 0) + ' (the end of the held IN718 strength data)' : '') + '. Change it under Limits of this design.') + '</p><div class="btnrow"><button class="btn prom" id="neGo">Create the engine</button></div><div class="hint bad" id="neErr" hidden></div>'
}
function newEngineConfig() {
  const th = NE.thrust, pc = NE.pc * 1e5, s = Math.sqrt(th / 1000 * 50e5 / pc), name = NE.name.trim(), cool = NE.cool && !neWater();
  const c = { name, operating: { pc, of: NE.of, eta_cstar: 0.94, fuel: NE.fuel, oxidizer: NE.ox }, chamber: { thrust: th, eps: 8, contraction: 6, l_star: 1.0, theta_conv_deg: 30, r_cu_over_rt: 1, r1_over_rt: 1.5, r2_over_rt: 0.382, divergent: 'parabola', theta_n_deg: 22, theta_e_deg: 12, l_frac: 0.85 } };
  if (neWater()) c.operating.fuel_water = NE.water;
  if (NE.ox === 'N2O') c.operating.ox_T = NE.oxT;
  if (cool) { c.cooling = [{ coolant: NE.fuel, n_channels: Math.max(8, Math.round(16 * s)), layout: 'single', direction: 'counter', x_from: 'injector', x_to: 'exit', width: { chamber: 1.2e-3 * s, throat: 1.2e-3 * s, exit: 1.2e-3 * s }, height: { chamber: 1.5e-3 * s, throat: 1.0e-3 * s, exit: 1.5e-3 * s }, wall: { chamber: 0.8e-3, throat: 0.8e-3, exit: 0.8e-3 }, T_in: 293.15, n_stations: 60 }]; c.structures = { closeout_thickness: 1e-3 } }
  if (cool || NE.ox === 'N2O') {
    const pox = NE.ox === 'N2O' ? (NE.psat ? NE.psat.p_sat : pc * 1.5) : pc * 1.5;
    c.feed = { p_fuel_delivery: pc * 1.5, p_ox_delivery: pox, dp_inj_over_pc_fuel: 0.2, dp_inj_over_pc_ox: NE.ox === 'N2O' ? NE.dpOx : 0.2 }
  }
  if (neOrifice()) c.orifice_injector = { n_holes_ox: 24, n_holes_fuel: 24, cd_ox: NE.ox === 'N2O' ? 0.66 : 0.7, cd_fuel: 0.7, n2o_model: 'nhne' };
  const se = LIST.liners && LIST.liners.IN718 && LIST.liners.IN718.strength_end; if (se && cool) c.limits = { T_wg_max: { max: se.value, unit: 'K', label: 'Hot wall, end of strength data', source: se.source + '. The starting value for a new design', material: 'IN718' } };
  return c
}
document.addEventListener('input', e => { const el = e.target, id = el.dataset && el.dataset.ne; if (!id) return; if (id === 'name') NE.name = el.value; else { const v = num(el.value); if (id === 'water') { if (isNum(v) && v >= 0 && v < 50) { NE.water = v / 100; $('neGo') && $('neGo').closest('#newEng') && neRe() } } else if (isNum(v) && v > 0) { NE[id] = id === 'thrust' ? KIND.F.from(v) : id === 'pc' ? KIND.P.from(v) / 1e5 : id === 'oxT' ? KIND.T.from(v) : v; if (NE.ox === 'N2O' && (id === 'oxT' || id === 'pc' || id === 'dpOx')) debN2o() } } });
const neRe = debounce(() => { const a = document.activeElement, id = a && a.dataset && a.dataset.ne, pos = a && a.selectionStart; $('newEng').innerHTML = newEngineHTML(); if (id) { const n = $('ne-' + id); n && n.focus(); try { n.setSelectionRange(pos, pos) } catch (e) { } } }, 350);
const debN2o = debounce(neN2o, 300);
document.addEventListener('change', e => { const el = e.target; if (el.dataset && el.dataset.nes) { NE[el.dataset.nes === 'ox' ? 'ox' : 'fuel'] = el.value; if (NE.fuel !== 'IPA' && NE.fuel !== 'ETHANOL') NE.water = 0; $('newEng').innerHTML = newEngineHTML(); if (NE.ox === 'N2O') neN2o() } });
document.addEventListener('click', async e => {
  if (e.target.closest('#neCool')) { NE.cool = !NE.cool; $('neCool').setAttribute('aria-checked', NE.cool) }
  if (e.target.closest('#neGo')) { const er = $('neErr'); if (!nameOk(NE.name.trim())) { er.hidden = false; er.textContent = NAME_HELP; return } er.hidden = true; const go = async () => {
      await neN2o(); let cfg = newEngineConfig(), note = '';
      if (NE.cool) { er.hidden = false; er.className = 'hint'; er.textContent = 'Checking that the jacket can be solved at these values...'; try { await api('POST', '/api/tier2', { config: cfg }) } catch (x) { delete cfg.cooling; delete cfg.feed; delete cfg.structures; note = 'The jacket could not be solved at these values (' + x.message + '). The engine was created without one. Add a jacket on the Cooling page once the chamber pressure and thrust are settled.' } er.hidden = true; er.className = 'hint bad' }
      engine.load(cfg, { kind: 'new', name: NE.name.trim() }); log('ok', 'New engine ' + NE.name); if (note) log('warn', note); NE.note = note; setPage('sizing') }; if (engine.dirty()) { modal('<h2>Discard unsaved changes?</h2><p>The current design has changes that are not saved.</p><div class="btnrow"><button class="btn prom" id="neDsc">Create anyway</button><button class="btn" data-close="1">Cancel</button></div>'); $('neDsc').onclick = () => { $('modal').hidden = true; go() } } else go() }
});
