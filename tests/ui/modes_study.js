/* Studies with one, several and all inputs on Range, on one stage and on several at once, and Range together with Limit and Target. Each result has to keep the
   free inputs inside their span and every other input as it was, also after "Use this design". Start the app, then: node tests/ui/modes_study.js OUT.json [case ...] */
const { chromium } = require('playwright'), fs = require('fs'), URL_ = process.env.URL_ || 'http://127.0.0.1:8765', [, , OUT = 'modes_study.json', ...ONLY] = process.argv;
const R = (s, k) => [s, k, 'range'], CASES = {
  'one': { set: [R('cooling', 'n')] },
  'several on one stage': { set: [R('cooling', 'n'), R('cooling', 'wth'), R('cooling', 'hth')] },
  'combustion and cooling': { set: [R('combustion', 'of'), R('cooling', 'n')] },
  'combustion and nozzle': { set: [R('combustion', 'pc'), R('nozzle', 'eps')] },
  'nozzle and cooling': { set: [R('nozzle', 'ls'), R('cooling', 'hth')] },
  'nozzle and injector': { set: [R('nozzle', 'eps'), R('injector', 'dpf')] },
  'cooling and injector': { set: [R('cooling', 'wth'), R('injector', 'dpf')] },
  'material and cooling': { set: [R('material', 'liner'), R('cooling', 'n')], method: 'best', liners: 2 },
  'four stages': { set: [R('combustion', 'of'), R('nozzle', 'eps'), R('cooling', 'n'), R('injector', 'dpf')] },
  'range with a limit and a target': { set: [R('cooling', 'n'), ['cooling', 'hth', 'limit']], wall: { state: 'limit', max: 1150 } },
  'range, solved for a target': { set: [R('combustion', 'of')], wall: { state: 'target', value: 1150 }, method: 'solve' },
  'sweep of two stages': { set: [R('nozzle', 'eps'), R('cooling', 'n')], method: 'sweep' },
  'value now outside its range': { set: [['cooling', 'n', 'range', { min: 27, max: 30 }]] },
  'solve on thrust, range on cooling': { set: [R('cooling', 'n')], q: ['d_t', 'fixed'] },
  'twelve free, the most a page runs': { all: 12, design: 1 }, 'all free, refused: an assumption': { all: 99 }, 'all design inputs free, refused: too many': { all: 99, design: 1 } };
const run = async c => {
  const C = CAE, A = C.A, sl = ms => new Promise(r => setTimeout(r, ms)), flat = (o, p = '', out = {}) => { if (o && typeof o === 'object') Object.entries(o).forEach(([k, v]) => flat(v, p ? p + '.' + k : k, out)); else out[p] = o; return out; };
  C.setTab('studies'); await C.selectNode('ST.board'); await sl(500); A.vars = {}; const S = C.study;
  if (c.q) { engine.setQ(c.q[0], { state: c.q[1], value: engine.cur(c.q[0]) }); await sl(1500); }
  const taken = [];
  if (c.all) for (const s of ['combustion', 'nozzle', 'cooling', 'structure', 'injector']) for (const r of C.ROWS[s]) { if (r.head || r.html || r.type === 'choice' || r.hide && r.hide() || r.core && !['pc', 'of', 'eps'].includes(r.core) || !C.canRange(r) || C.rowVal(r) == null || c.design && /^(operating\.eta_cstar|gas_side|deposit|structures)/.test(r.path || '') || taken.length >= c.all) continue; if (C.setChip(s, r.k, 'range')) taken.push(s + ' ' + r.k); }
  for (const [s, k, st, o] of c.set || []) { if (k === 'liner') { A.vars.liner = { state: 'range', stage: s, k, core: null }; continue; } const v = C.rowVal(C.ROWS[s].find(x => x.k === k || x.core === k)); if (!C.setChip(s, k, st, o || (st === 'limit' ? { min: v * 0.5, max: v * 2 } : undefined))) return { fail: 'could not set ' + s + ' ' + k }; }
  if (c.wall) A.vars['limit:T_wg_max'] = { stage: 'cooling', k: 'lim', ...c.wall };
  if (c.liners) A.materials = A.materials.filter(m => m.thermal_complete).slice(0, c.liners);      /* the app tries every liner, over 50 minutes */
  Object.keys(S.board).forEach(k => { S.board[k] = 'hold'; }); S.method = c.method || 'optimise'; S.goals = [{ metric: 'T_wg_max_K', sense: 'min' }]; S.size = 'quick'; S.msg = ''; C.pageRefresh(true); await sl(600);
  const vs = C.studyVars(), before = JSON.parse(JSON.stringify(engine.cfg)), n0 = S.runs.length, t0 = performance.now(); document.querySelector('#st-run').click(); await sl(1500);
  if (S.runs.length === n0) return { inputs: vs.length, fail: 'not started: ' + S.msg };
  const r = S.runs[0]; while (r.status === 'Running' && performance.now() - t0 < 1.5e6) await sl(1000);
  const out = { inputs: vs.length, free: vs.map(v => v.path), status: r.status, s: Math.round((performance.now() - t0) / 1000), err: r.err || undefined, wrong: [] }; if (r.status !== 'Completed') return out;
  const x = r.result, D = x.r ? x.r.designs : x.items ? x.items.flatMap(i => i.r ? i.r.designs : []) : []; out.designs = D.length;
  for (const d of D) for (const v of vs) { const val = d[v.path]; if (typeof val === 'number' && v.lo != null && (val < v.lo * (1 - 1e-6) - 1e-12 || val > v.hi * (1 + 1e-6) + 1e-12)) out.wrong.push(v.path + ' ' + val + ' outside ' + v.lo + ' to ' + v.hi); }
  const use = [...document.querySelectorAll('#content button')].find(b => /^(Use|Apply)/.test(b.innerText.trim()) && !b.disabled && b.getClientRects().length);
  if (use) { use.click(); await sl(3500); const a = flat(before), b = flat(engine.cfg), ch = [...new Set([...Object.keys(a), ...Object.keys(b)])].filter(k => a[k] !== b[k] && !(a[k] == null && b[k] == null) && !(typeof a[k] === 'number' && Math.abs(a[k] - b[k]) <= 1e-6 * Math.abs(a[k]))); out.changed = ch; const free = vs.flatMap(v => [v.path, ...((v.row.multi) || [])]); ch.filter(k => !free.some(p => k === p || k.startsWith(p + '.'))).forEach(k => out.wrong.push('fixed input changed: ' + k + ' ' + a[k] + ' to ' + b[k]));
    for (const v of vs) { const val = b[v.path]; if (typeof val === 'number' && v.lo != null && (val < v.lo * (1 - 1e-6) || val > v.hi * (1 + 1e-6))) out.wrong.push('taken ' + v.path + ' ' + val + ' outside ' + v.lo + ' to ' + v.hi); } engine.undo(); await sl(400); if (JSON.stringify(engine.cfg) !== JSON.stringify(before)) out.wrong.push('undo did not bring the design back'); } else out.use = 'no button';
  return out;
};
(async () => { const b = await chromium.launch(), all = [];
  for (const n of Object.keys(CASES).filter(n => !ONLY.length || ONLY.includes(n))) { const pg = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage(), bad = []; pg.on('pageerror', e => bad.push(e.message)); await pg.goto(URL_ + '/cae/#preset=demo_3kN_40bar'); await pg.waitForFunction('window.__caeBooted && engine.ready2()', null, { timeout: 120000 });
    const r = await pg.evaluate(run, CASES[n]).catch(e => ({ fail: e.message.split('\n')[0] })); all.push({ case: n, ...r, errors: bad }); fs.writeFileSync(OUT, JSON.stringify(all)); console.log(n, JSON.stringify({ ...r, errors: bad }).slice(0, 900)); await pg.close(); }
  await b.close(); })();
