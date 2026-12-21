// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* ============ Reference > Wiki: the built docs site (served at /wiki/) shown inside the app ============ */
const WK = { st: null, doc: '' };
const wikiDocFromHash = () => { const m = location.hash.match(/doc=([^&]*)/); try { return m ? decodeURIComponent(m[1]).replace(/^\/+/, '').replace(/\.\.+/g, '') : '' } catch (e) { return '' } };
const wikiUrl = doc => '/wiki/' + doc;
/* the wiki is the mkdocs Material theme: give it this app's colours and hide what the app already has */
function wikiStyle(fr) {
  let d; try { d = fr.contentDocument } catch (e) { return } if (!d || !d.body || !d.documentElement) return;
  const cs = getComputedStyle(document.documentElement), v = k => cs.getPropertyValue('--' + k).trim();
  const bg = getComputedStyle(document.body).backgroundColor.match(/[\d.]+/g) || [255, 255, 255], dark = (bg[0] * .299 + bg[1] * .587 + bg[2] * .114) < 128;
  d.body.setAttribute('data-md-color-scheme', dark ? 'slate' : 'default'); d.documentElement.style.colorScheme = dark ? 'dark' : 'light';
  if (!d.getElementById('bsepWikiLook')) { const l = d.createElement('link'); l.id = 'bsepWikiLook'; l.rel = 'stylesheet'; l.href = '/web/css/wiki.css'; d.head.appendChild(l) }
  let st = d.getElementById('bsepWikiTheme'); if (!st) { st = d.createElement('style'); st.id = 'bsepWikiTheme'; d.head.appendChild(st) }
  st.textContent = ':root,[data-md-color-scheme]{--md-default-bg-color:' + v('bg') + ';--md-default-fg-color:' + v('ink') + ';--md-default-fg-color--light:' + v('ink2') + ';--md-default-fg-color--lighter:' + v('line') + ';--md-default-fg-color--lightest:' + v('line') +
    ';--md-primary-fg-color:' + v('card') + ';--md-primary-bg-color:' + v('ink') + ';--md-primary-bg-color--light:' + v('ink2') + ';--md-accent-fg-color:' + v('accent') + ';--md-typeset-a-color:' + v('accent') + ';--md-typeset-color:' + v('ink') +
    ';--md-code-bg-color:' + v('card') + ';--md-code-fg-color:' + v('ink') + ';--md-footer-bg-color:' + v('card') + ';--md-footer-fg-color:' + v('ink') + ';--md-footer-fg-color--light:' + v('ink2') + ';--md-footer-bg-color--dark:' + v('card') + '}' +
    '.md-header__option,.md-footer-meta,.md-source{display:none!important}.md-header{box-shadow:none;border-bottom:1px solid ' + v('line') + '}';
}
function wikiFit() { const f = $('wkFrame'); if (!f) return; const bar = $('bar'), top = f.getBoundingClientRect().top; f.style.height = Math.max(360, window.innerHeight - top - (bar ? bar.offsetHeight : 0) - 16) + 'px' }
function wikiGo(doc) { WK.doc = doc || ''; const f = $('wkFrame'); if (f && S.page === 'wiki') { try { if (f.contentWindow.location.pathname === wikiUrl(WK.doc.split('#')[0])) return } catch (e) { } f.src = wikiUrl(WK.doc) } }
PAGES.wiki = {
  n: 'Wiki', kw: 'documentation docs help models methods sources how it works search manual',
  html: () => '<div class="stack"><div id="wkBanner"></div><div class="wkbar"><button class="btn sm" id="wkBack" hidden></button><button class="btn sm" id="wkHome">Wiki home</button><a class="lk" id="wkOpen" href="/wiki/" target="_blank" rel="noopener">Open in its own tab</a><span class="grow"></span><span class="cap" id="wkNote"></span></div><iframe id="wkFrame" class="wkframe" title="BSEP-Sim wiki"></iframe></div>',
  async after() {
    if (!WK.doc) WK.doc = wikiDocFromHash(); if (WK.from) { const bk = $('wkBack'); bk.hidden = false; bk.textContent = '\u2039 Back to ' + (WK.from.name || 'the page') } setHash('doc', encodeURIComponent(WK.doc)); wikiFit(); let st; try { st = await api('GET', '/api/wiki/status') } catch (e) { st = null } WK.st = st; const b = $('wkBanner'), f = $('wkFrame'); if (!b || !f) return;
    if (!st) { b.innerHTML = '<div class="alert err block">' + ic('err') + '<b class="t-err">The wiki status could not be read.</b><span>Is the server still running?</span></div>'; return }
    const cmd = '<code>' + esc(st.command) + '</code>';
    if (!st.built) { b.innerHTML = '<div class="alert warn block">' + ic('warn') + '<b class="t-warn">The wiki has not been built yet.</b><span>Open a terminal in the project folder, run ' + cmd + ' (install the docs tools first with <code>pip install -e ".[docs]"</code>), then reload this page.</span></div>'; f.hidden = true; $('wkOpen').hidden = true; $('wkHome').hidden = true; wikiFit(); return }
    if (st.stale) b.innerHTML = '<div class="alert warn block">' + ic('warn') + '<b class="t-warn">The wiki is older than the docs.</b><span>It was built ' + esc(st.built_at) + '; ' + esc(st.newest_doc_file) + ' changed ' + esc(st.newest_doc) + '. Some pages may be out of date. Run ' + cmd + ' in the project folder and reload.</span></div>';
    else $('wkNote').textContent = 'Built ' + st.built_at;
    wikiFit(); f.onload = () => { wikiStyle(f); let p = ''; try { p = f.contentWindow.location.pathname } catch (e) { return } const m = p.match(/^\/wiki\/(.*)$/); if (m) { WK.doc = m[1]; setHash('doc', m[1] ? encodeURIComponent(m[1]) : '') } wikiFit() };
    f.src = wikiUrl(WK.doc)
  },
  redraw() { const f = $('wkFrame'); if (f) wikiStyle(f) }
};
const WIKI_OF = { perf: 'models/thermochem-cea/', nozzle: 'models/nozzle-extension/', cooling: 'models/regen-cooling/', injector: 'models/injector-swirl/', struct: 'models/structures-chamber/', stab: 'models/stability/', startup: 'models/transient-regen/', throttle: 'models/engine-throttle/', flight: 'models/flight/', optimise: 'models/optimise/', sweep: 'models/optimise/', report: 'models/design-report/', hand: 'verification/hand-calcs/', verify: 'verification/registry/', cold: 'e5/cold-flow-plan/', fire: 'models/test-day/', envelope: 'models/test-day/', cfd: 'verification/gas-side-cfd/' };
for (const id in WIKI_OF) if (PAGES[id]) PAGES[id].wiki = WIKI_OF[id];
document.addEventListener('click', e => {
  const w = e.target.closest('[data-wiki]'); if (w) { e.preventDefault(); WK.from = S.page !== 'wiki' ? { page: S.page, scroll: $('scroll').scrollTop, name: PAGES[S.page] ? PAGES[S.page].n : '' } : WK.from; WK.doc = w.dataset.wiki; setHash('doc', encodeURIComponent(WK.doc)); setPage('wiki'); return }
  if (e.target.closest('#wkBack')) { wikiBack(); return }
  if (e.target.closest('#wkHome')) { WK.doc = ''; setHash('doc', ''); wikiGo('') }
});
window.addEventListener('hashchange', () => { if (S.page === 'wiki') { const d = wikiDocFromHash(); if (d !== WK.doc) wikiGo(d) } });
window.addEventListener('resize', wikiFit);
