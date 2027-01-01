// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* Runs one card script of the app without a browser and prints what its cards show. The scripts that index.html loads before it are loaded for real (units,
   number formats, glyphs, inputs, options); the page, the server and the charts are stand-ins.
   stdin: {script, cfg, tasks: {id: answer of the server or {error}}, ids: [element ids to print], steps: [...]}
   steps: {card: name} runs CAE.CARDS[name]; {cfg} replaces the design; {input: id, value}; {select: id, value}; {click: element id}; {stage: name} prints the page, {eval: an expression} adds its value to evals
   t1: the first-pass answer that the page still holds, to read the unit text of every input row
   stdout: {html: {id: innerHTML}, calls: [{id, name, params}], charts: [{h, series}], edits: [[path, value]], rows: {stage: [labels shown]}, stage: html, units: {stage: [text]}} */
const fs = require('fs'), path = require('path'), vm = require('vm');
const J = JSON.parse(fs.readFileSync(0, 'utf8')), ROOT = path.join(__dirname, '..', 'bsep_sim', 'web');
const nothing = new Proxy(function () { }, { get: (t, k) => (k === Symbol.toPrimitive ? () => '' : k === 'length' ? 0 : k === Symbol.iterator ? [][Symbol.iterator].bind([]) : k === 'then' ? undefined : nothing), apply: () => nothing, construct: () => nothing, set: () => true });
const make = o => new Proxy(Object.assign({ innerHTML: '', textContent: '', value: '', dataset: {}, disabled: false, insertAdjacentHTML(_, h) { this.innerHTML += h; } }, o), { get: (t, k) => (k === 'firstChild' ? (t.innerHTML ? {} : null) : k in t ? t[k] : nothing), set: (t, k, v) => { t[k] = v; return true; } });
const els = {}, on = {}, later = []; let loading = true;
const out = { html: {}, calls: [], charts: [], edits: [], rows: {} };
(J.ids || []).forEach(i => { els[i] = make({ id: i }); });
const known = s => (typeof s === 'string' && s[0] === '#' ? els[s.slice(1)] || (loading ? nothing : null) : loading ? nothing : null);
const document = { querySelector: known, querySelectorAll: () => [], getElementById: i => known('#' + i), createElement: () => make({}), createElementNS: () => make({}), documentElement: make({}), body: make({}), head: make({}), addEventListener: (n, f) => { (on[n] = on[n] || []).push(f); }, removeEventListener() { }, hidden: false };
const store = { getItem: () => null, setItem() { }, removeItem() { } };
const w = { document, console: { log() { }, warn() { }, info() { }, error: e => { throw e; } }, localStorage: store, sessionStorage: store, location: { search: '', hash: '', pathname: '/', href: 'http://x/', origin: 'http://x' }, navigator: { userAgent: '', clipboard: nothing }, history: nothing,
  setTimeout: f => { later.push(f); return 0; }, clearTimeout() { }, setInterval: () => 0, clearInterval() { }, requestAnimationFrame: () => 0, cancelAnimationFrame() { }, addEventListener() { }, removeEventListener() { }, matchMedia: () => ({ matches: false, addEventListener() { }, addListener() { } }), getComputedStyle: () => ({ getPropertyValue: () => '' }),
  fetch: () => new Promise(() => { }), WebSocket: function () { return nothing; }, ResizeObserver: function () { return nothing; }, MutationObserver: function () { return nothing; }, IntersectionObserver: function () { return nothing; }, performance: { now: () => 0 }, structuredClone, URLSearchParams, URL, TextEncoder, TextDecoder, Event: function () { }, CustomEvent: function () { }, innerWidth: 1400, innerHeight: 900, devicePixelRatio: 1 };
w.window = w.self = w.globalThis = w; vm.createContext(w);
const html = fs.readFileSync(path.join(ROOT, 'cae', 'index.html'), 'utf8'), src = [...html.matchAll(/<script src="\/(web|cae)\/(js\/[^"]+)"/g)].map(m => path.join(ROOT, m[1] === 'web' ? '' : 'cae', m[2]));
const last = src.findIndex(f => path.basename(f) === J.script); if (last < 0) throw new Error(J.script + ' is not on the page');
src.slice(0, last + 1).forEach(f => vm.runInContext(fs.readFileSync(f, 'utf8'), w, { filename: f }));
w.__out = out; w.__J = J;
vm.runInContext(`(() => { const C = window.CAE, J = __J, O = __out; let cfg = J.cfg;
  Object.defineProperty(engine, 'cfg', { configurable: true, get: () => cfg, set: v => { cfg = v; } }); window.__cfg = v => { cfg = v; };
  engine.key = () => JSON.stringify(cfg); engine.edit = (p, v) => { O.edits.push([p, v]); }; C.log = C.afterEdit = () => {};
  C.progBox = C.progBox || (() => '');                                             // from a script that loads later
  C.chart = (h, c) => { O.charts.push({ h: c.h, series: c.series.map(s => ({ n: s.n, x: s.x, y: s.y })) }); };
  C.task = (id, name, params) => { const r = J.tasks[id], key = engine.key() + JSON.stringify(params || {}), t = C.A.tk[id]; if (t && t.key === key) return t; O.calls.push({ id, name, params: params || {} });
    return C.A.tk[id] = r === undefined ? { key, name, busy: true, d: null, err: null } : r.error ? { key, name, busy: false, d: null, err: r.error } : { key, name, busy: false, d: r, err: null }; }; })()`, w);
loading = false;
later.splice(0).forEach(f => { try { f(); } catch (e) { /* start-up of the page itself */ } });
const target = (id, more) => Object.assign({ id, dataset: {}, classList: { contains: () => false, add() { }, remove() { }, toggle() { } }, matches: () => false, closest: s => (s === '#' + id ? {} : null), getAttribute: () => '', blur() { } }, more);
const fire = (n, t) => (on[n] || []).forEach(f => f({ target: t, preventDefault() { }, stopPropagation() { }, key: '' }));
(J.steps || []).forEach(s => {
  if (s.card) { const f = w.CAE.CARDS && w.CAE.CARDS[s.card]; if (!f) throw new Error('no card ' + s.card); f(); }
  else if (s.cfg) w.__cfg(s.cfg);
  else if (s.input) { const t = target('', { dataset: s.set || { r13: s.input }, value: s.value }); fire('input', t); }
  else if (s.select) { const t = target('', { dataset: s.set || { r13: s.select }, value: s.value }); t.closest = q => (q.startsWith('select[data-' + Object.keys(t.dataset)[0]) ? t : null); fire('change', t); }
  else if (s.click) fire('click', target(s.click));
  else if (s.eval) (out.evals = out.evals || []).push(vm.runInContext(s.eval, w));
  else if (s.stage) out.stage = w.CAE.STAGE[s.stage].html();
});
for (const k in els) out.html[k] = els[k].innerHTML || els[k].textContent;
for (const k in w.CAE.ROWS) out.rows[k] = w.CAE.ROWS[k].filter(r => !(r.hide && (() => { try { return r.hide(); } catch (e) { return true; } })())).map(r => { try { return r.lab; } catch (e) { return ''; } });
if (J.t1) { w.__t1 = J.t1; vm.runInContext('engine.s.t1 = __t1', w); out.units = {}; for (const k in w.CAE.ROWS) out.units[k] = w.CAE.ROWS[k].map(r => String(r.unit || '')); }
process.stdout.write(JSON.stringify(out));
