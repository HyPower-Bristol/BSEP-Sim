/* Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
   SPDX-License-Identifier: GPL-3.0-or-later */
/* Validation rank beside every result row, card and colour field. The wiki topic a row or card links to names the feature behind it, the server
   gives its rank (/api/ranks, bsep_sim/ranks.py). Inputs carry their own chip. A click opens the list of ranks. */
(function (C) {
  'use strict';
  const { q, qa, H } = C; let R = null;
  const FIELD = [[/mises|utilis/i, 'stress'], [/life/i, 'life'], [/overhang/i, 'fig-printability'], [/element/i, 'injector'], [/margin/i, 'fig-coolant-margin'], [/heat|flux|^q\b/i, 'heat-load'], [/wall|coolant|^T/i, 'wall-temp'], [/mach|gas|pressure|speed/i, 'perf']];
  const badge = topic => {
    const r = R.topics[topic], e = document.createElement('span'); if (!r) return null; const inp = r.rank === 'input';
    e.className = 'rk ' + (inp ? 'ri' : 'r' + r.rank); e.dataset.rk = topic; e.tabIndex = 0; e.setAttribute('role', 'button');
    e.title = (inp ? r.name : 'Rank ' + r.rank + ' of 5. ' + r.name + (r.feature ? '\n' + r.feature : '') + (r.notes ? '\n' + r.notes : '') + (r.evidence ? '\nEvidence: ' + r.evidence : ''));
    e.setAttribute('aria-label', e.title); e.textContent = inp ? 'input' : r.rank; return e;
  };
  const topicOf = el => { const x = el && [...el.querySelectorAll('[data-wkgo]')].find(n => !n.closest('.rfl') && R.topics[n.dataset.wkgo]); return x ? x.dataset.wkgo : null; };
  const own = (host, topic, put) => { const old = [...host.children].find(x => x.classList.contains('rk')); if (old && old.dataset.rk === topic) return; if (old) old.remove(); const b = topic && badge(topic); if (b) put(b); };
  const mark = () => {
    if (!R) return; const page = q('#page'); if (!page) return;
    qa('.cap', page).forEach(c => own(c, topicOf(c), b => { const at = [...c.children].filter(x => x.matches('[data-wkgo]')).pop(); if (at) at.after(b); else c.append(b); }));
    qa('table.q tr', page).forEach(tr => {
      if (tr.classList.contains('rfl')) return;
      const s = tr.querySelector(':scope > td.s'); if (!s) return; const t = (tr.dataset.r || s.classList.contains('s-fixed') || s.classList.contains('s-limit') && !('res' in tr.dataset)) && !s.classList.contains('s-solve') ? null : topicOf(tr);      // an input that is solved for is a result, and so is a value beside its limit (data-res)
      own(s, t, b => s.append(b)); s.classList.toggle('rkd', !!t);
    });
    const on = q('#fseg button.on'); if (on) { const f = FIELD.find(x => x[0].test(on.textContent)), seg = on.closest('.seg'); own(seg.parentElement, f ? f[1] : null, b => seg.after(b)); }
  };
  C.markRanks = mark; C.rankOf = t => (R ? R.topics[t] || null : null);
  let due = 0; const later = () => { if (due) return; due = requestAnimationFrame(() => { due = 0; mark(); }); };
  const page = q('#page'); if (page) new MutationObserver(later).observe(page, { childList: true, subtree: true, characterData: true });
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('.rk'); if (b) { e.preventDefault(); e.stopPropagation(); C.helpOpen('status'); } }, true);
  document.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.classList && e.target.classList.contains('rk')) C.helpOpen('status'); });
  api('GET', '/api/ranks').then(d => { R = d; mark(); }, e => C.log('No validation ranks: ' + e.message, 'w'));
})(CAE);
