/* Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
   SPDX-License-Identifier: GPL-3.0-or-later */
/* Runs before MathJax, which is served from docs/assets/mathjax so that the wiki works offline. */
window.MathJax = {
  tex: { inlineMath: [['\\(', '\\)']], displayMath: [['\\[', '\\]']], processEscapes: true },
  chtml: { mtextInheritFont: true },
  options: { ignoreHtmlClass: '.*', processHtmlClass: 'arithmatex' }
};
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
