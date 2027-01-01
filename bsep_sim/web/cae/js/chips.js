// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: what a Range, Limit or Target chip does on its own stage page. Range: the design worked at each value of the span (task st_range).
   Limit: the value now against the span, and a Fail on the stage when it is outside. Target: the value now against the aim.
   The pure part (values of a span, limit check) is tested in node by tests/test_chips.py. */
(function (root) {
  const P = {};
  /* n values from lo to hi; whole numbers without repeats for a whole-number input */
  P.rangeValues = (lo, hi, n, int) => {
    const v = Array.from({ length: Math.max(2, n || 5) }, (_, i) => lo + (hi - lo) * i / Math.max(1, (n || 5) - 1));
    return int ? [...new Set(v.map(Math.round))] : v.map(x => +x.toPrecision(8));
  };
  P.outside = (v, min, max) => typeof v === 'number' && ((min != null && v < min * (1 - 1e-9) - 1e-12) || (max != null && v > max * (1 + 1e-9) + 1e-12));
  /* the value a Limit or Target chip is held against (SI). s: engine.s, fresh1 and fresh2: the tiers answer the inputs on the screen. null while a
     calculation runs, and after one that was refused: a number of the design before is no answer for this one */
  const MEASURED = P.MEASURED = { 'limit:T_wg_max': 'T_wg_max', 'solved:fuel_p_margin': 'fuel_p_margin', 'solved:jacket_dp': 'jacket_dp' };
  const PRINTED = { 'limit:rib_min': 'min_rib', 'limit:roof_min': 'min_roof_deg', 'limit:channel_min': 'min_channel', 'limit:liner_min': 'min_liner' };
  P.measured = (key, r, s, fresh1, fresh2, input) => {
    const t1 = fresh1 ? s.t1 : null, t2 = fresh2 ? s.t2 : null, of = (o, k) => (o && typeof o[k] === 'number' ? o[k] : null);
    if (MEASURED[key]) return of(t2 && t2.summary, MEASURED[key]);
    if (PRINTED[key]) return of(t1 && t1.circuits[0] && t1.circuits[0].printability, PRINTED[key]);
    return r.perf ? of(t1 && t1.perf, r.perf) : input(r);
  };
  /* what the Range table says when results are missing: the reason of each row, once, with the values it holds for */
  /* the same reason at another temperature is one line, with the lowest and the highest of them */
  P.rangeNotes = rows => {
    const by = new Map(), T = /T = (\d+(?:\.\d+)?) K/;
    rows.forEach(x => (x.notes || []).forEach(n => { const k = n.replace(T, 'T'), g = by.get(k) || { text: n, at: [], T: [] }, m = T.exec(n); g.at.push(x.x); if (m) g.T.push(m[1]); by.set(k, g); }));
    return [...by.values()].map(g => { const t = g.T.sort((a, b) => a - b), lo = t[0], hi = t[t.length - 1]; return { text: lo === hi ? g.text : g.text.replace(T, 'T = ' + lo + ' to ' + hi + ' K'), all: g.at.length === rows.length, at: g.at }; });
  };
  /* the pressure parts (proof, burst, buckling, creep) count only once their check has run for the inputs on the screen: before that, and after an edit,
     the Structure stage says so and does not go back to the wall screen alone */
  P.pressureParts = (stress, surv, held) => {
    if (!stress || !stress.summary || (held || []).some(r => /^Pressure parts NOT CHECKED/.test(r.text))) return null;
    if (!surv) return { st: 'warn', text: 'Pressure parts NOT CHECKED: no result of the survival checks yet' };
    return surv.assessed === false ? { st: 'warn', text: 'Pressure parts NOT CHECKED: ' + (surv.why || 'the survival checks gave no result') } : null;
  };
  /* does a result change over the range: a difference in the last digits of the arithmetic is none (it also gave the chart an axis with no end of ticks) */
  P.moves = v => { const n = v.filter(x => typeof x === 'number'); return n.length < v.length ? new Set(v).size > 1 : Math.max(...n) - Math.min(...n) > 1e-9 * Math.max(...n.map(Math.abs)); };
  /* free inputs (Range) against targets, for the chips in use: { free, targets, limits, text }. The study methods take them as in studies.js: a sweep and
     the optimiser need a free input, Solve to a target needs one of each. can: the input is a number and the target is one that Solve takes */
  P.count = (states, can = true) => {
    const n = s => states.filter(x => x === s).length, free = n('range'), targets = n('target'), limits = n('limit'), many = (k, w) => k + ' ' + w + (k === 1 ? '' : 's');
    const text = !free && !targets ? 'Every input is fixed: one design.' : targets > free ? 'Give ' + many(targets - free, 'more input') + ' a Range, or make a target a limit.'
      : !targets ? 'Sweep the free ' + (free === 1 ? 'input' : 'inputs') + ', or optimise for a goal.' : free === 1 ? (can ? 'Solve to a target can run.' : 'Solve to a target needs a Range on a number, and its Target on the hot wall, the spare fuel pressure or the jacket pressure drop.') : free > targets ? 'More free inputs than targets: fix ' + (free - targets) + ', or optimise for a goal.' : 'Solve to a target takes one free input and one target at a time.';
    return { free, targets, limits, head: many(free, 'free input') + ', ' + many(targets, 'target') + ', ' + many(limits, 'limit'), text };
  };
  if (typeof module !== 'undefined' && module.exports) { module.exports = P; return; }

  const C = root.CAE, { q, H, A, wk, cap, SY } = C;
  const strip = s => String(s == null ? '' : s).replace(/<[^>]+>/g, '');
  const measured = (key, r) => key === 'limit:T_wg_max' && C.cases && C.cases.transient() ? C.cases.peak() : P.measured(key, r, engine.s, !engine.stale1(), !engine.stale2(), x => { const v = C.rowVal(x); return v == null && x.def != null ? x.def : v; });

  /* every chip of one stage, with the value now (SI) */
  C.chipsOf = stage => Object.keys(A.vars || {}).map(key => {
    const v = A.vars[key]; if (v.stage !== stage) return null;
    const r = (C.ROWS[stage] || []).find(x => C.rowKeyOf(x) === key); if (!r || (r.hide && r.hide()) || (v.state === 'range' && !C.canRange(r))) return null;
    return { key, v, r, now: measured(key, r) };
  }).filter(Boolean);

  /* the count over every stage, live */
  C.chipCount = () => {
    const use = Object.keys(A.vars || {}).map(k => ({ k, v: A.vars[k], r: (C.ROWS[A.vars[k].stage] || []).find(x => x.k === A.vars[k].k) })).filter(({ v, r }) => r && !(r.hide && r.hide()) && (v.state !== 'range' || C.canRange(r)));
    const can = use.every(({ k, v, r }) => (v.state === 'range' ? r.type !== 'choice' : v.state !== 'target' || C.solvable(k)));
    const c = P.count(use.map(x => x.v.state), can); return '<div class="hint chipcount"><b>' + c.head + '</b> in this design. ' + c.text + '</div>';
  };

  /* limit chips that are exceeded, for the stage status and the banner */
  C.chipFails = () => {
    const out = {};
    C.ROWS && Object.keys(C.ROWS).forEach(stage => C.chipsOf(stage).forEach(c => {
      if (c.v.state !== 'limit' || !P.outside(c.now, c.v.min, c.v.max)) return;
      const u = C.rowUnitOf(c.r), f = x => C.chipText(c.r, x) + (u ? ' ' + u : '');
      (out[stage] = out[stage] || []).push({ st: 'fail', key: c.key, text: strip(c.r.lab) + ' ' + f(c.now) + ' outside your limit ' + (flips(c.r) ? (c.v.max != null ? 'from ' + f(c.v.max) + ' ' : '') + (c.v.min != null ? 'up to ' + f(c.v.min) : '') : (c.v.min != null ? 'from ' + f(c.v.min) + ' ' : '') + (c.v.max != null ? 'up to ' + f(c.v.max) : '')) });
    }));
    return out;
  };

  const flips = r => !!(KIND[C.rowKindOf(r)] || {}).flip;
  /* the roof angle comes from horizontal, and is shown as overhang from vertical */
  const columns = d => d.columns.map(k => (k.key === 'roof' ? Object.assign({}, k, { label: 'Largest overhang from vertical', kind: 'Ov' }) : k));
  C.rangeColumns = columns;
  const rangeTask = c => {
    const r = c.r, paths = r.core ? [CORE[r.core].path] : r.multi ? r.multi : [r.path || r.rp];
    const values = r.type === 'choice' ? (c.v.choices || C.rangeChoices(r).map(x => x[0])) : P.rangeValues(c.v.min, c.v.max, c.v.n || 5, r.int);
    return C.task('range:' + c.key, 'st_range', { paths, values, stage: c.v.stage }, { run: true, label: 'Range of ' + strip(r.lab), stage: c.v.stage });
  };

  const rangeHTML = (c, i) => {
    const t = rangeTask(c), head = '<div class="sub2">' + (c.r.wk ? wk(c.r.wk, c.r.lab + ' over its range') : c.r.lab + ' over its range') + '</div>';
    if (!t || !t.d) return head + (t && t.err ? '<div class="empty">' + H(t.err) + '</div>' : C.progBox('st_range', 'Range of ' + strip(c.r.lab)));
    const d = Object.assign({}, t.d, { columns: columns(t.d) }), word = x => (c.r.type === 'choice' ? H(String(x).replace(/_/g, ' ')) : C.chipText(c.r, x)), unit = k => (KIND[k.kind] ? ku(k.kind) : k.kind === 'deg' ? '°' : k.kind);
    const val = (k, v, x) => (v == null ? '-' : k.dp == null ? kd(k.kind, v) : fmt(to(k, v), k.dp)) + (k.key === 'T_wg' && x.wall ? ' <span class="rg fail">' + (x.wall === 'melting' ? 'above melting at ' + kd('T', x.melt_K, 0) : 'over the limit of ' + kd('T', x.limit_K, 0)) + '</span>' : '');
    const table = '<div class="scrolly"><table class="dt rgt"><thead><tr><th>' + c.r.lab + (C.rowUnitOf(c.r) ? ', ' + H(C.rowUnitOf(c.r)) : '') + '</th>' + d.columns.map(k => '<th class="n">' + H(k.label) + (unit(k) ? ', ' + H(unit(k)) : '') + '</th>').join('') + '</tr></thead><tbody>'
      + d.rows.map(x => '<tr><td>' + word(x.x) + '</td>' + (x.error ? '<td colspan="' + Math.max(1, d.columns.length) + '">' + H(C.shortMsg(CAE_FIX.plain(x.error))) + '</td>' : d.columns.map(k => '<td class="n">' + val(k, x[k.key], x) + '</td>').join('')) + '</tr>').join('') + '</tbody></table></div>';
    const ok = d.rows.filter(x => !x.error), flat = ok.length > 1 && !d.columns.some(k => P.moves(ok.map(x => x[k.key])));
    const notes = P.rangeNotes(ok).map(n => '<div class="hint rgn">' + (n.all ? '' : 'At ' + n.at.map(word).join(', ') + (C.rowUnitOf(c.r) ? ' ' + H(C.rowUnitOf(c.r)) : '') + ': ') + H(C.unitText(CAE_FIX.plain(n.text))) + '</div>').join('');
    return head + (d.columns.length || ok.length < d.rows.length ? table : '') + notes + (c.r.type === 'choice' || flat ? '' : '<div class="rgc" data-rgc="' + i + '"></div>')
      + '<div class="hint">' + (flat && d.columns.length && !notes ? 'No listed result depends on this input over the range.' : !d.columns.length ? '' : ['combustion', 'nozzle'].includes(c.v.stage) ? (d.throat_held ? 'Throat held.' : 'Thrust held, the throat is re-sized at each value.') : '') + '</div>';
  };
  const to = (k, v) => (KIND[k.kind] ? KIND[k.kind].to(v) : v);
  /* the hot wall where it is listed and moves, else the first result that moves. C.chart takes kelvin and converts it. */
  const drawRange = (c, host) => {
    const t = A.tk['range:' + c.key]; if (!host || !t || !t.d) return;
    const rows = t.d.rows.filter(x => !x.error), moves = columns(t.d).filter(k => rows.every(r => r[k.key] != null) && P.moves(rows.map(r => r[k.key]))); if (rows.length < 2 || !moves.length) return;
    const y = moves.find(k => k.key === 'T_wg') || moves[0], k = C.rowKindOf(c.r), x = rows.map(r => (k ? KIND[k].to(r.x) : r.x)), u = KIND[y.kind] ? ku(y.kind) : y.kind === 'deg' ? '°' : y.kind;
    const lim = y.key === 'T_wg' && t.d.limit_K ? { y: t.d.limit_K, label: 'Limit ' + kd('T', t.d.limit_K) + ' ' + ku('T') } : null;
    C.chart(host, { h: 130, series: [{ n: y.label, c: y.key === 'T_wg' ? '--s2' : '--s1', x, y: rows.map(r => (y.kind === 'T' ? r[y.key] : to(y, r[y.key]))) }], unit: u, dec: y.dp == null ? undefined : y.dp, limit: lim, xlab: strip(c.r.lab) + (C.rowUnitOf(c.r) ? ', ' + C.rowUnitOf(c.r) : ''), tipTitle: v => sig(v, 4) });
  };

  const checkRow = c => {
    const f = v => (v == null ? '-' : C.chipText(c.r, v)), lim = c.v.state === 'limit';
    const k = C.rowKindOf(c.r), to = v => (k ? KIND[k].to(v) : v), gap = (a, b) => sig(Math.abs(to(a) - to(b)), 3);      /* a difference: in °C the offset must cancel */
    const span = lim ? C.chipSpan(c.r, c.v) : f(c.v.value);
    const verdict = c.now == null ? '<span class="rg idle">no value yet</span>' : lim ? (P.outside(c.now, c.v.min, c.v.max) ? '<span class="rg fail">Outside</span>' : '<span class="rg pass">Within</span>')
      : '<span class="rg idle">' + ((c.now >= c.v.value) !== flips(c.r) ? 'Above' : 'Below') + ' by ' + gap(c.now, c.v.value) + '</span>';
    const u = C.rowUnitOf(c.r);
    return '<tr><td class="sy">' + c.r.lab + (u ? ', ' + H(u) : '') + '</td><td>' + (lim ? 'Limit' : 'Target') + '</td><td class="n">' + span + '</td><td class="n">' + f(c.now) + '</td><td>' + verdict + '</td><td>' + (!lim && MEASURED[c.key] ? '<button class="bt sm" data-solvefor="1">Solve for it</button>' : '') + '</td></tr>';
  };

  C.chipCard = () => {
    const bd = q('#body'); if (!bd) return; let card = q('#sec-range');
    const br = C.nodeNow && C.nodeNow(), v = br && C.branchView(br.id);      /* a branch page lists the chips of its own inputs. The pages with an optimiser show their ranges and limits themselves */
    const list = A.mode === 'design' && !A.emb ? C.chipsOf(A.stage).filter(c => !v || (v.rows.includes(c.r.k) && (v.own ? c.v.state === 'target' : br.id !== '3.3/best'))) : [];
    if (!list.length) { if (card) card.remove(); return; }
    if (!card) {
      card = document.createElement('div'); card.id = 'sec-range'; card.className = 'xyt';
      const col = q('#content .lcol'); if (col) col.prepend(card); else bd.prepend(card);
      card.innerHTML = cap('chip-states', 'Range, limits and targets', '') + '<div class="cbd"><div id="rgBody"></div></div>';
    }
    const ranges = list.filter(c => c.v.state === 'range'), checks = list.filter(c => c.v.state !== 'range');
    const html = C.chipCount() + ranges.map(rangeHTML).join('') + (checks.length ? '<div class="scrolly"><table class="dt rgt"><thead><tr><th>Quantity</th><th>Chip</th><th class="n">Set</th><th class="n">Now</th><th></th><th></th></tr></thead><tbody>' + checks.map(checkRow).join('') + '</tbody></table></div>' : '');
    const body = q('#rgBody', card); if (body._html === html && !(card.offsetParent && ranges.length && !q('[data-rgc] svg', body))) return; body._html = html; body.innerHTML = html;
    ranges.forEach((c, i) => drawRange(c, q('[data-rgc="' + i + '"]', body)));
    reveal(card);
  };

  /* a chip just set is shown: the card can sit below the inputs on a narrow window */
  var show = false;
  function reveal(card) { if (!show) return; show = false; if (card.getBoundingClientRect().top > innerHeight * 0.75) C.scrollToEl(card); }
  const cv = C.commitVar; C.commitVar = (r, st, form, kk) => { const ok = cv(r, st, form, kk); if (ok && ['range', 'limit', 'target'].includes(st)) show = true; return ok; };

  document.addEventListener('click', e => { if (e.target.closest('[data-solvefor]')) C.solveFor(); });
  const rc = C.renderContent; C.renderContent = () => { rc(); C.chipCard(); };
  const pr = C.pageRefresh; C.pageRefresh = force => { pr(force); requestAnimationFrame(() => requestAnimationFrame(C.chipCard)); };
  const at = C.afterTask; C.afterTask = id => { at(id); if (String(id).startsWith('range:')) C.chipCard(); };
  const rs = C.reasons; C.reasons = () => {
    const out = rs ? rs() : {}, mine = C.chipFails();
    for (const s in mine) out[s] = (out[s] || []).concat(mine[s]);
    if (C.cases && C.cases.reasons().length) out.cooling = C.cases.reasons().concat(out.cooling || []);      // the case on the screen first
    const pp = C.coolFail() ? null : P.pressureParts(C.stress_(), C.surv_(), out.structure); if (pp) out.structure = [pp].concat(out.structure || []);      // first, so that it is never cut from the list
    return out;
  };
})(typeof window !== 'undefined' ? window : globalThis);
