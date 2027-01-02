// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* ============ basics ============ */
const $ = id => document.getElementById(id);
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const isNum = v => typeof v === 'number' && Number.isFinite(v);
const fmt = (v, dp = 0) => { if (!isNum(v)) return '-'; return Number(v).toLocaleString('en-GB', { minimumFractionDigits: dp, maximumFractionDigits: dp }).replace('-', '−') };
const sgn = (v, dp = 0) => (v > 1e-9 ? '+' : v < -1e-9 ? '−' : '') + fmt(Math.abs(v), dp);
/* significant digits, no grouping: used for text inside inputs so a typed value survives the round trip */
const sig = (v, n = 5) => { if (!isNum(v)) return ''; if (v === 0) return '0'; return String(+v.toPrecision(n)) };
const dig = v => { const a = Math.abs(v); return a >= 1000 ? 0 : a >= 100 ? 1 : a >= 10 ? 2 : a >= 1 ? 3 : 4 };
const G0 = 9.80665;
const css = h => getComputedStyle(document.documentElement).getPropertyValue(h).trim();
const ls = { get(k, d) { try { const v = localStorage.getItem('bsep' + k); return v === null ? d : v } catch (e) { return d } }, set(k, v) { try { localStorage.setItem('bsep' + k, v) } catch (e) { } } };
function niceTicks(lo, hi, n) { if (!(hi > lo)) return [lo]; const raw = (hi - lo) / n, m = Math.pow(10, Math.floor(Math.log10(raw))), r = raw / m, st = (r < 1.5 ? 1 : r < 3 ? 2 : r < 7 ? 5 : 10) * m, o = []; for (let v = Math.ceil(lo / st - 1e-9) * st; v <= hi + st * 1e-6; v += st) o.push(+v.toFixed(8)); return o }
function lerpArr(xs, ys, x) { if (!xs || !ys || !xs.length) return NaN; const n = xs.length - 1; if (n < 0) return NaN; if (x <= xs[0]) return ys[0]; if (x >= xs[n]) return ys[n]; let lo = 0, hi = n; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (xs[m] <= x) lo = m; else hi = m } return ys[lo] + (ys[hi] - ys[lo]) * (x - xs[lo]) / (xs[hi] - xs[lo]) }
const getPath = (o, p) => { for (const s of String(p).split('.')) { if (o == null) return undefined; o = o[s] } return o };
function setPath(o, p, v) { const s = String(p).split('.'); let c = o; for (let i = 0; i < s.length - 1; i++) { if (c[s[i]] == null) c[s[i]] = /^\d+$/.test(s[i + 1]) ? [] : {}; c = c[s[i]] } c[s[s.length - 1]] = v }
const clone = o => o === undefined ? undefined : JSON.parse(JSON.stringify(o));
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const debounce = (f, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => f(...a), ms) } };
const num = s => { s = String(s).trim().replace(/,/g, '.').replace('−', '-'); if (s === '' || !/^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$/.test(s)) return NaN; return parseFloat(s) };

/* ============ units ============ */
const UNITS = {
  p: { bar: [1e-5, 'bar'], psi: [1 / 6894.757293, 'psi'], atm: [1 / 101325, 'atm'] },
  t: { K: [1, 'K'], C: [1, '°C'] },
  l: { mm: [1e3, 'mm'], in: [1 / 0.0254, 'in'] },
  f: { N: [1, 'N'], lbf: [1 / 4.4482216152605, 'lbf'] },
  m: { 'kg/s': [1, 'kg/s'], 'lb/s': [1 / 0.45359237, 'lb/s'] }
};
const U = { p: ls.get('U_p', 'bar'), t: ls.get('U_t', 'K'), l: ls.get('U_l', 'mm'), f: ls.get('U_f', 'N'), m: ls.get('U_m', 'kg/s') };
/* the same settings for the units that have no switch of their own: js/imperial.js */
if (typeof window !== 'undefined') window.U_NOW = () => U;
/* kinds: what a stored SI value is. P Pa, T K, Lmm metres shown in mm, Lm metres shown in m, Lum metres shown in um, F N, M kg/s, '' none. */
const KIND = {
  P: { to: v => v * UNITS.p[U.p][0], from: v => v / UNITS.p[U.p][0], u: () => UNITS.p[U.p][1] },
  T: { to: v => U.t === 'C' ? v - 273.15 : v, from: v => U.t === 'C' ? v + 273.15 : v, u: () => UNITS.t[U.t][1] },
  dT: { to: v => v, from: v => v, u: () => UNITS.t[U.t][1] },
  Lmm: { to: v => v * UNITS.l[U.l][0], from: v => v / UNITS.l[U.l][0], u: () => UNITS.l[U.l][1] },
  Lm: { to: v => U.l === 'in' ? v / 0.0254 : v, from: v => U.l === 'in' ? v * 0.0254 : v, u: () => U.l === 'in' ? 'in' : 'm' },
  Lum: { to: v => U.l === 'in' ? v * 1e3 / 0.0254 : v * 1e6, from: v => U.l === 'in' ? v * 0.0254 / 1e3 : v / 1e6, u: () => U.l === 'in' ? 'mil' : 'µm' },
  F: { to: v => v * UNITS.f[U.f][0], from: v => v / UNITS.f[U.f][0], u: () => UNITS.f[U.f][1] },
  M: { to: v => v * UNITS.m[U.m][0], from: v => v / UNITS.m[U.m][0], u: () => UNITS.m[U.m][1] },
  Ov: { to: v => 90 - v, from: v => 90 - v, u: () => '°', flip: true }      // a roof angle is held from horizontal and shown as overhang from vertical
};
/* a print check or limit as it is shown: the floor of the roof angle reads as a ceiling of the overhang */
const shownCheck = k => (k.name !== 'roof_min' ? k : Object.assign({}, k, { label: 'Overhang from vertical', value: 90 - k.value, min: null, max: k.min == null ? null : 90 - k.min }));
const kdig = (k, v) => { const a = Math.abs(v); if (k === 'P') return a >= 100 ? 0 : a >= 1 ? 1 : 2; if (k === 'T' || k === 'dT') return a >= 100 ? 0 : 1; return dig(v) };
const kd = (k, si, dp) => { if (!isNum(si)) return '-'; const v = KIND[k] ? KIND[k].to(si) : si; return fmt(v, dp === undefined || ((k === 'P' || k === 'T' || k === 'dT') && dp > 0) ? kdig(k, v) : dp) };   // one precision per kind: pressure 100+ whole, else 1 (2 below 1); temperature whole above 100
const infoBtn = t => '<button type="button" class="infob" data-info="' + String(t).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;') + '" aria-label="More information" aria-expanded="false">i</button>';
/* engineering symbol with a real subscript: sym('p', 'c') -> p with subscript c */
const sym = (b, sub) => '<i class="sy">' + b + (sub ? '<sub>' + sub + '</sub>' : '') + '</i>';
const pretty = n => String(n == null ? '' : n).replace(/_/g, ' ');
const ku = k => KIND[k] ? KIND[k].u() : '';
const kv = (k, si, dp) => kd(k, si, dp) + ' ' + ku(k);                  // value with unit
const P = (pa, dp) => kd('P', pa, dp), T = (k, dp) => kd('T', k, dp), Lm = (m, dp) => kd('Lmm', m, dp);
const upr = () => ku('P'), ut = () => ku('T'), ul = () => ku('Lmm');
const LS = k => kd('T', k) + ' ' + ku('T');
const unitOfSchema = (f) => { const u = f.unit, d = f.display_unit; if (u === 'Pa') return 'P'; if (u === 'K') return 'T'; if (u === 'N') return 'F'; if (u === 'kg/s') return 'M'; if (u === 'm') return d === 'mm' ? 'Lmm' : d === 'um' ? 'Lum' : 'Lm'; return '' };
function setUnit(k, v) { U[k] = v; ls.set('U_' + k, v); log('info', 'Units: ' + k + ' = ' + v); if (window.__booted) redrawAll() }

/* ============ colour schemes and density ============ */
const K = {};
function readColors() { for (const n of THEME.cssVars) K[n] = css('--' + n) }
function applyScheme(id) { if (!THEME.schemes.some(s => s[0] === id)) id = THEME.defaultScheme; document.documentElement.dataset.scheme = id; ls.set('Scheme', id); const el = $('scheme'); if (el) el.value = id; readColors(); if (window.__booted) redrawAll() }
const hp = k => (location.hash.match(new RegExp(k + '=([\\w-]+)')) || [])[1];
function setHash(k, v) { const m = new Map((location.hash.slice(1) || '').split('&').filter(Boolean).map(s => s.split('='))); m.set(k, v); history.replaceState(null, '', '#' + [...m].map(a => a.join('=')).join('&')) }
function setDensity(d) { document.documentElement.dataset.density = d === 'compact' ? 'compact' : 'comfortable'; ls.set('Density', d); setHash('density', d); if (window.__booted) { syncSegs(); redrawAll() } }

/* ============ heat ramp ============ */
const RAMP = THEME.ramp.map(h => [1, 3, 5].map(i => parseInt(h.substr(i, 2), 16)));
const LUT = []; for (let i = 0; i < THEME.nCols; i++) { const t = i / (THEME.nCols - 1) * (RAMP.length - 1), k = Math.min(RAMP.length - 2, Math.floor(t)), f = t - k, a = RAMP[k], b = RAMP[k + 1]; LUT.push(a.map((v, j) => Math.round(v + (b[j] - v) * f))) }
const lutAt = t => LUT[Math.round(clamp(t, 0, 1) * (THEME.nCols - 1))];
const rgb = t => { const c = lutAt(t); return 'rgb(' + c[0] + ',' + c[1] + ',' + c[2] + ')' };
function legendBar(canvas) { const g = canvas.getContext('2d'); for (let i = 0; i < THEME.nCols; i++) { g.fillStyle = rgb(i / (THEME.nCols - 1)); g.fillRect(i, 0, 1, 1) } }

/* ============ log, icons ============ */
const LOG = [];
function log(level, msg) { const d = new Date(), t = [d.getHours(), d.getMinutes(), d.getSeconds()].map(n => String(n).padStart(2, '0')).join(':'); LOG.push({ t, level, msg }); if (LOG.length > 300) LOG.shift(); if (window.S && S.drawer === 'log') renderDrawer() }
const IC = {
  ok: '<svg class="ic" viewBox="0 0 16 16"><circle cx="8" cy="8" r="6.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M5 8.2 7.1 10.3 11 5.9" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  warn: '<svg class="ic" viewBox="0 0 16 16"><path d="M8 1.8 14.6 13.4H1.4z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M8 6.3v3.2M8 11.3v.1" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg>',
  err: '<svg class="ic" viewBox="0 0 16 16"><rect x="1.8" y="1.8" width="12.4" height="12.4" rx="2.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M5.3 5.3 10.7 10.7M10.7 5.3 5.3 10.7" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>',
  info: '<svg class="ic" viewBox="0 0 16 16"><circle cx="8" cy="8" r="6.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M8 7.2v3.6M8 4.9v.1" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg>',
  stale: '<svg class="ic" viewBox="0 0 16 16"><circle cx="8" cy="8" r="6.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-dasharray="2.5 2.5"/></svg>',
  lock: '<svg viewBox="0 0 24 24"><rect x="5" y="10.5" width="14" height="9.5" rx="2.5"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/></svg>'
};
const ic = k => '<span class="t-' + k + ' icw">' + IC[k] + '</span>';
const SEVW = { err: 'Over limit', warn: 'Warning', info: 'Note' };
const spinner = '<i class="sp"></i>';

/* ============ segmented controls, chips: delegated clicks ============ */
const SEG = {}, CHIP = {};
function segHTML(name, opts, val, cls) { return '<div class="seg ' + (cls || '') + '" data-seg="' + name + '"><i class="thumb"></i>' + opts.map(o => '<button data-v="' + esc(o[0]) + '" aria-pressed="' + (String(o[0]) === String(val)) + '"' + (o[2] ? ' title="' + esc(o[2]) + '" aria-label="' + esc(String(o[1]).replace(/<[^>]+>/g, '')) + '"' : '') + '>' + o[1] + '</button>').join('') + '</div>' }
const SEGPOS = {};
function syncSegs() {
  document.querySelectorAll('.seg').forEach(sg => {
    const th = sg.querySelector('.thumb'), nm = sg.dataset.seg;
    { const bs = [...sg.querySelectorAll('button')], on = bs.find(x => x.getAttribute('aria-pressed') === 'true') || bs[0]; bs.forEach(x => x.tabIndex = x === on ? 0 : -1) }   // one tab stop per segmented control; arrows move inside
    if (nm === 'den') sg.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x.dataset.v === document.documentElement.dataset.density));
    if (nm === 'sidetab') sg.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x.dataset.v === S.sideTab));
    const b = sg.querySelector('button[aria-pressed=true]');
    if (!th || !b || !sg.offsetWidth) return;
    const w = b.offsetWidth, x = b.offsetLeft;
    if (!th.dataset.p) { const p = SEGPOS[nm] || { w, x }; th.style.transition = 'none'; th.style.setProperty('--tw', p.w + 'px'); th.style.setProperty('--tx', p.x + 'px'); th.offsetWidth; th.style.transition = ''; th.dataset.p = 1 }
    th.style.setProperty('--tw', w + 'px'); th.style.setProperty('--tx', x + 'px'); SEGPOS[nm] = { w, x }
  })
}
document.addEventListener('keydown', e => {
  const b = e.target.closest && e.target.closest('.seg button'); if (b && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) { const bs = [...b.closest('.seg').querySelectorAll('button')], i = bs.indexOf(b), n = bs[clamp(i + (e.key === 'ArrowRight' ? 1 : -1), 0, bs.length - 1)]; if (n && n !== b) { e.preventDefault(); n.focus(); n.click() } return }
  const h = e.target.closest && e.target.closest('.nh,.np'); if (h && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) { const all = [...document.querySelectorAll('.nh,.np')], i = all.indexOf(h), n = all[clamp(i + (e.key === 'ArrowDown' ? 1 : -1), 0, all.length - 1)]; if (n) { e.preventDefault(); n.focus() } }
});
document.addEventListener('click', e => {
  const b = e.target.closest('.seg button');
  if (b) { const sg = b.closest('.seg'), nm = sg.dataset.seg || '', f = SEG[nm] || SEG[nm.split('-')[0]]; if (f) { sg.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); f(b.dataset.v, b, nm) } return }
  const c = e.target.closest('[data-chip]'); if (c && CHIP[c.dataset.chip]) CHIP[c.dataset.chip](c);
});

/* ============ server calls ============ */
class ApiError extends Error { constructor(m, body, status) { super(m); this.body = body; this.status = status } }
async function api(method, url, body) {
  let r;
  try { r = await fetch(url, { method, headers: body ? { 'content-type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined }) }
  catch (e) { throw new ApiError('The calculation server is not reachable.', null, 0) }
  const ct = r.headers.get('content-type') || '';
  if (!r.ok) { let j = null; try { j = await r.json() } catch (e) { } const er = j && j.error; throw new ApiError(er ? er.message || String(er) : 'Server error ' + r.status, er, r.status) }
  return ct.includes('json') ? r.json() : r.text();
}
async function download(url, body, name) {
  const r = await fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  if (!r.ok) { let j = null; try { j = await r.json() } catch (e) { } throw new ApiError(j && j.error ? j.error.message || String(j.error) : 'Export failed', j && j.error, r.status) }
  const cd = r.headers.get('content-disposition') || '', m = /filename="([^"]+)"/.exec(cd);
  saveBlob(await r.blob(), name || (m && m[1]) || 'export.txt');
}
function saveBlob(blob, name) { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 40000) }      // Safari can still be reading a large file seconds later
/* the video formats this browser says it records, best first: MP4 where the frames can be recorded again in another format, WebM first for a live recording */
const videoTypes = live => {
  if (!window.MediaRecorder || !HTMLCanvasElement.prototype.captureStream) return [];
  const mp4 = ['video/mp4;codecs=avc1.640028', 'video/mp4'], webm = ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'];
  return (live ? [...webm, 'video/mp4'] : [...mp4, ...webm]).filter(t => MediaRecorder.isTypeSupported(t));
};
const saveText = (text, name, type) => saveBlob(new Blob([text], { type: type || 'text/csv' }), name);
const fuelSupplyT = c => { const o = c.operating || {}, k = (c.cooling || []).find(k => k.coolant === o.fuel); return k ? k.T_in : o.fuel_T || 293.15 };          // where the fuel reaches the engine: the inlet of the jacket it cools
const csvSafe = v => (/^[=+\-@\t\r]/.test(v) && !isFinite(v) ? "'" + v : v);                     // text a spreadsheet would run as a formula
const csvOf = (head, rows) => head.map(h => /[",\n]/.test(h) ? '"' + h.replace(/"/g, '""') + '"' : h).join(',') + '\n' + rows.map(r => r.map(v => isNum(v) ? v : '"' + csvSafe(String(v == null ? '' : v)).replace(/"/g, '""') + '"').join(',')).join('\n') + '\n';

/* ============ generic chart (SVG) ============ */
const CHARTS = {}, ZOOM = {}; let DRAG = null;
/* cfg: xlo xhi lo hi, series[{x,y,cls,dash,w,label,op,nodot}], marks, hlines [{y,cls,label}], bands, limits [{y,cls,label}], strip{x,r}, tip(x), onclick(x), xfmt, yfmt, ylab, xlab, aspect, snap, station */
function chartCore(id, cfg) {
  cfg = Object.assign({}, cfg);
  const box = $(id); if (!box) return; const W = box.clientWidth; if (W < 120) return; const TH = THEME.chart;
  let H0 = W * (cfg.aspect || TH.aspect); if (cfg.fit) { const sc = $('scroll'), top = box.getBoundingClientRect().top - sc.getBoundingClientRect().top + sc.scrollTop; H0 = Math.min(H0, sc.clientHeight - top - 30) } const H = Math.round(clamp(H0, cfg.minH || TH.minH, cfg.maxH || TH.maxH)); box.style.setProperty('--h', H + 'px');
  if (!box.querySelector('svg') || !box.querySelector('.tip')) box.innerHTML = '<svg></svg><div class="tip"></div>';
  if (!box.querySelector('.ptb')) box.insertAdjacentHTML('beforeend', '<div class="ptb" role="toolbar" aria-label="Plot tools"><span class="ro" aria-live="off"></span><button type="button" data-pt="reset" title="Back to the full range (drag on the plot to zoom)">Reset zoom</button><button type="button" data-pt="png" title="Save this plot as a PNG picture">PNG</button><button type="button" data-pt="csv" title="Save the plotted values as CSV">CSV</button></div>');
  { const rb = box.querySelector('[data-pt=reset]'); if (rb) rb.disabled = !(ZOOM[id] && ZOOM[id][0] < ZOOM[id][1]) }
  const svg = box.querySelector('svg'); svg.setAttribute('width', W); svg.setAttribute('height', H);
  const ml = cfg.ml || TH.ml, mr = cfg.mr || TH.mr, mt = cfg.mt || TH.mt, mb = cfg.mb || (cfg.xlab ? 56 : 32), gap = 8; let { xlo, xhi, lo, hi } = cfg; const z = ZOOM[id];
  if (z && z[0] < z[1]) { xlo = Math.max(xlo, z[0]); xhi = Math.min(xhi, z[1]); let a = Infinity, b = -Infinity; for (const se of cfg.series) se.x.forEach((x, i) => { const y = se.y[i]; if (x >= xlo && x <= xhi && isNum(y)) { a = Math.min(a, y); b = Math.max(b, y) } }); if (b > a) { const p = (b - a) * .08; lo = a - p; hi = b + p } }
  if (!isFinite(xlo) || !isFinite(xhi)) { xlo = 0; xhi = 1 } if (!(Math.abs(lo) < 1e12 && Math.abs(hi) < 1e12)) { lo = 0; hi = 1 }
  if (!(xhi > xlo)) xhi = xlo + 1; if (!(hi > lo)) hi = lo + 1;
  const sx = (W - ml - mr) / (xhi - xlo);
  let stripH = 0, ky = 1, rmax = 0;
  if (cfg.strip) { rmax = Math.max(...cfg.strip.r); stripH = Math.min(2 * rmax * sx, Math.max(TH.stripMin, H * TH.stripShare)); ky = stripH / (2 * rmax) }
  if (cfg.strip && H < 330) { cfg = Object.assign({}, cfg, { strip: null }); stripH = 0; ky = 1 }
  const ph = H - mt - mb - stripH - (cfg.strip ? gap : 0), X = x => ml + (x - xlo) * sx, Y = t => mt + (1 - (t - lo) / (hi - lo)) * ph, bot = mt + ph, sy0 = bot + gap, syc = sy0 + stripH / 2, end = cfg.strip ? sy0 + stripH : bot;
  const yf = cfg.yfmt || ((v, dp) => fmt(v, dp)), xf = cfg.xfmt || ((v, dp) => fmt(v, dp)); let s = '';
  for (const b of cfg.bands || []) { const y1 = clamp(b.y1, lo, hi), y0 = clamp(b.y0, lo, hi); if (y1 > y0) s += '<rect class="' + b.cls + '" x="' + ml + '" y="' + Y(y1) + '" width="' + (W - ml - mr) + '" height="' + (Y(y0) - Y(y1)) + '"/>' }
  const nty = cfg.nty || Math.max(3, Math.min(TH.ticksY, Math.floor(ph / 46))), tkY = niceTicks(lo, hi, nty), stepY = tkY.length > 1 ? tkY[1] - tkY[0] : 1, dpY = stepY >= 1 ? 0 : Math.min(3, Math.ceil(-Math.log10(stepY) - 1e-9));
  for (const t of tkY) s += '<line class="grid" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(t) + '" y2="' + Y(t) + '"/><text x="' + (ml - 8) + '" y="' + (Y(t) + 5) + '" text-anchor="end">' + yf(t, dpY) + '</text>';
  if (cfg.ylab) s += '<text x="6" y="' + (mt - 14) + '" text-anchor="start">' + cfg.ylab + '</text>';
  const tkX = niceTicks(xlo, xhi, cfg.ntx || TH.ticksX), stepX = tkX.length > 1 ? tkX[1] - tkX[0] : 1, dpX = stepX >= 1 ? 0 : Math.min(3, Math.ceil(-Math.log10(stepX) - 1e-9));
  for (const x of tkX) s += '<line class="grid v" x1="' + X(x) + '" x2="' + X(x) + '" y1="' + mt + '" y2="' + end + '"/>' + (cfg.noxt ? '' : '<text x="' + X(x) + '" y="' + (end + 23) + '" text-anchor="middle">' + xf(x, dpX) + '</text>');
  if (cfg.xlab) s += '<text x="' + (W - mr) + '" y="' + (H - 8) + '" text-anchor="end">' + cfg.xlab + '</text>';
  for (const l of cfg.limits || []) if (l.y <= hi && l.y >= lo) s += '<line class="' + l.cls + '" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(l.y) + '" y2="' + Y(l.y) + '"/><text x="' + (ml + 8) + '" y="' + (Y(l.y) - 9) + '" text-anchor="start" class="hl ' + (l.tcls || '') + '">' + l.label + '</text>';
  for (const l of cfg.hlines || []) if (l.y <= hi && l.y >= lo) s += '<line class="ln thin ' + (l.cls || 's2') + ' ' + (l.dash || 'd1') + '" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(l.y) + '" y2="' + Y(l.y) + '"/><text x="' + (W - mr - 6) + '" y="' + (Y(l.y) - 6) + '" text-anchor="end" class="hl ' + (l.cls || 's2') + '">' + l.label + '</text>';
  for (const l of cfg.vlines || []) if (l.x <= xhi && l.x >= xlo) s += '<line class="ln thin ' + (l.cls || 's2') + ' ' + (l.dash || 'd2') + '" x1="' + X(l.x) + '" x2="' + X(l.x) + '" y1="' + mt + '" y2="' + bot + '"/><text x="' + (X(l.x) + 6) + '" y="' + (mt + 14) + '" class="hl">' + l.label + '</text>';
  if (cfg.strip) {
    const pts = []; const st = Math.max(1, Math.floor(cfg.strip.x.length / 500)); for (let i = 0; i < cfg.strip.x.length; i += st) pts.push([X(cfg.strip.x[i]), cfg.strip.r[i] * ky]);
    s += '<path class="shape" d="' + pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + (syc - p[1]).toFixed(1)).join('') + pts.slice().reverse().map(p => 'L' + p[0].toFixed(1) + ' ' + (syc + p[1]).toFixed(1)).join('') + 'Z"/><line class="axis-line" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + syc + '" y2="' + syc + '"/>';
    if (cfg.strip.throat !== undefined && cfg.strip.throat >= xlo && cfg.strip.throat <= xhi) s += '<line class="ln thin s2 d2" x1="' + X(cfg.strip.throat) + '" x2="' + X(cfg.strip.throat) + '" y1="' + mt + '" y2="' + end + '"/><text x="' + (X(cfg.strip.throat) + 6) + '" y="' + (sy0 + 14) + '">Throat</text>'
  }
  const ends = []; s += '<clipPath id="clp-' + id + '"><rect x="' + ml + '" y="' + (mt - 2) + '" width="' + (W - ml - mr) + '" height="' + (bot - mt + 4) + '"/></clipPath><g clip-path="url(#clp-' + id + ')">';
  for (const se of cfg.series) {
    if (!se.x.length) continue; let d = '', pen = false;
    se.x.forEach((x, i) => { const y = se.y[i]; if (!isNum(y) || !isNum(x)) { pen = false; return } d += (pen ? 'L' : 'M') + X(x).toFixed(1) + ' ' + Y(clamp(y, lo - (hi - lo), hi + (hi - lo))).toFixed(1); pen = true });
    s += '<path class="ln ' + se.cls + ' ' + (se.dash || '') + ' ' + (se.w || '') + (se.op ? ' faint' : '') + '" d="' + d + '"/>';
    if (se.label && se.endLabel) { let i = se.x.length - 1; while (i > 0 && !isNum(se.y[i])) i--; if (se.endOut) ends.push({ y: Y(se.y[i]) + 4, x: X(se.x[i]) + 8, l: se.endText || se.label, cls: se.cls, a: 'start' }); else ends.push({ y: Y(se.y[i]) - 8, x: X(se.x[i]) - 6, l: se.label, cls: se.cls, a: 'end' }) }
  }
  s += '</g>'; ends.sort((a, b) => a.y - b.y); ends.forEach((e, i) => { if (i && e.y < ends[i - 1].y + 16) e.y = ends[i - 1].y + 16; s += '<text class="hl lbl ' + e.cls + '" x="' + e.x + '" y="' + e.y + '" text-anchor="' + (e.a || 'end') + '">' + e.l + '</text>' });
  for (const m of cfg.marks || []) {
    const px = X(m.x), py = Y(m.y); if (!isNum(px) || !isNum(py)) continue;
    if (m.kind === 'diamond') s += '<path class="mk ' + (m.cls || '') + '" d="M' + px + ' ' + (py - 8) + 'L' + (px + 8) + ' ' + py + 'L' + px + ' ' + (py + 8) + 'L' + (px - 8) + ' ' + py + 'Z"/>';
    else s += '<circle class="mk ' + (m.cls || '') + (m.sel ? ' sel' : '') + '" cx="' + px + '" cy="' + py + '" r="' + (m.r || 5.5) + '"' + (m.id !== undefined ? ' data-mid="' + m.id + '"' : '') + '/>';
    if (m.label) { const right = px > W - 260; let an = m.anchor || (right ? 'end' : 'start'), dx = m.dx !== undefined ? m.dx : (right ? -10 : 10); if (an === 'end' && px - 7 * String(m.label).length < ml + 4) { an = 'start'; dx = Math.abs(dx) } else if (an === 'start' && px + dx + 7 * String(m.label).length > W - mr) { an = 'end'; dx = -Math.abs(dx) } s += '<text class="hl strong ' + (m.tcls || '') + '" x="' + (px + dx) + '" y="' + (py + (m.dy !== undefined ? m.dy : -10)) + '" text-anchor="' + an + '">' + m.label + '</text>' }
  }
  if (cfg.extra) s += cfg.extra({ X, Y, ml, W, H, mt, end, xlo, xhi, lo, hi, sx });
  if (!cfg.series.some(se => se.x.length)) s += '<text x="' + (ml + (W - ml - mr) / 2) + '" y="' + (mt + ph / 2) + '" text-anchor="middle">No series selected</text>';
  s += '<g class="dyn"></g><rect class="hit" x="' + ml + '" y="' + mt + '" width="' + (W - ml - mr) + '" height="' + (end - mt) + '"/>';
  svg.innerHTML = s; CHARTS[id] = { box, cfg, X, Y, mt, end, W, H, ml, sx, ky, xlo, xhi };
  if (!box._ro && window.ResizeObserver) { box._ro = new ResizeObserver(() => { const c = CHARTS[id]; if (c && c.box === box && Math.abs(box.clientWidth - c.W) > 2) { clearTimeout(box._rt); box._rt = setTimeout(() => typeof redrawCharts === 'function' && redrawCharts(), 60) } }); box._ro.observe(box) }
  const hit = svg.querySelector('.hit'); const xAt = e => { const r = hit.getBoundingClientRect(); let x = xlo + (e.clientX - r.left) / sx; if (cfg.snap) { let b = cfg.snap[0]; for (const v of cfg.snap) if (Math.abs(v - x) < Math.abs(b - x)) b = v; x = b } return clamp(x, xlo, xhi) };
  hit.onmousedown = e => { if (e.button !== 0) return; DRAG = { id, x0: xAt(e), x1: xAt(e), moved: false } };
  hit.onmousemove = e => { if (DRAG && DRAG.id === id) { DRAG.x1 = xAt(e); DRAG.moved = Math.abs(DRAG.x1 - DRAG.x0) * sx > 6 }  const r = box.getBoundingClientRect(); S.hover = { x: xAt(e), src: id, px: e.clientX - r.left, py: e.clientY - r.top }; cursorRefresh() };
  hit.onmouseleave = () => { S.hover = null; cursorRefresh() };
  hit.onclick = e => { if (DRAG && DRAG.skip) { DRAG = null; return } const r = hit.getBoundingClientRect(); cfg.onclick && cfg.onclick(xAt(e), hi - (e.clientY - r.top) / (end - mt) * (hi - lo), e) };
  chartDyn(id)
}
function chartDyn(id) {
  const c = CHARTS[id]; if (!c || !c.box.isConnected) return; const { cfg, X, Y, mt, end } = c, g = c.box.querySelector('.dyn'), tip = c.box.querySelector('.tip'); let s = '';
  if (cfg.station && S.station != null) s += '<line class="cursor st" x1="' + X(S.station) + '" x2="' + X(S.station) + '" y1="' + mt + '" y2="' + end + '"/>';
  const hv = S.hover && (S.hover.src === id || (cfg.group && CHARTS[S.hover.src] && CHARTS[S.hover.src].cfg.group === cfg.group)) ? S.hover : null, own = !!(S.hover && S.hover.src === id);   // charts of one group share the cursor
  if (DRAG && DRAG.id === id && DRAG.moved) s += '<rect class="zoomsel" x="' + X(Math.min(DRAG.x0, DRAG.x1)) + '" y="' + mt + '" width="' + Math.abs(X(DRAG.x1) - X(DRAG.x0)) + '" height="' + (end - mt) + '"/>';
  if (hv) { s += '<line class="cursor" x1="' + X(hv.x) + '" x2="' + X(hv.x) + '" y1="' + mt + '" y2="' + end + '"/>'; for (const se of cfg.series) if (se.x.length && !se.nodot) { const y = lerpArr(se.x, se.y, hv.x); if (isNum(y)) s += '<circle class="dot ' + se.cls + '" cx="' + X(hv.x) + '" cy="' + Y(y) + '" r="' + THEME.chart.dotR + '"/>' } }
  if (cfg.playhead) { const px = cfg.playhead(); if (isNum(px) && px >= c.xlo && px <= c.xhi) { s += '<line class="cursor st" x1="' + X(px) + '" x2="' + X(px) + '" y1="' + mt + '" y2="' + end + '"/>'; for (const se of cfg.series) if (se.x.length && !se.nodot) { const y = lerpArr(se.x, se.y, px); if (isNum(y)) s += '<circle class="dot ' + se.cls + '" cx="' + X(px) + '" cy="' + Y(y) + '" r="' + THEME.chart.dotR + '"/>' } } }
  g.innerHTML = s;
  { const ro = c.box.querySelector('.ptb .ro'); if (ro) { const xf = cfg.xfmt || ((v, d) => fmt(v, d)), yf = cfg.yfmt || ((v, d) => fmt(v, d)); ro.textContent = hv ? 'x ' + xf(hv.x, 1) + cfg.series.filter(se => se.x.length && se.label && !se.nodot).map(se => { const y = lerpArr(se.x, se.y, hv.x); return isNum(y) ? '  ' + se.label + ' ' + yf(y, 1) : '' }).join('') : '' } }
  if (hv && own && cfg.tip) { tip.innerHTML = cfg.tip(hv.x); tip.classList.add('on'); const tw = tip.offsetWidth; tip.style.setProperty('--tx', Math.min(Math.max(hv.px + 16, 4), c.W - tw - 4) + 'px'); tip.style.setProperty('--ty', Math.max(4, Math.min(hv.py - 20, c.H - tip.offsetHeight - 4)) + 'px') } else tip.classList.remove('on')
}
function cursorRefresh() { for (const id in CHARTS) chartDyn(id); const P = PAGES[S.page]; P && P.cursor && P.cursor() }
const kvi = (l, v, u) => '<div><div class="l">' + l + '</div><div class="v">' + v + (u ? '<small>' + u + '</small>' : '') + '</div></div>';
const tipRow = (cls, label, val) => '<div><span><i class="' + cls + '"></i>' + label + '</span><span>' + val + '</span></div>';
const legendHTML = (lo, hi, fv, id, notes, title) => { const span = hi - lo, pos = v => (v - lo) / span * 100, tk = niceTicks(lo, hi, 6), st = tk.length > 1 ? tk[1] - tk[0] : 1, dp = st >= 1 ? 0 : st >= .1 ? 1 : 2, mid = tk.map(t => { const p = pos(t); return p < 3 ? 'none' : p > 97 ? '-100%' : '-50%' }); return (title ? '<div class="legt">' + title + '</div>' : '') + '<div class="legbar"><canvas width="' + THEME.nCols + '" height="1" data-lg="' + id + '"></canvas></div><div class="legtk">' + tk.map((t, i) => '<span style="--l:' + pos(t) + '%;--tf:' + (mid[i] === 'none' ? 'none' : 'translateX(' + mid[i] + ')') + '">' + fv(t, dp) + '</span>').join('') + '</div>' + (notes || '') };
function paintLegends() { document.querySelectorAll('canvas[data-lg]').forEach(c => legendBar(c)) }

/* plot toolbar: zoom by dragging, reset, PNG, CSV. Zoom is kept per chart until the page changes. */
document.addEventListener('mouseup', () => { const d = DRAG; if (!d) return; if (d.moved && CHARTS[d.id]) { const a = Math.min(d.x0, d.x1), b = Math.max(d.x0, d.x1); ZOOM[d.id] = [a, b]; d.skip = true; const c = CHARTS[d.id]; setTimeout(() => { DRAG = null; chartCore(d.id, c.cfg) }, 0) } else DRAG = null });
document.addEventListener('click', e => {
  const b = e.target.closest('.ptb button'); if (!b) return; const box = b.closest('.chart'), c = box && CHARTS[box.id]; if (!c) return; const k = b.dataset.pt, nm = (box.id || 'plot').replace(/[^\w-]/g, '_');
  if (k === 'reset') { delete ZOOM[box.id]; chartCore(box.id, c.cfg) }
  else if (k === 'csv') { const cs = c.cfg.csv && c.cfg.csv(); if (cs) { saveText(csvOf(cs.head, cs.rows), nm + '.csv'); return } const rows = []; for (const se of c.cfg.series) se.x.forEach((x, i) => rows.push([se.label || se.cls, x, se.y[i]])); saveText(csvOf(['series', c.cfg.xlab || 'x', c.cfg.ylab || 'y'], rows), nm + '.csv') }
  else if (k === 'png') {
    const svg = box.querySelector('svg'), cl = svg.cloneNode(true), src = svg.querySelectorAll('*'), dst = cl.querySelectorAll('*'), props = ['fill', 'stroke', 'stroke-width', 'stroke-dasharray', 'opacity', 'font-size', 'font-family', 'font-weight', 'paint-order', 'stroke-linejoin'];
    src.forEach((el, i) => { const cs = getComputedStyle(el); dst[i].setAttribute('style', props.map(p => p + ':' + cs.getPropertyValue(p)).join(';')) }); cl.querySelectorAll('.hit,.dyn,.ptb').forEach(n => n.remove()); cl.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
    const w = +svg.getAttribute('width'), h = +svg.getAttribute('height'), img = new Image(), bg = getComputedStyle(document.body).backgroundColor;
    img.onload = () => { const cv = document.createElement('canvas'); cv.width = w * 2; cv.height = h * 2; const x = cv.getContext('2d'); x.fillStyle = bg; x.fillRect(0, 0, cv.width, cv.height); x.drawImage(img, 0, 0, cv.width, cv.height); cv.toBlob(bl => saveBlob(bl, nm + '.png')) };
    img.onerror = () => log('err', 'Could not make the picture'); img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(new XMLSerializer().serializeToString(cl))
  }
});

/* info button: the method detail behind a label, opened by click or Enter, closed by Esc or a click elsewhere */
function infoClose() { const p = document.getElementById('infopop'); if (p) { const b = p._b; p.remove(); b && b.setAttribute('aria-expanded', 'false') } }
document.addEventListener('click', e => {
  const b = e.target.closest('.infob'); const open = document.getElementById('infopop');
  if (open && (!b || open._b === b)) { infoClose(); if (b) return }
  if (!b) return; const p = document.createElement('div'); p.id = 'infopop'; p.className = 'infopop'; p.setAttribute('role', 'note'); p.textContent = b.dataset.info; p._b = b; document.body.appendChild(p); b.setAttribute('aria-expanded', 'true');
  const r = b.getBoundingClientRect(); p.style.left = Math.max(8, Math.min(r.left, innerWidth - p.offsetWidth - 8)) + 'px'; p.style.top = Math.min(r.bottom + 4, innerHeight - p.offsetHeight - 8) + 'px'
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') infoClose() });
