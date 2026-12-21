// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* ============ plain words for everything shown to people ============
   One place maps raw identifiers (config paths, metric keys, model symbols) to plain names. `plain()` is applied to every piece of
   text that reaches the page by a DOM observer, so server messages, flags and formulas never show a raw identifier, an underscore
   or a literal NaN. File paths are left alone (they belong in quiet "source" text). */
const NAMES = {
  of: 'Mixture ratio (O/F)', pc: 'Chamber pressure', eps: 'Area ratio', eta_cstar: 'c* efficiency', thrust: 'Thrust', mdot: 'Total flow', d_t: 'Throat diameter', pe: 'Exit pressure',
  cstar_hand_ratio: 'hand-check ratio of c*', t_post: 'post thickness', n_theta: 'number of angular points', l_star: 'characteristic length L*', T_wg_max: 'peak hot-wall temperature',
  isp_amb_eff: 'sea-level Isp', isp_vac_eff: 'vacuum Isp', cstar_eff: 'delivered c*', cstar_ideal: 'ideal c*', tc_K: 'chamber temperature', pe_bar: 'exit pressure', cf_amb: 'thrust coefficient at ambient pressure'
};
const SYMBOLS = [[/\beta_c\*/g, 'c* efficiency'], [/\beta_cstar\b/g, 'c* efficiency'], [/\beta_c\b/g, 'c* efficiency'], [/\bp_c\b/g, 'chamber pressure'], [/\bp_e\b/g, 'exit pressure'], [/\bp_amb\b/g, 'ambient pressure'],
  [/\br_t\b/g, 'throat radius'], [/\br_c\b/g, 'chamber radius'], [/\bT_c\b/g, 'chamber temperature'], [/\bA_t\b/g, 'throat area'], [/\bA_e\b/g, 'exit area'], [/\bTc\b/g, 'chamber temperature'], [/\bPe\b/g, 'exit pressure']];
const PHRASES = [[/Mixture ratio O\/F\b(?! \()/g, 'Mixture ratio (O/F)'], [/\bO\/F mass ratio\b/g, 'Mixture ratio (O/F)'], [/\(NaN\)/g, '(not available)'], [/\bNaN\b/g, 'not available'],
  [/\bcstar_hand_ratio\b/g, 'hand-check ratio of c*'], [/\bt_post\b/g, 'post thickness'], [/\bn_theta\b/g, 'number of angular points'], [/configs\/flight_example\.yaml/g, 'the example flight file'],
  [/\bsteady-window\b/g, 'steady window']];
const isPathy = s => /(^|\s)(data|configs|docs|runs|tools|bsep_sim)\/|\.(py|md|yaml|csv|h5|json|png)\b/.test(s);
function plain(s) {
  if (!s || typeof s !== 'string') return s; if (!/[_]|NaN|O\/F|\bPc\b|\bTc\b|\bPe\b/.test(s)) return s;
  if (isPathy(s)) return s.replace(/\(NaN\)/g, '(not available)').replace(/\bNaN\b/g, 'not available');
  let o = s; for (const [re, w] of PHRASES) o = o.replace(re, w); for (const [re, w] of SYMBOLS) o = o.replace(re, w);
  o = o.replace(/(^|[.!?]\s+|:\s+)Pc\b/g, '$1Chamber pressure').replace(/\bPc\b(?=\s*(?:\/|,|\)|$))/g, 'chamber pressure').replace(/\bPc\b/g, 'chamber pressure');
  o = o.replace(/\b([A-Za-z][A-Za-z0-9]*)((?:_[A-Za-z0-9]+)+)\b/g, (m, a, b) => NAMES[m] || (a + b).replace(/_/g, ' '));
  return o
}
function plainNodes(root) {
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: n => n.parentElement && /^(SCRIPT|STYLE|TEXTAREA|CODE)$/.test(n.parentElement.tagName) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT }); let n;
  while ((n = w.nextNode())) { const t = n.nodeValue; if (t && t.length > 2) { const p = plain(t); if (p !== t) n.nodeValue = p } }
}
let planQ = false;
const planObs = new MutationObserver(muts => { if (planQ) return; planQ = true; requestAnimationFrame(() => { planQ = false; for (const id of ['banner', 'kpi', 'pgbody', 'phead', 'dbody', 'sideBody', 'dchip', 'modalBox', 'pop']) { const e = document.getElementById(id); if (e) plainNodes(e) } }) });
for (const id of ['banner', 'kpi', 'pgbody', 'phead', 'dbody', 'sideBody', 'dchip', 'modalBox', 'pop']) { const e = document.getElementById(id); if (e) planObs.observe(e, { childList: true, subtree: true, characterData: true }) }
/* an audit for tests and for me: the text of the page that still holds a raw identifier, NaN or undefined */
function auditText() { const out = []; for (const id of ['pgbody', 'kpi', 'phead', 'dbody', 'sideBody', 'dchip', 'banner']) { const e = $(id); if (!e) continue; const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT); let n; while ((n = w.nextNode())) { const t = n.nodeValue; if (/NaN|undefined|\[object/.test(t) || (/[a-z0-9]_[a-z0-9]/.test(t) && !isPathy(t))) out.push(id + ': ' + t.trim().slice(0, 100)) } } return out }
