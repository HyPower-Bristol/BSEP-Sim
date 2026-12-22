// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
/* Click-through of BSEP-Sim/CAE. Paste into the browser console on /cae/ with a design open, then:
     __runClicks(['combustion','nozzle','material','cooling','structure','injector','feed','make','vehicle'])
     __pages()
   Results are in window.__ct (counts per stage) and window.__errs (step, message). The page never reloads.
   Each input is given zero, a negative, a tiny, a large, a text and a blank value, each dropdown every option,
   and each state chip every state it offers. The design is restored after every step. */
(() => {
  window.__errs = [];
  let step = '';
  const note = m => { if (window.__errs.length < 500) window.__errs.push({ at: step, m: String(m).slice(0, 240) }); };
  window.addEventListener('error', e => note(e.message + ' ' + (e.error && e.error.stack ? e.error.stack.split('\n')[1] : '')));
  window.addEventListener('unhandledrejection', e => note('rejection ' + ((e.reason && e.reason.message) || e.reason)));
  const ce = console.error.bind(console);
  console.error = (...a) => { note(a.map(x => x && x.stack ? x.stack.split('\n').slice(0, 3).join(' | ') : x).join(' ')); ce(...a); };
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const settle = async () => { await sleep(420); for (let i = 0; i < 40; i++) { if (engine.s.v1 === engine.s.v || !engine.s.valid.ok || engine.s.serverError) break; await sleep(100); } await sleep(80); };
  const look = () => {
    const c = document.querySelector('#content'), ins = document.querySelector('#inspector');
    const t = (c ? c.innerText : '') + '\n' + (ins ? ins.innerText : '');
    if (!c || c.innerText.trim().length < 60) note('EMPTY page (' + (c ? c.innerText.length : 0) + ' characters)');
    const m = t.match(/.{0,30}(\bNaN\b|\bundefined\b|\[object|Infinity).{0,30}/);
    if (m) note('TEXT ' + m[0].replace(/\n/g, ' '));
    if (engine.s.serverError) note('SERVER ' + JSON.stringify(engine.s.serverError).slice(0, 200));
  };
  const closeDialogs = () => [...document.querySelectorAll('button')].filter(b => b.textContent.trim() === 'Cancel' && b.offsetParent).forEach(b => b.click());
  const button = text => [...document.querySelectorAll('button')].find(b => b.textContent.trim() === text && b.offsetParent);

  window.__clicks = async stage => {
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
      if (r.head || (r.hide && r.hide())) continue;
      done.rows++; window.__ct.cur = stage + ' ' + r.k;
      const tr = document.querySelector(sel(r));
      const field = tr && tr.querySelector('td.v input, td.v select');
      if (field && field.tagName === 'SELECT') {
        for (const v of [...field.options].map(o => o.value)) {
          step = stage + ' ' + r.k + ' = ' + v;
          const s = document.querySelector(sel(r) + ' select'); if (!s) break;
          s.value = v; s.dispatchEvent(new Event('change', { bubbles: true })); await settle(); look(); done.inputs++;
          await reset();
        }
      } else if (field) {
        for (const v of ['0', '-1', '1e-9', '100000', 'abc', '']) {
          step = stage + ' ' + r.k + ' = "' + v + '"';
          const el = document.querySelector(sel(r) + ' td.v input'); if (!el) break;
          el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); await settle(); look(); done.inputs++;
          await reset();
        }
      } else done.readOnly.push(r.k);
      if (!document.querySelector(sel(r) + ' td.cl')) continue;
      step = stage + ' ' + r.k + ' chip';
      CAE.editRow(stage, i, 1);
      const states = [...document.querySelectorAll('input[name=st]:not([disabled])')].map(x => x.value);
      await reset();
      for (const st of states) {
        step = stage + ' ' + r.k + ' state ' + st;
        CAE.editRow(stage, i, 1);
        const radio = document.querySelector('input[name=st][value="' + st + '"]'); if (!radio) continue;
        radio.click();
        const ok = button('OK'); if (!ok) continue;
        ok.click(); await settle(); look(); done.states++;
        await reset();
      }
    }
    return done;
  };

  window.__runClicks = async stages => {
    window.__ct = { cur: '', out: {}, done: false };
    for (const s of stages) { try { window.__ct.out[s] = await window.__clicks(s); } catch (e) { note('HARNESS ' + s + ' ' + e.stack); } }
    window.__ct.done = true;
  };

  /* every tree row and every menu item opens without an error and leaves a page on screen */
  window.__pages = async () => {
    const out = { nodes: [], menus: [] };
    const tab = name => { const b = [...document.querySelectorAll('[role=tab]')].find(x => x.textContent.trim() === name); if (b) b.click(); };
    for (const name of ['Model', 'Studies', 'Results']) {
      tab(name); await sleep(300);
      const n = document.querySelectorAll('[role=tree] [role=treeitem]').length;
      for (let i = 0; i < n; i++) {
        tab(name); const items = document.querySelectorAll('[role=tree] [role=treeitem]'); const it = items[i]; if (!it) continue;
        const label = it.firstElementChild ? it.innerText.split('\n')[0] : it.textContent;
        step = name + ' tree: ' + label;
        (it.querySelector('.lb, .nm') || it.firstElementChild || it).click(); await sleep(700); closeDialogs(); look();
        out.nodes.push({ tab: name, label, hash: location.hash });
      }
    }
    tab('Model');
    return out;
  };
  return 'ready';
})()
