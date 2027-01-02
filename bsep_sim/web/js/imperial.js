// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* The imperial side of the units that have no switch of their own. Each follows one of the switches of the Units menu: MPa follows pressure = psi,
   lengths, areas, volumes, speeds and heat transfer coefficients follow length = in, and kg and g/s follow flow = lb/s. Stored values stay SI.
   conv(unit, U) is the one table of factors. text(s, U) converts "number unit" in free text. In a browser the rest of the file converts what is on the
   screen, so that a page does not have to: a number with its unit, a number beside a unit, and the cells under a column or row named "..., unit".
   Input boxes are never touched here: a form converts its own values with conv (C.conv in cae/js/ui.js). Tested in tests/test_imperial.py. */
(function (root) {
  const LB = 0.45359237, IN = 0.0254, FT = 0.3048, GAL = 231 * IN * IN * IN, MILE = 5280 * FT, G0 = 9.80665, BTU = 1055.05585262;      /* exact definitions, international table Btu */
  const PSI = LB * G0 / (IN * IN), BTU_HFT2F = BTU / (3600 * FT * FT * 5 / 9);
  /* [names in metric, setting, value of the setting that picks imperial, imperial unit, factor from metric] */
  const TABLE = [
    [['MPa'], 'p', 'psi', 'ksi', 1e6 / (1000 * PSI)],
    [['m/s'], 'l', 'in', 'ft/s', 1 / FT],
    [['kg'], 'm', 'lb/s', 'lb', 1 / LB],
    [['g/s'], 'm', 'lb/s', 'lb/s', 1e-3 / LB],
    [['L'], 'l', 'in', 'US gal', 1e-3 / GAL],
    [['L/s'], 'l', 'in', 'US gal/s', 1e-3 / GAL],
    [['W/(m² K)', 'W/(m2 K)', 'W/m²K', 'W/m2K', 'W/m² K', 'W/(m²K)'], 'l', 'in', 'Btu/(h ft² °F)', 1 / BTU_HFT2F],
    [['kW/(m² K)', 'kW/(m2 K)', 'kW/m²K', 'kW/m2K', 'kW/(m²K)'], 'l', 'in', 'Btu/(h ft² °F)', 1e3 / BTU_HFT2F],
    [['mm²', 'mm2'], 'l', 'in', 'in²', 1e-6 / (IN * IN)],
    [['cm²', 'cm2'], 'l', 'in', 'in²', 1e-4 / (IN * IN)],
    [['m'], 'l', 'in', 'ft', 1 / FT],
    [['km'], 'l', 'in', 'mi', 1000 / MILE]
  ];
  const BY = new Map(); TABLE.forEach(r => r[0].forEach(n => BY.set(n, r)));
  const active = U => TABLE.some(r => U[r[1]] === r[2]);

  /* the unit on the screen for a metric unit, or null when it stays. A basis such as MPa(g) is kept. */
  function conv(unit, U) {
    const s = String(unit || ''), m = /\((?:abs|g)\)$/.exec(s), r = BY.get(m ? s.slice(0, m.index) : s); if (!r || U[r[1]] !== r[2]) return null;
    const k = r[4], more = Math.max(0, Math.round(-Math.log10(k) + 0.2));      /* decimals that keep the precision of the metric number */
    return { u: r[3] + (m ? m[0] : ''), k, f: v => v * k, inv: v => v / k, dp: n => Math.max(0, n + more) };
  }

  /* ---- free text ---- */
  const NUM = '\\d+(?:,\\d{3})*(?:\\.\\d+)?(?:e[-+]?\\d+)?', SEP = ' to | and | -> | [<>] | × |\\/|-|\u2013|, (?=[-+\u2212]?' + NUM + '(?:, [-+\u2212]?' + NUM + ')* and [-+\u2212]?\\d)', LIST = '[-+\u2212]?' + NUM + '(?:(?:' + SEP + ')[-+\u2212]?' + NUM + ')*';
  const UNITS = [...BY.keys()].sort((a, b) => b.length - a.length).map(u => u.replace(/[()/]/g, '\\$&')).join('|');
  const TXT = new RegExp('(^|[\\s(\\[=~<>|±:,;×≤≥Ø])(' + LIST + ')([\\s\u00a0\u202f])(' + UNITS + ')(?![\\w²³·^*√/]|-[A-Za-z]| m[\\^²³/])', 'g');
  const CUT = new RegExp('(?<!\\de)(' + SEP + ')(?=[-+\u2212]?\\d)'), PURE = new RegExp('^\\s*(' + LIST + ')\\s*$');
  /* one number as it is written, times k, to as many significant figures as it had (at least two) */
  function scaled(s, k) {
    const neg = /^[-\u2212]/.test(s), plus = s[0] === '+', body = s.replace(/^[-+\u2212]/, ''), v = parseFloat(body.replace(/,/g, '')); if (!Number.isFinite(v)) return s;
    const digits = body.replace(/e.*$/, '').replace(/[.,]/g, '').replace(/^0+/, ''), sf = Math.max(2, Math.min(8, digits.length)), y = v * k;
    let out = '0';
    if (y && /e/i.test(body)) out = y.toExponential(sf - 1);
    else if (y) { const e = Math.floor(Math.log10(Math.abs(y))), dp = Math.max(0, Math.min(8, sf - 1 - e)); out = y.toFixed(dp); if (dp && !/\.\d/.test(s)) out = out.replace(/\.?0+$/, ''); if (/,/.test(s) || Math.abs(y) >= 1e4) out = out.replace(/^\d+/, d => d.replace(/\B(?=(\d{3})+$)/g, ',')); }
    return (neg && +out !== 0 ? (s[0] === '-' ? '-' : '\u2212') : plus ? '+' : '') + out;
  }
  const list = (s, k) => s.split(CUT).map((p, i) => (i % 2 ? p : scaled(p, k))).join('');
  function text(s, U) {
    if (s == null || !active(U)) return s;
    return String(s).replace(TXT, (m, a, num, sp, u) => { const c = conv(u, U); return c ? a + list(num, c.k) + sp + c.u : m; });
  }
  /* "Speed, m/s" or "Speed (m/s)" or "Speed, m/s, unvalidated": {unit, renamed} when the named unit changes */
  const NAMED = new RegExp('(, | \\()(' + UNITS + ')(\\((?:abs|g)\\))?(?=$|\\)|, | \\()');
  function named(s, U) {
    const m = NAMED.exec(String(s || '')); if (!m) return null; const c = conv(m[2] + (m[3] || ''), U);
    return c ? { k: c.k, u: c.u, text: s.slice(0, m.index) + m[1] + c.u + s.slice(m.index + m[0].length) } : null;
  }
  const number = (s, k) => { const m = PURE.exec(String(s)); return m ? String(s).replace(m[1], () => list(m[1], k)) : null; };
  const api = { TABLE, conv, text, named, number, active };
  if (typeof module !== 'undefined' && module.exports) { module.exports = api; return; }
  root.IMPERIAL = api;
  if (!root.document) return;

  /* ---- on the screen ---- */
  const SKIP = 'script,style,textarea,input,select,code,pre,[contenteditable],[data-metric],.wiki,#wiki,.wk-body';
  const done = new Map();      /* text node -> [as the page wrote it, as it is shown] */
  const write = (n, v) => { if (v === n.nodeValue) return; const had = done.get(n); done.set(n, [had && had[1] === n.nodeValue ? had[0] : n.nodeValue, v]); n.nodeValue = v; };
  const fresh = n => { const had = done.get(n); return !had || had[1] !== n.nodeValue; };      /* not yet converted by us */
  const orig = n => (fresh(n) ? n.nodeValue : done.get(n)[0]);      /* as the page wrote it */
  const back = n => { if (n && !fresh(n)) n.nodeValue = done.get(n)[0]; };
  const skipped = n => { const e = n.nodeType === 1 ? n : n.parentElement; return !e || !!e.closest(SKIP); };
  const textNodes = el => { const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), out = []; let n; while ((n = w.nextNode())) if (n.nodeValue.trim() && !skipped(n)) out.push(n); return out; };
  /* the one text node of an element that holds nothing but a number, or null */
  const lone = el => { if (!el || el.querySelector('input,select,textarea')) return null; const l = textNodes(el); return l.length === 1 && PURE.test(l[0].nodeValue) ? l[0] : null; };
  const scale = (n, k) => { if (n && fresh(n)) write(n, number(n.nodeValue, k)); };

  function inline(el) { for (const n of textNodes(el)) if (fresh(n)) write(n, text(n.nodeValue, root.U_NOW())); }
  /* <b>12</b><u>MPa</u> */
  function beside(el) {
    for (const u of [el, ...el.querySelectorAll('u,td,span,small,em,i')]) {
      if (u.childNodes.length !== 1 || u.firstChild.nodeType !== 3 || skipped(u)) continue;
      const was = orig(u.firstChild), s = was.trim(), c = conv(s, root.U_NOW()); if (!c) continue;
      let p = u.previousSibling; while (p && p.nodeType === 3 && !p.nodeValue.trim()) p = p.previousSibling;
      const n = !p ? null : p.nodeType === 3 ? (PURE.test(p.nodeValue) ? p : null) : lone(p); if (!n) continue;
      scale(n, c.k); if (fresh(u.firstChild)) write(u.firstChild, was.replace(s, c.u));
    }
  }
  /* the text node of a cell or label that names a unit. A column header can be the unit alone */
  const bare = (s, U) => { const c = conv(s.trim(), U); return c && { k: c.k, u: c.u, text: s.replace(s.trim(), c.u) }; };
  const namer = (el, head) => { for (const n of textNodes(el)) { const was = orig(n), h = named(was, root.U_NOW()) || (head && bare(was, root.U_NOW())); if (h && (fresh(n) || n.nodeValue.includes(h.u))) return { n, h }; } return null; };
  const rename = x => { if (fresh(x.n)) write(x.n, x.h.text); };
  function tables(el) {
    const own = el.closest('table'), all = [...el.querySelectorAll('table')]; if (own) all.push(own);
    for (const t of all) {
      let heads = [];      /* [column, what it names, its cells] under the last header row */
      /* a column with a number that cannot be converted keeps its unit and its numbers */
      const settle = () => heads.forEach(([, x, under]) => {
        if (under.some(c => /\d/.test(c.textContent) && !lone(c) && !c.querySelector('input,select') && !c.textContent.includes(x.h.u))) { back(x.n); under.forEach(c => back(lone(c))); return; }
        under.forEach(c => scale(lone(c), x.h.k)); if (!under.some(c => c.querySelector('input,select'))) rename(x);
      });
      for (const tr of t.rows) {
        const cells = [...tr.cells], isHead = cells.length && cells.every(c => c.tagName === 'TH'); let col = 0;
        if (isHead) { settle(); heads = []; cells.forEach(c => { if (c.colSpan === 1) { const x = namer(c, true); if (x) heads.push([col, x, []]); } col += c.colSpan; }); continue; }
        for (const c of cells) { const h = heads.find(x => x[0] === col); col += c.colSpan; if (h) h[2].push(c); }
        const x = cells.length > 1 && namer(cells[0]); if (x) { let hit = false; cells.slice(1).forEach(c => { const n = lone(c); if (n) { scale(n, x.h.k); hit = true; } }); if (hit) rename(x); }
      }
      settle();
    }
  }
  /* <span>Speed, m/s</span><b>3</b> */
  function pairs(el) {
    for (const e of el.querySelectorAll('span,label,dt,b,em')) {
      if (e.closest('table') || skipped(e)) continue; const next = e.nextElementSibling, n = next && lone(next); if (!n) continue;
      const x = namer(e); if (x) { scale(n, x.h.k); rename(x); }
    }
  }
  const apply = el => { if (!el.isConnected || skipped(el)) return; inline(el); beside(el); tables(el); pairs(el); };

  let watcher = null;
  const watch = () => { if (watcher) watcher.observe(document.body, { subtree: true, childList: true, characterData: true }); };
  function run(records) {
    const els = new Set();
    for (const r of records) { let e = r.target.nodeType === 1 ? r.target : r.target.parentElement; if (!e) continue; if (e.parentElement && e !== document.body && !/^(DIV|TABLE|BODY|SECTION|svg|g)$/.test(e.tagName)) e = e.parentElement.closest('table,div,section,svg,body') || e.parentElement; els.add(e); }
    watcher.disconnect(); els.forEach(apply); watch();
  }
  function restore() { for (const [n, [was, shown]] of done) if (n.nodeValue === shown) n.nodeValue = was; done.clear(); }
  /* put the page back as it was written, then convert it for the units now picked */
  function refresh() {
    if (watcher) { watcher.disconnect(); watcher = null; }
    restore(); if (!active(root.U_NOW())) return;
    watcher = new MutationObserver(run); apply(document.body); watch();
  }
  api.refresh = refresh; api.restore = restore;
  /* text drawn on a canvas (3-D labels, video frames) */
  const C2 = root.CanvasRenderingContext2D && root.CanvasRenderingContext2D.prototype;
  if (C2) for (const f of ['fillText', 'measureText']) { const was = C2[f]; C2[f] = function (s, ...a) { return was.call(this, text(s, root.U_NOW()), ...a); }; }
  const start = () => { refresh(); const set = root.setUnit; if (set) root.setUnit = (k, v) => { if (watcher) { watcher.disconnect(); watcher = null; } restore(); set(k, v); refresh(); }; setInterval(() => { for (const n of done.keys()) if (!n.isConnected) done.delete(n); }, 30000); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})(typeof window !== 'undefined' ? window : globalThis);
