// The Live page on a fake clock (tests/test_data_live.py). The server answers once and then never again: prints what the page shows 1 s and 6 s after that answer.
// The clock of the computer is set back an hour in between, which must change nothing.
const fs = require('fs'), path = require('path'), root = path.resolve(__dirname, '..');
let now = 1e6; const timers = []; let id = 0;
let back = 0;
Date.now = () => 1.7e12 + now - back;
Object.defineProperty(global, 'performance', { value: { now: () => now }, configurable: true });
global.setTimeout = (f, ms) => { timers.push({ id: ++id, at: now + (ms || 0), f }); return id; };
global.setInterval = (f, ms) => { timers.push({ id: ++id, at: now + ms, f, every: ms }); return id; };
global.clearTimeout = global.clearInterval = k => { const i = timers.findIndex(t => t.id === k); if (i >= 0) timers.splice(i, 1); };
const flush = () => new Promise(r => setImmediate(r));
const go = async ms => { const end = now + ms; for (;;) { timers.sort((a, b) => a.at - b.at); const t = timers[0]; if (!t || t.at > end) break; now = Math.max(now, t.at); if (t.every) t.at += t.every; else timers.shift(); t.f(); for (let i = 0; i < 5; i++) await flush(); } now = end; };
const el = {}, q = s => (el[s] = el[s] || { innerHTML: '', textContent: '', dataset: {}, insertAdjacentHTML() { } });
global.document = { addEventListener() { }, activeElement: null, querySelector: q, querySelectorAll: () => [] };
Object.assign(global, { isNum: v => typeof v === 'number' && isFinite(v), num: Number, fmt: (v, n) => Number(v).toFixed(n || 0), kd: (k, v, n) => Number(v).toFixed(n || 0), ku: k => k, KIND: new Proxy({}, { get: () => ({ to: v => v, from: v => v }) }), CHIPG: {}, H: String });
const row = { key: 'pc', label: 'Chamber pressure', unit: 'Pa', expected: 40e5, low: 36e5, high: 44e5, now: 40e5, state: 'inside', worst: 0 };
const answer = { phase: 'steady', ignition: 3, shutdown: null, rows: [row], events: [], state: 'steady', time: 5, silent: 0.1, t: [4, 5], series: { pc: [40e5, 40e5] }, left_out: 0, fires: 1 };
let asked = 0;
global.engine = { cfg: { operating: { pc: 40e5, of: 1.2 } }, key: () => 'k', run: name => (name === 'live_expect' ? Promise.resolve({ expected: { flags: [], trace: {} } }) : name === 'live_read' ? (asked++ ? new Promise(() => { }) : Promise.resolve(answer)) : Promise.resolve({ files: [], maps: [] })) };
const TM = { nodes: {}, specs: {}, fireInit() { }, page: (a, b) => a + b, card: () => '', tbl: () => '', err: String, hw: () => ({}), td: { map: { channels: { pc: {} } } } };
global.CAE = { q, H: String, GL: { fail: '', need: '', pass: '', idle: '', warn: '' }, A: { mode: 'test', node: 'T10' }, TM, chart() { }, log() { }, unitText: String };
(0, eval)(fs.readFileSync(path.join(root, 'bsep_sim/web/cae/js/test_live.js'), 'utf8'));
(async () => {
  TM.fireInit(); Object.assign(TM.lv, { path: 'data/uploads/a.csv', map: 'td', amb: 1e5 }); TM.nodes.T10.go(); for (let i = 0; i < 20; i++) await flush();
  await go(1000); const text = () => q('#lvNow').innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' '); const a = text(); back = 3600e3; await go(5000); console.log(JSON.stringify({ asked, fresh: a, late: text() }));
})();
