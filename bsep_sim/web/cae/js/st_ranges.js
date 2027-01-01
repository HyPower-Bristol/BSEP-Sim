// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE Studies: "Stated ranges" (Morris or Sobol sensitivity and the worst case, task global_sensitivity) and "Fast what-if" (a surface fitted to
   the cooling march with its held-out error, task surrogate). Ranges of the first come from sources and cannot be typed. The user types those of the second. */
(function (C) {
  const { q, qa, H, A, GL, wk } = C, ST = C.STATE;
  const R = A.rng = { method: 'morris', busy: false, err: '', d: null, v: -1, out: null };
  const F = A.fst = { rows: null, busy: false, err: '', m: null, v: -1, ans: null, at: {}, seq: 0 };
  const cap = (w, t, s) => '<div class="cap"><b>' + wk(w, t) + '</b><span>' + (s || '') + '</span></div>';
  const un = u => C.qty(u).u, uv = (u, v) => C.qty(u).to(v), ud = (u, v) => C.qty(u).d(v), tx = t => H(C.unitText(t));
  const f4 = v => v == null || !isFinite(v) ? '-' : sig(v, 4), short = s => H(String(s).replace(/ \(.*/, ''));
  const bad = t => '<div class="banner bad">' + GL.fail + '<span>' + H(t) + '</span></div>', warn = t => '<div class="banner bad">' + GL.warn + '<span>' + H(t) + '</span></div>';
  const prog = t => { const p = (engine.s.tprog || {})[t] || {}; return C.waitBox(p.msg ? p.msg : 'Starting', 'lines'); };
  const none = () => (engine.cfg.cooling || []).length ? '' : bad('This study needs a cooling circuit.');
  const meta = () => { if (!A.senMeta && !R.asked) { R.asked = true; api('GET', '/api/sensitivity/meta').then(m => { A.senMeta = m; render(); }).catch(() => { R.asked = false; }); } return A.senMeta; };

  /* ---- stated ranges ---- */
  const at = (d, x) => Object.keys(x).map(k => { const i = d.inputs.find(z => z.name === k); return short(i.label) + ' ' + f4(uv(i.unit, x[k])) + ' ' + un(i.unit); }).join(', ');
  /* the inputs with their ranges: of a run, or of the design as it is before one */
  const ranges = d => '<div class="cbd" style="overflow-x:auto"><table class="dt"><thead><tr><th>Input</th><th class="n">Low</th><th class="n">High</th><th>Source</th></tr></thead><tbody>' + d.inputs.map(i => '<tr><td>' + short(i.label) + (un(i.unit) ? ', ' + H(un(i.unit)) : '') + '</td><td class="n">' + f4(uv(i.unit, i.lo)) + '</td><td class="n">' + f4(uv(i.unit, i.hi)) + '</td><td>' + tx(i.source) + '<div class="hint">' + tx(i.note) + '</div></td></tr>').join('')
    + d.held.map(x => { const i = ((A.senMeta || {}).inputs || []).find(z => z.name === x[0]); return '<tr><td>' + (i ? short(i.label) : H(x[0])) + '</td><td class="n" colspan="2">held</td><td class="hint">' + tx(x[1]) + '</td></tr>'; }).join('') + '</tbody></table></div>';
  const list = () => {
    const v = engine.s.v; if (R.busy || R.d || R.lv === v || none()) return; R.lv = v; R.list = null;
    engine.run('global_sensitivity', { list: true }).then(d => { R.list = d; }, e => { if (e.superseded) R.lv = null; else R.list = { err: e.message }; }).then(() => { if (R.list) render(); });
  };
  const pageGlobal = () => {
    list();
    const d = R.d, old = d && R.v !== engine.s.v;
    let h = '<div class="xyt">' + cap('global-sensitivity', 'Stated ranges', 'all inputs that have a range with a source, moved together') + '<div class="cbd">' + (none() || '<div class="rowf"><label>Method</label><select id="gs-m">' + [['morris', 'Morris, about 30 analyses'], ['sobol', 'Sobol, about 130 analyses']].map(m => '<option value="' + m[0] + '"' + (R.method === m[0] ? ' selected' : '') + '>' + m[1] + '</option>').join('') + '</select></div><div class="act"><button class="bt def" id="gs-run"' + (R.busy ? ' disabled' : '') + '>Run</button></div><div class="hint">' + (R.method === 'morris' ? 'Morris moves every input over its stated range, one after another from several starts, and ranks the inputs by how much each moves a result.' : 'Sobol moves all inputs together and gives the share of the spread of a result that each one causes.') + ' The step study of What-if sensitivity moves one input by a step of your choice. This one uses ranges with a source, which the run lists. Results: hot wall, coolant outlet temperature, jacket pressure drop' + (engine.cfg.feed ? ' and fuel pressure to spare' : '') + ', each with its lowest and highest value.</div>')
      + (R.busy ? prog('global_sensitivity') : '') + (R.err ? bad(R.err) : '') + (old ? warn('The design changed since this run.') : '') + '</div></div>';
    if (!d) return R.busy || !R.list || R.lv !== engine.s.v ? h : h + (R.list.err ? bad(R.list.err) : '<div class="xyt">' + cap('stated-ranges', 'Ranges a run would use', R.list.inputs.length + ' inputs move') + ranges(R.list) + '</div>');
    const outs = Object.keys(d.outputs); if (!outs.includes(R.out)) R.out = outs.includes('T_wg_max_K') ? 'T_wg_max_K' : outs[0];
    const o = d.outputs[R.out], w = d.worst[R.out], rows = d.order[R.out].map(n => d.rows.find(r => r.output === R.out && r.input === n)), mo = d.method === 'morris', dv = v => v == null ? '-' : f4(ud(o.unit, v));
    h += '<div class="xyt">' + cap('global-sensitivity', short(o.label), un(o.unit)) + '<div class="cbd"><div class="rowf"><label>Result</label><select id="gs-o" style="max-width:100%;min-width:0">' + outs.map(k => '<option value="' + k + '"' + (k === R.out ? ' selected' : '') + '>' + H(d.outputs[k].label) + '</option>').join('') + '</select></div>'
      + '<table class="q mt"><tr><td class="sy">As designed</td><td class="v" style="white-space:nowrap"><b>' + f4(uv(o.unit, d.base[R.out])) + '</b></td><td></td></tr>' + (w.checked ? '<tr><td class="sy">Lowest</td><td class="v" style="white-space:nowrap"><b>' + f4(uv(o.unit, w.low)) + '</b></td><td class="hint">' + at(d, w.at_low) + '</td></tr><tr><td class="sy">Highest</td><td class="v" style="white-space:nowrap"><b>' + f4(uv(o.unit, w.high)) + '</b></td><td class="hint">' + at(d, w.at_high) + '</td></tr>' : '<tr><td class="sy">Over the ranges</td><td class="v" style="white-space:nowrap"><b>Not checked</b></td><td class="hint">an analysis failed</td></tr>') + '</table>'
      + '<div style="overflow-x:auto"><table class="dt"><thead><tr><th>Input</th>' + (mo ? '<th class="n">Mean effect</th><th class="n">Mean size</th><th class="n">Spread of the effect</th>' : '<th class="n">Alone</th><th class="n">With interactions</th><th class="n">95 % limits</th>') + '</tr></thead><tbody>'
      + rows.map(r => '<tr><td>' + short(r.input_label) + '</td>' + (mo ? [r.mu, r.mu_star, r.sigma].map(v => '<td class="n">' + dv(v) + '</td>').join('') : '<td class="n">' + fmt(r.first, 2) + '</td><td class="n">' + fmt(r.total, 2) + '</td><td class="n">' + fmt(r.total_lo, 2) + ' to ' + fmt(r.total_hi, 2) + '</td>') + '</tr>').join('') + '</tbody></table></div>'
      + '<div class="hint">' + (mo ? 'Change of the result over the whole range of one input. A spread as large as the mean means that the effect depends on the other inputs.' : 'Share of the variance over the ranges.') + ' ' + H(d.label.split('. ').slice(1).join('. ')) + '</div>' + d.notes.map(n => '<div class="hint">' + tx(n) + '</div>').join('') + '</div></div>';
    h += '<div class="xyt">' + cap('stated-ranges', 'Ranges used', d.n_runs + ' analyses, ' + d.n_failed + ' failed') + ranges(d) + '</div>';
    return h;
  };
  const runGlobal = async () => {
    const v = engine.s.v; Object.assign(R, { busy: true, err: '', d: null }); render();
    try { R.d = await engine.run('global_sensitivity', { method: R.method, outputs: ['T_wg_max_K', 'T_coolant_out_K', 'jacket_dp_bar'].concat(engine.cfg.feed ? ['pressure_margin_bar'] : []) }); R.v = v; } catch (e) { R.err = e.message; } R.busy = false; render();
  };

  /* ---- fast what-if ---- */
  const START = ['of', 'pc', 'channel_height'];
  const now = n => { const c = engine.cfg, k = (c.cooling || [])[0] || {}; return { pc: c.operating.pc / 1e5, of: c.operating.of, eta_cstar: c.operating.eta_cstar, thrust: c.chamber.thrust, channel_width: (k.width || {}).throat * 1e3, channel_height: (k.height || {}).throat * 1e3, n_channels: k.n_channels, liner_thickness: (k.wall || {}).throat * 1e3, roughness: k.ra == null ? null : k.ra * 1e6, coolant_T_in: k.T_in, gas_scale: (c.gas_side || {}).scale == null ? 1 : c.gas_side.scale, delivery_pressure: c.feed ? c.feed.p_fuel_delivery / 1e5 : null }[n]; };
  C.sensNow = now;
  const span = n => { const x = now(n), w = n === 'coolant_T_in' ? 0.05 : n === 'eta_cstar' ? 0.05 : 0.2; return n === 'n_channels' ? [Math.max(2, Math.round(x * 0.8)), Math.round(x * 1.2)] : [+sig(x * (1 - w), 3), +sig(x * (1 + w), 3)]; };
  const usable = n => { const x = now(n); return typeof x === 'number' && isFinite(x) && x > 0; };
  const pageFast = () => {
    const m = meta(), no = none(); if (no) return '<div class="xyt">' + cap('surrogate', 'Fast what-if') + '<div class="cbd">' + no + '</div></div>'; if (!m) return C.waitBox('Loading the list of inputs', 'lines');
    if (!F.rows) F.rows = Object.fromEntries(START.filter(usable).map(n => [n, span(n)]));
    const s = F.m, old = s && F.v !== engine.s.v, names = m.inputs.filter(i => usable(i.name));
    let h = '<div class="xyt">' + cap('surrogate', 'Fast what-if', 'a surface fitted to the cooling march, read as you move an input') + '<div class="cbd" style="overflow-x:auto"><table class="q mt" style="table-layout:auto"><tr class="gh"><th>Input</th><th class="n">Now</th><th class="n">Low</th><th class="n">High</th></tr>' + names.map(i => { const r = F.rows[i.name]; return '<tr><td class="sy"><label><input type="checkbox" data-fsel="' + i.name + '"' + (r ? ' checked' : '') + '> ' + short(i.label) + (un(i.unit) ? ', ' + H(un(i.unit)) : '') + '</label></td><td class="n">' + f4(uv(i.unit, now(i.name))) + '</td>' + [0, 1].map(e => '<td class="n">' + (r ? '<input data-frng="' + i.name + ':' + e + '" size="5" style="width:4.5em" inputmode="decimal" aria-label="' + short(i.label) + (e ? ', high' : ', low') + '" value="' + sig(uv(i.unit, r[e]), 6) + '">' : '') + '</td>').join('') + '</tr>'; }).join('') + '</table>'
      + '<div class="act"><button class="bt def" id="fs-run"' + (F.busy ? ' disabled' : '') + '>Make the surface</button></div><div class="hint">It predicts the hot wall, the highest heat flux, the coolant outlet temperature, the jacket pressure drop, the fuel pressure to spare and the ideal Isp. Each comes with its largest error at points that were left out of the fit.</div>' + (C.plan ? '<div class="vx plan">' + C.plan.fast() + '</div>' : '') + (F.busy ? prog('surrogate') : '') + (F.err ? bad(F.err) : '') + (old ? warn('The design changed since the surface was made. Make it again.') : '') + '</div></div>';
    if (!s || old) return h;
    h += '<div class="xyt">' + cap('surrogate', 'Read the surface', s.n_fitted + ' fitted and ' + s.n_held_out + ' held-out points' + (s.n_failed ? ', ' + s.n_failed + ' failed' : '') + ', ' + s.stations + ' stations along the engine') + '<div class="cbd">' + s.inputs.map(i => '<div class="rowf"><label for="fs-' + i.name + '">' + short(i.label) + '</label><input type="range" id="fs-' + i.name + '" data-fat="' + i.name + '" min="' + i.lo + '" max="' + i.hi + '" step="' + (i.integer ? 1 : (i.hi - i.lo) / 200) + '" value="' + F.at[i.name] + '"><b data-fval="' + i.name + '">' + f4(uv(i.unit, F.at[i.name])) + ' ' + H(un(i.unit)) + '</b></div>').join('')
      + '<div id="fs-ans">' + answer() + '</div><div class="act"><button class="bt sm" id="fs-use">Use these inputs and calculate</button></div></div></div>'; return h;
  };
  const answer = () => {
    const a = F.ans, s = F.m; if (!a) return '';
    return (a.checked ? '' : warn('Not checked: ' + a.why + '.')) + '<div style="overflow-x:auto"><table class="dt"><thead><tr><th>Result</th><th class="n">Surface</th><th class="n">Largest held-out error</th><th></th></tr></thead><tbody>' + Object.keys(a.values).map(k => { const v = a.values[k]; return '<tr><td>' + H(v.label) + '</td><td class="n"><b>' + f4(uv(v.unit, v.value)) + '</b> ' + H(un(v.unit)) + '</td><td class="n">' + sig(ud(v.unit, v.error), 2) + ' ' + H(un(v.unit)) + '</td><td>' + H(C.unitText(v.word)) + '</td></tr>'; }).join('') + '</tbody></table></div><div class="hint">' + H(s.label) + '</div>';
  };
  const runFast = async () => {
    const v = engine.s.v; Object.assign(F, { busy: true, err: '', m: null, ans: null }); render();
    try { const d = await engine.run('surrogate', { ranges: F.rows }); F.m = d.model; F.ans = d.answer; F.at = Object.assign({}, d.answer.at); F.v = v; } catch (e) { F.err = e.message; } F.busy = false; render();
  };
  const ask = async () => { const n = ++F.seq; await new Promise(r => setTimeout(r, 120)); if (n !== F.seq) return; try { const d = await engine.run('surrogate', { model: F.m, at: F.at }); if (n === F.seq) { F.ans = d.answer; const h = q('#fs-ans'); if (h) h.innerHTML = answer(); } } catch (e) { if (n === F.seq && !e.superseded) { F.ans = null; const h = q('#fs-ans'); if (h) h.innerHTML = bad(e.message); } } };
  const patchOf = () => { const p = {}, c = engine.cfg.cooling[0]; for (const i of F.m.inputs) { const n = i.name, x = F.at[n]; if (Math.abs(x - now(n)) <= 1e-9 * Math.abs(x)) continue;
    const st = { channel_width: 'width', channel_height: 'height', liner_thickness: 'wall' }[n]; if (st) { const f = x / now(n), o = JSON.parse(JSON.stringify(c[st])); ['chamber', 'throat', 'exit'].forEach(k => { o[k] *= f; }); if (o.points) o.points = o.points.map(a => [a[0], a[1] * f]); p['cooling.0.' + st] = o; }
    else p[{ pc: 'operating.pc', of: 'operating.of', eta_cstar: 'operating.eta_cstar', thrust: 'chamber.thrust', n_channels: 'cooling.0.n_channels', roughness: 'cooling.0.ra', coolant_T_in: 'cooling.0.T_in', gas_scale: 'gas_side.scale', delivery_pressure: 'feed.p_fuel_delivery' }[n]] = x * ({ pc: 1e5, roughness: 1e-6, delivery_pressure: 1e5 }[n] || 1); } return p; };

  /* ---- pages ---- */
  const PG = { 'st:ranges': pageGlobal, 'st:fast': pageFast }, pid = () => A.tab === 'studies' && A.emb && PG[A.emb.page] ? A.emb.page : null;
  const render = () => {
    const id = pid(), nat = q('#nat'), c = q('#content'); if (!id || !nat) return; const ae = document.activeElement; if (ae && nat.contains(ae) && ae.tagName === 'INPUT' && ae.type !== 'checkbox') return;
    const st = c.scrollTop; C.clearCharts(); nat.innerHTML = '<div class="natpage" style="--mod:var(--a-neutral)">' + PG[id]() + '</div>'; c.scrollTop = st; const on = (s, e, f) => { const x = q(s, nat); if (x) x[e] = f; };
    on('#gs-m', 'onchange', e => { R.method = e.target.value; }); on('#gs-run', 'onclick', runGlobal); on('#gs-o', 'onchange', e => { R.out = e.target.value; render(); });
    qa('[data-fsel]', nat).forEach(i => i.onchange = () => { const n = i.dataset.fsel; if (i.checked && Object.keys(F.rows).length >= 5) { F.err = 'Choose 5 inputs or fewer.'; } else { F.err = ''; if (i.checked) F.rows[n] = span(n); else delete F.rows[n]; } render(); });
    qa('[data-frng]', nat).forEach(i => i.onchange = () => { const [n, e] = i.dataset.frng.split(':'), v = C.qty((A.senMeta.inputs.find(z => z.name === n) || {}).unit).from(num(i.value)); if (!(isNum(v) && v > 0)) { i.classList.add('bad'); return; } i.classList.remove('bad'); F.rows[n][+e] = v; });
    on('#fs-run', 'onclick', runFast); qa('[data-fat]', nat).forEach(i => i.oninput = () => { F.at[i.dataset.fat] = +i.value; const m = F.m.inputs.find(z => z.name === i.dataset.fat), b = q('[data-fval="' + i.dataset.fat + '"]', nat); if (b) b.textContent = f4(uv(m.unit, +i.value)) + ' ' + un(m.unit); ask(); });
    on('#fs-use', 'onclick', () => { const p = patchOf(); if (Object.keys(p).length) { engine.edit(p); C.noteChange(); C.log('Inputs of the fast what-if are in the design. The cooling march runs.', 'k'); } });
  };
  Object.keys(PG).forEach(p => { C.natPages[p] = { title: 'Studies', enter: () => { }, mount: () => { meta(); render(); }, after: () => render() }; });
  const i0 = ST.STUDIES.findIndex(x => x.id === 'ST.sens');
  ST.STUDIES.splice(i0 + 1, 0, { id: 'ST.ranges', label: 'Stated ranges', emb: 'st:ranges' }, { id: 'ST.fast', label: 'Fast what-if', emb: 'st:fast' });
  setInterval(() => { if (pid() && (R.busy || F.busy)) render(); }, 1000);
  ['tier1', 'edit'].forEach(e => engine.on(e, () => { if (pid()) setTimeout(render, 50); }));
})(CAE);
