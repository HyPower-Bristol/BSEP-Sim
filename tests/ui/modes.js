/* Every input that offers modes, through each of them by its own dialog: Fixed, Solve, Range, Target, Limit, and back to Fixed with the value it had.
   Typed limits: normal, minimum above maximum, equal, one blank, both blank, text, impossible, the value held now outside the span, and the same in the other units. Undo and redo of each.
   Start the app, then: node tests/ui/modes.js OUT.json [example ...]      URL_ gives another address. It never writes to a design. */
const { chromium } = require('playwright'), fs = require('fs'), URL_ = process.env.URL_ || 'http://127.0.0.1:8765', [, , OUT = 'modes.json', ...EX] = process.argv;
const inPage = async stage => {
  const C = CAE, A = C.A, q = (s, r = document) => r.querySelector(s), out = [], sl = ms => new Promise(r => setTimeout(r, ms));
  if (A.mode === 'design') C.setTab('model'); C.gotoStage(stage); await sl(300); if (!q('table.q[data-inp="' + stage + '"]')) C.fillInspector(stage);
  const near = (a, b) => a === b || (a == null && b == null) || (typeof a === 'number' && typeof b === 'number' && Math.abs(a - b) <= 1.5e-3 * Math.max(Math.abs(a), Math.abs(b), 1e-12));
  const core = () => JSON.stringify(Object.keys(CORE).map(k => +(engine.cur(k) || 0).toPrecision(5))), cfg = () => JSON.stringify(engine.cfg);
  const calm = async () => { await sl(60); for (let i = 0; i < 100 && engine.stale1() && !engine.blocked(); i++) await sl(50); };
  const openRow = i => { const t = [...document.querySelectorAll('table.q[data-inp="' + stage + '"]')].map(t => q('[data-chip="' + i + '"][role=button]', t)).find(Boolean); if (!t) return null; t.click(); return q('#modal'); };
  const ok = m => { q('[data-b=ok]', m).click(); const up = q('#modal'), e = up && q('.dlgerr', up); const r = up ? (e ? e.innerText : 'stays open without a reason') : ''; if (up) C.closeDialog(); return r; };
  const pick = (m, st) => { const x = q('input[name=st][value=' + st + ']', m); x.checked = true; return [...x.closest('.rad').querySelectorAll('[data-mm]')]; };
  const ROWS = C.ROWS[stage] || [];
  for (let i = 0; i < ROWS.length; i++) {
    const r = ROWS[i]; if (r.head || r.html) continue; const name = String(r.lab).replace(/<[^>]*>/g, '').replace(/&[a-z]+;/g, ' ').trim(), key = C.rowKeyOf(r), rec = (what, good, note) => out.push({ stage, name, k: r.k, what, good, note });
    let m = openRow(i); if (!m) { rec('dialog', null, r.hide && r.hide() ? 'not used by this design' : 'no modes offered'); continue; }
    if (!q('input[name=st]', m)) { rec('dialog', null, 'another dialog'); C.closeDialog(); continue; }
    const modes = [...m.querySelectorAll('input[name=st]:not(:disabled)')].map(x => x.value), first = (q('input[name=st]:checked', m) || {}).value; C.closeDialog(); rec('modes', true, modes.join(', '));
    const shown = () => C.rowState(r), before = cfg(), cBefore = core(), held = C.rowVal(r), kk = C.rowKindOf(r), to = x => (KIND[kk] ? KIND[kk].to(x) : x), from = x => (KIND[kk] ? KIND[kk].from(x) : x), choice = r.type === 'choice';
    const home = async () => { while (engine.s.undo.length > depth) engine.undo(); A.vars = {}; if (r.core && Object.keys(engine.states).length) engine.clearStates(); if (r.core) await calm(); if (!r.core && cfg() !== before) return false; return true; }, depth = engine.s.undo.length;
    const lim0 = C.rowRange && C.rowRange(r), kk0 = kk, guess = to(lim0 ? (lim0[0] > 0 ? Math.sqrt(lim0[0] * lim0[1]) : (lim0[0] + lim0[1]) / 2) : kk0 === 'T' ? 1000 : (KIND[kk0] || {}).flip ? 45 : 1);      /* for a box that opens empty */
    const now = typeof held === 'number' && isFinite(held) && held !== 0 ? to(held) : null, f = (x, d = 4) => String(+x.toPrecision(d));
    for (const st of modes) {
      m = openRow(i); const b = pick(m, st); if (b.length && b.every(x => x.value === '') && st !== 'solve') { const c = now || guess; b.forEach((x, j) => { const v = b.length === 1 ? c : r.int ? Math.max(1, Math.round(c)) + j : c + (j ? 0.1 : -0.1) * Math.abs(c), R = (lim0 || [-Infinity, Infinity]).slice(0, 2).map(to).sort((p, q) => p - q); x.value = f(Math.min(R[1], Math.max(R[0], v))); }); }
      const e = ok(m); if (r.core) await calm(); const s = shown(); rec('to ' + st, e === '' && (s === st || st === 'fixed' && ['fixed', 'need', 'limit', 'solve', 'assumed'].includes(s)), e || 'reads ' + s);
      if (e === '' && st !== first && !r.core) { const v = JSON.stringify(A.vars[key] || null); if (v !== 'null') { engine.undo(); const gone = !A.vars[key] && cfg() === before; engine.redo(); rec('undo, redo ' + st, gone && JSON.stringify(A.vars[key]) === v, gone ? '' : 'undo left ' + JSON.stringify(A.vars[key] || null)); } }
      const back = modes.includes('fixed') ? 'fixed' : first; m = openRow(i); if (back) { const bb = pick(m, back); if (back === 'limit') bb.forEach(x => { x.value = ''; }); const e2 = ok(m); if (r.core) await calm(); const same = r.core ? core() === cBefore : cfg() === before && !A.vars[key]; rec(st + ' back to ' + back, e2 === '' && same, e2 || (same ? '' : 'the design changed: ' + (r.core ? cBefore + ' to ' + core() : ''))); } else C.closeDialog();
      await home();
    }
    for (const st of ['range', 'limit', 'target']) {
      if (!modes.includes(st) || choice) continue; const c = now || guess, u = Math.abs(c), lim = lim0, pairs = st === 'target'
        ? [['normal', [c], 1], ['blank', [''], 0], ['text', ['abc'], 0]].concat(r.solved ? [] : [['impossible', [to(-1000)], 0]])
        : [['normal', [c - 0.1 * u, c + 0.1 * u], 1], ['minimum above maximum', [c + 0.1 * u, c - 0.1 * u], 0], ['equal', [c, c], 0], ['one blank', [c - 0.1 * u, ''], st === 'limit' ? 1 : 0], ...(r.limit ? [] : [['both blank', ['', ''], 0]]), ['text', ['abc', 'x'], 0], ['value now outside', [c + 0.1 * u, c + 0.2 * u], 1]].concat(lim ? [['impossible', KIND[kk] && KIND[kk].flip ? [to(lim[1]) - 1000, to(lim[0]) + 1000] : [to(lim[0]) - 10 * (1 + Math.abs(to(lim[0]))), to(lim[1]) + 10 * (1 + Math.abs(to(lim[1])))], 0]] : []);
      for (const [what, v, good] of pairs) {
        m = openRow(i); const b = pick(m, st); if (b.length !== v.length) { rec(st + ', ' + what, null, b.length + ' boxes'); C.closeDialog(); continue; }
        b.forEach((x, j) => { x.value = typeof v[j] === 'number' ? f(r.int && st === 'range' ? (j ? Math.ceil(v[j]) : Math.floor(v[j])) : v[j]) : v[j]; }); const typed = b.map(x => x.value), e = ok(m), s = A.vars[key], got = s && (st === 'target' ? [s.value] : KIND[kk] && KIND[kk].flip ? [s.max, s.min] : [s.min, s.max]), right = got && typed.every((t, j) => t === '' ? got[j] == null : near(got[j], from(+t)));
        const inside = good && lim && typed.some(t => t !== '' && (from(+t) < lim[0] || from(+t) > lim[1]));      /* what a test types may itself lie outside the span that the input takes */
        rec(st + ', ' + what, good && !inside ? e === '' && (right || r.core && st === 'target') : e !== '' && !s, 'typed ' + typed.join(' to ') + (e ? ': ' + e : s ? ', taken' : ', nothing held')); if (r.core) await calm(); await home();
      }
    }
    if (!(await home()) || cfg() !== before && !r.core) { rec('left behind', false, 'the design is not as it was'); engine.load(JSON.parse(before), engine.s.src); await calm(); }
  }
  return out;
};
(async () => {
  const b = await chromium.launch(), all = [], bad = [];
  for (const ex of EX.length ? EX : ['demo_3kN_40bar']) for (const units of ['own', 'other']) {
    const pg = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage(); pg.on('pageerror', e => bad.push(ex + ' ' + e.message)); pg.on('console', m => { if (m.type() === 'error' && !/Failed to load/.test(m.text())) bad.push(ex + ' ' + m.text().slice(0, 300)); });
    await pg.goto(URL_ + '/cae/#preset=' + ex); await pg.waitForFunction('window.__caeBooted && engine.s.t1', null, { timeout: 90000 });
    if (units === 'other') await pg.evaluate(() => { [['p', 'psi'], ['t', Object.keys(UNITS.t).find(x => x !== U.t)], ['l', 'in'], ['f', 'lbf'], ['m', Object.keys(UNITS.m).find(x => x !== U.m)]].forEach(([k, v]) => { if (UNITS[k][v]) setUnit(k, v); }); CAE.pageRefresh(true); });
    for (const st of await pg.evaluate(() => Object.keys(CAE.ROWS).filter(s => CAE.ROWS[s].length))) { const r = await pg.evaluate(inPage, st).catch(e => [{ stage: st, name: '(stage)', what: 'run', good: false, note: e.message.split('\n')[0] }]); r.forEach(x => all.push({ ex, units, ...x })); fs.writeFileSync(OUT, JSON.stringify(all)); const f = r.filter(x => x.good === false); console.log(ex, units, st, r.length, 'checks,', f.length, 'wrong'); f.forEach(x => console.log('   ', x.name, '|', x.what, '|', x.note)); }
    await pg.close();
  }
  console.log(all.filter(x => x.good).length + ' right, ' + all.filter(x => x.good === false).length + ' wrong, page errors: ' + (bad.length ? JSON.stringify([...new Set(bad)]) : 'none')); await b.close();
})();
