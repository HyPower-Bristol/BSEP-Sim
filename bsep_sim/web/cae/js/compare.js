// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: a second design beside the open one on every branch page. It is a kept version, the best design of a study or the design before a change that is being tried.
   The views of the branch (js/views.js) then draw both: the open one solid, the other one as a dashed outline, or side by side. The bar above the views lists the inputs
   that differ and the main results of both, and takes either with one click. Every number is a full solve of the server (tier 1 and 2), and one that is still being solved says so.
   Results, Compare designs is the long form of the same table, for any number of designs.

   C.compare.set({ name, cfg })   compares with a whole config          C.compare.off()
   C.compare.model()              the other design as CAE.model, or null     C.compare.name(), C.compare.side() */
(function (C) {
  const { A, H, q } = C, GL_ = C.GL; let X = null, side = false, diff = { k: '', rows: null }, open = false;
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b), arr = c => { c = JSON.parse(JSON.stringify(c)); if (c.cooling && !Array.isArray(c.cooling)) c.cooling = [c.cooling]; return c; };
  /* server tasks of the other design, asked once each */
  const taskOf = x => (id, name, params, o) => {
    const k = name + JSON.stringify(params || {}); let t = x.tasks[k]; if (t) return t; if (!(o && o.run)) return null; t = x.tasks[k] = { busy: true, d: null, err: null, name, id, params };
    api('POST', '/api/task/' + name, { config: engine.noFault(x.cfg), params: params || {} }).then(d => { t.d = d; }, e => { t.err = C.shortMsg ? C.shortMsg(e.message) : e.message; }).then(() => { t.busy = false; if (X === x) C.views.draw(); }); return t;
  };
  const P = C.compare = {
    model: () => (X && X.m) || null, name: () => (X ? X.name : ''), side: () => side, now: () => X,
    async set(o) {
      const x = X = { name: o.name, cfg: arr(o.cfg), trying: !!o.trying, tasks: {}, busy: true }; diff.k = ''; bar();
      const build = () => { x.m = C.modelOf(x.cfg, x.t1, x.t2 || null); x.m.task = taskOf(x); Object.defineProperty(x.m, 'ranges', { get: () => C.model && C.model.ranges });      /* one colour scale for both */
        A.ghost = { x: x.t1.geometry.contour_x_mm, r: x.t1.geometry.contour_r_mm, label: x.name }; C.drawView(); };
      try {
        const b = { config: engine.noFault(x.cfg) }; x.t1 = await api('POST', '/api/tier1', b); if (X !== x) return; build();
        if (x.t1.circuits.length) { x.t2 = await api('POST', '/api/tier2', Object.assign({ options: { hand_checks: false } }, b)); if (X !== x) return; }
      } catch (e) { x.err = e.message; }
      x.busy = false; if (X === x && x.t1) build(); else if (X === x) bar();
    },
    off() { X = null; A.ghost = null; C.drawView(); },
    /* keep the design as it is now, then change it: the kept one stays on the page as the outline */
    tryChange() { P.set({ name: 'Before the change', cfg: keep('Before a change'), trying: true }); },
    /* the other design becomes the open one. The open one is kept first, and stays on the page as the one that is compared */
    take() { if (!X) return; const x = X, mine = keep(x.trying ? 'Tried change' : 'Before ' + x.name); C.useStudyDesign(JSON.parse(JSON.stringify(x.cfg)), x.name, 'compare'); if (x.trying) P.off(); else P.set({ name: 'Yours before ' + x.name.replace(/^Yours before /, ''), cfg: mine }); }
  };
  const keep = label => { const v = A.versions.find(y => same(y.cfg, engine.cfg)); if (v) return v.cfg; C.keepVersion(label, 'compare'); return A.versions[A.versions.length - 1].cfg; };

  /* ================================================================ the bar ================================================================ */
  const MAIN = ['Thrust the throat is sized for', 'Sea-level Isp, s', 'Peak hot wall, as held to the limit', 'Hot-wall margin to the limit', 'Coolant outlet', 'Jacket pressure drop', 'Spare fuel pressure'];
  const val = (v, k, dp) => (v == null ? '-' : k === 'S' ? H(String(v).replace(/_/g, ' ')) : k ? fmt(KIND[k].to(v), dp) + ' <span class="u">' + ku(k) + '</span>' : fmt(v, dp)), get = (f, r) => { try { return f(r); } catch (e) { return null; } };
  const input = (path, v) => { const m = meta(path) || {}, k = typeof v === 'number' ? unitOfSchema(m) : ''; return v == null ? 'not set' : typeof v === 'boolean' ? (v ? 'on' : 'off') : typeof v !== 'number' ? H(CHOICE_WORDS[v] || String(v).replace(/_/g, ' ')) : k ? sig(KIND[k].to(v), 4) + ' <span class="u">' + ku(k) + '</span>' : sig(v, 4) + (m.display_unit ? ' <span class="u">' + H(m.display_unit) + '</span>' : ''); };
  const readDiff = () => { const k = engine.key() + X.name; if (diff.k === k) return; diff.k = k; const x = X; clearTimeout(diff.t); diff.t = setTimeout(() => api('POST', '/api/design-diff', { a: engine.noFault(engine.cfg), b: engine.noFault(x.cfg) }).then(d => { if (X === x && diff.k === k) { diff.rows = d.rows.filter(r => r.path !== 'name'); diff.err = null; bar(); } }, e => { if (diff.k === k) { diff.rows = null; diff.err = e.message; bar(); } }), 200); };
  const table = () => {
    readDiff(); const late1 = engine.stale1(), late2 = engine.stale2(), wait = '<span class="hint">calculating</span>', me = { t1: engine.s.t1, t2: engine.s.t2, cfg: engine.cfg }, it = { t1: X.t1, t2: X.t2, cfg: X.cfg }, rows = diff.rows || [];
    const head = t => '<tr class="gh"><th>' + t + '</th><th class="n">This design</th><th class="n o">' + H(X.name) + '</th><th class="n">Change</th></tr>';
    const col = C.cmpRows.filter(r => MAIN.includes(r[0])).map(([n, f, k, dp, x]) => { const two = /t2/.test(f), late = two ? late2 : late1, a = late ? null : get(f, me), b = get(f, it), lb = b == null && X.busy; if (a == null && b == null && !late && !lb) return null; return [n, late ? wait : val(a, k, dp) + (x && a != null ? get(x, me) || '' : ''), lb ? wait : val(b, k, dp) + (x && b != null ? get(x, it) || '' : ''), a == null || b == null ? '' : sgn(k && k !== 'dT' ? KIND[k].to(a) - KIND[k].to(b) : a - b, dp)]; }).filter(Boolean);
    const line = (t, i, c) => '<tr><td class="' + (c || '') + '">' + t + '</td>' + col.map(r => '<td class="n ' + (c || '') + '">' + r[i] + '</td>').join('') + '</tr>', res = '<table class="dt"><tr class="gh"><th></th>' + col.map(r => '<th class="n">' + r[0] + '</th>').join('') + '</tr>' + line('This design', 1) + line(H(X.name), 2, 'o') + line('Change', 3) + '</table>';
    const inp = rows.slice(0, 10).map(r => '<tr><td>' + H(labelOf(r.path, meta(r.path))) + '</td><td class="n">' + input(r.path, r.a) + '</td><td class="n o">' + input(r.path, r.b) + '</td><td class="n">' + (typeof r.a === 'number' && typeof r.b === 'number' && r.b ? sgn(100 * (r.a - r.b) / Math.abs(r.b), 1) + ' %' : '') + '</td></tr>').join('');
    return '<div class="vxct">' + res + (open ? '<table class="dt">' + head('Inputs that differ') + (diff.err ? '<tr><td colspan="4">' + H(diff.err) + '</td></tr>' : !diff.rows ? '<tr><td colspan="4">' + wait + '</td></tr>' : inp || '<tr><td colspan="4">' + (X.trying ? 'Nothing changed yet. Change any input, and the views and values follow.' : 'Every input is the same.') + '</td></tr>') + (rows.length > 10 ? '<tr><td colspan="4">and ' + (rows.length - 10) + ' more</td></tr>' : '') + '</table>' : '') + '</div>' + (X.err ? '<div class="hint">' + GL_.fail + ' ' + H(X.name) + ' has no result: ' + H(X.err) + '</div>' : open ? '<div class="hint">Both designs are solved in full at the steady point. Strength, start-up and the other runs of their own are not part of this table.</div>' : '');
  };
  const options = () => A.versions.map(v => ['v' + v.n, 'V' + v.n + ': ' + v.label]).concat((C.studyBests ? C.studyBests() : []).map((b, i) => ['b' + i, b.name]));
  const bar = P.bar = () => {
    const tl = q('#top>.topl'), n = C.nodeNow && C.nodeNow(), on = tl && n && !n.res && !(C.branchView(n.id) || {}).own && A.mode === 'design' && !A.emb && C.model && !(C.gated && C.gated(n.id)) && A.stage !== 'home'; let el = q('#vxcmp'); if (!on) { if (el) el.remove(); return; }
    if (!el) { el = document.createElement('div'); el.id = 'vxcmp'; } const vx = q('#vx'), up = q('.lcol', tl) ? q('#vp') : q('#top'); if (vx ? vx.previousElementSibling !== el : up.nextElementSibling !== el) { if (vx) vx.before(el); else up.after(el); }
    const B = (k, t, c) => '<button class="bt sm' + (c ? ' def' : '') + '" data-vc="' + k + '">' + t + '</button>';
    const T = X ? table() : '', h = '<div class="act"><b>Compare</b>' + (X ? '<span class="vxk"><i></i>This design</span><span class="vxk o"><i></i>' + H(X.name) + '</span><span class="seg">' + [['over', 'Overlay'], ['side', 'Side by side']].map(([k, t]) => '<button data-vc="' + k + '" class="' + ((k === 'side') === side ? 'on' : '') + '">' + t + '</button>').join('') + '</span>' + B('keep', X.trying ? 'Keep the change' : 'Keep this design', 1) + B('take', X.trying ? 'Go back' : 'Use ' + H(X.name)) + B('more', (open ? 'Hide the inputs' : 'Inputs that differ') + (!open && diff.rows ? ' (' + diff.rows.length + ')' : '')) + B('full', 'Compare designs')
      : '<select id="vcSel" aria-label="Design to compare with"><option value="">Pick a design</option>' + options().map(o => '<option value="' + o[0] + '">' + H(o[1]) + '</option>').join('') + '</select>' + B('ver', 'Keep this version') + B('try', 'Try a change') + '<span class="hint">' + H(P.said || 'Your design against an optimised one or an earlier one' + (vx ? ', in the views below' : '')) + '</span>') + '</div>' + (X ? T : '');
    if (el._h !== h && !el.contains(document.activeElement && document.activeElement.id === 'vcSel' ? document.activeElement : null)) { el._h = h; el.innerHTML = h; }
  };
  document.addEventListener('change', e => { if (e.target.id !== 'vcSel' || !e.target.value) return; const k = e.target.value, i = +k.slice(1); e.target.blur(); if (k[0] === 'v') { const v = A.versions[i]; P.set({ name: 'V' + v.n + ', ' + v.label, cfg: v.cfg }); } else { const b = C.studyBests()[i]; P.set({ name: b.name, cfg: b.cfg }); } });
  document.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-vc]'), k = b && b.dataset.vc; if (!k) return; P.said = '';
    if (k === 'over' || k === 'side') { side = k === 'side'; C.views.draw(); } else if (k === 'keep') P.off(); else if (k === 'take') P.take(); else if (k === 'try') P.tryChange(); else if (k === 'more') { open = !open; bar(); } else if (k === 'full') C.openNode('R.4');
    else if (k === 'ver') { const had = A.versions.find(y => same(y.cfg, engine.cfg)); if (had) P.said = 'This design is already kept as V' + had.n + '.'; else { C.keepVersion('Kept by hand', 'compare'); P.said = 'Kept as V' + (A.versions.length - 1) + '.'; } bar(); }
  });
  engine.on('load', d => { if (!(d && d.saved)) { X = null; side = false; } });
  const dr = C.views.draw; C.views.draw = () => { dr(); bar(); };
})(CAE);
