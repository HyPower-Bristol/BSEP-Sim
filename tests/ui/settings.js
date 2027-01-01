/* Changes every control of the app's pages once, through the page, and says what came of it.

     python3 -m bsep_sim.cli serve --port 8765 --workers 3
     node tests/ui/settings.js out.json [preset] [pages]

   pages: a comma list of stage ids, branch ids, R.*, ST.* and T* (default: every page, which takes hours, so give a few or run several at once).
   Each record holds the page, the control, the value, what moved (design, text, page, window, file or none), a message of the page, errors of the browser
   and of the server, whether the design saves and comes back the same (keep), and how many Undo steps restore it. Controls that appear after a change are
   followed. A wrong word and a number below zero go into every number field. "none" is right for a field that waits for a button.
   clickthrough.js covers the chip states, units and menus. */
const { chromium } = require('playwright'), fs = require('fs');
const URL_ = process.env.BSEP_URL || 'http://127.0.0.1:8765', [, , OUT = 'settings.json', PRESET = 'demo_3kN_40bar', PAGES] = process.argv;
// runs in the page: visible controls with a stable key
const PAGE = () => {
  window.__sig = e => { const d = Object.entries(e.dataset).filter(([k]) => k !== 'tip').map(([k, v]) => k + '=' + v).join('&'), row = e.closest('tr'), sec = e.closest('[id^="sec-"],.xyt[id],.panelbox[id]');
    let s = e.tagName.toLowerCase() + (e.type && e.tagName !== 'SELECT' && e.tagName !== 'BUTTON' ? ':' + e.type : '') + (e.id ? '#' + e.id : '') + (d ? '[' + d + ']' : '') + (e.name ? '(' + e.name + '=' + e.value + ')' : '');
    if (!e.id && !d && !e.name) s += '{' + (e.getAttribute('aria-label') || (e.textContent || '').trim().slice(0, 40) || (row && row.innerText.trim().slice(0, 40)) || e.className) + '}';
    return (sec ? sec.id + ' ' : '') + s; };
  window.__label = e => { const row = e.closest('tr'); return (e.getAttribute('aria-label') || (e.labels && e.labels[0] && e.labels[0].innerText) || (e.tagName === 'BUTTON' && e.innerText) || (row && row.innerText) || e.title || '').replace(/\s+/g, ' ').trim().slice(0, 90); };
  window.__controls = (root = '#page, #inspector, #brbar, .dialog, dialog, #dlg') => { const seen = {}, out = [];
    document.querySelectorAll(root).forEach(r => r.querySelectorAll('input,select,textarea,button').forEach(e => { if (!e.getClientRects().length || e.type === 'hidden') return; if (out.some(o => o.e === e)) return; const b = __sig(e), n = seen[b] = (seen[b] || 0) + 1;
      out.push({ e, key: b + (n > 1 ? ' @' + n : ''), label: __label(e), tag: e.tagName, type: e.type, dis: !!e.disabled || !!e.readOnly, val: e.type === 'checkbox' || e.type === 'radio' ? e.checked : e.value, opts: e.tagName === 'SELECT' ? [...e.options].map(o => ({ v: o.value, t: o.text, d: o.disabled })) : undefined }); })); return out; };
  window.__list = r => __controls(r).map(({ e, ...o }) => o);
  window.__find = key => (__controls().find(c => c.key === key) || {}).e || null;
};
async function open(browser, bad, preset = 'demo_3kN_40bar') {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true }), page = await ctx.newPage();
  page.on('response', r => { if (r.status() >= 400) bad.push('HTTP ' + r.status() + ' ' + r.request().method() + ' ' + new URL(r.url()).pathname); });
  page.on('pageerror', e => bad.push('JS ' + e.message + ' ' + ((e.stack || '').split('\n')[1] || '').trim()));
  page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) bad.push('CONSOLE ' + m.text().slice(0, 300)); });
  await page.goto(URL_ + '/cae/#preset=' + preset);
  await page.waitForFunction('window.__caeBooted && engine.s.t1', null, { timeout: 90000 });
  await page.evaluate(PAGE); return page;
}
const quiet = (page, max = 60000) => page.evaluate(async max => { const sl = ms => new Promise(r => setTimeout(r, ms)), t0 = Date.now(); await sl(350); let calm = 0;
  while (Date.now() - t0 < max && calm < 3) { const busy = Object.values(CAE.A.tk).some(t => t && t.busy) || CAE.study.runs.some(r => r.status === 'Running') || (engine.s.valid.ok && !engine.s.serverError && !(engine.ready2() || CAE.coolNone())) || [...document.querySelectorAll('#body .skelw')].some(e => e.offsetParent); calm = busy ? 0 : calm + 1; await sl(120); } return calm >= 3; }, max);
const SKIP = /brgo=|#brall|\[f=|\[c=(rainbow|perc)|\[n=(12|24|48|96|256)\]|\[v3=|\[act=|openEmb=|goto=|#nextbtn|#freezeBtn|btn-x|v3=rec|cvx=video/;      // links, menus and files that other tests cover
const group = k => { const m = /\[([a-z0-9]+)=([^:&\]]+:)?/i.exec(k); return /mcmp=|mpk=|nzuse=|plpt=|pruse=|ccuse=|gal=|cadsel=|wiget=|prset=|mcmpadd=|rnfe=|vrestore=|vshow=/.test(k) && m ? k.split(' ')[0] + ' ' + m[1] + (m[2] || '') : null; };
(async () => {
  const b = await chromium.launch(), bad = [], rec = []; let pg, seen = new Set(), groups = {}, base, files = 0;
  const start = async () => { if (pg) await pg.context().close().catch(() => { }); pg = await open(b, bad, PRESET); pg.setDefaultTimeout(6000); pg.on('dialog', d => d.accept('ui test').catch(() => { })); pg.on('download', () => files++); pg.context().on('page', p => p !== pg && p.close().catch(() => { })); await quiet(pg); await pg.evaluate(() => { const c = JSON.parse(JSON.stringify(engine.cfg)); if (c.cooling) c.cooling[0].n_stations = 40; engine.load(c, engine.s.src); }); await quiet(pg); base = await pg.evaluate(() => { window.__base = JSON.stringify(engine.cfg); window.__src = engine.s.src; return __base; }); };
  const go = async id => { await pg.evaluate(async id => { document.querySelectorAll('button').forEach(x => { if (/^(Cancel|Close)$/.test(x.textContent.trim()) && x.offsetParent && x.closest('.dlg,.modal,dialog,[role=dialog]')) x.click(); }); if (JSON.stringify(engine.cfg) !== __base) { engine.load(JSON.parse(__base), __src); } CAE.A.vars = {}; CAE.setTab(/^R/.test(id) ? 'results' : /^ST/.test(id) ? 'studies' : 'model'); if (/^T\d/.test(id)) { if (CAE.A.mode !== 'test') { if (!CAE.A.frozen) await CAE.freeze(); await CAE.setMode('test'); } CAE.selectNode(id); } else { if (CAE.A.mode === 'test') await CAE.setMode('design'); if (/^(R|ST)\./.test(id)) CAE.selectNode(id); else if (CAE.STATE.SID[id]) CAE.gotoStage(id); else await CAE.openNode(id); } }, id); await quiet(pg, 25000); };
  const snap = () => pg.evaluate(() => { const c = document.querySelector('#content') || document.body, t = c.innerText + '\n' + (document.querySelector('#inspector') || { innerText: '' }).innerText, h = s => { let x = 0; for (let i = 0; i < s.length; i++) x = (x * 31 + s.charCodeAt(i)) | 0; return x; }, p = document.querySelector('#page');
    const m = t.match(/.{0,40}(\bNaN\b|\bundefined\b|\[object|Infinity|\bnull\b|(?<!PAR |PAR \d{0,9}|gov \d{0,12})\d{8,}).{0,30}/); return { cfg: JSON.stringify(engine.cfg), text: h(t), html: h(c.innerHTML), all: h(document.body.innerHTML), odd: m && m[0].replace(/\s+/g, ' '), se: engine.s.serverError && (engine.s.serverError.code + ': ' + engine.s.serverError.message).slice(0, 220), shown: !!document.querySelector('#serverr,#nocool,#banner,.ferr,#natnote'), wide: p ? p.scrollWidth - p.clientWidth : 0, ferr: [...document.querySelectorAll('#page .ferr')].filter(e => e.getClientRects().length).map(e => e.innerText.trim()).join(' | ').slice(0, 200), taskerr: Object.entries(CAE.A.tk).filter(([, t]) => t && t.err).map(([k, t]) => k + ': ' + String(t.err).slice(0, 160)), len: t.trim().length }; });
  /* do one thing to one control, and say what came of it */
  const act = async (node, path, c, val) => {
    const h = await pg.evaluateHandle(k => __find(k), c.key), el = h.asElement(); if (!el) return null;
    const r = { node, path: path.map(p => p.key + '=' + p.val), key: c.key, label: c.label, to: val }, b0 = bad.length, f0 = files, s0 = await snap(), t0 = Date.now();
    try {
      if (c.tag === 'SELECT') await el.selectOption(val);
      else if (c.type === 'checkbox' || c.type === 'radio') await el.click();
      else if (c.type === 'range') { await el.evaluate((e, v) => { e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); }, val); }
      else if (c.tag === 'INPUT' || c.tag === 'TEXTAREA') { await el.fill(val); await pg.waitForTimeout(450); r.typing = (await snap()).ferr; await pg.keyboard.press('Tab'); }
      else await el.click();
    } catch (e) { r.fault = 'cannot act: ' + e.message.split('\n').slice(0, 1).join(' ').slice(0, 160) + (/intercepts/.test(e.message) ? ' covered by ' + (/<[^>]{0,120}> .{0,20}intercepts/.exec(e.message) || [''])[0] : ''); }
    r.calm = await quiet(pg, 40000); r.ms = Date.now() - t0; const s1 = await snap();
    r.effect = s1.cfg !== s0.cfg ? 'design' : s1.text !== s0.text ? 'text' : s1.html !== s0.html ? 'page' : s1.all !== s0.all ? 'window' : files > f0 ? 'file' : 'none'; r.moved = s1.text !== s0.text;
    ['odd', 'se', 'ferr'].forEach(k => { if (s1[k] && s1[k] !== s0[k]) r[k] = s1[k]; }); if (s1.se && !s1.shown) r.hidden = s1.se; if (s1.wide > 1 && s0.wide <= 1) r.wide = s1.wide; const te = s1.taskerr.filter(x => !s0.taskerr.includes(x)); if (te.length) r.taskerr = te; if (s1.len < 60) r.blank = s1.len;
    const now = await pg.evaluate(k => { const e = __find(k); return e ? (e.type === 'checkbox' || e.type === 'radio' ? e.checked : e.value) : undefined; }, c.key); r.reads = now; if (bad.length > b0) r.errors = bad.slice(b0);
    if (r.effect === 'design') { r.paths = await pg.evaluate(() => { const o = [], w = (a, b, p) => { if (JSON.stringify(a) === JSON.stringify(b)) return; if (a && b && typeof a === 'object' && typeof b === 'object') new Set([...Object.keys(a), ...Object.keys(b)]).forEach(k => w(a[k], b[k], p ? p + '.' + k : k)); else o.push(p + ': ' + JSON.stringify(a) + ' > ' + JSON.stringify(b)); }; w(JSON.parse(__base), engine.cfg, ''); return o.slice(0, 6).map(x => x.slice(0, 160)); });
      if (!s1.se && !(s1.ferr)) r.keep = await pg.evaluate(async () => { const n = 'uitest_' + Math.random().toString(36).slice(2, 8), c = JSON.stringify(engine.cfg); try { const q = await fetch('/api/designs/' + n, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ config: engine.cfg }) }); if (!q.ok) return 'save ' + q.status + ' ' + (await q.text()).slice(0, 200); const g = await (await fetch('/api/designs/' + n)).json(), s = o => Array.isArray(o) ? o.map(s) : o && typeof o === 'object' ? Object.fromEntries(Object.keys(o).sort().filter(k => o[k] != null).map(k => [k, s(o[k])])) : o, a = s(JSON.parse(c)), d = s(g.config || g); delete a.name; delete d.name; const lost = Object.keys(a).filter(k => JSON.stringify(a[k]) !== JSON.stringify(d[k])); return lost.length ? 'differs: ' + lost.map(k => k + ' ' + JSON.stringify(a[k]).slice(0, 120) + ' / ' + JSON.stringify(d[k] === undefined ? null : d[k]).slice(0, 120)).join('; ') : 'ok'; } catch (e) { return 'save ' + e.message; } finally { fetch('/api/designs/' + n, { method: 'DELETE' }); } });
      r.undo = await pg.evaluate(async b => { let n = 0; while (JSON.stringify(engine.cfg) !== b && n < 6) { engine.undo(); n++; await new Promise(r => setTimeout(r, 60)); } return JSON.stringify(engine.cfg) === b ? n : 'not restored'; }, s0.cfg);
      if (typeof r.undo === 'number') { const c2 = await pg.evaluate(async n => { for (let i = 0; i < n; i++) { engine.redo(); await new Promise(r => setTimeout(r, 40)); } return JSON.stringify(engine.cfg); }, r.undo); if (c2 !== s1.cfg) r.redo = 'differs'; } }
    rec.push(r); if (rec.length % 20 === 0) fs.writeFileSync(OUT, JSON.stringify(rec)); return r;
  };
  const values = c => {
    if (c.tag === 'SELECT') { const l = c.opts.filter(o => o.v !== c.val && !o.d).map(o => o.v); return l.length ? l : []; }
    if (c.type === 'checkbox' || c.type === 'radio') return ['click']; if (c.tag === 'BUTTON') return ['click']; if (c.type === 'range') return ['MAX'];
    if (c.type === 'file') return []; const v = parseFloat(String(c.val).replace(/,/g, '')), whole = /int=1|_n\b|bolts|n_/.test(c.key);
    if (c.val === '') return ['1', 'abc']; if (!isFinite(v)) return [c.val + ' x', ''];
    if (/[ ,;]/.test(String(c.val).trim())) return [c.val.replace(/[\d.]+$/, m => String(+(m * 1.1).toPrecision(4))), 'abc'];
    return [String(whole || Number.isInteger(v) && v > 1 ? v + Math.max(1, Math.round(v * .1)) : v === 0 ? 1 : +(v * 1.1).toPrecision(4)), 'abc', '-7'];
  };
  const work = async (node, path, list, depth, known = new Set()) => { known = new Set([...known, ...list.map(c => c.key)]);
    for (const c of list) {
      if (seen.has(c.key)) continue; seen.add(c.key); const g = group(c.key); if (g) { groups[g] = (groups[g] || 0) + 1; if (groups[g] > 2) { rec.push({ node, key: c.key, label: c.label, group: g }); continue; } }
      if (SKIP.test(c.key)) { rec.push({ node, key: c.key, label: c.label, skipped: 1 }); continue; } if (c.dis) { rec.push({ node, path: path.map(p => p.key + '=' + p.val), key: c.key, label: c.label, disabled: 1 }); seen.delete(c.key); seen.add('D' + c.key); continue; }
      for (const v of values(c)) {
        const where = path.concat([{ key: c.key, val: v }]), [before, at] = await pg.evaluate(() => [JSON.stringify(engine.cfg), JSON.stringify([CAE.A.node, CAE.A.stage, CAE.A.emb && 1])]); let r;
        try { r = await act(node, path, c, v); } catch (e) { rec.push({ node, key: c.key, to: v, fault: 'HARNESS ' + e.message.slice(0, 200) }); }
        if (!r && !rec.some(x => x.key === c.key && x.to === v)) rec.push({ node, path: path.map(p => p.key), key: c.key, label: c.label, to: v, gone: 1 });
        console.log(node, c.key, v, r ? r.effect + (r.fault || r.odd || r.hidden || r.errors ? ' !! ' + (r.fault || r.odd || r.hidden || r.errors) : '') : '-');
        /* what it brought up */
        if (r) { let fresh = []; if (depth < 3 && v !== 'abc' && v !== '-7') try { fresh = (await pg.evaluate(() => CAE.A.node || CAE.A.stage)) && (await pg.evaluate(() => __list())).filter(x => !seen.has(x.key) && !known.has(x.key) && !SKIP.test(x.key)); } catch (e) { }
          if (fresh.length) { await quiet(pg, 40000); await work(node, where, fresh, depth + 1, known); } else if (r && await pg.evaluate(async ([n, b, node]) => { for (let i = 0; i < n; i++) { engine.undo(); await new Promise(r => setTimeout(r, 40)); } return JSON.stringify(engine.cfg) === b && !document.querySelector('.modal'); }, [typeof r.undo === 'number' ? r.undo : 0, before, node])) { await quiet(pg, 40000); if (await pg.evaluate(() => JSON.stringify([CAE.A.node, CAE.A.stage, CAE.A.emb && 1])) === at && (await pg.evaluate(k => !!__find(k), c.key))) continue; } }
        /* back to the same place */
        try { await go(node); for (const p of path) { const e = await pg.evaluateHandle(k => __find(k), p.key), x = e.asElement(); if (!x) continue; if (p.key.includes('select')) await x.selectOption(p.val); else if (/input:(checkbox|radio)/.test(p.key)) { if (!(await x.evaluate(z => z.checked))) await x.click(); } else if (/input/.test(p.key)) { await x.fill(p.val); await pg.keyboard.press('Tab'); } else await x.click(); await quiet(pg, 25000); } }
        catch (e) { rec.push({ node, key: c.key, to: v, fault: 'HARNESS back ' + e.message.slice(0, 160) }); await start(); await go(node); }
      }
    }
  };
  await start();
  const pages = PAGES ? PAGES.split(',') : await pg.evaluate(() => { const S = CAE.STATE; return S.TREE.flatMap(g => [g.stage].concat(g.kids.flatMap(k => [k.id].concat(S.partsOf(k).map(p => p.id))))).concat(S.STUDIES.map(x => x.id), S.RESULTS.map(x => x.id), S.TEST.map(x => x.id)); });
  for (const n of pages) { const t = Date.now(); try { await go(n); const s = await snap(); if (s.odd) rec.push({ node: n, key: '(page)', odd: s.odd }); await work(n, [], await pg.evaluate(() => __list()), 0); } catch (e) { rec.push({ node: n, key: '(page)', fault: 'HARNESS ' + e.message.slice(0, 200) }); await start(); } console.log('== ' + n, Math.round((Date.now() - t) / 1000) + ' s'); fs.writeFileSync(OUT, JSON.stringify(rec)); }
  await b.close(); fs.writeFileSync(OUT, JSON.stringify(rec)); const bad_ = rec.filter(r => r.fault || r.errors || r.odd || r.hidden || r.undo === 'not restored' || r.redo || (r.keep && r.keep !== 'ok'));
  bad_.forEach(r => console.log('LOOK', r.node, r.key, r.to, r.fault || r.errors || r.odd || r.hidden || r.keep + ', undo ' + r.undo)); console.log(rec.filter(r => r.effect).length + ' changes on ' + pages.length + ' pages, ' + bad_.length + ' to look at');
})();
