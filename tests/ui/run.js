// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
/* Runs tests/ui/clickthrough.js over every page and control and stores the result in tests/ui/last_run.json. Repeat before each release.
     bsep serve --port 8765        (in another terminal)
     node tests/ui/run.js [--url http://127.0.0.1:8765] [--only combustion,Model] [--pages 6] [--no-save]
   Needs Node and Playwright with Chromium (npm install playwright). Exit code 1 when a step left a fault. */
const fs = require('fs'), path = require('path'), { execSync } = require('child_process');
const { chromium } = require('playwright');

const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i < 0 ? d : process.argv[i + 1]; };
const URL_ = arg('url', 'http://127.0.0.1:8765'), PAGES = +arg('pages', 6), only = arg('only', '').split(arg('only', '').includes(';') ? ';' : ',').filter(Boolean);
const SCRIPT = fs.readFileSync(path.join(__dirname, 'clickthrough.js'), 'utf8');
const STAGES = ['combustion', 'nozzle', 'material', 'cooling', 'structure', 'injector', 'feed', 'igniter', 'make', 'vehicle', 'extension'];
const PARTS = { cooling: 6, nozzle: 4, combustion: 3, structure: 2, injector: 2, feed: 2 };      // long stages are split by input row
const JOBS = STAGES.flatMap(s => Array.from({ length: PARTS[s] || 1 }, (_, i) => ({ id: s, run: `__runClicks(['${s}'], ${i}, ${PARTS[s] || 1}).then(() => __ct.out)` })))
  .concat(['Model', 'Studies', 'Results'].map(t => ({ id: t, run: `__pages(['${t}'])` })))
  .concat([{ id: 'Test', run: `__pages(['Test', 'Test, frozen'])` }])
  .concat([{ id: 'Trust', run: '__trust()' }])
  .concat([{ id: 'Units', run: '__units()' }])
  .concat([{ id: 'Limits', run: '__limits()' }])
  .concat([{ id: 'Ranges', run: '__ranges()' }])
  .concat(STAGES.map(s => ({ id: 'Branches ' + s, run: `__branches(['${s}'])` })))
  .concat(['n2o', 'methane', 'lox_cooled', 'uncooled'].flatMap(e => ['combustion', 'material', 'cooling', 'structure', 'injector', 'make'].map(s => ({ id: `Branches ${s} on ${e}`, run: `__branches(['${s}'], '${e}')` }))))
  .concat([{ id: 'Branches feed on gas_side', run: `__branches(['feed'], 'gas_side')` }])      // neither jacket nor injector yet
  .concat(['', 'n2o', 'uncooled'].map(e => ({ id: 'Vehicle' + (e && ' on ' + e), run: `__vehicle('${e}')` })))
  .concat([{ id: 'Links', run: '__links()' }])
  .concat([{ id: 'Access', run: '__access()' }])
  .concat([{ id: 'Waiting', run: '__waiting()' }])
  .concat([{ id: 'Refused', run: '__refused()' }])
  .concat([{ id: 'Old results', run: '__old()' }])
  .concat([{ id: '3-D view', run: '__view3d()' }])
  .concat([{ id: '3-D sector', run: '__sector()' }])
  .concat([0, 1, 2].map(i => ({ id: 'Injector cards', run: `__injector(${i})` })))
  .concat([['menus 1-3', STAGES.slice(0, 3)], ['menus 4-6', STAGES.slice(3, 6)], ['menus 7-11', STAGES.slice(6)]].map(([id, s]) => ({ id, run: `__menus(${JSON.stringify(s)})` })))
  .filter(j => (!only.length || only.includes(j.id)) && !(process.argv.includes('--demo') && / on (n2o|methane|lox_cooled|uncooled|gas_side)$/.test(j.id)));      // --demo leaves out the other engines

(async () => {
  const browser = await chromium.launch(), t0 = Date.now(), out = { inputs: {}, pages: [], menus: [], faults: [] }, queue = JOBS.slice();
  const worker = async () => {
    for (let job; (job = queue.shift());) {
      const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } }), page = await ctx.newPage(), bad = [];
      ctx.on('page', p => p !== page && p.close());
      page.on('response', r => { if (r.status() >= 500) bad.push({ at: 'request', m: r.status() + ' ' + new URL(r.url()).pathname }); });
      try {
        await page.goto(URL_ + '/cae/#preset=demo_3kN_40bar');
        await page.waitForFunction('window.__caeBooted && engine.s.t1', null, { timeout: 90000 });
        await page.evaluate(SCRIPT);
        const r = await page.evaluate(job.run);
        if (Array.isArray(r)) out[/^menus/.test(job.id) ? 'menus' : 'pages'].push(...r); else for (const s in r) { const a = out.inputs[s] = out.inputs[s] || { rows: 0, inputs: 0, states: 0, readOnly: [] }; ['rows', 'inputs', 'states'].forEach(k => { a[k] += r[s][k]; }); a.readOnly = a.readOnly.concat(r[s].readOnly).sort(); }
        bad.push(...await page.evaluate('window.__errs'));
      } catch (e) { bad.push({ at: job.id, m: 'HARNESS ' + e.message.slice(0, 300) }); }
      out.faults.push(...bad.map(b => ({ job: job.id, step: b.at, message: b.m })));
      console.log(`${job.id}: ${bad.length} fault(s), ${Math.round((Date.now() - t0) / 1000)} s`);
      bad.forEach(b => console.log('  - ' + b.at + ' | ' + b.m));
      await ctx.close();
    }
  };
  await Promise.all(Array.from({ length: PAGES }, worker)); await browser.close();
  const n = k => Object.values(out.inputs).reduce((a, s) => a + s[k], 0);
  let version = ''; try { version = execSync('git describe --always --dirty', { cwd: __dirname }).toString().trim(); } catch (e) { }
  const head = { date: new Date().toISOString().slice(0, 10), version, design: 'demo_3kN_40bar', other_engines: !process.argv.includes('--demo'), input_rows: n('rows'), values_typed: n('inputs'), chip_states: n('states'), pages_opened: out.pages.length, menu_items: out.menus.length, faults: out.faults.length };
  out.inputs = Object.fromEntries(STAGES.filter(s => out.inputs[s]).map(s => [s, out.inputs[s]])); out.pages.sort(); out.menus.sort();
  if (!only.length && !process.argv.includes('--no-save')) fs.writeFileSync(path.join(__dirname, 'last_run.json'), JSON.stringify(Object.assign(head, out), null, 1) + '\n');
  console.log(head);
  process.exit(out.faults.length ? 1 : 0);
})();
