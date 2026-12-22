/* Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
   SPDX-License-Identifier: GPL-3.0-or-later */
/* Runs before MathJax, which is served from docs/assets/mathjax so that the wiki works offline. */
window.MathJax = {
  tex: { inlineMath: [['\\(', '\\)']], displayMath: [['\\[', '\\]']], processEscapes: true },
  chtml: { mtextInheritFont: true },
  options: { ignoreHtmlClass: '.*', processHtmlClass: 'arithmatex' }
};
/* An equation in a line of text that is wider than the column scrolls in a box of its own, so a phone shows all of it. */
const fitEquations = () => document.querySelectorAll('span.arithmatex').forEach(e => {
  e.classList.remove('wide');
  const box = e.closest('p,li,td,dd,figcaption');
  if (box && e.firstElementChild && e.firstElementChild.getBoundingClientRect().width > box.clientWidth) e.classList.add('wide');
});
window.MathJax.startup = { pageReady: () => window.MathJax.startup.defaultPageReady().then(fitEquations) };
window.addEventListener('resize', fitEquations);
/* The app shows the wiki in a side panel. There the app chrome replaces the repository link and the footer, and the wiki opens
   light or dark to match the app around it. */
if (window.self !== window.top) {
  document.documentElement.classList.add('in-app');
  window.addEventListener('load', () => {
    try {
      const c = (getComputedStyle(window.parent.document.body).backgroundColor.match(/[\d.]+/g) || []).map(Number);
      const dark = c.length > 2 && c[3] !== 0 && c[0] * 0.299 + c[1] * 0.587 + c[2] * 0.114 < 128;
      document.body.setAttribute('data-md-color-scheme', dark ? 'slate' : 'default');
    } catch (e) { /* another site has framed the page, so its colours cannot be read */ }
  });
}
/* A picture of the app opens at full size over the page. Without this script the link opens the file. */
document.addEventListener('click', e => {
  const a = e.target.closest('a.full');
  if (!a || e.ctrlKey || e.metaKey || e.shiftKey || !window.HTMLDialogElement) return;
  e.preventDefault();
  const img = a.querySelector('img'), d = document.createElement('dialog'), h = document.createElement('header'), b = document.createElement('button'), big = new Image();
  d.className = 'zoom'; h.textContent = img.alt; b.type = 'button'; b.title = 'Close'; b.setAttribute('aria-label', 'Close'); b.textContent = '\u2715'; big.src = a.href; big.alt = img.alt;
  h.append(b); d.append(h, big); document.body.append(d);
  b.onclick = big.onclick = () => d.close();
  d.onclick = ev => { if (ev.target === d) d.close(); };
  d.onclose = () => { d.remove(); a.focus(); };
  d.showModal();
});
