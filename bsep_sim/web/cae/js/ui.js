// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: shared helpers, icons, status glyphs, application state, log, menus, dialogs. Loads after the old core.js / engine.js / fields.js, which supply api(), engine, fmt(), units and the schema fields. */
const CAE = window.CAE = {};
(function (C) {
  const q = (s, r) => (r || document).querySelector(s);
  const qa = (s, r) => [...(r || document).querySelectorAll(s)];
  const SVGNS = 'http://www.w3.org/2000/svg';
  const el = (t, a, txt) => { const e = document.createElementNS(SVGNS, t); for (const k in a) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; return e; };
  const cv = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const H = esc;                                        // html escape from core.js
  const interp = (xs, ys, x) => {
    const n = xs.length - 1; if (n < 0) return NaN; if (x <= xs[0]) return ys[0]; if (x >= xs[n]) return ys[n];
    let lo = 0, hi = n; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (xs[m] <= x) lo = m; else hi = m; }
    const a = ys[lo], b = ys[hi]; if (a == null || b == null) return a == null ? b : a;
    return a + (b - a) * (x - xs[lo]) / (xs[hi] - xs[lo] || 1);
  };
  const nearestIdx = (xs, x) => { let b = 0, d = 1e18; for (let i = 0; i < xs.length; i++) { const e = Math.abs(xs[i] - x); if (e < d) { d = e; b = i; } } return b; };
  const sorted = (xs, ys) => { const o = xs.map((x, i) => i).sort((a, b) => xs[a] - xs[b]); return [o.map(i => xs[i]), o.map(i => ys[i])]; };
  const arr = a => (a || []).map(v => (v == null ? NaN : v));
  const finite = a => a.filter(v => typeof v === 'number' && isFinite(v));

  /* ---- icons (the mockup set) ---- */
  const IC = {
    part: 'M3 5l5-2.5L13 5v6l-5 2.5L3 11ZM3 5l5 2.5L13 5M8 7.5v6', list: 'M3 4h10M3 8h10M3 12h10M2 4h.1M2 8h.1M2 12h.1', sketch: 'M2 13l1-3 7-7 2 2-7 7ZM9 4l2 2', edit: 'M3 13l1-3 6-6 2 2-6 6ZM9 5l2 2', dim: 'M2 11h12M2 9v4M14 9v4M5 7h6',
    cut: 'M8 2v12M2 8h12', table: 'M2.5 3.5h11v9h-11ZM2.5 7h11M7 3.5v9', info: 'M8 7v4.5M8 4.6v.1M8 1.8a6.2 6.2 0 1 0 0 12.4 6.2 6.2 0 0 0 0-12.4Z', mat: 'M3 3h10v10H3ZM3 8h10M8 3v10', sec: 'M3 4h10v8H3ZM3 7h10', assign: 'M3 3h10v10H3ZM5.5 8.2l2 2 3.5-4', layer: 'M2 6l6-3 6 3-6 3ZM2 9l6 3 6-3',
    move: 'M8 2v12M2 8h12M8 2l-2 2M8 2l2 2M8 14l-2-2M8 14l2-2', rot: 'M12.5 8A4.5 4.5 0 1 1 10 4M10 1.8V4.4H12.6', link: 'M6.5 9.5l3-3M5 8l-1.5 1.5a2.1 2.1 0 0 0 3 3L8 11M11 8l1.5-1.5a2.1 2.1 0 0 0-3-3L8 5', step: 'M3 12h3V8h3V4h4', out: 'M3 3h7v10H3ZM10 6h3M11.5 4.5L13 6l-1.5 1.5',
    prop: 'M3 3h10v10H3ZM6 6h4v4H6Z', flame: 'M8 2c1 3 4 4 4 7.5A4 4 0 0 1 4 9.5C4 8 5 7 5.5 5.5 6.5 6.5 7 6 8 2Z', drop: 'M8 2c2.5 3.4 4 5.2 4 7.2a4 4 0 0 1-8 0C4 7.2 5.5 5.4 8 2Z', load: 'M8 2v8M5 7l3 3 3-3M3 13h10', bc: 'M3 13l5-9 5 9ZM2 14.5h12', limit: 'M2 13V3M2 5h11M2 8.5h8M2 12h12',
    elem: 'M3 13V3h10v10ZM3 8h10M8 3v10', check: 'M3 8.5l3.3 3.3L13 4.5', task: 'M3 3h10v10H3ZM6 6h4M6 9h3', resp: 'M2 12c2 0 2-8 4-8s2 8 4 8 1-3 4-3', obj: 'M8 2.5a5.5 5.5 0 1 0 0 11 5.5 5.5 0 0 0 0-11ZM8 6a2 2 0 1 0 0 4 2 2 0 0 0 0-4Z',
    play: 'M5 3.5l7 4.5-7 4.5Z', job: 'M3 3h10v10H3ZM5.5 9.5l1.5 1.5 3.5-4', mon: 'M2.5 3h11v8h-11ZM6 13.5h4M8 11v2.5', chart: 'M2.5 13.5h11M4 13V8M7.5 13V4M11 13V6.5', cont: 'M3 3h10v10H3ZM3 6l10-1M3 9.5l10-1.5M3 12.5l10-2', xy: 'M3 2.5V13h10.5M4.5 10l3-4 2.5 2 3-4.5', box: 'M3 5l5-2.5L13 5v6l-5 2.5L3 11Z',
    fnew: 'M4 2h5l3 3v9H4ZM9 2v3h3', fopen: 'M2 5h4l1.5 1.5H14v6.5H2Z', fsave: 'M3 3h8l2 2v8H3ZM5.5 3v3h5V3M5.5 13V9h5v4', print: 'M4 6V2.5h8V6M3 6h10v5H3ZM5 9.5h6V13H5Z', zoom: 'M7 2.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9ZM10.3 10.3L14 14', fit: 'M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4M5.5 5.5h5v5h-5Z',
    pan: 'M8 2v12M2 8h12M8 2l-2 2M8 2l2 2M8 14l-2-2M8 14l2-2M2 8l2-2M2 8l2 2M14 8l-2-2M14 8l-2 2', undo: 'M5 6H10a3 3 0 0 1 0 6H6M5 6l2.5-2.5M5 6l2.5 2.5', redo: 'M11 6H6a3 3 0 0 0 0 6h4M11 6L8.5 3.5M11 6L8.5 8.5',
    wire: 'M3 5l5-2.5L13 5v6l-5 2.5L3 11ZM3 5l5 2.5L13 5M8 7.5v6', shade: 'M3 5l5-2.5L13 5v6l-5 2.5L3 11Z', cursor: 'M4 2l8 6-3.5.8L10.5 13 9 13.6 7 9.4 4.5 12Z', pal: 'M8 2.5a5.5 5.5 0 1 0 0 11c1 0 1.5-.7 1.2-1.5-.3-.8.2-1.5 1-1.5H12a2 2 0 0 0 2-2 5.5 5.5 0 0 0-6-6Z', iso: 'M2.5 5.5L8 2.5l5.5 3v5L8 13.5l-5.5-3Z',
    term: 'M2.5 3.5h11v9h-11ZM5 6.5l2 1.5-2 1.5M8.5 10h3', msg: 'M2 3h12v9H2ZM5 6h6M5 9h4', clock: 'M8 2a6 6 0 1 0 0 12A6 6 0 0 0 8 2ZM8 4.5V8l2.5 1.5', lock: 'M4 7h8v6H4ZM5.5 7V5a2.5 2.5 0 0 1 5 0v2', cal: 'M3 3.5h10v9H3ZM3 6.5h10M6 2v3M10 2v3'
  };
  const ico = n => '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"><path d="' + (IC[n] || IC.box) + '"/></svg>';
  const G = (cls, inner) => '<svg viewBox="0 0 14 14" class="g ' + cls + '">' + inner + '</svg>';
  const GL = {
    pass: G('ok', '<circle cx="7" cy="7" r="5.6" fill="none" stroke="currentColor" stroke-width="1.2"/><path d="M4.4 7.2l1.8 1.8 3.5-3.8" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>'),
    warn: G('warn', '<path d="M7 1.8 13 12.2H1Z" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round"/><path d="M7 5.6v3M7 10.1v.1" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>'),
    fail: G('fail', '<circle cx="7" cy="7" r="5.6" fill="none" stroke="currentColor" stroke-width="1.2"/><path d="M4.8 4.8l4.4 4.4M9.2 4.8l-4.4 4.4" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>'),
    stale: G('stale', '<path d="M11.4 7A4.4 4.4 0 1 1 9.9 3.7" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/><path d="M10.6 1.4v2.8H7.8" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>'),
    idle: G('idle', '<circle cx="7" cy="7" r="5.6" fill="none" stroke="currentColor" stroke-width="1.2" stroke-dasharray="2 2.2"/>'),
    need: G('need', '<circle cx="7" cy="7" r="5.6" fill="none" stroke="currentColor" stroke-width="1.2"/><path d="M7 4.2v3.4M7 9.4v.1" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>'),
    running: G('running', '<circle cx="7" cy="7" r="5.4" fill="none" stroke="currentColor" stroke-width="1.3" stroke-dasharray="8 6"/>'),
    coming: G('coming', '<circle cx="7" cy="7" r="5.6" fill="none" stroke="currentColor" stroke-width="1" stroke-dasharray="1 2.4"/>'),
    off: G('off', '<path d="M3 7h8" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>')
  };
  GL.ok = GL.pass; GL.failed = GL.fail.replace(/\bfail\b/, 'failed');
  const CHIPG = {
    fixed: '<svg viewBox="0 0 12 12" class="sg"><circle cx="6" cy="6" r="2.2" fill="currentColor"/></svg>',      /* no lock: the value can be typed over, a study leaves it alone */
    locked: '<svg viewBox="0 0 12 12" class="sg"><rect x="2.5" y="5.2" width="7" height="5" rx="1.2" fill="none" stroke="currentColor" stroke-width="1.1"/><path d="M4 5.2V3.8a2 2 0 0 1 4 0v1.4" fill="none" stroke="currentColor" stroke-width="1.1"/></svg>',
    solve: '<svg viewBox="0 0 12 12" class="sg"><path d="M2 4h8M2 8h8" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>',
    range: '<svg viewBox="0 0 12 12" class="sg"><path d="M1.5 6h9M3.5 3.8 1.3 6l2.2 2.2M8.5 3.8 10.7 6 8.5 8.2" fill="none" stroke="currentColor" stroke-width="1.1" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    target: '<svg viewBox="0 0 12 12" class="sg"><circle cx="6" cy="6" r="4.2" fill="none" stroke="currentColor" stroke-width="1.1"/><circle cx="6" cy="6" r="1.4" fill="currentColor"/></svg>',
    limit: '<svg viewBox="0 0 12 12" class="sg"><path d="M2 6h6.5M8.5 2.5v7" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/><path d="M6.5 4.2 8.5 6 6.5 7.8" fill="none" stroke="currentColor" stroke-width="1.1" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    need: '<svg viewBox="0 0 12 12" class="sg"><circle cx="6" cy="6" r="4.8" fill="none" stroke="currentColor" stroke-width="1.1"/><path d="M6 3.4v3M6 8.2v.1" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>'
  };
  const CHIPW = { fixed: 'Fixed', solve: 'Solve', range: 'Range', target: 'Target', limit: 'Limit', need: 'Needs input' };
  const WIKIG = '<svg class="wki" viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="5.2" fill="none" stroke="currentColor" stroke-width="1"/><path d="M6 5.3v3.2M6 3.3v.2" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>';

  /* ---- symbols: engineering symbols for the common quantities, words for the rest ---- */
  const sub = (b, s) => s ? b + '<sub>' + s + '</sub>' : b;
  const SY = { pc: sub('p', 'c'), of: 'O/F', md: 'ṁ', cs: 'c*', isp: sub('I', 'sp'), eps: 'ε', Tc: sub('T', 'c'), dp: 'Δp', At: sub('A', 't'), Dt: sub('D', 't'), Ls: 'L*', gam: 'γ' };

  /* ---- wiki affordance: a label that opens the matching section through wikimap.js ---- */
  /* free text from the server and the docs-derived notes quotes bar and K; pressures convert directly, temperatures only after a word that makes them absolute (a temperature difference would shift in degC) */
  /* ---- the unit switch for numbers the pages hold in mm, µm, bar, kg/s and N: C.conv(unit) gives the unit on the screen, null when it is the same ---- */
  const CONV = { mm: ['Lmm', 1e-3, 1], 'µm': ['Lum', 1e-6, 1], bar: ['P', 1e5, -1], 'kg/s': ['M', 1, 0], N: ['F', 1, 0] };
  C.conv = unit => {
    const m = /^(mm|µm|bar|kg\/s|N)(\((?:abs|g)\))?$/.exec(unit || ''); if (!m) return window.IMPERIAL ? IMPERIAL.conv(unit, U) : null;      /* MPa, m/s, kg and the rest: js/imperial.js */
     const [k, si, d] = CONV[m[1]], u = ku(k); if (u === m[1]) return null;
    return { u: u + (m[2] || ''), f: v => KIND[k].to(v * si), inv: v => KIND[k].from(v) / si, dp: n => Math.max(0, n + (u === 'atm' ? 0 : d)) };
  };
  /* a number that the server gives in `unit`, on the screen and back: u the unit shown, to and from for a value, d and di for a difference or an error */
  C.qty = unit => {
    const c = C.conv(unit === 'um' ? 'µm' : unit), same = v => v, val = f => v => (v == null ? null : f(v));      /* no value stays no value: null in a formula counts as 0 */
    if (c) return { u: c.u, to: val(c.f), from: val(c.inv), d: val(c.f), di: val(c.inv) };
    if (unit === 'K') return { u: ku('T'), to: val(KIND.T.to), from: val(KIND.T.from), d: same, di: same };
    return { u: unit === '-' ? '' : unit === 'um' ? 'µm' : unit || '', to: same, from: same, d: same, di: same };
  };
  const valueText = (v, dp, unit) => { const c = C.conv(unit); return c && isNum(v) ? fmt(c.f(v), c.dp(dp)) + ' ' + c.u : fmt(v, dp) + ' ' + unit; };
  C.uv = (v, unit) => { const c = C.conv(unit); return c && isNum(v) ? c.f(v) : v; }; C.uu = unit => (C.conv(unit) || { u: unit }).u; C.si = (v, unit) => { const c = C.conv(unit); return c && isNum(v) ? c.inv(v) : v; };      /* a number held in a metric unit, and that unit, as shown */
  C.valueText = valueText; C.unitForms = [];      /* functions that draw a form with typed values again after a change of units (main.js) */
  C.T = (v, dp) => kd('T', v, dp) + ' ' + ku('T'); C.dT = (v, dp) => kd('dT', v, dp) + ' ' + ku('dT');      /* a temperature, and a difference of temperatures */
  C.mmT = (v, dp) => valueText(v, dp, 'mm'); C.umT = (v, dp) => valueText(v, dp, 'µm'); C.flowT = (v, dp) => valueText(v, dp, 'kg/s'); C.forceT = (v, dp) => valueText(v, dp, 'N'); C.barT = (v, dp, kind) => valueText(v, dp, 'bar' + (kind || ''));
  /* a printed number and its unit, for a table row: [number, unit] in the units on the screen. Text that is not one number stays as it is. */
  C.unitPair = (text, unit) => {
    const c = C.conv(unit), m = c && /^([-+\u2212]?)([\d,]*\.?\d+)$/.exec(String(text)); if (!m) return [text, unit];
    const v = parseFloat(m[2].replace(/,/g, '')) * (m[1] === '-' || m[1] === '\u2212' ? -1 : 1), dp = (m[2].split('.')[1] || '').length; return [fmt(c.f(v), c.dp(dp)), c.u];
  };
  { const t = UNIT_TEXT.make({ conv: C.conv, tc: () => U.t === 'C', uT: () => ku('T'), fmt });
    /* a key of the design file in the words of its input: structures.n_fires is its label, structures.flange has none and reads 'flange' */
    const KEY = /\b(?:structures|injector|feed|cooling|limits|operating|chamber|gas_side|losses)(?:\.(?:\d+|[a-z][A-Za-z0-9_]*))+/g;
    const words = p => { if (/\.(?:py|md|csv|json|ya?ml)$/.test(p)) return p; const row = Object.values(C.ROWS || {}).flat().find(r => r.path === p), m = row ? String(row.lab).replace(/<[^>]*>/g, '') : typeof labelOf === 'function' ? labelOf(p, meta(p)) : p, w = m === p ? p.split('.').pop().replace(/_/g, ' ') : m.replace(/ \([^)]*\)$/, ''); return /^[A-Z][a-z]/.test(w) ? w.charAt(0).toLowerCase() + w.slice(1) : w; };
    C.unitText = s => { const x = t.text(s); return typeof x === 'string' ? (window.CAE_FIX ? CAE_FIX.names(x) : x).replace(/\s*\([a-z_]+\/[^()]*\.(?:py|md|csv|ya?ml)\b[^()]*\)/g, '').replace(KEY, words) : x; }; C.unitLabel = t.label; }      /* free text and labels, unit_text.js */
  /* rows of tables built by several helpers get their wiki link here: first cell of each row under the container */
  const LINKS = [['#libTbl', 'liner-registry'], ['#survBody', 'stress'], ['#printedBody', 'st-printed'], ['#feBody', 'wall-temp'],
    ['#injTbl', 'injector'], ['#injSpray', 'injector-friction'], ['#chugTbl', 'acoustics'], ['#tankTbl', 'feed'], ['#msParts', 'mass-volumes']];
  C.linkRows = root => {
    LINKS.forEach(([sel, id]) => { if (!WIKIMAP[id]) return; (root || document).querySelectorAll(sel + ' tr').forEach(tr => { const td = tr.querySelector('td'); if (!td || tr.querySelector('th') || td.querySelector('.wk,.wki-b,[data-wkgo]') || !td.textContent.trim()) return; td.innerHTML = wk(id, td.innerHTML); }); });
  };
  C.PRESET_LABEL = {};
  C.presetLabel = (n, kind) => (kind !== 'design' && C.PRESET_LABEL[n]) || n;
  C.localStamp = full => { const d = new Date(), z = n => String(n).padStart(2, '0'), t = z(d.getHours()) + ':' + z(d.getMinutes()); return full ? d.getFullYear() + '-' + z(d.getMonth() + 1) + '-' + z(d.getDate()) + ' ' + t : t; };
  /* a symbol in a label opens its own definition (docs/reference/symbols.md), the rest of the label opens the section of the quantity */
  const SYMS = [[sub('p', 'c'), 'pc'], [sub('p', 'e'), 'pe'], [sub('p', 'inj'), 'pinj'], [sub('p', 'sat'), 'psat'], [sub('I', 'sp'), 'isp'], [sub('T', 'c'), 'tc'], [sub('T', 'r'), 'tr'], [sub('A', 't'), 'throat'], [sub('D', 't'), 'throat'], [sub('A', 'o'), 'gain'],
    [sub('B', 'f'), 'gain'], [sub('p', '2'), 'pdown'], [sub('ρ', '1'), 'rho'], [sub('ρ', 'liquid'), 'rho'], ['O/F', 'of'], ['c*', 'cstar'], ['L*', 'lstar'], ['Δp', 'dp'], ['ṁ', 'mdot'], ['ε', 'eps'], ['γ', 'gamma']];
  /* the definition an input name opens: that of its symbol, when the name ends with one */
  C.symOf = html => { const s = SYMS.find(x => String(html).endsWith(x[0])); return s && WIKIMAP['sym-' + s[1]] ? 'sym-' + s[1] : null; };
  /* what a branch does besides showing its cards. The stage files fill it: C.branch('1.1', { act: { label, run, busy, off }, key: () => text beside the name, st: () => [state, why] })
     act.busy() is true while the main action runs, act.off() gives the reason it cannot run now, or ''. */
  /* C.branchLine[parent] = id => the same object, for lines that come and go. C.brOf(id) reads both */
  /* the name of a held material in words: CuCrZr_LPBF_solution_aged_RT -> CuCrZr LPBF, solution aged, room temperature data */
  /* the wheel over a picture scrolls the page until the picture is clicked. Then it zooms, until the pointer leaves. With Ctrl or Cmd, a pinch, or where nothing can scroll it always zooms */
  const pic = e => e.closest && (e.closest('#vp,.v3root') || (e.closest('canvas') || {}).parentElement); let armed = null;
  document.addEventListener('pointerdown', e => { armed = pic(e.target) || null; }, true);
  document.addEventListener('pointerover', e => { if (armed && !armed.contains(e.target)) armed = null; }, true);
  C.wheelZooms = (el, e) => {
    if (e.ctrlKey || e.metaKey || document.fullscreenElement || armed && armed === pic(el)) return true;
    for (let p = el.parentElement; p; p = p.parentElement) if (p.scrollHeight > p.clientHeight + 1 && (p === document.documentElement || /auto|scroll/.test(getComputedStyle(p).overflowY))) return false;
    return true;
  };
  C.matName = n => { if (!n) return ''; const w = [[/solutionannealed/, 'solution annealed'], [/twostepaged/, 'two-step aged'], [/stressrelief(\d+)C/, 'stress relieved at $1 °C'], [/annealed(\d+)C/, 'annealed at $1 °C'], [/asbuilt/, 'as built'], [/direct_aged/, 'direct aged'], [/solution_aged/, 'solution aged'], [/_(\d+)deg/, ' at $1°'], [/_RT$/, ', room temperature data'], [/_SAA/, ', solution annealed and aged'], [/_HIP/, ', hot isostatic pressed'], [/wrought_Haynes$/, 'wrought, Haynes data']]; let t = String(n); w.forEach(([a, b]) => { t = t.replace(a, b); }); t = t.replace(/_/g, ' ').replace(/ ,/g, ','); return t.replace(/^(\w+) (LPBF|wrought) (?=\w)/, '$1 $2, '); };
  C.here = () => String(A.node || '').replace(/^r:/, '');      /* the branch on the screen, under Model or under Results */
  C.oxName = () => { const x = ((typeof engine !== 'undefined' && engine.cfg && engine.cfg.operating) || {}).oxidizer || 'LOX'; return { LOX: 'LOx' }[x] || x; };
  C.branchLine = {}; C.brOf = id => C.BR[id] || (C.branchLine[String(id).split('/')[0]] && /\//.test(id) ? C.branchLine[String(id).split('/')[0]](id) : null) || {};
  C.progBox = (name, label) => '<div class="empty">' + (label || 'Calculating') + '</div>';          // until r10_load.js puts the real one in
  C.BR = {}; C.branch = (id, o) => Object.assign(C.BR[id] = C.BR[id] || {}, o);

  /* draws a part of the page again and gives the focus back to the same control: the one with the same id, else the same data, else the same place */
  /* typing goes on in the new box where it was in the old one. What is not in the design yet stays as typed, and so does "0.60" for 0.6. The cursor keeps its place, at the end in a
     number box. A box that nobody typed in is selected whole */
  let keeping = false;
  const typedOn = (a, to) => {
    if (!a._typed) { to.select(); return; } const at = a.selectionStart, num = a.type === 'number'; if (a._open || (num && a.value !== '' && Number(to.value) === Number(a.value))) to.value = a.value;
    to._typed = true; to._open = a._open; to._kept = true; if (num) to.type = 'text'; const e = at == null ? to.value.length : at; to.setSelectionRange(e, e); if (num) to.type = 'number';
  };
  if (typeof document !== 'undefined') {
    document.addEventListener('input', e => { e.target._typed = e.target._open = true; }, true); document.addEventListener('change', e => { e.target._open = false; }, true);
    document.addEventListener('focusout', e => { const t = e.target; if (keeping) return; if (t._kept && t._open) t.dispatchEvent(new Event('change', { bubbles: true })); t._typed = false; });      // the browser sends no change for a value that was carried over
  }
  C.keepFocus = (host, draw_) => {
    const a = document.activeElement, F = 'a[href],button,input,select,textarea,[tabindex]'; if (!a || a === host || !host.contains(a)) return draw_();
    const mark = e => e.tagName + '|' + e.id + '|' + Object.entries(e.dataset).filter(([k]) => k !== 't').map(x => x.join('=')).join('&') + '|' + (e.parentElement ? e.parentElement.id : ''), m = mark(a), n = [...host.querySelectorAll(F)].indexOf(a), same = [...host.querySelectorAll(F)].filter(e => mark(e) === m).indexOf(a);
    keeping = true; try { draw_(); } finally { keeping = false; } const all = [...host.querySelectorAll(F)], to = all.filter(e => mark(e) === m)[same] || (all[n] && all[n].tagName === a.tagName ? all[n] : all.slice(0, n).reverse().find(e => e.tagName === a.tagName && !e.disabled) || null); if (to && !to.disabled) { to.focus({ preventScroll: true }); if (to !== a && to.tagName === 'INPUT' && a.type === to.type && /^(number|text)$/.test(a.type)) typedOn(a, to); } else if (to || all[n]) { const e = all.slice(n).find(x => !x.disabled); if (e) e.focus({ preventScroll: true }); }
  };
  C.symLink = html => { let s = String(html); if (/<\w+ /.test(s)) return s; SYMS.forEach(([t, id], n) => { s = s.replace(new RegExp('(^|[\\s(>])' + t.replace(/[*/]/g, '\\$&') + '(?=$|[\\s,.)<])'), (m, a) => a + '\u0001' + n + '\u0002'); });
    return s.replace(/\u0001(\d+)\u0002/g, (m, n) => '<span class="syl" data-wkgo="sym-' + SYMS[n][1] + '" title="' + H(WIKIMAP['sym-' + SYMS[n][1]][1]) + '">' + SYMS[n][0] + '</span>'); };
  const wk = (id, html) => (WIKIMAP[id] ? '<span class="wk" tabindex="0" role="link" data-wkgo="' + id + '" title="' + H(WIKIMAP[id][1]) + '">' + C.symLink(html) + WIKIG + '</span>' : html);
  const wki = (id, twin) => (WIKIMAP[id] ? '<span class="wki-b"' + (twin ? ' aria-hidden="true"' : ' tabindex="0" role="link"') + ' data-wkgo="' + id + '" title="' + H(WIKIMAP[id][1]) + ' Opens the wiki." style="display:inline-flex">' + WIKIG + '</span>' : '');
  const cap = (id, title, subt, right) => '<div class="cap"><span data-wkgo="' + id + '" class="wk" tabindex="0" role="link" style="cursor:pointer">' + title + '</span>' + wki(id, true) + (subt ? '<span class="sub">' + subt + '</span>' : '') + (right ? '<span class="right">' + right + '</span>' : '') + '</div>';

  /* ---- application state ---- */
  const A = C.A = {
    mode: 'design', stage: 'combustion', node: null, tab: 'model', view: '2d', cmap: 'perceptual', nb: 256, open: new Set(), cursor: null, wire: false,
    field: { combustion: 'mach', nozzle: 'mach', material: 'assign', cooling: 'wall_t', structure: 'mises', injector: 'elements', feed: 'press', igniter: 'plain', make: 'roof', vehicle: 'plain', extension: 'plain' },
    cs: 'Design point', ran: {}, edits: {}, sig: {}, pending: {}, running: {}, stress: null, materials: null, hist: [], hi: 0, jobs: [], jobSeq: 0, emb: null,
    frozen: null, vpH: 270, notes: {}, mat: null
  };
  const CASES = ['Design point', 'Start-up', 'Shutdown', 'Three fires'];

  /* ---- messages ---- */
  const log = C.log = (m, cls) => {
    const L = q('#log'); if (!L) return; const was = L.querySelector('#cmdrow') ? q('#cmdrow').previousElementSibling : L.lastElementChild; if (was && was._m === m && was.className === (cls || '')) { was._n = (was._n || 1) + 1; was.textContent = m + ' (' + was._n + ' times)'; return; }      /* the same line again adds to its count */
    const d = document.createElement('div'); d._m = m; if (cls) d.className = cls; d.textContent = m;
    const cmd = q('#cmdrow'); L.insertBefore(d, cmd || null); while (L.children.length > 400) L.removeChild(L.firstChild); L.scrollTop = L.scrollHeight;
  };

  /* ---- tooltip ---- */
  C.tip = (el_, t) => { let tp = q('#tip'); if (!tp) { tp = document.createElement('div'); tp.id = 'tip'; document.body.appendChild(tp); } tp.textContent = t; const r = el_.getBoundingClientRect(); tp.style.left = Math.min(innerWidth - 330, r.left) + 'px'; tp.style.top = (r.bottom + 6) + 'px'; tp.classList.add('on'); };
  C.untip = () => { const t = q('#tip'); if (t) t.classList.remove('on'); };
  document.addEventListener('mouseover', e => { const a = e.target.closest('[data-tip]'); if (a) C.tip(a, a.dataset.tip); });
  document.addEventListener('mouseout', e => { if (e.target.closest('[data-tip]')) C.untip(); });

  /* ---- menus ---- */
  const closeMenus = C.closeMenus = () => { qa('#popmenu').forEach(m => m.remove()); qa('.menubar .mi.open').forEach(m => m.classList.remove('open')); };
  C.menuAt = (x, y, items, cls) => {
    closeMenus(); const m = document.createElement('div'); m.className = cls || 'dd'; m.id = 'popmenu';
    items.forEach(it => {
      if (!it) { m.appendChild(document.createElement('hr')); return; }
      const d = document.createElement('div');
      if (it.hd) { d.className = 'hd'; d.textContent = it.hd; } else {
        d.innerHTML = '<span>' + H(it.t) + '</span>' + (it.k ? '<em>' + H(it.k) + '</em>' : ''); if (it.dis) d.className = 'dis'; if (it.cur) d.classList.add('cur');
        d.onclick = () => { if (it.dis) return; closeMenus(); it.f && it.f(); };
      }
      m.appendChild(d);
    });
    m.style.left = x + 'px'; m.style.top = y + 'px'; document.body.appendChild(m);
    const r = m.getBoundingClientRect(); if (r.right > innerWidth) m.style.left = (innerWidth - r.width - 4) + 'px'; if (r.bottom > innerHeight) m.style.top = Math.max(4, innerHeight - r.height - 4) + 'px';
  };
  document.addEventListener('mousedown', e => { if (!e.target.closest('#popmenu') && !e.target.closest('.menubar .mi') && !e.target.closest('.sel,.cb')) closeMenus(); });

  /* ---- dialogs ---- */
  C.closeDialog = () => qa('#modal').forEach(m => { const o = m.opener; m.remove(); if (o && o.isConnected && o.focus) o.focus(); });
  C.dialog = (title, bodyHTML, buttons, o) => {
    const opener = document.activeElement; C.closeDialog(); o = o || {}; const m = document.createElement('div'); m.className = 'modal'; m.id = 'modal'; m.opener = opener;
    m.innerHTML = '<div class="dlg" style="' + (o.w ? 'min-width:' + o.w + 'px;max-width:' + o.w + 'px' : '') + '"><header>' + H(title) + '<b id="dx">&#10005;</b></header>' + bodyHTML + '<footer>' + (buttons || [['OK', 'ok', 1], ['Cancel', 'cancel']]).map(b => '<button class="bt' + (b[2] ? ' def' : '') + '" data-b="' + b[1] + '">' + H(b[0]) + '</button>').join('') + '</footer></div>';
    document.body.appendChild(m);
    const done = k => { const r = o.on && o.on(k, m); if (r !== false) C.closeDialog(); };
    qa('[data-b]', m).forEach(b => b.onclick = () => done(b.dataset.b)); q('#dx', m).onclick = () => C.closeDialog();
    m.addEventListener('mousedown', e => { if (e.target === m) C.closeDialog(); });
    m.addEventListener('keydown', e => { if (e.key === 'Escape') C.closeDialog(); else if (e.key === 'Enter' && e.target.tagName === 'INPUT') done('ok'); });
    const f = q('input,select', m); if (f) f.focus(); else { m.tabIndex = -1; m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true'); m.focus(); }
    return m;
  };

  /* ---- floating window (drag by the header) ---- */
  C.makeDraggable = f => {
    const h = q('header', f); if (!h) return;
    h.onmousedown = e => { if (e.target.closest('[data-close]')) return; const r = f.getBoundingClientRect(), ox = e.clientX - r.left, oy = e.clientY - r.top; const mv = ev => { f.style.left = Math.max(0, ev.clientX - ox) + 'px'; f.style.top = Math.max(0, ev.clientY - oy) + 'px'; f.style.right = 'auto'; }; const up = () => { document.removeEventListener('mousemove', mv); document.removeEventListener('mouseup', up); }; document.addEventListener('mousemove', mv); document.addEventListener('mouseup', up); };
  };

  Object.assign(C, { q, qa, el, cv, H, interp, nearestIdx, sorted, arr, finite, IC, ico, GL, CHIPG, CHIPW, WIKIG, SY, sub, wk, wki, cap, CASES });
})(CAE);
