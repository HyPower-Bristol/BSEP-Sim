// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* Quantity states of the seven core quantities (no DOM; tests/test_chips.py runs it in node).
   The server needs a square set on four degrees of freedom (p_c, O/F, area ratio, size). `repair` takes the one change the user
   made and returns the whole set that goes with it, fixing or freeing the partner quantities at their present values:
     p_c solved   thrust and throat held          O/F solved   total flow and throat held
     eps solved   exit pressure held              size         one of thrust, throat, total flow held, the others solved
     a target     held like a fixed value, another quantity solves
   A set that is the plain configuration (p_c, O/F, eps and thrust or throat given) comes back as no states at all. */
(function (root) {
  const BASE = ['pc', 'of', 'eps'], SIZE = ['thrust', 'd_t', 'mdot'], PINNED = ['fixed', 'target', 'range'];
  const pinned = s => !!s && PINNED.includes(s.state);
  const num = v => typeof v === 'number' && isFinite(v);

  /* cfg: {pc, of, eps, thrust, r_t}; states: the states now; cur(k): value now; spec: null means fixed at the present value
     -> {states, patch}: patch is the config paths that carry the same values */
  function repair(cfg, states, cur, k, spec) {
    const mode = spec ? spec.state : 'fixed', st = states || {};
    const value = x => (pinned(st[x]) && num(st[x].value) ? st[x].value : num(cur(x)) ? cur(x) : x === 'd_t' ? (num(cfg.r_t) ? 2 * cfg.r_t : null) : cfg[x]);
    const given = spec && num(spec.value) ? spec.value : null;
    const mid = spec && num(spec.min) && num(spec.max) ? (spec.min + spec.max) / 2 : null;

    let solved = BASE.filter(b => st[b] && (st[b].state === 'solve' || st[b].state === 'limit'));
    const target = {}; BASE.forEach(b => { if (st[b] && st[b].state === 'target') target[b] = st[b].value; });
    let held = SIZE.find(x => pinned(st[x])) || (cfg.r_t != null ? 'd_t' : 'thrust');
    let heldSpec = pinned(st[held]) ? Object.assign({}, st[held]) : { state: 'fixed', value: value(held) };
    let pe = st.pe && (pinned(st.pe) || st.pe.state === 'limit') ? Object.assign({}, st.pe) : null;
    const own = {};                                   // a limit on a derived quantity, carried as it is

    const next = b => (given != null ? given : mid != null ? mid : value(b));
    if (BASE.includes(k)) {
      solved = solved.filter(b => b !== k); delete target[k];
      if (mode === 'solve' || mode === 'limit') solved = [k];
      else if (mode === 'target') target[k] = next(k);
      if (k === 'eps') pe = mode === 'solve' || mode === 'limit' ? { state: 'fixed', value: value('pe') } : null;
    } else if (k === 'pe') {
      if (mode === 'limit') { own.pe = Object.assign({}, spec); pe = null; solved = solved.filter(b => b !== 'eps'); }
      else if (mode === 'fixed' || mode === 'target' || mode === 'range') { pe = { state: mode, value: next('pe') }; delete target.eps; solved = ['eps']; }
      else { pe = null; solved = solved.filter(b => b !== 'eps'); }
    } else if (SIZE.includes(k)) {
      if (mode === 'fixed' || mode === 'target' || mode === 'range') { held = k; heldSpec = { state: mode, value: next(k) }; }
      else {
        if (mode === 'limit') own[k] = Object.assign({}, spec);
        if (k === held || mode === 'solve') {
          held = k === 'd_t' ? 'thrust' : 'd_t';
          heldSpec = { state: 'fixed', value: value(held) };
          if (held === 'thrust' && k === 'd_t') solved = solved.filter(b => b === 'eps');     // p_c and O/F need a known throat
        }
      }
    }

    const out = {};
    ['pc', 'of'].forEach(b => {
      if (solved.includes(b)) out[b] = b === k && mode === 'limit' ? Object.assign({}, spec) : { state: 'solve' };
      else if (target[b] != null) out[b] = { state: 'target', value: target[b] };
      else out[b] = { state: 'fixed', value: b === k ? next(b) : value(b) };
    });
    if (solved.includes('eps') || pe) {
      out.eps = k === 'eps' && mode === 'limit' ? Object.assign({}, spec) : { state: 'solve' };
      out.pe = pe || { state: 'fixed', value: value('pe') };
    } else if (target.eps != null) out.eps = { state: 'target', value: target.eps };
    else out.eps = { state: 'fixed', value: k === 'eps' ? next('eps') : value('eps') };

    const throatKnown = solved.includes('pc') || solved.includes('of');
    if (throatKnown) {
      const eq = SIZE.includes(k) && (mode === 'fixed' || mode === 'target' || mode === 'range') && k !== 'd_t' ? k
        : k === 'thrust' && (mode === 'solve' || mode === 'limit') ? 'mdot' : k === 'mdot' && (mode === 'solve' || mode === 'limit') ? 'thrust'
          : held !== 'd_t' && !solved.includes('of') ? held : solved.includes('of') ? 'mdot' : 'thrust';
      out.d_t = held === 'd_t' ? heldSpec : { state: 'fixed', value: value('d_t') };
      out[eq] = held === eq ? heldSpec : { state: 'fixed', value: k === eq ? next(eq) : value(eq) };
    } else {
      out[held] = heldSpec;
      const other = held === 'd_t' ? 'thrust' : 'd_t';
      out[other] = { state: 'solve' };
    }
    Object.assign(out, own);

    const plain = !solved.length && !Object.keys(target).length && !pe && !Object.keys(own).length && held !== 'mdot' && out[held].state === 'fixed';
    const patch = {};
    if (out.pc.state !== 'solve' && num(out.pc.value)) patch['operating.pc'] = out.pc.value;
    if (out.of.state !== 'solve' && num(out.of.value)) patch['operating.of'] = out.of.value;
    if (out.eps.state !== 'solve' && num(out.eps.value)) patch['chamber.eps'] = out.eps.value;
    if (pinned(out.thrust) && num(out.thrust.value)) { patch['chamber.thrust'] = out.thrust.value; patch['chamber.r_t'] = null; }
    else if (pinned(out.d_t) && num(out.d_t.value)) { patch['chamber.r_t'] = out.d_t.value / 2; patch['chamber.thrust'] = null; }
    return { states: plain ? {} : out, patch };
  }

  const API = { repair, pinned };
  if (typeof module !== 'undefined' && module.exports) module.exports = API; else root.BSEP_STATES = API;
})(typeof window !== 'undefined' ? window : globalThis);
