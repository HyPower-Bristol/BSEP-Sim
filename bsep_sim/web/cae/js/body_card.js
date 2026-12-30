// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* The rows of Make > Body features (bodyHtml) and one edit of the config block `body` (bodyEdit). */
(function () {
function fmt(val) {
  return Number(Math.round(val + 'e6') + 'e-6');
}

function bodyHtml(body, len) {
  const L = len || { u: () => 'mm', to: v => v * 1000 };      // the length unit in use: the app's KIND.Lmm, from metres
  const row = (label, key, m, min, max) => '<label class="v3r"><span>' + label + ', ' + L.u() + '</span><input class="v3sel" type="number" data-body="' + key + '" value="' + fmt(L.to(m)) + '" min="' + fmt(L.to(min / 1000)) + '" max="' + fmt(L.to(max / 1000)) + '" step="any"></label>';
  const lugs = body && body.lugs ? body.lugs : null;
  const ribs = body && body.ribs ? body.ribs : null;
  const scallop = body && body.scallop !== null && body.scallop !== undefined ? body.scallop : null;
  const fillet = body && body.fillet !== undefined ? body.fillet : 0.003;

  let html = '';

  // Mounting lugs
  html += '<div class="v3h">Mounting lugs</div>';
  html += '<label class="v3l"><input type="checkbox" data-body="lugs.on"' + (lugs ? ' checked' : '') + '> On</label>';
  if (lugs) {
    html += '<label class="v3r"><span>Count</span><input class="v3sel" type="number" data-body="lugs.count" value="' + fmt(lugs.count) + '" min="1" max="4" step="1"></label>';
    html += '<label class="v3r"><span>Position, %</span><input class="v3sel" type="number" data-body="lugs.station" value="' + fmt(lugs.station * 100) + '" min="5" max="90" step="1"></label>';
    html += row('Bore', 'lugs.bore', lugs.bore, 3, 30);
    html += row('Thickness', 'lugs.thickness', lugs.thickness, 3, 20);
    html += row('Reach', 'lugs.reach', lugs.reach, 8, 60);
    html += '<label class="v3r"><span>Angle, deg</span><input class="v3sel" type="number" data-body="lugs.angle" value="' + fmt(lugs.angle) + '" min="0" max="360" step="1"></label>';
  }

  // Outside ribs
  html += '<div class="v3h">Outside ribs</div>';
  html += '<label class="v3l"><input type="checkbox" data-body="ribs.on"' + (ribs ? ' checked' : '') + '> On</label>';
  if (ribs) {
    html += '<label class="v3r"><span>Count</span><input class="v3sel" type="number" data-body="ribs.count" value="' + fmt(ribs.count) + '" min="1" max="24" step="1"></label>';
    html += '<label class="v3r"><span>From, %</span><input class="v3sel" type="number" data-body="ribs.start" value="' + fmt(ribs.start * 100) + '" min="0" max="95" step="1"></label>';
    html += '<label class="v3r"><span>To, %</span><input class="v3sel" type="number" data-body="ribs.end" value="' + fmt(ribs.end * 100) + '" min="5" max="100" step="1"></label>';
    html += row('Height', 'ribs.height', ribs.height, 1, 20);
    html += row('Width', 'ribs.width', ribs.width, 1.5, 10);
    html += '<label class="v3r"><span>Straight outer edge</span><input type="checkbox" data-body="ribs.bridge"' + (ribs.bridge ? ' checked' : '') + '></label>';
  }

  // Flange scallops
  html += '<div class="v3h">Flange scallops</div>';
  html += '<label class="v3l"><input type="checkbox" data-body="scallop.on"' + (scallop !== null ? ' checked' : '') + '> On</label>';
  if (scallop !== null) {
    html += row('Depth', 'scallop.depth', scallop, 1, 15);
  }

  // Fillet radius row (shown only when at least one feature is on)
  if (lugs || ribs || scallop !== null) {
    html += row('Fillet radius', 'fillet', fillet, 0, 10);
  }

  return html;
}

function bodyEdit(body, key, value) {
  const DEFAULT_LUGS = { count: 2, station: 0.45, bore: 0.008, thickness: 0.006, reach: 0.018, angle: 0 };
  const DEFAULT_RIBS = { count: 4, start: 0.55, end: 0.8, height: 0.004, width: 0.003, bridge: true };
  const DEFAULT_SCALLOP = 0.006;
  const DEFAULT_FILLET = 0.003;

  let lugs = body && body.lugs ? { ...body.lugs } : null;
  let ribs = body && body.ribs ? { ...body.ribs } : null;
  let scallop = body && body.scallop !== null && body.scallop !== undefined ? body.scallop : null;
  let fillet = body && body.fillet !== undefined ? body.fillet : DEFAULT_FILLET;

  function clamp(v, min, max) {
    return Math.max(min, Math.min(max, v));
  }

  if (key === 'lugs.on') {
    lugs = value ? (lugs ? lugs : { ...DEFAULT_LUGS }) : null;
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
    if (!Number.isFinite(num)) {
      if (!lugs && !ribs && scallop === null) return null;
      return { lugs, ribs, scallop, fillet };
    }

    if (key === 'lugs.count') {
      if (lugs) lugs.count = Math.round(clamp(num, 1, 4));
    } else if (key === 'lugs.station') {
      if (lugs) lugs.station = clamp(num, 5, 90) / 100;
    } else if (key === 'lugs.bore') {
      if (lugs) lugs.bore = clamp(num, 3, 30) / 1000;
    } else if (key === 'lugs.thickness') {
      if (lugs) lugs.thickness = clamp(num, 3, 20) / 1000;
    } else if (key === 'lugs.reach') {
      if (lugs) lugs.reach = clamp(num, 8, 60) / 1000;
    } else if (key === 'lugs.angle') {
      if (lugs) lugs.angle = clamp(num, 0, 360);
    } else if (key === 'ribs.count') {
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

  if (!lugs && !ribs && scallop === null) {
    return null;
  }

  return { lugs, ribs, scallop, fillet };
}

if (typeof window !== 'undefined') window.CAE = window.CAE || {};
if (typeof module !== 'undefined') module.exports = { bodyHtml, bodyEdit }; else window.CAE.body = { bodyHtml, bodyEdit };
})();
