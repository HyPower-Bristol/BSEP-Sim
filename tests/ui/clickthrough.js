// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
/* Click-through of BSEP-Sim/CAE, run in the page. tests/ui/run.js loads it in Chromium and stores the result in tests/ui/last_run.json.
   By hand: paste into the browser console on /cae/ with a design open, then __runClicks(['combustion', 'nozzle']), __menus(['feed']) or __pages(['Model']).
   Results are in window.__ct (counts per stage) and window.__errs (step, message). The page never reloads.
   Each input is given zero, a negative, a tiny, a large, a text and a blank value, each dropdown every option,
   and each state chip every state it offers, which has to hold what was typed and, for a Range, finish. The design is restored after every row and every state. */
(() => {
  window.__errs = [];
  let step = '';
  const note = m => { if (window.__errs.length < 500) window.__errs.push({ at: step, m: String(m).slice(0, 240) }); };
  window.addEventListener('error', e => note(e.message + ' ' + (e.error && e.error.stack ? e.error.stack.split('\n')[1] : '')));
  window.addEventListener('unhandledrejection', e => note('rejection ' + ((e.reason && e.reason.message) || e.reason)));
  const ce = console.error.bind(console);
  console.error = (...a) => { note(a.map(x => x && x.stack ? x.stack.split('\n').slice(0, 3).join(' | ') : x).join(' ')); ce(...a); };
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const unshown = () => engine.s.serverError && CAE.A.mode === 'design' && !CAE.A.emb && !document.querySelector('#serverr, #nocool');
  const settle = async () => { await sleep(420); for (let i = 0; i < 40; i++) { if (engine.s.v1 === engine.s.v || !engine.s.valid.ok || engine.s.serverError) break; await sleep(100); } await sleep(80);
    for (let i = 0; i < 20 && unshown(); i++) await sleep(50); };      // an error that has just come in has one second to reach the page
  const look = () => {
    const c = document.querySelector('#content'), ins = document.querySelector('#inspector');
    const t = (c ? c.innerText : '') + '\n' + (ins ? ins.innerText : '');
    if (!c || c.innerText.trim().length < 60) note('EMPTY page (' + (c ? c.innerText.length : 0) + ' characters)');
    const m = t.match(/.{0,30}(\bNaN\b|\bundefined\b|\[object|Infinity).{0,30}/);
    if (m) note('TEXT ' + m[0].replace(/\n/g, ' '));
    const pg = document.querySelector('#page'); if (pg && pg.scrollWidth > pg.clientWidth + 1) note('WIDE page, ' + (pg.scrollWidth - pg.clientWidth) + ' px past its edge');
    CAE.markRanks(); ranked();
    /* a value the model cannot solve is answered by the banner on the page. Anything else from the server is a fault. */
    const er = engine.s.serverError;
    if (er && (er.code === 'server' || unshown())) note('SERVER ' + JSON.stringify(er).slice(0, 200));
  };
  /* every card and result row has its validation rank, on its own line or on the card it stands in, and a dash where it says it was not checked */
  const ranked = () => {
    const seen = e => e.offsetParent, name = e => e.innerText.replace(/\s+/g, ' ').trim().slice(0, 40); if (!CAE.rankOf('perf')) return;
    document.querySelectorAll('#page .cap').forEach(c => { if (seen(c) && !c.closest('#brparts') && !c.querySelector('.rk')) note('RANK missing on the card ' + name(c)); });
    document.querySelectorAll('#page .rk').forEach(b => { const h = b.closest('tr, .cap'); if (h && seen(b) && /^(\d\/5|Method)/.test(b.textContent) && (/(?<![a-z])(not (checked|run|assessed|available|calculated|stated)|no (data|result)|n\/a)(?![a-z])/i.test(h.innerText.replace(b.textContent, '')) || (h.matches('tr') && h.querySelector('td.v b') && /^(-|none|missing)?$/.test(h.querySelector('td.v b').textContent.trim())) || (h.matches('.cap') && h.parentElement.querySelector('.empty') && !h.parentElement.querySelector('table, canvas') && ![...h.parentElement.querySelectorAll('svg')].some(x => x.clientWidth > 60)))) note('RANK beside a result that was not checked: ' + name(h)); });
    document.querySelectorAll('#page table.q tr').forEach(t => {
      if (!seen(t) || t.dataset.r || !t.querySelector('td.v') || t.querySelector('.rk, td.v input, td.v select, td.v button')) return;
      const chip = t.querySelector('td.s'); if (chip && !chip.classList.contains('s-solve') && /Fixed|Limit|Input|Assumed/.test(chip.innerText)) return;      // labelled as an input
      const card = t.closest('.xyt, .card, .panelbox'); if (!card || !card.querySelector('.cap .rk')) note('RANK missing on the row ' + name(t));
    });
  };
  const closeDialogs = () => [...document.querySelectorAll('button')].filter(b => b.textContent.trim() === 'Cancel' && b.offsetParent).forEach(b => b.click());
  const button = text => [...document.querySelectorAll('button')].find(b => b.textContent.trim() === text && b.offsetParent);

  /* one stage; part of parts splits its rows between pages running side by side */
  window.__clicks = async (stage, part = 0, parts = 1) => {
    const base = JSON.stringify(engine.cfg), src = engine.s.src;
    const sel = r => 'table.q[data-inp="' + stage + '"] tr[data-r="' + r.k + '"]';
    const reset = async () => {
      closeDialogs(); if (document.activeElement) document.activeElement.blur();
      engine.load(JSON.parse(base), src); CAE.gotoStage(stage); await settle();
      for (let i = 0; i < 30 && (CAE.ROWS[stage] || []).length && !document.querySelector('table.q[data-inp="' + stage + '"] tr[data-r]'); i++) await sleep(100);
    };
    const done = { rows: 0, inputs: 0, states: 0, readOnly: [] };
    await reset(); look();
    const rows = CAE.ROWS[stage] || [];
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      if (i % parts !== part || r.head || (r.hide && r.hide())) continue;
      done.rows++; window.__ct.cur = stage + ' ' + r.k;
      const tr = document.querySelector(sel(r));
      const field = tr && tr.querySelector('td.v input:not([type=radio]), td.v select');
      if (field && field.tagName === 'SELECT') {
        for (const v of [...field.options].map(o => o.value)) {
          step = stage + ' ' + r.k + ' = ' + v;
          const s = document.querySelector(sel(r) + ' select'); if (!s) break;
          s.value = v; s.dispatchEvent(new Event('change', { bubbles: true })); await settle(); look(); done.inputs++;
        }
        await reset();
      } else if (field) {
        for (const v of ['0', '-1', '1e-9', '100000', 'abc', '']) {
          step = stage + ' ' + r.k + ' = "' + v + '"';
          const el = document.querySelector(sel(r) + ' td.v input'); if (!el) break;
          const kind = CAE.rowKindOf(r), R = CAE.rowRange(r), x = parseFloat(v), si = kind && KIND[kind] ? KIND[kind].from(x) : x, before = JSON.stringify(engine.cfg);
          if (!R) note('RANGE at entry: none');
          el.focus(); el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); await settle(); look(); done.inputs++;
          if (R && isFinite(x) && (si < R[0] || si > R[1])) { if (!document.querySelector('tr.ferr')) note('RANGE at entry: no message'); if (JSON.stringify(engine.cfg) !== before) note('RANGE at entry: the value was taken'); }
        }
        await reset();
      } else done.readOnly.push(r.k);
      if (!document.querySelector(sel(r) + ' td.cl')) continue;
      step = stage + ' ' + r.k + ' chip';
      CAE.editRow(stage, i, 1);
      const states = [...document.querySelectorAll('input[name=st]:not([disabled])')].map(x => x.value);
      CAE.closeDialog();
      for (const st of states) {
        step = stage + ' ' + r.k + ' state ' + st;
        CAE.editRow(stage, i, 1);
        const radio = document.querySelector('input[name=st][value="' + st + '"]'); if (!radio) continue;
        radio.click();
        /* a Limit takes 1 to 2 and a Target 1, or values inside what the input accepts; a Range keeps the span offered, and an input that is blank or zero has none to offer */
        const boxes = [...radio.closest('.rad').querySelectorAll('[data-mm]')], key = CAE.rowKeyOf(r), kind = CAE.rowKindOf(r);
        boxes.forEach(b => { if (st === 'range' && b.value) return; if (st === 'range' && isNum(CAE.rowVal(r)) && CAE.rowVal(r) !== 0) note('RANGE offers no span'); else { const hi = b.dataset.mm === 'max', to = v => (kind && KIND[kind] ? KIND[kind].to(v) : v), R = CAE.rowRange(r), [lo, up] = R ? [to(R[0]), to(R[1])].sort((x, y) => x - y) : []; b.value = !R || (lo <= 1 && up >= 2) ? (hi ? '2' : '1') : String(sig(lo + (up - lo) * (hi ? 0.5 : 0.25), 4)); } });
        const typed = boxes.map(b => [b.dataset.mm, num(b.value)]);
        const ok = button('OK'); if (!ok) continue;
        ok.click(); await settle(); done.states++;
        if (CAE.rowState(r) !== st) note('CHIP shows ' + CAE.rowState(r));
        const held = CAE.A.vars[key];
        const flip = kind && KIND[kind].flip ? { min: 'max', max: 'min' } : {};      /* the overhang from vertical is held as an angle from horizontal, so the ends change places */
        if (held) typed.forEach(([k, v]) => { const y = held[flip[k] || k], x = kind ? KIND[kind].to(y) : y; if (!(Math.abs(x - v) <= 2e-3 * Math.abs(v))) note('CHIP ' + k + ' typed ' + v + ' held ' + x); });
        if (st === 'range') {
          const task = () => CAE.A.tk['range:' + key];
          for (let i = 0; i < 1800 && !(task() && (task().d || task().err)); i++) await sleep(100);
          if (!task() || !task().d) note('RANGE ' + (task() ? task().err || 'did not finish: ' + JSON.stringify([task().busy, engine.s.tprog.st_range, Object.keys(engine.s.tasks), engine.s.v, engine.s.v1, engine.s.v2]) : 'did not start'));
          await sleep(60);
        }
        look();
        await reset();
      }
    }
    return done;
  };

  window.__runClicks = async (stages, part, parts) => {
    window.__ct = { cur: '', out: {}, done: false };
    for (const s of stages) { try { window.__ct.out[s] = await window.__clicks(s, part, parts); } catch (e) { note('HARNESS ' + s + ' ' + e.stack); } }
    window.__ct.done = true;
  };

  /* cards in view that hold a title and nothing else */
  const blankCards = () => [...document.querySelectorAll(':is(#body,.topl>.lcol,#inpcol>.side) [id^="sec-"]')].filter(c => c.offsetParent && c.querySelector(':scope > .cap')).filter(c => {
    const body = [...c.children].filter(e => !e.classList.contains('cap')); return !body.some(e => e.offsetParent && (e.innerText.trim() || e.querySelector('svg,canvas,input,select,button')));
  }).map(c => c.id);

  /* every tree row of the given tabs (Model, Studies, Results, Test, and 'Test, frozen' with a frozen copy open) opens without an error and leaves a page on screen */
  window.__pages = async names => {
    const nodes = [], rows = () => [...document.querySelectorAll('#tree .n')], tab = name => { const b = document.getElementById('tab' + name); if (b && !b.disabled) b.click(); };
    for (const name of names) {
      if (/^Test/.test(name)) { if (name !== 'Test') { await CAE.setMode('design'); await CAE.freeze(); } CAE.setMode('test'); for (let i = 0; i < 100 && CAE.A.mode !== 'test'; i++) await sleep(100); } else tab(name);
      await sleep(400);
      const open = () => { if (name === 'Model' || name === 'Results') CAE.STATE.STAGES.forEach(x => CAE.A.open.add(x.id)); CAE.renderTree(); };
      open();
      for (const id of rows().map(n => n.dataset.id).filter(id => !/root$/.test(id))) {      // in Results: r:4.5 is a branch, R.1 a page
        if (!/^Test/.test(name)) tab(name);
        open(); const it = rows().find(n => n.dataset.id === id); if (!it) { note('ROW ' + id + ' is gone'); continue; }
        const label = it.querySelector('.nt').textContent;
        step = name + ' tree: ' + label;
        (it.querySelector('.nt') || it).click(); await sleep(600); closeDialogs(); look();
        const vx = document.querySelector('#vx'); if (vx) { const o = new MutationObserver(() => { }); o.observe(vx.parentElement, { childList: true }); CAE.views.draw(); if (o.takeRecords().some(r => [...r.removedNodes].includes(vx))) note('VIEWS are moved when drawn again: the focus is lost, and WebKit scrolls the page while a view plays'); o.disconnect(); }
        if (name === 'Model' && /^\d+\.\d+$/.test(id)) {
          if (!location.hash.endsWith('node=' + encodeURIComponent(CAE.STATE.slug(id)))) note('ADDRESS is ' + location.hash);
if ([...document.querySelectorAll('#body,.topl>.lcol,#inpcol>.side')].map(e => e.innerText).join('').trim().length < 40 && !document.querySelector('#inpcol tr[data-r]')) note('BRANCH shows nothing');
          if (window.scrollY > 0) note('BRANCH does not open at the top');
          let empty = blankCards(); for (let i = 0; i < 80 && (empty.length || document.querySelector(':is(#body,.topl>.lcol,#inpcol>.side) .skelw')); i++) { await sleep(100); empty = blankCards(); }
          if (empty.length && !document.querySelector('.skelw')) note('BRANCH shows a card with only its title: ' + empty);
          const v = CAE.BRANCH_VIEW[id], gone = v ? v.rows.filter(k => !CAE.ROWS[CAE.A.stage].some(r => r.k === k)) : []; if (gone.length && CAE.A.stage !== 'injector') note('BRANCH names inputs that do not exist: ' + gone);      /* the injector has the inputs of its element type only */
        }
        if (/^r:\d+\.\d+$/.test(id) && CAE.BRANCH_VIEW[id.slice(2)]) {
          if (!document.querySelector('#brbar') || !document.querySelector('#brbar').innerText.includes(CAE.STATE.num(id.slice(2)))) note('RESULTS branch has no page of its own');
          if (document.querySelector('#inpcol') && document.querySelector('#inpcol').offsetParent) note('RESULTS shows the inputs');
          if (!location.hash.endsWith('node=' + encodeURIComponent('r:' + CAE.STATE.slug(id.slice(2))))) note('ADDRESS is ' + location.hash);
        }
        /* rows of the material, make and test pages open the wiki; a list of files or parts to pick from and the second line of a form are none */
        if (/^Test/.test(name) || /^[39](\.|$)/.test(id)) { const bare = [...document.querySelectorAll('#page table.q td.sy')].filter(t => t.offsetParent && t.textContent.trim() && !t.closest('.tm-list,tr[data-cadsel]') && !t.querySelector('[data-wkgo],input')).map(t => t.textContent.trim().slice(0, 40)); if (bare.length) note('NO WIKI LINK on ' + bare.length + ' rows: ' + bare.slice(0, 4).join(', ')); }
        if (name === 'Results') { const vp = () => ((document.querySelector('#vp') || { textContent: '' }).textContent.match(/(Primary var|Model): .*?(?= Y scale)/) || [''])[0], was = vp(); CAE.drawView(); if (vp() !== was) note('VIEWPORT shows "' + was + '", the page is on "' + vp() + '"'); }
        nodes.push(name + ': ' + label);
      }
    }
    /* the charts while the cooling march is out: a slow computer shows this page before the march is back */
    if (names.includes('Results')) {
      step = 'Results tree: Charts, no cooling result yet'; tab('Results'); CAE.selectNode('R.1'); await sleep(600);
      for (let i = 0; i < 600 && !document.querySelector('#imp svg'); i++) await sleep(100);
      const t2 = engine.s.t2; engine.s.t2 = null; CAE.renderResults(); engine.s.t2 = t2; CAE.renderResults(); look();
    }
    return nodes;
  };

  /* what a page must not say: that all is well while a structure check fails, or two different results for the thrust.
     The thrust input is what the engine is sized for, so it is not counted. */
  const thrusts = () => {
    const out = {};
    document.querySelectorAll('#content tr, #inspector tr').forEach(tr => {
      const c = [...tr.children], lab = c.length > 1 ? c[0].innerText.trim() : ''; if (!tr.offsetParent || c.length < 2 || c[1].querySelector('input')) return;
      const v = num((c[1].innerText.replace(/,/g, '').match(/-?[\d.]+/) || [''])[0]);
      if (/^(F|Thrust)( delivered)?(,.*)?$/i.test(lab) && isFinite(v)) (out[lab] = out[lab] || []).push(v);
    });
    return out;
  };
  window.__trust = async () => {
    const base = JSON.stringify(engine.cfg), src = engine.s.src, seen = [];
    const structure = () => CAE.state.stages.structure;
    const wait = async f => { for (let i = 0; i < 600 && !f(); i++) await sleep(100); return f(); };
    const visit = async (kind, check) => { for (const x of CAE.STATE.STAGES) { step = 'trust, ' + kind + ': ' + x.name; CAE.gotoStage(x.id); await settle(); await sleep(300); look(); check(x); seen.push('Trust, ' + kind + ': ' + x.name); } };
    if (!await wait(() => engine.s.losses && engine.s.vl === engine.s.v)) note('LOSSES did not finish');
    let found = 0;
    await visit('thrust', () => { found += Object.keys(thrusts()).length; const t = thrusts(), all = Object.values(t).flat(); if (all.some(v => Math.abs(v - all[0]) > 1e-3 * Math.abs(all[0]))) note('THRUST ' + JSON.stringify(t)); });
    if (!found) note('THRUST is on no page');
    /* a flag stands beside the value it is about */
    for (const st of ['structure', 'injector']) {
      step = st + ' flags'; CAE.gotoStage(st); await settle(); await wait(() => document.querySelector('#content tr.rfl'));
      if (!document.querySelector('#content tr[data-flag]') || !document.querySelector('#content tr.rfl [data-wkgo]')) note('FLAG no row is marked');
    }
    /* a closeout too thin for the coolant pressure */
    const cfg = JSON.parse(base); cfg.structures = Object.assign({}, cfg.structures, { closeout_thickness: 1e-4 }); engine.load(cfg, src); CAE.gotoStage('structure');
    if (!await wait(() => structure().status === 'fail')) note('STRUCTURE does not fail: ' + JSON.stringify(structure()));
    else await visit('structure fails', x => { const p = document.querySelector('#ctx .pill').innerText; if (!/fail|structure/i.test(p) && !/^(Coming|Off|Optional|Not )/.test(p)) note('PILL reads ' + p); const b = document.querySelector('#banner'); if (b && /within|all limits/i.test(b.innerText)) note('BANNER reads ' + b.innerText); });
    engine.load(JSON.parse(base), src); await settle();
    return seen;
  };

  /* the unit switch: with psi, °C, in, lbf and lb/s on, no page of the tree keeps a value or a label in bar, K, mm, N or kg/s */
  window.__units = async () => {
    const seen = [], was = Object.assign({}, U), found = {};
    /* names of inputs, sensors and file columns, which are not values */
    const names = /x_a -> x_b mm|x and r \(mm unless|\bx in mm\b|type K\b|K-type|_bar|_kg_s|_mm|_K\b|IEC 60584|Cavitation number K|acceleration K|Largest K upstream|This hole, K|Left of K|K up to|K, millionths|kg\/s and N|JPL|TR 32/;
    const scan = () => {
      const page = document.querySelector('#page'), w = document.createTreeWalker(page, NodeFilter.SHOW_TEXT);
      for (let n; (n = w.nextNode());) {
        const p = n.parentElement, raw = n.textContent.replace(/\s+/g, ' ').trim(), t = raw.replace(/\S*_\S*/g, '').replace(/\d+kN \d+bar/g, '').replace(/[WJ]\/\([^)]*K\)/g, '').replace(/Case bar/g, '').replace(/h K-type|type K/g, ''); if (!t || !p.getClientRects().length || p.closest('script,style,textarea,details:not([open]) > :not(summary),.rec,.tm-src')) continue;
        if (/\b4K (picture|or )|4K picture|\d-\d+ K\b|evaluated\)|bar IN718|mark on each bar|bore or K|, in mm$|20 mm tall/.test(raw)) continue;      /* the range and the words of a source, a loss factor K, the unit of a CAD file */
        const m = /(^|[\s\d(,])(mm|µm|bar(\((abs|g)\))?|kg\/s|K|N)(?![\w²³/(-])/.exec(t); if (!m || names.test(raw)) continue;
        const key = step + m[2] + ' | ' + raw.slice(Math.max(0, m.index - 60), m.index + 60); if (!found[key]) { found[key] = 1; note('UNIT ' + key.slice(step.length)); }
      }
    };
    ['p:psi', 't:C', 'l:in', 'f:lbf', 'm:lb/s'].forEach(x => setUnit(...x.split(':'))); CAE.renderToolbar(); CAE.pageRefresh(true);
    CAE.setTab('model'); CAE.STATE.STAGES.forEach(x => CAE.A.open.add(x.id));
    for (const st of CAE.STATE.STAGES.filter(x => !x.coming)) { step = 'units: ' + st.id; seen.push('Units: ' + st.id); CAE.gotoStage(st.id); await settle(); for (let i = 0; i < 300 && Object.values(CAE.A.tk).some(t => t && t.busy); i++) await sleep(100); await sleep(300); scan();
      /* a chart beside its table: the print limits read the same in both, so a heading and its curve cannot be in two units */
      for (const id of CAE.STATE.TREE.filter(g => g.stage === st.id).flatMap(g => g.kids.flatMap(k => [k].concat(CAE.STATE.partsOf(k)))).map(k => k.id)) { step = 'units: ' + id; await CAE.openNode(id); await settle(); for (let i = 0; i < 200 && Object.values(CAE.A.tk).some(t => t && t.busy); i++) await sleep(100); await sleep(150); scan(); } step = 'units: ' + st.id;      /* and every branch of the stage */
      if (st.id === 'make') { await CAE.openNode('9.1/walls'); await sleep(600); const lab = [...document.querySelectorAll('#ch-chw text, #ch-lin text')].map(e => (/^Limit ([\d.]+)/.exec(e.textContent) || [])[1]).filter(Boolean).map(Number), tab = [...document.querySelectorAll('#results tr[data-res] td.s')].map(e => parseFloat(e.textContent.replace(/[^\d.]*/, ''))); if (lab.length !== 2 || !lab.every(v => tab.some(w => Math.abs(v - w) < 0.02 * w))) note('UNIT the print limits read ' + lab + ' on the charts and ' + tab + ' in the table'); }
    }
    for (const n of CAE.STATE.RESULTS.concat(CAE.STATE.STUDIES)) { step = 'units: ' + n.label; seen.push('Units: ' + n.label); CAE.A.tab = /^R/.test(n.id) ? 'results' : 'studies'; CAE.selectNode(n.id); await sleep(500); for (let i = 0; i < 300 && Object.values(CAE.A.tk).some(t => t && t.busy); i++) await sleep(100); await sleep(300); scan(); }
    CAE.setTab('model'); await CAE.setMode('design'); await CAE.freeze(); CAE.setMode('test'); for (let i = 0; i < 100 && CAE.A.mode !== 'test'; i++) await sleep(100);
    for (const n of CAE.STATE.TEST) { step = 'units: ' + n.label; seen.push('Units: ' + n.label); CAE.selectNode(n.id); await sleep(1200); scan(); }
    Object.keys(was).forEach(k => setUnit(k, was[k]));
    /* the switch while a result page is open: the page is drawn again, and the control in use keeps the focus */
    CAE.setTab('model'); await CAE.setMode('design'); setUnit('p', 'bar'); setUnit('t', 'K'); setUnit('l', 'mm'); CAE.pageRefresh(true);
    for (const e of ['r:station', 'r:circuit', 'r:map2']) { step = 'units: open page ' + e; seen.push('Units: open page ' + e); CAE.openEmbed(e); await settle(); for (let i = 0; i < 300 && !engine.ready2(); i++) await sleep(100); await sleep(900); setUnit('p', 'psi'); CAE.pageRefresh(true); await sleep(500); const t = document.querySelector('#nat').innerText; const kb = /.{0,50}\bbar\b.{0,30}/.exec(t.replace(/\s+/g, ' ')); if (!/psi/.test(t) || kb) note('UNIT the open page keeps bar: ' + (kb ? kb[0] : 'no psi')); setUnit('p', 'bar'); CAE.pageRefresh(true); await sleep(300); }
    { const x = document.querySelector('#rv-x'); if (x) { x.focus(); x.selectedIndex = (x.selectedIndex + 1) % x.options.length; x.onchange(); await sleep(200); if (document.activeElement.id !== 'rv-x') note('FOCUS is lost when the map is drawn again'); } }
    return seen;
  };

  /* the 3-D view: the gas field is one closed body that shows from every side, a tic contour is drawn, and the coolant pressure falls along the jacket */
  window.__view3d = async () => {
    const seen = [], wait = async f => { for (let i = 0; i < 1200 && !f(); i++) await sleep(100); return f(); }, V = CAE.view3d, open_ = async (name, st) => {
      step = '3-D: ' + name; seen.push('3-D: ' + name); await wait(() => engine.s.serverError || engine.ready2()); if (engine.s.serverError) note('SERVER ' + engine.s.serverError.message);
      CAE.gotoStage(st); await settle(); CAE.A.view = '3d'; CAE.renderToolbar(); CAE.drawView(); await wait(() => V.stageView() && V.stageView().g && !/Building/.test(document.querySelector('#vp').innerText)); await sleep(700); return V.stageView();
    };
    /* share of the picture that is drawn, and the share of it in a strong colour, right after a draw */
    const shares = S => { const gl = S.gl, w = S.canvas.width, h = S.canvas.height, a = new Uint8Array(w * h * 4); S.draw(); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, a); let n = 0, c = 0; for (let i = 0; i < a.length; i += 4) if (a[i + 3] > 200) { n++; if (Math.max(a[i], a[i + 1], a[i + 2]) - Math.min(a[i], a[i + 1], a[i + 2]) > 60) c++; } return [n / (w * h), c / Math.max(1, n)]; };
    const round = S => { const gas = S.drawList().filter(d => d.group === 'gas'); if (gas.some(d => d.cap) || !gas.some(d => d.name === 'gas' && !d.tr)) note('3-D shows the gas as a flat plane'); for (const yaw of [38, 128, 218, 308]) { S.cam.yaw = yaw * Math.PI / 180; const [n, c] = shares(S); if (n < 0.03) note('3-D draws nothing at ' + yaw + ' degrees'); else if (c < 0.3) note('3-D shows the field on ' + Math.round(c * 100) + ' % of the body at ' + yaw + ' degrees'); } };
    await CAE.openDesign('preset', 'demo_3kN_40bar'); round(await open_('Mach', 'combustion'));
    engine.edit({ 'chamber.divergent': 'tic', 'chamber.l_frac': 0.8, 'chamber.r2_over_rt': 0.45 }); round(await open_('tic contour', 'nozzle')); engine.undo();
    const S = await open_('coolant pressure', 'feed'), P = S.F && S.F.P[2] && S.F.P[2][0], L = CAE.model.L; if (!P || !(P[P.length - 1] - P[0] > 5)) note('3-D coolant pressure does not fall along the jacket'); else if (Math.abs(P[0] - Math.min(...L.p_bar)) > 0.1 || S.F.hi - S.F.lo > 2 * (Math.max(...L.p_bar) - Math.min(...L.p_bar))) note('3-D coolant pressure scale ' + S.F.lo + ' to ' + S.F.hi);
    CAE.A.view = '2d'; CAE.renderToolbar(); CAE.drawView(); return seen;
  };

  /* the 3-D sector: solved, drawn in every colour, judged, and gone with the design it was solved for. The wall cell takes the same stress fields */
  window.__sector = async () => {
    step = '3-D sector'; const wait = async f => { for (let i = 0; i < 900 && !f(); i++) await sleep(100); return f(); }, st = () => CAE.branchState('5.3/sector')[0], done = id => () => { const t = CAE.A.tk[id]; return t && !t.busy; }, pic = () => document.querySelector('#s3pic');
    await CAE.openDesign('preset', 'demo_3kN_40bar'); await wait(() => engine.ready2()); CAE.openNode('5.3/sector'); await settle(); if (st() === 'pass') note('SECTOR has a verdict before it is solved');
    document.querySelector('#s3run').click(); if (!await wait(done('st-sec3')) || !CAE.A.tk['st-sec3'].d) { note('SECTOR did not solve'); return [step]; } await settle(); if (st() !== 'pass') note('SECTOR verdict is ' + st());
    const seen = new Set(); for (const k of ['T', 'vm', 'hoop', 'axial', 'use']) {
      document.querySelector('[data-s3k="' + k + '"]').click(); const V = CAE.SEC3.view(), gl = V.gl; if (!gl) { note('SECTOR has no WebGL'); break; } V.draw(); const w = V.cv.width, h = V.cv.height, a = new Uint8Array(w * h * 4); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, a);
      let n = 0, sum = 0; for (let i = 0; i < a.length; i += 4) if (a[i + 3] > 200) { n++; sum += a[i] * 3 + a[i + 1] * 5 + a[i + 2] * 7; } if (n < 0.03 * w * h) note('SECTOR draws nothing for ' + k); seen.add(sum);
    }
    if (seen.size < 5) note('SECTOR looks the same in two colours');
    document.querySelector('#s3x').value = '40'; document.querySelector('#s3run').click(); await sleep(100); await wait(done('st-sec3')); await settle(); if (st() !== 'warn') note('SECTOR at a cold place gives ' + st());
    CAE.openNode('5.3/cell'); await wait(done('st-fe')); await settle(); const cv = () => document.querySelector('#feV canvas').toDataURL(), was = cv(); document.querySelector('[data-fek="use"]').click(); if (cv() === was) note('WALL CELL does not change its stress field');
    CAE.openNode('5.3/sector'); engine.edit('operating.pc', engine.cfg.operating.pc * 0.97); await sleep(300); if (!pic().hidden || st() === 'pass') note('SECTOR of the old design stays on the page'); engine.undo(); await settle(); return [step];
  };

  /* every number field of every page refuses a value far outside its range, says so, and goes back to the value it had */
  window.__ranges = async () => {
    const seen = [],  sel = '#page input[data-core],#page input[data-multi],#page input[data-p],#page input[data-rk],#page input[data-tm],#page input[data-tcf],#page input[data-nz],#page input[data-ex],#page input[data-fe],#page input[data-fo],#page input[data-fl],#page input[data-fc],#page input[data-fp],#page input[data-sz],#page input[data-xh],#page input[data-ori],#page input[data-pfc]';
    const page = async name => {
      step = 'ranges: ' + name; seen.push('Ranges: ' + name); let n = 0;
      for (let i = 0; i < document.querySelectorAll(sel).length; i++) for (const bad of ['1e12', '-1e12']) {
        const el = document.querySelectorAll(sel)[i], id = el && (el.dataset.tm || ''); if (!el || !el.offsetParent || el.disabled || /checkbox|radio/.test(el.type) || ((CAE.TM.specs[id] || {}).text_in && !/^(f\.eta|cf\.d)$/.test(id)) || el.dataset.fc === 'name' || el.dataset.fk === 's' || /(Source|name)$/i.test(el.getAttribute('aria-label') || '')) continue;
        const lab = ((el.closest('tr') && el.closest('tr').querySelector('.sy')) || { textContent: el.getAttribute('aria-label') || Object.values(el.dataset).join(' ') }).textContent.trim(), was = el.value, cfg = JSON.stringify(engine.cfg); n++;
        el.focus(); el.value = bad; ['input', 'change'].forEach(t => el.dispatchEvent(new Event(t, { bubbles: true })));
        if (!el.classList.contains('bad') || !document.querySelector('#page .ferr')) note('RANGE takes ' + bad + ' in ' + lab); if (JSON.stringify(engine.cfg) !== cfg) { note('RANGE changed the design: ' + lab); engine.undo(); }
        el.blur(); await sleep(15); const key = JSON.stringify(el.dataset), now = [...document.querySelectorAll(sel)].find(x => x === el || !el.isConnected && JSON.stringify(x.dataset) === key);      /* a card that arrives late moves the places */ if (now && now.value !== was) note('RANGE ' + lab + ' reads ' + now.value + ' after ' + bad + ' was refused, it was ' + was);
      }
      seen[seen.length - 1] += ', ' + n / 2 + ' fields'; if (!n && !/CAD|Vehicle|Igniter|sheet|Calibration|Test data/.test(name)) note('RANGE found no field');
    };
    CAE.setTab('model'); for (const st of CAE.STATE.STAGES.filter(x => !x.coming)) { CAE.gotoStage(st.id); await settle(); await sleep(400);
      /* the optional parts, so that their fields are there too */
      for (const b of ['#exOn', '#vehOn', '#fsAdd', '[data-fsadd]', '#igAdd']) { const e = document.querySelector('#page ' + b); if (e && e.offsetParent && !e.disabled) { e.click(); await settle(); await sleep(700); } }
      await page(st.name); }
    await CAE.freeze(); CAE.setMode('test'); for (let i = 0; i < 100 && CAE.A.mode !== 'test'; i++) await sleep(100);
    for (const n of CAE.STATE.TEST) { CAE.selectNode(n.id); await sleep(900); await page(n.label); }
    return seen;
  };

  /* every row of every table has a way into the wiki: on the row, on its table or on its card (issue #47) */
  window.__links = async () => {
    const seen = [], shown = e => e.offsetParent !== null;
    const page = async name => {
      step = 'links: ' + name; await settle(); await sleep(900); let n = 0; const none = new Set();
      document.querySelectorAll('#content tr').forEach(t => {
        const f = t.cells[0]; if (!shown(t) || t.querySelector('th') || !f || !f.textContent.trim() || t.cells.length === 1 && f.classList.contains('hint')) return; n++;      /* a note belongs to the row above it */
        const card = t.closest('.xyt'); if (!t.querySelector('[data-wkgo]') && !(card && card.querySelector('.cap [data-wkgo]')) && !t.closest('table').querySelector('tr.gh [data-wkgo],th [data-wkgo]')) none.add(f.textContent.trim().slice(0, 60));
      });
      seen.push('Links: ' + name + ', ' + n + ' rows'); none.forEach(x => note('LINK none in row ' + x));
    };
    CAE.setTab('model'); for (const st of CAE.STATE.STAGES.filter(x => !x.coming)) { CAE.gotoStage(st.id); await settle(); await sleep(400);
      for (const b of ['#exOn', '#vehOn', '#fsAdd', '[data-fsadd]', '#igAdd']) { const e = document.querySelector('#page ' + b); if (e && e.offsetParent && !e.disabled) { e.click(); await settle(); await sleep(700); } }
      await page(st.name); }
    for (const r of CAE.STATE.RESULTS) { CAE.openEmbed(r.emb, r); await page(r.label); }
    CAE.setTab('model'); await CAE.freeze(); CAE.setMode('test'); for (let i = 0; i < 100 && CAE.A.mode !== 'test'; i++) await sleep(100);
    for (const n of CAE.STATE.TEST) { CAE.selectNode(n.id); await page(n.label); }
    return seen;
  };

  /* accessibility of every page (issue #91): a name on every control, contrast of the text, text size, and every control that takes a click within reach of the keyboard */
  window.__access = async () => {
    const seen = [], lum = c => { const f = c.map(v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; }, rgba = s => { const m = /rgba?\(([^)]+)\)/.exec(s); if (!m) return null; const a = m[1].split(/[ ,/]+/).map(Number); return [a[0], a[1], a[2], a[3] == null ? 1 : a[3]]; };
    const ground = e => { const st = []; for (let n = e; n; n = n.parentElement) { const s = getComputedStyle(n); if (s.backgroundImage !== 'none') return null; const c = rgba(s.backgroundColor); if (c && c[3] > 0) { st.push(c); if (c[3] === 1) break; } } let b = [255, 255, 255]; st.reverse().forEach(c => { b = b.map((v, i) => v * (1 - c[3]) + c[i] * c[3]); }); return b; };
    const shown = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > .05; };
    const what = e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (e.className && e.className.baseVal === undefined ? '.' + String(e.className).trim().split(/\s+/)[0] : ''), said = new Set(), once = (k, m) => { if (!said.has(k)) { said.add(k); note(m); } };
    const page = async name => {
      step = 'access: ' + name; await settle(); await sleep(700); let n = 0;
      document.querySelectorAll('body input,body select,body textarea,body button,body a[href],body [role=button]').forEach(e => {
        if (!shown(e) || e.type === 'hidden') return; n++; const row = e.closest('tr'), by = e.getAttribute('aria-labelledby');
        const t = (e.getAttribute('aria-label') || (by && document.getElementById(by.split(' ')[0]) || {}).textContent || (e.labels && [...e.labels].map(l => l.textContent).join(' ')) || e.title || (/^(BUTTON|A)$/.test(e.tagName) || e.getAttribute('role') === 'button' ? e.textContent : '') || '').trim();
        if (!t) once('name ' + what(e) + Object.keys(e.dataset).join(), 'ACCESS no name on ' + what(e) + ' ' + JSON.stringify(e.dataset) + (row ? ' in row ' + row.textContent.trim().slice(0, 30) : ''));
        if (e.tabIndex < 0 && !e.disabled) once('tab ' + what(e), 'ACCESS out of reach of the keyboard: ' + what(e));
      });
      document.querySelectorAll('[data-wkgo],[data-act],[data-node],[data-chip],[data-v],[onclick]').forEach(e => { if (shown(e) && !/^(BUTTON|A|INPUT|SELECT|OPTION)$/.test(e.tagName) && e.tabIndex < 0 && !(e.dataset.chip && !e.getAttribute('role')) && !e.closest('button,a,[tabindex="0"],[aria-hidden=true]') && !e.querySelector('button,a,[tabindex="0"]')) once('click ' + what(e) + Object.keys(e.dataset)[0], 'ACCESS takes a click and not a key: ' + what(e) + ' ' + e.textContent.trim().slice(0, 30)); });
      const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); for (let x; (x = w.nextNode());) {
        const e = x.parentElement; if (!x.textContent.trim() || !e || /^(SCRIPT|STYLE|OPTION|NOSCRIPT)$/.test(e.tagName) || !shown(e) || e.closest('[disabled],[aria-hidden=true],.dis,svg,canvas,#viewport')) continue;
        const s = getComputedStyle(e), c = rgba(s.color), b = ground(e); if (!c || !b) continue; const f = b.map((v, i) => v * (1 - c[3]) + c[i] * c[3]), a = lum(f), g = lum(b), k = (Math.max(a, g) + .05) / (Math.min(a, g) + .05), px = parseFloat(s.fontSize), big = px >= 24 || (px >= 18.66 && +s.fontWeight >= 700);
        if (k < (big ? 3 : 4.5) - .05) once('con ' + s.color + b.map(Math.round), 'ACCESS contrast ' + k.toFixed(2) + ' of ' + what(e) + ' "' + x.textContent.trim().slice(0, 30) + '", ' + s.color + ' on ' + b.map(Math.round)); if (px < 11 && !e.closest('sub,sup')) once('px ' + px + what(e), 'ACCESS text of ' + px + ' px: ' + what(e) + ' "' + x.textContent.trim().slice(0, 30) + '"');
      }
      seen.push('Access: ' + name + ', ' + n + ' controls');
    };
    CAE.setTab('model'); for (const st of CAE.STATE.STAGES.filter(x => !x.coming)) { CAE.gotoStage(st.id); await page(st.name); }
    for (const r of CAE.STATE.STUDIES) { CAE.openEmbed(r.emb, r); await page(r.label); } for (const r of CAE.STATE.RESULTS) { CAE.openEmbed(r.emb, r); await page(r.label); }
    CAE.setTab('model'); await CAE.freeze(); CAE.setMode('test'); for (let i = 0; i < 100 && CAE.A.mode !== 'test'; i++) await sleep(100); for (const n of CAE.STATE.TEST) { CAE.selectNode(n.id); await page(n.label); }
    return seen;
  };

  /* a design that is refused while a result page is open: the page says so, and Undo takes the note away */
  window.__refused = async () => {
    const pages = CAE.STATE.RESULTS.filter(r => /^r:/.test(r.emb)), seen = [], text = () => (document.querySelector('#natnote') || { innerText: '' }).innerText;
    for (let i = 0; i < 300 && !engine.ready2(); i++) await sleep(100);
    for (const p of pages) for (const [path, bad] of [['operating.fuel_T', 900], ['chamber.contraction', 0.5]]) {
      step = 'Refused design on ' + p.label + ', ' + path; CAE.openEmbed(p.emb); await sleep(300); if (text()) note('NOTE before the design was refused');
      engine.edit(path, bad); for (let i = 0; i < 60 && !text(); i++) await sleep(100); if (!/last good design/.test(text())) note('NOTE missing');
      engine.undo(); for (let i = 0; i < 100 && text(); i++) await sleep(100); if (text()) note('NOTE stays after Undo: ' + text());
      seen.push('Refused: ' + p.label + ', ' + path);
    }
    return seen;
  };

  /* while the march or a job is on its way, no card of a branch page is a title over nothing */
  window.__waiting = async () => {
    const seen = [], held = [], run = engine.run, look_ = async what => { CAE.setTab('model'); for (const id of Object.keys(CAE.BRANCH_VIEW)) { step = 'waiting: ' + what + ', ' + id; CAE.selectNode(id); await sleep(450); const b = blankCards(); if (b.length) note('WAITING card with only its title: ' + b); } seen.push('Waiting: ' + what); };
    engine.run = (...a) => new Promise((yes, no) => held.push([a, yes, no])); CAE.A.tk = {}; await look_('for a job');
    const t2 = engine.s.t2; Object.defineProperty(engine.s, 't2', { get: () => null, set: () => { }, configurable: true }); CAE.pageRefresh(true); await look_('for the march');
    Object.defineProperty(engine.s, 't2', { value: t2, writable: true, configurable: true, enumerable: true }); engine.run = run; held.forEach(([a, yes, no]) => run.apply(engine, a).then(yes, no)); CAE.pageRefresh(true); await settle();
    for (let i = 0; i < 600 && Object.values(CAE.A.tk).some(t => t.busy); i++) await sleep(100); await sleep(400); step = 'waiting: after'; if (document.querySelector(':is(#body,.topl>.lcol,#inpcol>.side) .cardwait .skelw')) note('WAITING stays after the result'); return seen;
  };

  /* Limit and Range chips on designs other than the demo engine: no value while the march runs or after it refused an edit, the reason when the wall
     screen cannot run, the mark on a wall over its limit, and the chips after Save */
  window.__limits = async () => {
    const seen = [], wait = async f => { for (let i = 0; i < 1200 && !f(); i++) await sleep(100); return f(); }, step_ = t => { step = 'limits: ' + t; seen.push('Limits: ' + t); };
    const card = () => (document.querySelector('#rgBody') || { innerText: '' }).innerText.replace(/\s+/g, ' '), answered = () => wait(() => engine.s.serverError || engine.ready2()), fails = () => CAE.state.stages.cooling.reasons.filter(r => /outside your limit/.test(r.text)).length;
    const row = (st, k) => CAE.ROWS[st].find(r => r.k === k), set = (st, k, v) => { const r = row(st, k); CAE.A.vars[CAE.rowKeyOf(r)] = Object.assign({ stage: st, k, core: r.core || null }, v); CAE.pageRefresh(true); };
    const open_ = async (name, st) => { await CAE.openDesign('preset', name); await answered(); CAE.gotoStage(st); await settle(); };
    for (const name of ['demo_3kN_40bar', 'example_2kN_30bar_lox_methane']) {
      step_(name + ', limit'); await open_(name, 'cooling'); const T = engine.s.t2.summary.T_wg_max, n = engine.cfg.cooling[0].n_channels;
      for (const [d, word] of [[40, 'Within'], [-40, 'Outside']]) {
        set('cooling', 'lim', { state: 'limit', min: null, max: T + d }); await sleep(400); if (!card().includes(word) || fails() !== (d < 0 ? 1 : 0)) note('LIMIT reads ' + card()); look();
        engine.edit('cooling.0.n_channels', 2000); for (let i = 0; i < 20 && !engine.s.serverError && !card().includes('no value yet'); i++) await sleep(50);      /* one second to redraw */
        if (!engine.s.serverError && !card().includes('no value yet')) note('LIMIT while the march runs: ' + card());
        await answered(); await sleep(500); if (!engine.s.serverError) note('LIMIT the march took the edit'); if (!card().includes('no value yet') || fails()) note('LIMIT after a refused march: ' + card()); look();
        engine.edit('cooling.0.n_channels', n); await answered(); await sleep(400);
      }
      step_(name + ', save'); const was = card(); await engine.save('click_through_save'); await answered(); await sleep(600); if (card() !== was || !fails()) note('LIMIT after Save: ' + card()); await api('DELETE', '/api/designs/click_through_save');
    }
    for (const [name, also, says] of [['example_2kN_30bar_lox_methane', {}, 'outside the tabulated range'], ['example_2kN_30bar_lox_rp1', { structures: null }, 'no structures block']]) {
      step_(name + ', range on Structure'); await open_(name, 'structure'); if (Object.keys(also).length) { engine.edit(also); await answered(); }
      set('combustion', 'pc', { state: 'range', min: 2.8e6, max: 3.2e6, n: 3 }); const r = row('combustion', 'pc'), v = CAE.A.vars[CAE.rowKeyOf(r)]; v.stage = 'structure'; CAE.ROWS.structure.push(r); CAE.pageRefresh(true);
      if (!await wait(() => card().includes(says))) note('RANGE gives no reason: ' + card()); if (/No listed result/.test(card())) note('RANGE says that nothing depends on it'); look(); CAE.ROWS.structure.pop(); CAE.A.vars = {};
    }
    step_('range over the limit'); await open_('demo_3kN_40bar', 'cooling'); set('cooling', 'sc', { state: 'range', min: 0.5, max: 3, n: 3 }); if (!await wait(() => /over the limit of 1,255/.test(card()))) note('RANGE does not mark a wall over its limit: ' + card()); look();
    CAE.A.vars = {}; await CAE.openDesign('preset', 'demo_3kN_40bar'); await settle(); return seen;
  };

  /* results that outlive their design: an old study is not offered, a refused design shows no numbers, Undo brings the results back, a jacket for the old throat is dropped */
  window.__old = async () => {
    const wait = async (f, s) => { for (let i = 0; i < s * 10 && !f(); i++) await sleep(100); return !!f(); }, q = x => document.querySelector(x), text = x => (q(x) || { innerText: '' }).innerText;
    const quiet = async () => { await settle(); await sleep(500); await wait(() => !Object.values(CAE.A.tk).some(t => t.busy) && !CAE.study.runs.some(r => r.status === 'Running') && (engine.ready2() || engine.s.serverError || CAE.coolNone()), 200); await sleep(500); };
    const open_ = async id => { await CAE.openNode(id); await quiet(); }, fresh = async () => { await CAE.openDesign('preset', 'demo_3kN_40bar'); await quiet(); }, change = async (p, v) => { engine.edit(p, v); CAE.noteChange(); await quiet(); }, undo = async () => { engine.undo(); CAE.noteChange(); await quiet(); };
    const dry = async () => { const c = JSON.parse(JSON.stringify(engine.cfg)); ['cooling', 'liner', 'structures', 'transient'].forEach(k => delete c[k]); engine.load(c, engine.s.src); await quiet(); };
    step = 'old optimiser result'; await fresh(); await open_('4.3'); CAE.study.size = 'quick'; q('[data-chrun=go]').click(); await quiet(); await wait(() => !CAE.study.runs.some(r => r.status === 'Running'), 900);       /* the search takes minutes */ await wait(() => q('[data-chuse]') && !q('[data-chuse]').disabled, 200); const use = () => q('[data-chuse]');
    if (!use() || use().disabled) note('OLD a fresh result cannot be used');
    await change('operating.pc', 55e5); if (!use() || !use().disabled) note('OLD a result of 40 bar is offered at 55 bar');
    await undo(); if (use().disabled) note('OLD the result is not back after Undo');
    step = 'typed on over the range'; await open_('1.2'); const box = q('#inpcol input[data-core="pc"]'); if (box) { const pc = engine.cfg.operating.pc; box.focus(); ['90', '900', '9000', '90000'].forEach(v => { box.value = v; box.dispatchEvent(new Event('input', { bubbles: true })); }); await sleep(900); if (engine.cfg.operating.pc !== pc) note('OLD a refused value was taken: ' + engine.cfg.operating.pc); if (!q('#page .ferr')) note('OLD no reason under the field'); box.blur(); await quiet(); if (!q('#page .ferr')) note('OLD the reason goes when the field is left'); } else note('OLD no field for the pressure');
    step = 'refused design'; await open_('4.6'); CAE.brOf('4.6').act.run(); await quiet(); const had = !!(CAE.A.tk['cs-tr'] && CAE.A.tk['cs-tr'].d); if (!had) note('OLD no start-up result to begin with');
    await change('cooling.0.width.throat', 0.0036); for (const id of ['4.4', '4.5', '4.6', '4.3', '4.5/wall']) { await open_(id); const t = text('#page'); if (/on its way|\brunning\b/i.test(t)) note('OLD ' + id + ' waits for a run that does not come'); if (/\d under [\d,]+ (K|°C)/.test(t)) note('OLD ' + id + ' judges a wall that has no result'); const long = /.{0,40}\d{7,}.{0,20}/.exec(t + text('.msg')); if (long) note('OLD ' + id + ' prints long digits in ' + [...document.querySelectorAll('#page *, .msg *')].filter(e => !e.children.length && /\d{7,}/.test(e.textContent)).map(e => '#' + (e.closest('[id]') || {}).id + ' .' + e.className).slice(0, 2) + ': ' + long[0]); }
    if (/All stages current/.test(text('#ctx'))) note('OLD the header says that all stages are current'); if (CAE.model && CAE.model.L) note('OLD the picture keeps the wall temperatures'); if (CAE.branchState('4.3')[0] !== 'fail') note('OLD Channels has no mark'); if (CAE.state.stages.combustion.status === 'fail') note('OLD Combustion fails for a channel width');
    const cards = () => [...document.querySelectorAll(':is(#body,.topl>.lcol,#inpcol>.side) .xyt, :is(#body,.topl>.lcol,#inpcol>.side) .panelbox')].filter(e => e.offsetParent).map(e => e.id);
    for (const id of ['7.1', '7.1/fuel', '7.2', '5.2/hot', '5.5', '6.9', '9.4', '9.5', 'r:4.5', 'r:7.1', 'cooling', 'feed']) { await open_(id); if (cards().length) note('OLD ' + id + ' shows results of a refused design: ' + cards()); if (!/No cooling result/.test(text('#banner'))) note('OLD ' + id + ' gives no reason'); if (/[+-]?\d+\.\d bar/.test([...document.querySelectorAll('#tree .n')].map(n => n.innerText).join(' '))) note('OLD the tree shows a spare pressure on ' + id); }
    await open_('9.5'); if (!q('#bract').disabled) note('OLD a refused design can be frozen'); const fz = CAE.A.frozen; await CAE.freeze(); if (CAE.A.frozen !== fz) note('OLD a refused design was frozen');
    const r = await fetch('/api/cae/frozen', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ config: engine.cfg, name: 'refused' }) }); if (r.ok) note('OLD the server froze a refused design');
    await undo(); await open_('4.6'); if (!(CAE.A.tk['cs-tr'] && CAE.A.tk['cs-tr'].d)) note('OLD start-up is not back after Undo'); if (CAE.state.count) note('OLD stale after Undo: ' + CAE.state.stale);
    step = 'added jacket and Undo'; await dry(); await open_('4.5'); q('#bract').click(); await quiet(); await quiet(); if (CAE.coolNone()) note('OLD no jacket was added'); await undo(); if (!CAE.coolNone()) note('OLD Undo left the jacket'); if (CAE.state.stages.feed.status === 'stale' || CAE.state.count) note('OLD Undo leaves a stale stage'); await open_('material'); CAE.A.field.material = 'wall_t'; CAE.drawView(); if (/\d{3}/.test(text('.legend'))) note('OLD a wall temperature scale without a jacket');
    step = 'jacket for the throat before'; await open_('4.5'); q('#bract').click(); await sleep(300); await change('chamber.thrust', 4500); await quiet(); if (!CAE.coolNone()) note('OLD the jacket of the old throat went in'); else if (!q('#cstLate')) note('OLD the dropped jacket is not said');
    await fresh(); return window.__errs;
  };

  /* every item of every menu, on each stage. Printing and opening another window are left out. */
  /* every branch and part of the model tree: it opens with its own content and address, an input of it moves a result, its main action does something, and no two pages are the same */
  window.__branches = async (stages, engine_) => {
    /* other engines than the demo: what a page takes for granted shows on them */
    if (engine_) { const [preset, change] = { n2o: ['example_2kN_30bar_n2o_ipa'], methane: ['example_2kN_30bar_lox_methane'], lox_cooled: ['demo_3kN_40bar', { 'cooling.0.coolant': 'LOX', 'cooling.0.T_in': 90.17 }], uncooled: ['demo_3kN_40bar', 'uncooled'], gas_side: ['demo_3kN_40bar', 'uncooled'] }[engine_]; await CAE.openDesign('preset', preset); if (change === 'uncooled') { const c = JSON.parse(JSON.stringify(engine.cfg)); ['cooling', 'liner', 'structures', 'transient'].concat(engine_ === 'gas_side' ? ['injector', 'feed'] : []).forEach(k => delete c[k]); engine.load(c, engine.src); } else if (change) engine.edit(change); if (change !== 'uncooled') engine.edit('structures', Object.assign(CAE.structStart(), engine.cfg.structures, { skip_life_without_ra: true })); await settle(); for (let i = 0; i < 200 && !(engine.ready2() || engine.s.serverError || change === 'uncooled'); i++) await sleep(100); }
    const ST = CAE.STATE, el = s => document.querySelector(s), seen = [], pages = {}, base = JSON.stringify(engine.cfg), src = engine.src, busy = () => Object.values(CAE.A.tk).some(t => t && t.busy) || CAE.study.runs.some(r => r.status === 'Running') || !!(CAE.A.win && CAE.A.win.busy);
    const wait = async (f, s) => { for (let i = 0; i < s * 10 && !f(); i++) await sleep(100); return f(); }, quiet = async s => { await settle(); await sleep(250); let ok = true; for (let i = 0, calm = 0; i < 12 && calm < 2; i++) { ok = await wait(() => !busy(), s || 150); await sleep(450); calm = busy() || [...document.querySelectorAll(':is(#body,.topl>.lcol,#inpcol>.side) .skelw')].some(e => e.offsetParent) && i < 8 ? 0 : calm + 1; } return ok; };      /* one result can start the next */
    const body = () => { const one = root => { const c = root.cloneNode(true), vis = [...root.querySelectorAll('*')], cp = [...c.querySelectorAll('*')]; vis.forEach((v, i) => { if (v.matches('.xyt,.panelbox') && !v.offsetParent) cp[i].dataset.gone = '1'; }); c.querySelectorAll('[data-gone]').forEach(x => x.remove()); return c.innerHTML; }, p = el('#brparts'); return ([...document.querySelectorAll('#body,.topl>.lcol,#inpcol>.side')].map(one).join('') + (p ? p.innerHTML : '') + [...document.querySelectorAll('.vx svg text')].map(e => e.textContent).join(' ')).replace(/\s+/g, ' '); };
    const text = () => [...document.querySelectorAll(':is(#body,.topl>.lcol,#inpcol>.side) .xyt,:is(#body,.topl>.lcol,#inpcol>.side) .panelbox')].filter(e => e.offsetParent).map(e => e.innerText).join(' ').replace(/\s+/g, ' ').trim(), back = async id => { if (JSON.stringify(engine.cfg) !== base || Object.keys(CAE.A.vars).length) { CAE.A.vars = {}; engine.load(JSON.parse(base), src); await settle(); } if (CAE.A.node !== id || CAE.A.emb) { CAE.setTab('model'); CAE.selectNode(id); } await quiet(); };
    let files = 0; ['saveText', 'saveBlob', 'download'].forEach(f => { window[f] = () => { files++; return Promise.resolve(); }; }); window.prompt = () => null; window.confirm = () => true;
    for (const g of ST.TREE.filter(x => stages.includes(x.stage))) for (const k of g.kids) for (const [x, nth] of [[k, 0]].concat(ST.partsOf(k).map((p, i) => [p, i]))) {
      const id = x.id, off = () => (CAE.branchState(id) || [])[0] === 'idle'; step = 'branch ' + ST.num(id) + ' ' + x.label; seen.push(step); await back(id);
      if (CAE.A.emb) { look(); continue; }      /* a page of its own */
      const bar = el('#brbar'); if (!bar || !bar.innerText.includes(ST.num(id))) { note('BRANCH has no bar with its number'); continue; } if (!el('#brfoot button')) note('BRANCH has no way on');
      if (ST.bySlug(decodeURIComponent((location.hash.match(/node=([^&]*)/) || [])[1] || '')) !== id) note('BRANCH address is ' + location.hash);
      await wait(() => !/Waiting for the/.test(text()) && ![...document.querySelectorAll(':is(#body,.topl>.lcol,#inpcol>.side) .skelw')].some(e => e.offsetParent), 90);      /* the cooling march is no job of the list */
      const t = text(), parts = el('#brparts'); if (!parts && t.length < 60) note('BRANCH is empty: ' + t); if (/No result yet/.test(t)) note('BRANCH waits for a result and offers none'); { const w = [...document.querySelectorAll(':is(#body,.topl>.lcol,#inpcol>.side) .skelw')].find(e => e.offsetParent); if (w) note('BRANCH still waits after its runs have ended: ' + ((w.closest('[id^="sec-"]') || {}).id || '') + ' ' + w.innerText.trim()); }
      const shut = (() => { const a = CAE.brOf(id).act; const w = /^5/.test(id) && CAE.stress_ && CAE.stress_(); return /NOT CHECKED|No joint in this design/.test(t) && !!(a && a.off && a.off()) || !!(w && w.summary && !w.summary.structures_ok && /NOT CHECKED|No result/i.test(t)); })();      /* a page that says why this engine has no result here */
      if (!shut && (t.length > 60 || !parts)) { if (pages[t] && !off()) note('BRANCH is the same page as ' + pages[t]); pages[t] = step; }
      look(); if (shut || nth > 1 && ST.DYN[k.id]) continue;      /* lines that come and go share one page: two of them are worked through */
      /* one input of the page moves a result */
      let worked = false;
      const n0 = [...document.querySelectorAll('#inpcol table.q[data-inp] input,:is(#body,.topl>.lcol,#inpcol>.side) input.chv')].filter(e => e.offsetParent && !e.disabled && !/checkbox|radio/.test(e.type) && Number.isFinite(parseFloat(e.value.replace(/,/g, ''))) && parseFloat(e.value) !== 0).length; let moved = !n0;
      for (let i = 0, ran = false; i < n0 && !moved; i++) {
        worked = ran; const f = [...document.querySelectorAll('#inpcol table.q[data-inp] input,:is(#body,.topl>.lcol,#inpcol>.side) input.chv')].filter(e => e.offsetParent && !e.disabled && !/checkbox|radio/.test(e.type) && Number.isFinite(parseFloat(e.value.replace(/,/g, ''))) && parseFloat(e.value) !== 0)[i]; if (!f) break;
        const was = body(), v = parseFloat(f.value.replace(/,/g, '')), whole = Number.isInteger(v) && v > 1 && v < 500 && f.closest('tr[data-r="n"]'); f.focus(); f.value = String(whole ? v + 2 : +(v * 0.9).toPrecision(5)); ['input', 'change'].forEach(e => f.dispatchEvent(new Event(e, { bubbles: true }))); f.blur(); await quiet(); moved = (JSON.stringify(engine.cfg) !== base || !!f.closest('#body') || !document.contains(f)) && body() !== was; look(); await back(id);
        const a = CAE.brOf(id).act; if (!moved && !ran && i === n0 - 1 && a && a.busy && !(a.off && a.off()) && (!a.cancel || id === '4.11')) { ran = true; i = -1; a.run(); await quiet(); }      /* a result that is worked out on request */
      }
      if (!moved) note('BRANCH none of its ' + n0 + ' inputs moves its results');
      /* the main action */
      if (worked) continue; { const a = CAE.brOf(id).act; if (a && a.busy) await wait(() => !a.busy(), 90); CAE.branchBar(); } const b = el('#bract'); if (!b) { if (!off()) note('BRANCH has no main action'); continue; } if (b.disabled) { if (!b.title && !(b.nextElementSibling || {}).innerText) note('BRANCH main action is off without a reason'); continue; }
      if (CAE.A.view === '3d' && /3-D/.test(b.innerText)) { CAE.setView('section'); await sleep(300); }      /* an earlier page can have left the picture in 3-D already */
      const was = body(), wn = CAE.A.node, wt = CAE.A.tab, wc = JSON.stringify(engine.cfg), wj = CAE.A.jobSeq, wf = files, wm = CAE.A.mode, wv = CAE.A.view, wl = (el('.log,#msgs,#msg') || {}).innerText; b.click(); await sleep(400); if (busy() && !(await wait(() => !busy(), 90))) { const c = el('#brcancel'); if (c) { c.click(); if (!(await wait(() => !busy(), 60))) note('BRANCH main action does not stop when it is cancelled'); } else note('BRANCH main action runs longer than 90 s and cannot be cancelled: ' + Object.keys(CAE.A.tk).filter(i => CAE.A.tk[i] && CAE.A.tk[i].busy).join(', ')); }
      const same = () => body() === was && CAE.A.view === wv && CAE.A.node === wn && CAE.A.tab === wt && JSON.stringify(engine.cfg) === wc && CAE.A.jobSeq === wj && files === wf && CAE.A.mode === wm && !el('.dlg') && !el('dialog[open]') && !el('.v3exp:not([hidden])'); await wait(() => !same(), 30); await settle(); await sleep(300); if (same()) note('BRANCH main action "' + b.innerText + '" does nothing');
      look(); document.querySelectorAll('.dlg,.modal').forEach(d => { const c = [...d.querySelectorAll('button')].find(z => /Cancel|Close/.test(z.innerText)); if (c) c.click(); }); if (CAE.A.mode !== wm) CAE.setMode(wm); await back(id);
    }
    /* the keys of the tree, and Back */
    step = 'branches: tree keys'; const row = () => el('#tree .n[tabindex="0"],.tree .n[tabindex="0"]'); CAE.setTab('model'); CAE.selectNode('1.1'); await settle(); const h0 = location.hash; CAE.selectNode('1.1/fuel'); await settle(); if (location.hash === h0) note('TREE a part has no address of its own'); history.back(); await sleep(900); if (CAE.A.node !== '1.1') note('TREE Back leads to ' + CAE.A.node); if (!row()) note('TREE no row takes the keyboard');
    return seen;
  };

  /* the vehicle and the extension worked through on one engine: the example flies, an extension of a material with a held emissivity is evaluated, and every branch
     shows a result or the reason why there is none. The picture of the Vehicle stage is the vehicle, and the flight path on 10.2 */
  window.__vehicle = async engine_ => {
    if (engine_) await window.__branches([], engine_); const el = s => document.querySelector(s), seen = [], idle = async s => { await sleep(400); for (let i = 0; i < s * 10 && Object.values(CAE.A.tk).some(t => t && t.busy); i++) await sleep(100); await settle(); await sleep(300); };
    const open = async id => { step = (engine_ || 'demo') + ': branch ' + id; seen.push('Vehicle: ' + step); CAE.setTab('model'); CAE.selectNode(id); await sleep(700); }, shown = () => [...document.querySelectorAll('#body .xyt')].filter(e => e.offsetParent).map(e => e.innerText).join(' ').replace(/\s+/g, ' ');
    const press = async s => { const b = el('#bract'); if (!b) { note('VEHICLE has no main action'); return; } if (b.disabled) { if (!/NOT CHECKED/.test(shown() + el('#banner').innerText)) note('VEHICLE main action is off without a reason on the page'); return; } b.click(); await idle(s); look(); };
    const answers = () => { const t = shown() + ' ' + el('#banner').innerText; if (!/NOT CHECKED: an extension/.test(t) && (/No result yet|No flight yet|Not run/.test(t) || !/\d/.test(shown() + [...document.querySelectorAll('.vx svg text')].map(e => e.textContent).join(' ')))) note('VEHICLE no result and no reason: ' + t.slice(0, 120)); };
    CAE.A.vehicleOn = false; await open('10.1'); for (let i = 0; i < 100 && !el('#vehCg'); i++) await sleep(100); if (!el('#vehCg') || !/switched off/.test(el('#vp').innerText)) note('VEHICLE picture is not the vehicle while the stage is off');
    el('#vehOn').click(); await idle(5); if (!el('#vehCg') || !/after a flight/.test(el('#vp').innerText)) note('VEHICLE picture has no centre of gravity, or does not say when the centre of pressure comes');
    await open('10.2'); await press(120); if (!el('#vehPath') || !el('#vehDown') || !/apogee/.test(el('#vp').innerText)) note('VEHICLE no flight path on 10.2'); answers();
    for (const id of ['10.1', '10.3', '10.4', '10.5']) { await open(id); if (!el('#vehCg') || !el('#vehCp')) note('VEHICLE picture lacks the centre of gravity or of pressure'); if (id === '10.5') await press(240); answers(); }
    await open('10.6'); if (!el('#bract').disabled) note('VEHICLE spread can be flown without an uncertain input'); const type = (k, v) => { const i = el('[data-fs="' + k + '"]'); i.value = v; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true })); };
    type('wind_east', 2); type('n', 10); await settle(); await press(120); if (!el('#vehLand') || !/10 flights/.test(shown())) note('VEHICLE no landing map or table on 10.6'); answers();
    type('wind_east', 3); await settle(); el('#bract').click(); await sleep(1500); if (!el('#brcancel')) note('VEHICLE spread cannot be cancelled'); else { el('#brcancel').click(); await idle(20); CAE.renderTree(); if (!/Not run/.test(el('#sprOut').innerText)) note('VEHICLE a cancelled spread still shows as flying'); }
    await open('11.1'); if (el('#exOn')) el('#exOn').click(); await idle(5); const dry = !(engine.cfg.cooling || []).length;
    if (!dry) { if (!/Held with a source: .*C103/.test(el('#exForm').innerText)) note('EXTENSION does not say which materials hold an emissivity'); await open('11.3'); const go = el('#banner [data-brgo]'); if (!go || go.dataset.brgo !== '11.1') note('EXTENSION 11.3 has no link to the input on 11.1'); await open('11.1'); }
    const m = el('[data-ex="material"]'); m.value = 'C103'; m.dispatchEvent(new Event('change', { bubbles: true })); await idle(5); if (!/Held for C103: .*Materion/.test(el('#exForm').innerText)) note('EXTENSION held emissivity without its source');
    await press(120); for (const id of ['11.1', '11.2', '11.3', '11.4']) { await open(id); look(); answers(); } return seen;
  };

  window.__menus = async stages => {
    const items = [], base = JSON.stringify(engine.cfg), src = engine.s.src, skip = /^(Print|Open the (existing|earlier) app)/;
    const dialogs = () => { const m = document.querySelector('#modal'); if (m) CAE.closeDialog(); const h = document.querySelector('#drawer'); if (h && !h.hidden && CAE.helpClose) CAE.helpClose(); };
    for (const stage of stages) {
      const names = () => { CAE.gotoStage(stage); return [...document.querySelectorAll('#menubar .mi')]; };
      const own = names().filter(m => stage === stages[0] || m.classList.contains('modm')).map(m => m.textContent);     // the shared menus once
      const listed = {};
      for (const menu of own) {
        const open = () => { const m = names().find(x => x.textContent === menu); m.dispatchEvent(new MouseEvent('mousedown', { bubbles: true })); return [...document.querySelectorAll('#popmenu > div:not(.hd)')]; };
        const n = open().length; CAE.closeMenus();
        for (let i = 0; i < n; i++) {
          const it = open()[i]; if (!it) continue;
          const text = it.querySelector('span').textContent; step = stage + ' menu ' + menu + ': ' + text;
          if (listed[text] && listed[text] !== menu) note('MENU item is also under ' + listed[text]); listed[text] = menu;
          if (skip.test(text)) { CAE.closeMenus(); continue; }
          it.click(); await sleep(450); look(); dialogs(); items.push(stage + ' ' + menu + ': ' + text);
          if (JSON.stringify(engine.cfg) !== base) { engine.load(JSON.parse(base), src); await settle(); }
        }
      }
    }
    return items;
  };
  /* the cards of the Injector page: every element type with empty and wrong inputs, the count scan, the orifice calculator, the
     high-frequency screen and the cold-flow test */
  window.__injector = async part => {
    const seen = [], base = JSON.stringify(engine.cfg), src = engine.s.src, el = s => document.querySelector(s), step_ = t => { step = 'injector ' + t; seen.push('Injector: ' + t); };
    const fire = (e, v, type) => { e.value = v; e.dispatchEvent(new Event(type, { bubbles: true })); };
    const answered = async (key, card, msg) => {      /* a press of the button ends in a result, an error or a message on the card */
      for (let i = 0; i < 600; i++) { const t = CAE.A.tk[key]; if (t ? !t.busy : el(msg) && el(msg).textContent.trim()) break; await sleep(100); }
      const hidden = () => { const t = CAE.A.tk[key]; return t && t.err && !el(card).innerText.includes(String(t.err).slice(0, 20)); };
      await sleep(60); for (let i = 0; i < 20 && hidden(); i++) await sleep(50);      /* one second for the card to draw it */
      const t = CAE.A.tk[key]; if (!(t && (t.d || t.err)) && !(el(msg) && el(msg).textContent.trim())) note('CARD gives no answer'); if (hidden()) note('CARD hides its error: ' + t.err); look();
    };
    const reset = async () => { engine.load(JSON.parse(base), src); CAE.gotoStage('injector'); await settle(); for (let i = 0; i < 100 && !el('#injType'); i++) await sleep(100); };
    await reset();
    if (part > 0) {      /* parts 1 and 2 share the element types, part 0 is the cards */
      for (const type of [...el('#injType').options].map(o => o.value).filter((v, i) => v && i % 2 === part - 1)) {
        step_('type ' + type); await reset(); fire(el('#injType'), type, 'change'); await settle(); await sleep(300); look();
        const held = JSON.stringify(engine.cfg);
        for (const k of CAE.ROWS.injector.filter(r => type !== 'coax_swirl' && r.type !== 'choice' && !r.html && !(r.hide && r.hide())).map(r => r.k)) for (const v of ['', 'abc', '0', '100000']) {
          const f = el('table.q[data-inp="injector"] tr[data-r="' + k + '"] td.v input'); if (!f) { note('ROW ' + k + ' has no field'); break; }
          step = 'injector type ' + type + ', ' + k + ' = "' + v + '"'; fire(f, v, 'input'); await settle(); look();
          if (v === '100000') { if (document.activeElement) document.activeElement.blur(); engine.load(JSON.parse(held), src); CAE.gotoStage('injector'); await settle(); }
        }
      }
    } else {
      for (const v of ['', 'abc', '0', '1.5', '1 2 3 4 5 6 7 8 9', '2, 4']) { step_('counts "' + v + '"'); delete CAE.A.tk.injscan; el('#injScanMsg').textContent = ''; el('#injCounts').value = v; el('#injScan').click(); await answered('injscan', '#sec-sweeps', '#injScanMsg'); }
      for (const id of ['oriFluid', 'oriSolve', 'oriCdm']) for (const v of [...el('#' + id).options].map(o => o.value)) { step_(id + ' ' + v); fire(el('#' + id), v, 'change'); el('#oriMsg').textContent = ''; el('#oriRun').click(); await answered('orifice', '#sec-orifice', '#oriMsg'); }
      for (const k of [...document.querySelectorAll('[data-ori]')].map(e => e.dataset.ori)) { const f = () => el('[data-ori="' + k + '"]'), was = f().value; for (const v of ['', 'abc', '-1', '0', '1e12']) { step_('orifice ' + k + ' = "' + v + '"'); delete CAE.A.tk.orifice; el('#oriMsg').textContent = ''; f().value = v; el('#oriRun').click(); await answered('orifice', '#sec-orifice', '#oriMsg'); } f().value = was; }
      const head = 'circuit,kind,p_up_bar,mdot_kg_s,T_C\n', cold = async (name, text) => { step_('cold flow: ' + name); delete CAE.A.tk.cfred; if (el('#cfMsg')) el('#cfMsg').textContent = ''; fire(el('#cfText'), text, 'input'); el('#cfRun').click(); await answered('cfred', '#sec-coldred', '#cfMsg'); };
      for (const [n, t] of [['empty', ''], ['spaces', '  \n '], ['words', 'abc'], ['header only', head], ['one point', head + 'fuel,test,4.2,0.5,20'], ['no flow', head + 'fuel,test,4.2,,20'], ['negative flow', head + 'fuel,test,4.2,-0.5,20\nfuel,test,8,-0.7,20'], ['zero flow', head + 'fuel,test,4.2,0,20\nfuel,test,8,0,20'],
        ['words for numbers', head + 'fuel,test,high,much,20'], ['unknown circuit', head + 'water,test,4.2,0.5,20'], ['unknown kind', head + 'fuel,guess,4.2,0.5,20'], ['far from the design', head + 'fuel,zero,0.1,,20\nfuel,test,4.2,50,20\nfuel,test,8,70,20'], ['missing column', 'circuit,kind\nfuel,test']]) await cold(n, t);
      for (const f of ['WATER', 'IPA', 'ETHANOL', 'LOX', 'RP1']) { el('#cfExample').click(); await sleep(100); const text = el('#cfText').value; fire(el('#cfFluid'), f, 'change'); fire(el('#cfSource'), f === 'IPA' ? '' : 'test 1', 'input'); await cold('example with ' + f, text); }
      fire(el('#cfFluid'), 'WATER', 'change'); el('#cfExample').click(); await cold('example', el('#cfText').value);
      if (el('#cfAccept')) { step_('cold flow: no reason'); el('#cfAccept').click(); await sleep(200); if (!el('#cfMsg').textContent.trim()) note('CARD takes an empty reason'); el('#cfWhy').value = 'checked by hand'; el('#cfAccept').click(); await sleep(200); await answered('cfred', '#sec-coldred', '#cfMsg'); }
      if (el('#cfUse')) { step_('cold flow: use the result'); el('#cfUse').click(); await settle(); await sleep(300); look(); if (JSON.stringify(engine.cfg) === base) note('CARD the measured value is not in the design'); }
      for (const b of ['#hfCav', '#hfBaf', '#hfCav', '#hfBaf']) { step_('high-frequency ' + b); for (let i = 0; i < 100 && !(el(b) && el(b).offsetParent); i++) await sleep(100); if (!el(b)) { note('BUTTON is gone'); break; } el(b).click(); await settle(); await sleep(300); look(); }
    }
    engine.load(JSON.parse(base), src); await settle();
    return seen;
  };
  return 'ready';
})()
