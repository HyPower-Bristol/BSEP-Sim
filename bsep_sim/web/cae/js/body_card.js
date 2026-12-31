// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* The rows of Make > Body features (bodyHtml) and one edit of the config block `body` (bodyEdit). */
(function () {
function fmt(val) {
  return Number(Math.round(val + 'e6') + 'e-6');
}

function bodyHtml(body, len, temp, force) {
  const F = force || { u: () => 'N', to: v => v };
  const T = temp || { u: () => 'K', to: v => v };
  const L = len || { u: () => 'mm', to: v => v * 1000 };      // the length unit in use: the app's KIND.Lmm, from metres
  const row = (label, key, m, min, max) => '<label class="v3r"><span>' + label + ', ' + L.u() + '</span><input class="v3sel" type="number" data-body="' + key + '" value="' + (m === null ? '' : fmt(L.to(m))) + '" min="' + fmt(L.to(min / 1000)) + '" max="' + fmt(L.to(max / 1000)) + '" step="any"></label>';
  const ribs = body && body.ribs ? body.ribs : null;
  const scallop = body && body.scallop !== null && body.scallop !== undefined ? body.scallop : null;
  const fillet = body && body.fillet !== undefined ? body.fillet : 0.003;

  const set = key => (body && body[key] !== null && body[key] !== undefined ? body[key] : null);
  const count = (label, key, min, max) => '<label class="v3r"><span>' + label + '</span><input class="v3sel" type="number" data-body="' + key + '" value="' + (set(key) === null ? '' : set(key)) + '" min="' + min + '" max="' + max + '" step="1"></label>';

  let html = '';

  // Throat supports: outside ribs
  html += '<div class="v3h">Throat supports (outside ribs)</div>';
  html += '<div class="note">Optional fins across the narrow throat that stiffen the nozzle against side loads. The engine does not need them to run, and no calculation here says whether your design needs them.</div>';
  html += '<label class="v3l"><input type="checkbox" data-body="ribs.on"' + (ribs ? ' checked' : '') + '> On</label>';
  if (ribs) {
    html += '<label class="v3r"><span>Count</span><input class="v3sel" type="number" data-body="ribs.count" value="' + fmt(ribs.count) + '" min="1" max="24" step="1"></label>';
    html += '<label class="v3r"><span>From, %</span><input class="v3sel" type="number" data-body="ribs.start" value="' + fmt(ribs.start * 100) + '" min="0" max="95" step="1"></label>';
    html += '<label class="v3r"><span>To, %</span><input class="v3sel" type="number" data-body="ribs.end" value="' + fmt(ribs.end * 100) + '" min="5" max="100" step="1"></label>';
    html += row('Height', 'ribs.height', ribs.height, 1, 20);
    html += row('Width', 'ribs.width', ribs.width, 1.5, 10);
    html += '<label class="v3r"><span>Load for the rib check, ' + F.u() + ' (blank: the thrust)</span><input class="v3sel" type="number" data-body="rib_load" value="' + (body.rib_load ? fmt(F.to(body.rib_load)) : '') + '" min="0" step="any"></label>';
    html += '<label class="v3r"><span>Straight outer edge</span><input type="checkbox" data-body="ribs.bridge"' + (ribs.bridge ? ' checked' : '') + '></label>';
  }

  // Flange scallops
  html += '<div class="v3h">Flange scallops</div>';
  html += '<label class="v3l"><input type="checkbox" data-body="scallop.on"' + (scallop !== null ? ' checked' : '') + '> On</label>';
  if (scallop !== null) html += row('Depth', 'scallop.depth', scallop, 1, 15);
  if (ribs || scallop !== null) {
    const t = body.temperature ? fmt(T.to(body.temperature)) : '';
    html += '<label class="v3r"><span>Temperature for the checks, ' + T.u() + '</span><input class="v3sel" type="number" data-body="temperature" value="' + t + '" step="any"></label>';
  }

  // Fillet radius row (shown only when at least one feature is on)
  if (ribs || scallop !== null) {
    html += row('Fillet radius', 'fillet', fillet, 0, 10);
  }

  html += '<div class="v3h">Flange and ring ribs</div>';
  html += row('Flange thickness', 'flange_t', set('flange_t'), 4, 30);
  html += count('Bolts', 'bolts', 4, 36);
  html += count('Thin ribs round each ring', 'ring_ribs', 0, 120);
  html += '<div class="note">Blank: ' + (+L.to(0.008).toFixed(2)) + ' ' + L.u() + ', 6 bolts and automatic ribs. 0 ribs is none. The CAD parts leave the ribs out: only the full render draws them.</div>';
  html += '<div class="note">Thickness and bolt count go into the scalloped flange check (UNVALIDATED), and the bolt count into the gimbal mount screw check. The flange checks under Structures use their own numbers.</div>';

  return html;
}

function bodyEdit(body, key, value) {
  const DEFAULT_RIBS = { count: 4, start: 0.55, end: 0.8, height: 0.004, width: 0.003, bridge: true };
  const DEFAULT_SCALLOP = 0.006;
  const DEFAULT_FILLET = 0.003;

  let ribs = body && body.ribs ? { ...body.ribs } : null;
  let scallop = body && body.scallop !== null && body.scallop !== undefined ? body.scallop : null;
  let fillet = body && body.fillet !== undefined ? body.fillet : DEFAULT_FILLET;

  let temperature = body && body.temperature ? body.temperature : null;
  let ribLoad = body && body.rib_load ? body.rib_load : null;
  const more = {};      // flange_t (m), bolts, ring_ribs: left out when blank
  const MORE = { flange_t: [4, 30], bolts: [4, 36], ring_ribs: [0, 120] };
  for (const k in MORE) if (body && body[k] !== null && body[k] !== undefined) more[k] = body[k];
  const result = () => (!ribs && scallop === null && temperature === null && ribLoad === null && !Object.keys(more).length ? null
    : Object.assign({ ribs, scallop, fillet }, temperature === null ? null : { temperature }, ribLoad === null ? null : { rib_load: ribLoad }, more));

  function clamp(v, min, max) {
    return Math.max(min, Math.min(max, v));
  }

  if (key === 'rib_load') {
    ribLoad = String(value).trim() !== '' && Number.isFinite(Number(value)) ? clamp(Number(value), 1, 1e6) : null;
  } else if (key === 'temperature') {
    temperature = String(value).trim() !== '' && Number.isFinite(Number(value)) ? clamp(Number(value), 200, 1500) : null;
  } else if (key in MORE) {
    let n = String(value).trim() === '' ? null : Number(value);
    if (n === null) delete more[key];
    else if (Number.isFinite(n)) {
      if (key === 'flange_t' && typeof KIND !== 'undefined') n = KIND.Lmm.from(n) * 1000;      // body.js passes this one in the length unit in use
      n = clamp(n, MORE[key][0], MORE[key][1]);
      more[key] = key === 'flange_t' ? fmt(n / 1000) : Math.round(n);
    }
  } else if (key === 'ribs.on') {
    ribs = value ? (ribs ? ribs : { ...DEFAULT_RIBS }) : null;
  } else if (key === 'scallop.on') {
    scallop = value ? (scallop !== null ? scallop : DEFAULT_SCALLOP) : null;
  } else if (key === 'ribs.bridge') {
    if (ribs) {
      ribs.bridge = Boolean(value);
    }
  } else {
    const isNum = typeof value === 'number' || (typeof value === 'string' && value.trim() !== '');
    const num = isNum ? Number(value) : NaN;
    if (!Number.isFinite(num)) return result();

    if (key === 'ribs.count') {
      if (ribs) ribs.count = Math.round(clamp(num, 1, 24));
    } else if (key === 'ribs.start') {
      if (ribs) {
        ribs.start = clamp(num, 0, 95) / 100;
        if (ribs.end < ribs.start + 0.05) {
          ribs.end = Math.round((ribs.start + 0.05) * 1e8) / 1e8;
        }
      }
    } else if (key === 'ribs.end') {
      if (ribs) {
        ribs.end = clamp(num, 5, 100) / 100;
        if (ribs.start > ribs.end - 0.05) {
          ribs.start = Math.round((ribs.end - 0.05) * 1e8) / 1e8;
        }
      }
    } else if (key === 'ribs.height') {
      if (ribs) ribs.height = clamp(num, 1, 20) / 1000;
    } else if (key === 'ribs.width') {
      if (ribs) ribs.width = clamp(num, 1.5, 10) / 1000;
    } else if (key === 'scallop.depth') {
      if (scallop !== null) scallop = clamp(num, 1, 15) / 1000;
    } else if (key === 'fillet') {
      fillet = clamp(num, 0, 10) / 1000;
    }
  }

  return result();
}

if (typeof window !== 'undefined') window.CAE = window.CAE || {};
if (typeof module !== 'undefined') module.exports = { bodyHtml, bodyEdit }; else window.CAE.body = { bodyHtml, bodyEdit };
})();
