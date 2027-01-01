/* Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
   SPDX-License-Identifier: GPL-3.0-or-later */
/* Validation rank beside every result row, card and colour field. The wiki topic a row or card links to names the feature behind it, the server
   gives its rank (/api/ranks, bsep_sim/ranks.py). Inputs carry their own chip. A row or card that says it was not checked shows a dash. A click opens the list of ranks. */
(function (root) {
  'use strict';
  /* the text of a result that says it was not checked, else null. No rank may stand beside it. */
  const open = text => (/(?<![a-z])(not (checked|run|assessed|available|calculated|stated)|no (data|result)|n\/a)(?![a-z])/i.test(String(text || '')) ? String(text).replace(/\s+/g, ' ').trim().slice(0, 240) : null);
  const blank = v => /^(-|none|missing|calculating)?$/i.test(String(v || '').trim());      // a value cell without a value
  if (typeof module !== 'undefined' && module.exports) module.exports = { open, blank };
  const C = root.CAE; if (!C || typeof document === 'undefined') return;
  const { q, qa, H } = C; let R = null;
  const FIELD = [[/mises|utilis/i, 'stress'], [/life/i, 'life'], [/overhang/i, 'fig-printability'], [/element/i, 'injector-layout'], [/margin/i, 'fig-coolant-margin'], [/heat|flux|^q\b/i, 'heat-load'], [/wall|coolant|^T/i, 'wall-temp'], [/mach|gas|pressure|speed/i, 'perf']];
  /* said in words on a card, as n/5 in a narrow cell. It is about the method, not about the value beside it */
  const SAID = { 2: 'Method partly checked', 3: 'Method not checked', 4: 'Method verified', 5: 'Method validated' };
  const badge = (topic, why, long) => {
    const r = R.topics[topic], e = document.createElement('span'); if (!r) return null; const inp = r.rank === 'input'; e.dataset.why = why || '';
    if (why && !inp) { e.className = 'rk ri'; e.dataset.rk = topic; e.tabIndex = 0; e.setAttribute('role', 'button'); e.title = 'No rank: ' + why; e.setAttribute('aria-label', e.title); e.textContent = '-'; return e; }
    e.className = 'rk ' + (inp ? 'ri' : 'r' + r.rank); e.dataset.rk = topic; e.tabIndex = 0; e.setAttribute('role', 'button');
    e.title = (inp ? r.name : 'How well this calculation has been checked: ' + r.rank + ' of 5, ' + r.name.toLowerCase() + '. It says nothing about whether the value is good.' + (r.feature ? '\n' + r.feature : '') + (r.notes ? '\n' + r.notes : '') + (r.evidence ? '\nEvidence: ' + r.evidence : ''));
    e.setAttribute('aria-label', e.title); e.textContent = inp ? 'input' : long ? SAID[r.rank] || r.rank + '/5' : r.rank + '/5'; return e;
  };
  const words = el => { const x = el.cloneNode(true); qa('.rk, td.s[class*="s-"]', x).forEach(b => b.remove()); qa('td, b', x).forEach(t => t.append(' ')); return x.textContent; };      /* the text without the badge and the state chip. A plain td.s holds the verdict of the row and stays */
  /* why a card has no result to rank: its title or a banner says so, or it holds a message and neither a chart nor a table of results */
  const cardOpen = c => {
    const card = c.parentElement, said = open(words(c)) || qa('.banner', card).map(x => open(words(x))).find(Boolean); if (said) return said;
    const msg = qa('.empty, .hint', card).find(x => x.classList.contains('empty') || open(x.textContent)); if (!msg) return undefined;
    const got = qa('table, canvas, svg', card).some(x => !x.closest('.cap, button, .empty, .hint, .act') && !x.querySelector('input, select') && (x.tagName !== 'svg' || x.clientWidth > 60));
    return got ? undefined : words(msg).replace(/\s+/g, ' ').trim().slice(0, 240) || 'no result';
  };
  const topicOf = el => { const x = el && [...el.querySelectorAll('[data-wkgo]')].find(n => !n.closest('.rfl') && R.topics[n.dataset.wkgo]); return x ? x.dataset.wkgo : null; };
  const own = (host, topic, put, why, long) => { const old = [...host.children].find(x => x.classList.contains('rk')); if (old && old.dataset.rk === topic && old.dataset.why === (why || '')) return; if (old) old.remove(); const b = topic && badge(topic, why, long); if (b) put(b); };
  const mark = () => {
    if (!R) return; const page = q('#page'); if (!page) return;
    qa('.cap', page).forEach(c => own(c, topicOf(c), b => { const at = [...c.children].filter(x => x.matches('[data-wkgo]')).pop(); if (at) at.after(b); else c.append(b); }, cardOpen(c), true));
    qa('table.q tr', page).forEach(tr => {
      if (tr.classList.contains('rfl')) return;
      const s = tr.querySelector(':scope > td.s'); if (!s) return; const t = (tr.dataset.r || s.classList.contains('s-fixed') || s.classList.contains('s-limit') && !('res' in tr.dataset)) && !s.classList.contains('s-solve') ? null : topicOf(tr);      // an input that is solved for is a result, and so is a value beside its limit (data-res)
      own(s, t, b => s.append(b), t && (tr.dataset.why || open(words(tr) + (open(words(s)) ? ': ' + words(s) : '')) || (tr.querySelector('td.v b') && blank(tr.querySelector('td.v b').textContent) ? words(tr).trim() + ': no result' : null))); s.classList.toggle('rkd', !!t);
    });
    const on = q('#fseg button.on'); if (on) { const f = FIELD.find(x => x[0].test(on.textContent)), seg = on.closest('.seg'); own(seg.parentElement, f ? f[1] : null, b => seg.after(b)); }
  };
  C.markRanks = mark; C.rankOf = t => (R ? R.topics[t] || null : null);
  let due = 0; const later = () => { if (due) return; due = requestAnimationFrame(() => { due = 0; mark(); }); };
  const page = q('#page'); if (page) new MutationObserver(later).observe(page, { childList: true, subtree: true, characterData: true });
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('.rk'); if (b) { e.preventDefault(); e.stopPropagation(); C.helpOpen('status'); } }, true);
  document.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.classList && e.target.classList.contains('rk')) C.helpOpen('status'); });
  api('GET', '/api/ranks').then(d => { R = d; mark(); }, e => C.log('No validation ranks: ' + e.message, 'w'));
})(typeof window !== 'undefined' ? window : globalThis);
