// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* ============ start-up ============ */
(async () => {
  readColors();
  const resolvePage = v => { if (!v) return v; if (PAGES[v]) return v; const g = NAV.find(x => x.g.toLowerCase().replace(/ /g, '') === v.toLowerCase().replace(/[ _-]/g, '')); return g && g.pages.find(id => PAGES[id]) || v };
  window.addEventListener('hashchange', () => { const s = hp('scheme'); if (s) applyScheme(s); const d = hp('density'); if (d) setDensity(d); const v = resolvePage(hp('page')); if (v && PAGES[v] && v !== S.page) setPage(v); else if (v && !PAGES[v]) badPage(v) });
  /* plain English for engine-side text that still carries code names (the server should say it this way; until it does, say it here) */
  const PLAIN = [[/`/g, ''], [/\bcstar_hand_ratio\b/g, 'hand-check ratio of c*'], [/\bt_post\b/g, 'post thickness'], [/\bn_theta\b/g, 'number of angular points'], [/ \(NaN\)/g, ''], [/\bbsep_sim\.heat\.radiation\b/g, 'the radiation model'], [/\bconfig feed\.p_fuel_delivery\b/g, 'the fuel delivery pressure setting'], [/\(--no-band\)/g, '(not requested)'], [/,? ?\(?\bdocs\/[\w\/.-]+\.md\)?/g, ' (see the wiki)'], [/;? ?\btools\/[\w.-]+\.py\)?/g, ''], [/\bstructures\/station\.py\b/g, 'the station cycle definition'], [/\bbsep[ _]sim\.heat\.radiation\b/g, 'the radiation model'], [/\bUNVALIDATED\b/g, 'unvalidated']];
  let plainT = 0; const plainDo = () => { plainT = 0; const root = $('stage'); if (!root) return; const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); let n; while ((n = w.nextNode())) { if (n.parentElement && n.parentElement.closest('input,textarea,script,style,code')) continue; let t = n.nodeValue, u = t; for (const [re, r] of PLAIN) u = u.replace(re, r); if (u !== t) n.nodeValue = u } };
  new MutationObserver(() => { if (!plainT) plainT = setTimeout(plainDo, 80) }).observe($('stage'), { childList: true, subtree: true, characterData: true });
  $('skipLink').onclick = e => { e.preventDefault(); const h = $('pgh') || $('pgbody'); h.focus(); h.scrollIntoView({ block: 'start' }) };
  const badPage = v => { $('pgbody').insertAdjacentHTML('afterbegin', '<div class="alert warn block badpage">' + ic('warn') + '<span><b class="t-warn">There is no page called "' + esc(v) + '".</b> Pick one from the list on the left, or search for it with ' + MODK + 'K.</span></div>') };
  if (MAC) { document.querySelectorAll('[title*="Ctrl"]').forEach(e => { e.title = e.title.replace(/Ctrl\+/g, '\u2318') }); const f = document.querySelector('#pal .foot'); if (f) f.textContent = f.textContent.replace(/Ctrl\+/g, '\u2318') } else if ($('cmdKey')) $('cmdKey').textContent = 'Ctrl+K';
  matchMedia('(prefers-color-scheme:dark)').addEventListener('change', () => { readColors(); if (window.__booted) redrawAll() });
  S.side = innerWidth > 900; $('app').classList.toggle('noside', !S.side); let wasNarrow = innerWidth <= 900; addEventListener('resize', () => { const n = innerWidth <= 900; if (n !== wasNarrow) { wasNarrow = n; S.side = !n; $('app').classList.toggle('noside', !S.side) } });
  try { await Promise.all([loadSchema(), loadHeat()]) } catch (e) { $('banner').innerHTML = '<div class="alert err block">' + ic('err') + '<b class="t-err">Server not reachable</b><span>' + esc(e.message) + ' Start it with: bsep serve</span></div>'; return }
  engine.connect();
  await openStartDesign();
  window.__booted = true; const want = resolvePage(hp('page')); setPage(want && PAGES[want] ? want : 'sizing'); if (want && !PAGES[want]) badPage(want); readColors(); refresh();
  engine.on('tier1', () => { if (engine.s.t1 && !S.sized) { S.sized = 1; const x = xRange(); setStation(0); } });
})();
async function openStartDesign() {
  const last = (ls.get('Last', '') || '').split(':'), want = hp('preset') ? ['preset', hp('preset')] : hp('design') ? ['design', hp('design')] : last.length === 2 ? last : ['preset', 'demo_3kN_40bar'];
  for (const [kind, name] of [want, ['preset', 'demo_3kN_40bar'], ['preset', 'example_1kN_50bar']]) {
    try { await openDesign(kind, name); return } catch (e) { log('err', 'Could not open ' + kind + ' ' + name + '. ' + e.message) }
  }
  const p = (await api('GET', '/api/presets')).presets; if (p.length) await openDesign('preset', p[0].name)
}
async function openDesign(kind, name) {
  const d = await api('GET', '/api/' + (kind === 'preset' ? 'presets' : 'designs') + '/' + encodeURIComponent(name));
  engine.load(d.config, { kind, name, version: d.version }); ls.set('Last', kind + ':' + name); S.stationSet = 0; log('ok', 'Opened ' + kind + ' ' + name); if ((d.changes || []).length) log('warn', name + ' is a file of an older version. Changed while opening it: ' + d.changes.join('; ') + '. The file itself is unchanged until you save.'); if (window.__booted) { renderSide(); const P = PAGES[S.page]; if (P && !P.coming) { setPage(S.page) } }
}

setInterval(async () => { try { const h = await api('GET', '/api/health'); if (h.code_stale !== S.codeStale) { S.codeStale = h.code_stale; renderBanner() } } catch (e) { } }, 15000);

/* sortable tables: click or Enter on a column header; numbers sort as numbers. Re-rendered tables return to server order. */
(() => {
  const num = t => { const m = t.replace(/−/g, '-').replace(/,/g, '').match(/-?\d+(\.\d+)?(e[+-]?\d+)?/i); return m ? parseFloat(m[0]) : NaN };
  const ok = t => { const b = t.tBodies[0]; return b && t.tHead && b.rows.length > 2 && ![...b.rows].some(r => r.classList.contains('reasonrow') || [...r.cells].some(c => c.colSpan > 1)) };
  function sortBy(th) {
    const t = th.closest('table'), i = th.cellIndex, b = t.tBodies[0], dir = th.getAttribute('aria-sort') === 'ascending' ? 'descending' : 'ascending';
    for (const h of t.tHead.rows[0].cells) h.removeAttribute('aria-sort'); th.setAttribute('aria-sort', dir);
    const rows = [...b.rows].map((r, k) => ({ r, k, t: (r.cells[i] ? r.cells[i].textContent.trim() : '') })), allN = rows.every(x => !x.t || !isNaN(num(x.t)));
    rows.sort((a, c) => (allN ? (num(a.t) || 0) - (num(c.t) || 0) : a.t.localeCompare(c.t, undefined, { numeric: true })) || a.k - c.k); if (dir === 'descending') rows.reverse();
    for (const x of rows) b.appendChild(x.r)
  }
  let q = 0; const mark = () => { q = 0; for (const t of document.querySelectorAll('#stage table.tbl')) { if (!ok(t)) continue; for (const th of t.tHead.rows[0].cells) { if (!th.classList.contains('sortable')) { th.classList.add('sortable'); th.tabIndex = 0; th.title = 'Sort by this column' } } } };
  new MutationObserver(() => { if (!q) q = requestAnimationFrame(mark) }).observe(document.getElementById('stage'), { childList: true, subtree: true });
  document.addEventListener('click', e => { const th = e.target.closest('th.sortable'); if (th) sortBy(th) });
  document.addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('th.sortable')) { e.preventDefault(); sortBy(e.target) } });
})();

/* draggable split between the main column and the inspector column of two-column pages; the width is remembered per page */
(() => {
  const SEL = '.clsplit,.hgrid,.opgrid,.xsgrid';
  function setup(g) {
    g.dataset.split = '1'; g.style.position = 'relative'; const key = 'Split.' + S.page, saved = parseFloat(ls.get(key)); const gut = document.createElement('div'); gut.className = 'gutter'; gut.tabIndex = 0; gut.setAttribute('role', 'separator'); gut.setAttribute('aria-orientation', 'vertical'); gut.setAttribute('aria-label', 'Resize the columns (arrow keys, Home resets)'); g.appendChild(gut);
    const place = () => { const a = g.firstElementChild; if (!a || a === gut) return; const gap = parseFloat(getComputedStyle(g).columnGap) || 12; gut.style.left = (a.offsetLeft + a.offsetWidth + gap / 2 - 4) + 'px' }, set = px => { const w = g.clientWidth; px = Math.max(240, Math.min(w - 240, px)); g.style.setProperty('--sp', px + 'px'); ls.set(key, String(Math.round(px))); requestAnimationFrame(() => { place(); typeof redrawCharts === 'function' && redrawCharts() }) };
    if (saved > 0) { g.style.setProperty('--sp', saved + 'px'); requestAnimationFrame(() => typeof redrawCharts === 'function' && redrawCharts()) } else g.style.setProperty('--sp', '1.5fr'); place(); new ResizeObserver(place).observe(g);
    gut.addEventListener('pointerdown', e => { gut.setPointerCapture(e.pointerId); const mv = ev => set(ev.clientX - g.getBoundingClientRect().left - 6), up = () => { gut.removeEventListener('pointermove', mv); gut.removeEventListener('pointerup', up) }; gut.addEventListener('pointermove', mv); gut.addEventListener('pointerup', up) });
    gut.addEventListener('keydown', e => { const a = g.firstElementChild; if (e.key === 'ArrowLeft') { e.preventDefault(); set(a.offsetWidth - 24) } else if (e.key === 'ArrowRight') { e.preventDefault(); set(a.offsetWidth + 24) } else if (e.key === 'Home') { g.style.setProperty('--sp', '1.5fr'); ls.set(key, ''); requestAnimationFrame(() => { place(); typeof redrawCharts === 'function' && redrawCharts() }) } })
  }
  let q = 0; new MutationObserver(() => { if (!q) q = requestAnimationFrame(() => { q = 0; for (const g of document.querySelectorAll('#pgbody ' + SEL.split(',').join(',#pgbody '))) if (!g.dataset.split) setup(g) }) }).observe(document.getElementById('stage'), { childList: true, subtree: true });
})();

/* unsaved edits are lost on reload: say so */
window.addEventListener('beforeunload', e => { if (window.engine && engine.dirty && engine.dirty()) { e.preventDefault(); e.returnValue = '' } });
