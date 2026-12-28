// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the unit switch for free text (flags of the solver, formulas of the hand checks, captions). Pure, tested in node (tests/test_unit_text.py).
   make(o) gives { text, label }. o: conv(unit) -> { u, f, dp } or null when the unit stays, tc() true when temperatures are shown in °C, uT() its unit,
   fmt(value, decimals). A temperature converts only when the text shows that it is one. A difference of temperatures keeps its number. The rest stays in K. A unit without a number stays: in the key "x_a -> x_b mm" of a list it names
   the unit of the bare numbers that follow. */
(function (root) {
  const NUM = '\\d[\\d,]*(?:\\.\\d+)?', SEP = ' to | and | -> |\\/|-|\u2013', LIST = '[-+\u2212]?' + NUM + '(?:(?:' + SEP + ')' + NUM + ')*';      /* one number, or "10 to 20", "20-37", "3/4/5" before one unit */
  const TXT = new RegExp('(^|[\\s(=~<>|±])(' + LIST + ')(\\s?)(mm|µm|um|bar(?:\\((?:abs|g)\\))?|kg\\/s|N|K)(?![\\w²³/^(-])', 'g'), CUT = new RegExp('(?<=\\d)(' + SEP + ')(?=\\d)');
  const val = v => parseFloat(v.replace(/,/g, '').replace('\u2212', '-')), dps = v => (v.split('.')[1] || '').length, ZERO = 273.15;
  const DIFF = /(\bby|\bd[Tt]\w*\|?|margin|\brise|\bgains?|offset|error|spread|residual)[ =:]*(of |about )?$/, DIFF2 = /^ (of heating|margin|per\b|rise|higher|lower|hotter|colder|short|to spare)/, SMALL2 = /^ (below|above|over|under)\b/;
  const AND = / (K|°C) (hotter|colder|higher|lower)\b[^.;:]* and $/;      /* the second of two differences: "28 K hotter here and 80 K there" */
  const ABS = /(\babove|\bjacket from|\bbelow|\bat|\bnear|reaches|\bover|\bunder|exceeds|temperature|hot \(|\bT\w* ?=|\bTc \([^)]*\) =|=|~|<|>) ?$/;
  const make = o => ({
    label: t => String(t == null ? '' : t).replace(/(, | \(|^)(mm|µm|bar(?:\((?:abs|g)\))?|kg\/s|N|K)(?=\)?$)/, (m, a, u) => { const c = o.conv(u); return a + (c ? c.u : u === 'K' ? o.uT() : u); }),
    text: t => {
      t = String(t == null ? '' : t).replace(TXT, (m, a, list, sp, u, at, all) => {
        const each = f => a + list.split(CUT).map((p, i) => (i % 2 ? p : f(p))).join('');
        if (u !== 'K') { const c = o.conv(u === 'um' ? 'µm' : u); const f = v => { const y = c.f(val(v)); let n = c.dp(dps(v)); while (y && n < 6 && Math.abs(y) < 0.5 * 10 ** -n) n++; return o.fmt(y, n); };      /* 1 mm is 0.04 in, not 0.0 in */
          return c ? each(f) + (sp || ' ') + c.u : m; }
        if (!o.tc()) return m;
        const before = all.slice(0, at) + a, after = all.slice(at + m.length), lo = Math.min(...list.split(CUT).filter((p, i) => !(i % 2)).map(val));
        if (/^[-+\u2212]/.test(list) || DIFF.test(before) || lo < ZERO && AND.test(before) || DIFF2.test(after) || lo < ZERO && SMALL2.test(after) && !ABS.test(before)) return a + list + sp + o.uT();
        return lo >= ZERO || ABS.test(before) ? each(v => o.fmt(val(v) - ZERO, dps(v))) + sp + o.uT() : m;
      });
      return o.tc() ? t.replace(/ per K\b/g, ' per ' + o.uT()) : t;
    }
  });
  if (typeof module !== 'undefined' && module.exports) module.exports = { make }; else root.UNIT_TEXT = { make };
})(typeof window !== 'undefined' ? window : globalThis);
