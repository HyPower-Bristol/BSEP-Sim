// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: says so when a page takes another number than the one typed (a limit of the field, or a size that the part cannot have). It compares the field after the page was drawn again. */
(function (C) {
  const num = s => { const v = parseFloat(String(s).replace(',', '.')); return isFinite(v) ? v : null; };
  const same = el => { const d = [...el.attributes].filter(a => a.name.startsWith('data-') && a.value !== ''); return el.id ? '#' + CSS.escape(el.id) : d.length ? el.tagName + d.map(a => '[' + a.name + '="' + CSS.escape(a.value) + '"]').join('') : null; };
  document.addEventListener('change', e => {
    const el = e.target; if (!el.matches || !el.matches('#page input') || /checkbox|radio|range|file/.test(el.type)) return;
    const want = num(el.value), key = same(el), lo = num(el.min), hi = num(el.max), old = el.parentElement && el.parentElement.querySelector(':scope > .typedn'); if (old) old.remove(); if (want == null || !key || /[^\d.,eE+\s-]/.test(el.value)) return;
    let said = false; const look = () => {
      const now = document.querySelector('#page ' + key), got = now && now !== document.activeElement ? num(now.value) : null; if (got == null || Math.abs(got - want) <= 0.006 * Math.max(Math.abs(want), Math.abs(got))) return;
      const why = hi != null && want > hi ? ', the most this field takes' : lo != null && want < lo ? ', the least this field takes' : ', the nearest value this page can use', text = el.value + ' became ' + now.value + why + '.';
      const n = document.createElement('span'); n.className = 'hint typedn'; n.setAttribute('role', 'status'); n.textContent = text; if (!now.parentElement.querySelector(':scope > .typedn')) now.after(n); if (!said) C.log(text, 'w'); said = true;
    };
    [150, 1200, 4000].forEach(t => setTimeout(look, t));      /* a page may draw its card again when a model is ready */
  }, true);
})(CAE);
