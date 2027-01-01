// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: window widths. (1) the dock handle and the auto-collapse under 1100 px, (2) the » menu for toolbars that do not fit, (3) narrow charts keep their
   plot area instead of the 112 px of end labels. The layout rules are in css/responsive.css; this file only moves nodes (the nodes keep their handlers). */
(function (C) {
  const { q, qa, A } = C;
  const app = q('#app'), body = q('.body'), mq = window.matchMedia('(max-width: 1099px)');

  /* ---------- dock ---------- */
  const lsGet = k => { try { return localStorage.getItem('bsepCae' + k); } catch (e) { return null; } }, lsSet = (k, v) => { try { localStorage.setItem('bsepCae' + k, v); } catch (e) { } };
  const handle = document.createElement('button'); handle.id = 'dockToggle'; handle.className = 'dockT'; handle.type = 'button'; handle.title = 'Show or hide the Model, Studies and Results dock'; handle.setAttribute('aria-label', 'Show or hide the dock');
  body.insertBefore(handle, q('.toolbox'));
  const dockOpen = () => { const v = lsGet(mq.matches ? 'DockN' : 'DockW'); return v ? v === 'open' : !mq.matches; };
  const applyDock = () => { app.classList.toggle('narrow', mq.matches); app.classList.toggle('dock-off', !dockOpen()); handle.setAttribute('aria-expanded', dockOpen() ? 'true' : 'false'); };
  handle.onclick = () => { lsSet(mq.matches ? 'DockN' : 'DockW', dockOpen() ? 'closed' : 'open'); applyDock(); setTimeout(() => C.pageRefresh(true), 30); };
  q('#tree').addEventListener('click', e => { if (mq.matches && dockOpen() && !e.target.closest('[data-ex]') && e.target.closest('.n')) { lsSet('DockN', 'closed'); applyDock(); setTimeout(() => C.pageRefresh(true), 30); } });
  applyDock();
  (mq.addEventListener ? mq.addEventListener.bind(mq, 'change') : mq.addListener.bind(mq))(() => { applyDock(); setTimeout(() => C.pageRefresh(true), 30); });

  /* ---------- » menu ---------- */
  const closeAll = () => qa('.ovfp').forEach(p => { p.hidden = true; });
  document.addEventListener('mousedown', e => { if (!e.target.closest('.ovfp') && !e.target.closest('.ovfb')) closeAll(); });
  document.addEventListener('click', e => { const p = e.target.closest('.ovfp'); if (p && e.target.closest('button') && !e.target.closest('.cb,.sel')) setTimeout(closeAll, 0); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeAll(); });
  function fit(bar, keep) {
    if (!bar) return;
    if (bar.scrollWidth <= bar.clientWidth + 1) return;
    if (typeof keep === 'function') keep = keep();
    const btn = document.createElement('button'), pop = document.createElement('div'); btn.type = 'button'; btn.className = 'ib ovfb'; btn.title = 'More'; btn.setAttribute('aria-label', 'More'); btn.textContent = '»'; pop.className = 'ovfp'; pop.hidden = true;
    bar.appendChild(btn); bar.appendChild(pop);
    const keeps = k => keep && (k.matches(keep) || k.querySelector(keep)), cand = [...bar.children].filter(k => k !== btn && k !== pop && !k.classList.contains('sp') && !keeps(k)), moved = [];
    while (bar.scrollWidth > bar.clientWidth + 1 && cand.length) { const k = cand.pop(); moved.unshift(k); k.style.display = 'none'; }
    moved.forEach(k => { k.style.display = ''; pop.appendChild(k); });
    btn.onclick = () => { if (!pop.hidden) { pop.hidden = true; return; } closeAll(); pop.hidden = false; const r = btn.getBoundingClientRect(), w = pop.offsetWidth; pop.style.top = (r.bottom + 2) + 'px'; pop.style.left = Math.max(4, Math.min(r.left, innerWidth - w - 4)) + 'px'; };
  }
  const wrap = (name, sel, keep) => { const o = C[name]; if (!o || o._fit) return; C[name] = function () { const r = o.apply(this, arguments); fit(q(sel), keep); return r; }; C[name]._fit = 1; };
  wrap('renderToolbar', '#tb1'); wrap('renderCtx', '#ctx', () => (innerWidth < 480 ? '#modeseg,#modsel' : '#nextbtn,#modeseg,#modsel' + (innerWidth < 1100 ? '' : ',#verdict,#gofail'))); wrap('renderHead', '#chead', '.ttl'); wrap('renderMenus', '#menubar', '.hq');
  let rt = 0; window.addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(() => { try { C.renderToolbar(); C.renderCtx(); C.renderHead(); C.renderMenus(); } catch (e) { console.error(e); } }, 140); });

  /* ---------- charts: narrow ones keep their plot area; labels that land on each other are moved apart ---------- */
  const deoverlap = svg => {
    const ts = [...svg.querySelectorAll('text')].filter(t => t.textContent.trim()); if (ts.length < 2) return;
    for (let pass = 0; pass < 3; pass++) {
      let moved = false; const rs = ts.map(t => t.getBoundingClientRect());
      for (let i = 0; i < ts.length; i++) for (let j = i + 1; j < ts.length; j++) {
        const a = rs[i], b = rs[j]; if (!a.width || !b.width) continue; const ix = Math.min(a.right, b.right) - Math.max(a.left, b.left), iy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (ix <= 2 || iy <= 2) continue; const li = ts[i].classList.contains('lab'), lj = ts[j].classList.contains('lab'); if (!li && !lj) continue;
        const k = li && lj ? (b.top >= a.top ? j : i) : (li ? i : j), o = k === i ? j : i, dy = (rs[k].top >= rs[o].top ? 1 : -1) * (iy + 1);
        ts[k].setAttribute('y', String(+ts[k].getAttribute('y') + dy)); rs[k] = ts[k].getBoundingClientRect(); moved = true;
      }
      if (!moved) break;
    }
  };
  const c0 = C.chart; if (c0 && !c0._narrow) { C.chart = (host, cfg) => { const w = host && host.clientWidth; if (w && w < 540 && cfg && (cfg.right === undefined || cfg.right > 40)) cfg = Object.assign({}, cfg, { right: 14 }); const r = c0(host, cfg); try { const sv = host && host.querySelector('svg'); if (sv && sv.getBoundingClientRect().width > 0) deoverlap(sv); } catch (e) { } return r; }; C.chart._narrow = 1; }
})(CAE);
