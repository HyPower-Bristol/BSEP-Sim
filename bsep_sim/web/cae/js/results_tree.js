/* Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
   SPDX-License-Identifier: GPL-3.0-or-later */
/* Results tab: the stages and branches of the model tree, then the pages for the whole engine. A stage opens its results without the inputs, each
   branch heads its own section, and a click on a branch scrolls to it. The address is #...&node=r:4.5. */
(function (root) {
  'use strict';
  /* branch -> the card it heads: the first of its cards that no earlier branch heads, else its first card. 'results' is the table on the right. */
  const heads = (kids, view, has) => {
    const used = {}, out = [];
    kids.forEach(k => { const v = view[k.id]; if (!v) return; const secs = has ? v.secs.filter(has) : v.secs, s = secs.find(x => !used[x]) || secs[0] || 'results';      /* has: the card is on the page now */ used[s] = 1; out.push([k, s]); });
    return out;
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = { heads };
  const C = root.CAE; if (!C || typeof document === 'undefined') return;
  const { q, qa, H, A } = C, ST = C.STATE;
  const kidsOf = st => (ST.TREE.find(g => g.stage === st) || { kids: [] }).kids, on = () => A.mode === 'design' && A.tab === 'results' && !A.emb && /^r:/.test(A.node || '');

  C.resultRows = (row, S) => ST.TREE.map(g => {
    const s = ST.SID[g.stage], cur = g.stage === A.stage && /^r:/.test(A.node || ''), open = A.open.has(g.stage) || (cur && !A.collapsed), sg = S.stages[g.stage];
    return row({ id: 'r:' + g.stage, t: s.n + '  ' + s.name, ico: 'chart', d: 1, has: 1, open, sel: A.node === 'r:' + g.stage, here: cur, acc: cur ? s.accent : '', st: sg.status, why: sg.why || '', dim: s.optional })
      + (open ? g.kids.map(k => C.branchRows(k, s, 'r:', () => 'xy')).join('') : '');
  }).join('') + row({ id: 'rroot', t: 'Whole engine', ico: 'chart', d: 0, has: 1, open: 1 });

  const mark = () => {
    document.body.classList.toggle('resview', on()); const page = q('#body'); if (!page) return; if (!on()) { qa('.rsec', page).forEach(x => x.remove()); return; }
    const at = new Map(); heads(kidsOf(A.stage), C.BRANCH_VIEW, x => q('#' + x, page)).forEach(([k, s]) => { let el = q('#' + s, page); if (s === 'results' && el) el = el.closest('.panelbox') || el; if (el) at.set(el, (at.get(el) || []).concat(k)); });
    qa('.rsec', page).forEach(x => { if (!at.has(x.nextElementSibling)) x.remove(); });
    at.forEach((ks, el) => { const t = ks.map(k => ST.num(k.id) + '  ' + k.label).join(', '), p = el.previousElementSibling; if (p && p.classList.contains('rsec')) { if (p.textContent !== t) p.textContent = t; return; } const h = document.createElement('h3'); h.className = 'rsec'; h.dataset.kids = ks.map(k => k.id).join(' '); h.textContent = t; el.before(h); });
  };
  /* a part has no heading of its own under Results: its first card is what is shown */
  const head = id => { const v = /\//.test(id) && C.branchView(id), c = v && v.secs.map(x => q('#' + x)).find(e => e && e.offsetParent); return c || qa('.rsec').find(x => x.dataset.kids.split(' ').includes(id.split('/')[0])); };
  /* the cards above a section grow while they fill: the page stays with the section until the reader scrolls, types or clicks, at most 30 s */
  let stop = () => { };
  const follow = id => {
    stop(); const body = q('#body'), acts = ['wheel', 'touchstart', 'keydown', 'mousedown']; if (!body) return; let last = 0;
    const ro = new ResizeObserver(() => { if (A.node !== 'r:' + id) return stop(); clearTimeout(last); last = setTimeout(() => { const h = head(id); if (A.node === 'r:' + id && h) window.scrollTo(0, Math.max(0, h.getBoundingClientRect().top + window.scrollY - 44)); }, 80); }), end = setTimeout(() => stop(), 30000);
    stop = () => { ro.disconnect(); clearTimeout(end); clearTimeout(last); acts.forEach(a => window.removeEventListener(a, stop, true)); stop = () => { }; };
    ro.observe(body); acts.forEach(a => window.addEventListener(a, stop, true));
  };
  const scroll = id => { const h = head(id); if (h) C.scrollToEl(h); return !!h; };
  C.openResult = id => {
    const st = ST.SID[id] ? id : (ST.find(id) || {}).stage; if (!st) return false;
    const at_ = ST.find(id), k = at_ && (at_.p || at_.k);
    if (k && k.emb && C.natPages && C.natPages[k.emb]) { C.gotoStage(st, null, k.emb, 'r:' + id, 'results'); return true; }
    C.gotoStage(st, null, null, 'r:' + id, 'results'); mark();
    if (k && k.coming) { C.log(k.label + ': model not built (Coming).', 'w'); return true; }
    if (k) { setTimeout(() => scroll(id), 60); follow(id); }
    return true;
  };
  let due = 0; const later = () => { if (due) return; due = requestAnimationFrame(() => { due = 0; mark(); }); };
  const page = q('#page'); if (page) new MutationObserver(later).observe(page, { childList: true, subtree: true });
})(typeof window !== 'undefined' ? window : globalThis);
