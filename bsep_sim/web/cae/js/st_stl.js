// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the Check an STL card of the Make page: print check of a file of the user, from the 'stl_check' task (bsep_sim/cad/stl_check.py, docs/models/stl-check.md). */
(function (C) {
  const { q, H, GL, A, card } = C, mx = C.mx, UN = ['mm', 'cm', 'm', 'inch'], BU = ['+x', '-x', '+y', '-y', '+z', '-z'], LIM = [['min_wall', 'Thinnest wall', 'mm'], ['min_channel', 'Narrowest gap', 'mm'], ['overhang_deg', 'Overhang from vertical', '°'], ['height', 'Build height', 'mm']];
  const shown = (u, v) => (v == null || u !== 'mm' ? v : +KIND.Lmm.to(v / 1e3).toPrecision(5)), box = (k, u, v) => (v != null && k === 'overhang_deg' ? C.overhang(v) : shown(u, v)), len = (v, n) => kd('Lmm', v / 1e3, n);      /* the task works in mm */
  const S = () => (A.stl = A.stl || { name: '', files: null, build: '+z', unit: 'mm', lim: {}, def: {}, msg: '' });
  const MARK = { pass: ['pass', 'Pass'], fail: ['fail', 'Fail'], 'not checked': ['need', 'Not checked'], 'for information': ['idle', 'For information'] };
  /* sends one STL file to the app and gives its stored name */
  C.stlUpload = async f => { const r = await fetch('/api/upload/stl?name=' + encodeURIComponent(f.name), { method: 'POST', body: f }), j = await r.json(); if (!r.ok) throw new Error((j.error || {}).message || 'The file was not taken'); return j.name; };
  const own = () => { const l = ((engine.s.t1 || {}).limit_defs || {}).roof_min; return l && l.min != null ? l.min : null; };      /* the print limit of the design, from horizontal: the check takes it unless one is typed */
  const params = () => { const s = S(), p = { name: s.name, build: s.build, unit: s.unit }; if (Object.keys(s.lim).length) p.limits = Object.assign({}, s.lim); return p; };
  const now = () => JSON.stringify([params(), own()]);
  const opt = (l, c) => l.map(v => '<option' + (v === c ? ' selected' : '') + '>' + H(v) + '</option>').join('');
  /* the result is of the file and the settings, whatever the design: it is kept here and not with the design's tasks */
  const M = C.stlCard = {
    html: () => card('sec-stl', 'stl-check', 'Check an STL', 'any part, before it goes to the printer', '<div id="slIn"></div><div id="slOut"></div>'),
    async files() { const s = S(); s.files = []; try { const d = await engine.run('stl_files', {}); s.files = d.files; s.def = d.limits; } catch (e) { if (e.superseded) s.files = null; else s.msg = e.message; } this.draw(); if (C.stlGeoCard) C.stlGeoCard.draw(); },
    draw() {
      const i = q('#slIn'), o = q('#slOut'), s = S(); if (!i) return; if (!s.files) { this.files(); return; } const a = document.activeElement;
      if (!(a && a.closest('#slIn') && a.tagName === 'INPUT')) i.innerHTML = '<div class="act"><button class="bt sm" id="slUp">Choose a file from this computer</button><input type="file" id="slFile" accept=".stl" hidden><label>Stored <select data-sl="name"><option value="">' + (s.files.length ? 'Choose' : 'none') + '</option>' + opt(s.files, s.name) + '</select></label></div>'
        + '<div class="act"><label>Unit of the file <select data-sl="unit">' + opt(UN, s.unit) + '</select></label><label>Build direction <select data-sl="build">' + opt(BU, s.build) + '</select></label>' + LIM.map(l => '<label>' + l[1] + ' <input class="txt" style="width:48px;text-align:right" data-sl="' + l[0] + '" value="' + (s.lim[l[0]] == null ? '' : box(l[0], l[2], s.lim[l[0]])) + '" placeholder="' + (s.def[l[0]] == null ? '' : box(l[0], l[2], l[0] === 'overhang_deg' && own() != null ? own() : s.def[l[0]])) + '" aria-label="' + l[1] + '"> ' + (l[2] === 'mm' ? ku('Lmm') : l[2]) + '</label>').join('')
        + '<button class="bt sm def mainact" id="slRun"' + (s.name && !s.busy ? '' : ' disabled') + '>Check</button></div>';
      const d = s.d; if (s.busy) { o.innerHTML = C.progBox('stl_check', 'Print check'); return; } if (s.msg) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(s.msg) + '</span></div>'; return; } if (!d) { o.innerHTML = ''; return; }
      const n = k => d.checks.filter(c => c.state === k).length, f = n('fail'), u = n('not checked'), g = f ? 'fail' : u ? 'need' : 'pass';
      o.innerHTML = (now() === s.key ? '' : '<div class="hint">Inputs changed since this check</div>') + '<div class="banner' + (f ? ' bad' : g === 'pass' ? ' tm-frame' : '') + '">' + GL[g] + '<span><b>' + H(d.file) + '</b>: ' + (f ? f + (f > 1 ? ' checks fail' : ' check fails') + (u ? ', ' + u + ' not checked' : '') : u ? u + ' not checked' : 'every check passes') + '. ' + d.size.map(v => len(v, 1)).join(' x ') + ' ' + ku('Lmm') + ' in this direction' + (d.volume_mm3 == null ? '' : ', ' + fmt(d.volume_mm3 / 1e3, 2) + ' cm³') + '</span></div>'
        + '<div class="tm-scroll" style="overflow-x:auto">' + mx.table(['Check', 'Value', 'Limit', 'Result'], d.checks.map(c => ({ c, u: /, mm$/.test(c.name) ? 'mm' : '' })).map(({ c, u }) => [H(C.unitLabel(c.name.charAt(0).toUpperCase() + c.name.slice(1))) + '<div class="hint">' + H(C.unitText(c.note)) + '</div>', c.value === true ? 'yes' : c.value === false ? 'no' : c.value == null ? '-' : String(shown(u, c.value)), c.limit === true ? 'yes' : c.limit == null ? '' : String(shown(u, c.limit)), '<span class="tm-st">' + GL[MARK[c.state][0]] + ' ' + MARK[c.state][1] + '</span>'])) + '</div>'
        + mx.table(['Build direction', 'Height, ' + ku('Lmm'), 'Overhang from vertical past the limit, mm²'], d.builds.map(b => ({ cls: b.build === d.build ? 'sel' : '', cells: [b.build, len(b.height, 1), fmt(b.overhang_mm2, 1)] }))) + mx.flags(d.flags.concat(['The printer can still go wrong. Inspect the finished part']));
    },
    async run() {
      const s = S(); if (!s.name || s.busy) return; const p = params(); s.busy = true; s.msg = ''; this.draw(); const job = C.jobStart('Print check, ' + s.name, 'make', () => engine.cancel('stl_check'), 'stl_check');
      try { const k = now(); s.d = await engine.run('stl_check', p); s.key = k; C.jobEnd(job, 'Completed'); } catch (e) { s.d = null; s.msg = e.superseded ? '' : e.message; C.jobEnd(job, 'Aborted', s.msg); } s.busy = false; this.draw();
    }
  };
  C.branch('9.7', { act: { label: 'Check the file', doing: 'Checking', run: () => { if (!document.querySelector('#slIn .bad')) M.run(); }, cancel: () => engine.cancel('stl_check'), busy: () => !!S().busy, off: () => (S().name ? '' : 'Choose an STL file below') }, key: () => (S().d ? S().d.file : ''),
    st: () => { const s = S(), d = s.d; if (s.busy || !d) return s.msg ? ['fail', s.msg] : ['idle', '']; if (now() !== s.key) return ['stale', 'Inputs changed since this check']; const n = k => d.checks.filter(c => c.state === k).length; return n('fail') ? ['fail', n('fail') + ' of ' + d.checks.length + ' checks fail'] : n('not checked') ? ['warn', n('not checked') + ' of ' + d.checks.length + ' NOT CHECKED'] : ['pass', 'Every check passes']; } });
  document.addEventListener('change', async e => {
    if (e.target.id === 'slFile' && e.target.files[0]) {
      const f = e.target.files[0], s = S(); s.msg = ''; s.d = null; q('#slOut').innerHTML = '<div class="hint">Reading ' + H(f.name) + '</div>';
      try { const n = await C.stlUpload(f); s.files = null; s.name = n; s.d = null; await M.files(); M.run(); } catch (er) { s.msg = er.message; M.draw(); } return;
    }
    const k = e.target.dataset && e.target.dataset.sl; if (!k) return; const s = S(), v = e.target.value.trim(); if (k === 'name' || k === 'unit' || k === 'build') { s[k] = v; if (k === 'name') { s.d = null; s.msg = ''; } M.draw(); return; }
    const x = num(v), ok = v === '' || (isNum(x) && x > 0 && (k !== 'overhang_deg' || x < 90)); e.target.classList.toggle('bad', !ok); if (!ok) return; if (v === '') delete s.lim[k]; else s.lim[k] = k === 'overhang_deg' ? KIND.Ov.from(x) : LIM.find(l => l[0] === k)[2] === 'mm' ? KIND.Lmm.from(x) * 1e3 : x;
  });
  document.addEventListener('click', e => { if (e.target.closest('#slUp')) q('#slFile').click(); if (e.target.closest('#slRun') && !document.querySelector('#slIn .bad')) M.run(); });
})(CAE);
