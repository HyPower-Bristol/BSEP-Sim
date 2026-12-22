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
  if (typeof module !== 'undefined' && module.exports) { module.exports = P; return; }

  const C = root.CAE, { q, H, A, wk, cap, SY } = C;
  const strip = s => String(s == null ? '' : s).replace(/<[^>]+>/g, '');
  const MEASURED = { 'limit:T_wg_max': 'T_wg_max', 'solved:fuel_p_margin': 'fuel_p_margin', 'solved:jacket_dp': 'jacket_dp' };

  /* every chip of one stage, with the value now (SI) */
  C.chipsOf = stage => Object.keys(A.vars || {}).map(key => {
    const v = A.vars[key]; if (v.stage !== stage) return null;
    const r = (C.ROWS[stage] || []).find(x => C.rowKeyOf(x) === key); if (!r || (r.hide && r.hide())) return null;
    let now = null;
    if (MEASURED[key]) { const s = engine.s.t2 && engine.s.t2.summary; now = s && s[MEASURED[key]]; } else now = C.rowVal(r);
    return { key, v, r, now };
  }).filter(Boolean);

  /* limit chips that are exceeded, for the stage status and the banner */
  C.chipFails = () => {
    const out = {};
    C.ROWS && Object.keys(C.ROWS).forEach(stage => C.chipsOf(stage).forEach(c => {
      if (c.v.state !== 'limit' || !P.outside(c.now, c.v.min, c.v.max)) return;
      const u = C.rowUnitOf(c.r), f = x => C.chipText(c.r, x) + (u ? ' ' + u : '');
      (out[stage] = out[stage] || []).push({ st: 'fail', key: c.key, text: strip(c.r.lab) + ' ' + f(c.now) + ' outside your limit ' + (c.v.min != null ? 'from ' + f(c.v.min) + ' ' : '') + (c.v.max != null ? 'up to ' + f(c.v.max) : '') });
    }));
    return out;
  };

  const rangeTask = c => {
    const r = c.r, paths = r.core ? [CORE[r.core].path] : r.multi ? r.multi : [r.path];
    const values = r.type === 'choice' ? (c.v.choices || C.choicesFor(r).map(x => x[0])) : P.rangeValues(c.v.min, c.v.max, c.v.n || 5, r.int);
    return C.task('range:' + c.key, 'st_range', { paths, values }, { run: true, label: 'Range of ' + strip(r.lab), stage: c.v.stage });
  };

  const rangeHTML = (c, i) => {
    const t = rangeTask(c), head = '<div class="sub2">' + (c.r.wk ? wk(c.r.wk, strip(c.r.lab) + ' over its range') : H(strip(c.r.lab)) + ' over its range') + '</div>';
    if (!t || !t.d) return head + (t && t.err ? '<div class="empty">' + H(t.err) + '</div>' : C.progBox('st_range', 'Range of ' + strip(c.r.lab)));
    const d = t.d, cooled = d.rows.some(x => x.T_wg_max_K != null), word = x => (c.r.type === 'choice' ? H(String(x).replace(/_/g, ' ')) : C.chipText(c.r, x));
    const n = (v, f, dp) => (v == null ? '-' : fmt(f ? f(v) : v, dp));
    const cols = [['Sea-level ' + SY.isp + ', 1-D, s', x => n(x.isp_s, null, 1)], ['Throat Ø, ' + ku('Lmm'), x => n(x.d_t, KIND.Lmm.to, 2)], [SY.md + ', ' + ku('M'), x => n(x.mdot, KIND.M.to, 3)]]
      .concat(cooled ? [['Hot wall, ' + ku('T'), x => (x.T_wg_max_K == null ? '-' : fmt(KIND.T.to(x.T_wg_max_K), 0) + (d.limit_K && x.T_wg_max_K > d.limit_K ? ' <span class="rg fail">over limit</span>' : ''))],
        ['Jacket ' + SY.dp + ', ' + ku('P'), x => n(x.jacket_dp_bar, v => KIND.P.to(v * 1e5), 1)], ['Spare fuel, ' + ku('P'), x => n(x.pressure_margin_bar, v => KIND.P.to(v * 1e5), 1)]] : []);
    const table = '<div class="scrolly"><table class="dt rgt"><thead><tr><th>' + H(strip(c.r.lab)) + (C.rowUnitOf(c.r) ? ', ' + H(C.rowUnitOf(c.r)) : '') + '</th>' + cols.map(x => '<th class="n">' + x[0] + '</th>').join('') + '</tr></thead><tbody>'
      + d.rows.map(x => '<tr><td>' + word(x.x) + '</td>' + (x.error ? '<td colspan="' + cols.length + '">' + H(CAE_FIX.plain(x.error)) + '</td>' : cols.map(k => '<td class="n">' + k[1](x) + '</td>').join('')) + '</tr>').join('') + '</tbody></table></div>';
    return head + table + (c.r.type === 'choice' ? '' : '<div class="rgc" data-rgc="' + i + '"></div>')
      + '<div class="hint">' + (d.throat_held ? 'Throat held.' : 'Thrust held, the throat is re-sized at each value.') + '</div>';
  };
  const drawRange = (c, host) => {
    const t = A.tk['range:' + c.key]; if (!host || !t || !t.d) return;
    const rows = t.d.rows.filter(x => !x.error); if (rows.length < 2) return;
    const k = C.rowKindOf(c.r), x = rows.map(r => (k ? KIND[k].to(r.x) : r.x)), cooled = rows.every(r => r.T_wg_max_K != null);
    const lim = cooled && t.d.limit_K ? { y: KIND.T.to(t.d.limit_K), label: 'Limit ' + fmt(KIND.T.to(t.d.limit_K), 0) + ' ' + ku('T') } : null;
    C.chart(host, { h: 130, series: [cooled ? { n: 'Hot wall', c: '--s2', x, y: rows.map(r => KIND.T.to(r.T_wg_max_K)) } : { n: 'Isp', c: '--s1', x, y: rows.map(r => r.isp_s) }], unit: cooled ? ku('T') : 's', dec: 0, limit: lim, xlab: strip(c.r.lab) + (C.rowUnitOf(c.r) ? ', ' + C.rowUnitOf(c.r) : ''), tipTitle: v => fmt(v, 3) });
  };

  const checkRow = c => {
    const f = v => (v == null ? '-' : C.chipText(c.r, v)), lim = c.v.state === 'limit';
    const span = lim ? (c.v.min != null ? (c.v.max != null ? f(c.v.min) + ' to ' + f(c.v.max) : 'at least ' + f(c.v.min)) : 'up to ' + f(c.v.max)) : f(c.v.value);
    const verdict = c.now == null ? '<span class="rg idle">no value yet</span>' : lim ? (P.outside(c.now, c.v.min, c.v.max) ? '<span class="rg fail">Outside</span>' : '<span class="rg pass">Within</span>')
      : '<span class="rg idle">' + (c.now >= c.v.value ? 'Above' : 'Below') + ' by ' + f(Math.abs(c.now - c.v.value)) + '</span>';
    const u = C.rowUnitOf(c.r);
    return '<tr><td class="sy">' + H(strip(c.r.lab)) + (u ? ', ' + H(u) : '') + '</td><td>' + (lim ? 'Limit' : 'Target') + '</td><td class="n">' + span + '</td><td class="n">' + f(c.now) + '</td><td>' + verdict + '</td><td>' + (!lim && MEASURED[c.key] ? '<button class="bt sm" data-solvefor="1">Solve for it</button>' : '') + '</td></tr>';
  };

  C.chipCard = () => {
    const bd = q('#body'); if (!bd) return; let card = q('#sec-range', bd);
    const list = A.mode === 'design' && !A.emb ? C.chipsOf(A.stage) : [];
    if (!list.length) { if (card) card.remove(); return; }
    if (!card) {
      card = document.createElement('div'); card.id = 'sec-range'; card.className = 'xyt';
      const col = q('.lcol', bd); if (col) col.prepend(card); else bd.prepend(card);
      card.innerHTML = cap('chip-states', 'Range, limits and targets', '') + '<div class="cbd"><div id="rgBody"></div></div>';
    }
    const ranges = list.filter(c => c.v.state === 'range'), checks = list.filter(c => c.v.state !== 'range');
    const html = ranges.map(rangeHTML).join('') + (checks.length ? '<table class="dt rgt"><thead><tr><th>Quantity</th><th>Chip</th><th class="n">Set</th><th class="n">Now</th><th></th><th></th></tr></thead><tbody>' + checks.map(checkRow).join('') + '</tbody></table>' : '');
    const body = q('#rgBody', card); if (body._html === html) return; body._html = html; body.innerHTML = html;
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
    return out;
  };
})(typeof window !== 'undefined' ? window : globalThis);
