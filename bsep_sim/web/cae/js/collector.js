// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* How the fuel leaves the cooling jacket (config `collector`): the settings edit and the card's controls. fittings.js wires them to the page. */
(function (C) {
  function collectorEdit(spec, key, value) {
    let current;
    if (spec === null || spec === undefined) {
      current = { route: 'port' };
    } else if (typeof spec === 'object' && spec !== null) {
      current = { ...spec };
    } else {
      return { route: 'port' };
    }
    if (key === 'route') {
      if (value === 'port' || value === 'manifold') {
        current.route = value;
      } else {
        return normalizeResult(spec);
      }
    } 
    else if (key === 'side' || key === 'side_end' || key === 'blend' || key === 'bore') {
      if (value === '') {
        delete current[key];
      } else {
        const num = Number(value);
        if (isNaN(num)) {
          return normalizeResult(spec);
        }
        if (key === 'blend') {
          if (num < 0) return normalizeResult(spec);
        } else {
          if (num <= 0) return normalizeResult(spec);
        }
        current[key] = num / 1000;
      }
      const sideVal = current.side !== undefined ? current.side : undefined;
      const sideEndVal = current.side_end !== undefined ? current.side_end : undefined;
      if (sideVal !== undefined && sideEndVal !== undefined) {
        if (sideEndVal > sideVal) {
          return normalizeResult(spec);
        }
      }
    } 
    else if (key === 'version') {
      // value: 'simple', 'topology', or the shape-tuned settings
      for (const k of ['side', 'side_end', 'blend', 'passages', 'bore', 'angle', 'version']) delete current[k];
      if (value === 'topology') current.version = value;
      else if (value !== 'simple') Object.assign(current, value);
    }
    else if (key === 'temperature') {
      if (value === '') delete current.temperature;
      else if (Number(value) > 0 && Number(value) <= 1500) current.temperature = Number(value);
      else return normalizeResult(spec);
    }
    else if (key === 'angle') {
      const num = Number(value);
      if (value === '') delete current.angle;
      else if (Number.isNaN(num) || num < 0 || num > 10) return normalizeResult(spec);
      else current.angle = num;
    }
    else if (key === 'passages') {
      if (value === '') {
        delete current.passages;
      } else {
        const num = Number(value);
        if (!Number.isInteger(num) || num < 1 || num > 6) {
          return normalizeResult(spec);
        }
        current.passages = num;
      }
    } 
    else {
      return normalizeResult(spec);
    }
    return normalizeResult(current);
  }
  function normalizeResult(spec) {
    if (spec === null || spec === undefined) {
      return null;
    }
    const copy = { ...spec };
    const keys = Object.keys(copy);
    if (keys.length === 1 && keys[0] === 'route' && copy.route === 'port') {
      return null;
    }
    if (keys.length === 0) {
      return null;
    }
    return copy;
  }
  function versionOf(spec, tuned) {
    const s = spec || {}, keys = ['side', 'side_end', 'blend', 'passages', 'bore', 'angle'].filter(k => s[k] != null);
    if (s.version === 'topology') return 'topology';
    if (!keys.length) return 'simple';
    return tuned && keys.length === Object.keys(tuned).length && keys.every(k => Math.abs(s[k] - tuned[k]) < 1e-6) ? 'tuned' : 'own';
  }
  function collectorHtml(spec, sizes, tuned) {
    const temp = (typeof KIND !== 'undefined' && KIND.T) || { to: v => v, u: () => 'K' };
    const len = typeof KIND === 'undefined' ? { to: v => v * 1000, u: () => 'mm' } : KIND.Lmm;      // the unit switch of the app, from metres
    const safeSpec = spec || {};
    const route = safeSpec.route === 'manifold' ? 'manifold' : 'port';
    const formatLength = (val) => {
      if (val === null || val === undefined || isNaN(val)) return '';
      return len.to(Number(val)).toFixed(len.u() === 'in' ? 4 : 2);
    };
    const formatInt = (val) => {
      if (val === null || val === undefined || isNaN(val)) return '';
      return String(Math.round(Number(val)));
    };
    const getVal = (field, formatter) => {
      if (safeSpec[field] !== null && safeSpec[field] !== undefined && !isNaN(safeSpec[field])) {
        return formatter(safeSpec[field]);
      }
      return '';
    };
    const getPlaceholder = (field, formatter) => {
      if (sizes && sizes[field] !== null && sizes[field] !== undefined && !isNaN(sizes[field])) {
        return formatter(sizes[field]);
      }
      return '';
    };
    let html = `<label class="v3r"><span>Fuel leaves by</span><select class="v3sel" data-col="route"><option value="port"${route === 'port' ? ' selected' : ''}>Outside port and fitting</option><option value="manifold"${route === 'manifold' ? ' selected' : ''}>Built-in manifold</option></select></label>`;
    if (route === 'manifold') {
      const now = versionOf(spec, tuned);
      html += '<label class="v3r"><span>Version</span><select class="v3sel" data-col="version">' + [['simple', 'Simple'], ['tuned', 'Shape-tuned'], ['topology', 'Topology optimised (demo engine)']]
        .concat(now === 'own' ? [['own', 'Your own sizes']] : []).map(o => `<option value="${o[0]}"${o[0] === now ? ' selected' : ''}>${o[1]}</option>`).join('') + '</select></label>';
      html += '<div class="act"><button class="bt sm" data-colcompare>Compare the versions in 3-D</button></div>';
      if (now === 'topology') return html + '<div class="note">This shape cannot be printed: much of its roof is too flat. The CAD parts refuse it.</div>';
      const sideVal = getVal('side', formatLength);
      const sidePlaceholder = getPlaceholder('side', formatLength);
      const sideEndVal = getVal('side_end', formatLength);
      const sideEndPlaceholder = getPlaceholder('side_end', formatLength);
      const blendVal = getVal('blend', formatLength);
      const blendPlaceholder = getPlaceholder('blend', formatLength);
      const passagesVal = getVal('passages', formatInt);
      const passagesPlaceholder = getPlaceholder('passages', formatInt);
      html += `<label class="v3r"><span>Passage at outlet, ${len.u()}</span><input type="number" step="any" min="0" data-col="side" value="${sideVal}" placeholder="${sidePlaceholder}"></label>`;
      html += `<label class="v3r"><span>Passage opposite, ${len.u()}</span><input type="number" step="any" min="0" data-col="side_end" value="${sideEndVal}" placeholder="${sideEndPlaceholder}"></label>`;
      html += `<label class="v3r"><span>Blend radius, ${len.u()}</span><input type="number" step="any" min="0" data-col="blend" value="${blendVal}" placeholder="${blendPlaceholder}"></label>`;
      html += `<label class="v3r"><span>Transfer passages</span><input type="number" min="1" max="6" data-col="passages" value="${passagesVal}" placeholder="${passagesPlaceholder}"></label>`;
      html += `<label class="v3r"><span>Passage diameter, ${len.u()}</span><input type="number" step="any" min="0" data-col="bore" value="${getVal('bore', formatLength)}" placeholder="${sizes && sizes.d ? formatLength(sizes.d) : ''}"></label>`;
      html += `<label class="v3r"><span>Passage opening half angle, deg</span><input type="number" step="any" min="0" max="10" data-col="angle" value="${getVal('angle', String)}" placeholder="0"></label>`;
      if (sizes && sizes.d) html += `<div class="note">CAD parts: this ring under a pointed roof, so it prints, and ${sizes.passages} passages of ${formatLength(sizes.d)} ${len.u()} through the flange. The injector face plate takes a hole at each, and needs a seal inside and outside them.</div>`;
      html += `<label class="v3r"><span>Shell temperature for the check, ${temp.u()}</span><input type="number" step="any" data-col="temperature" value="${spec && spec.temperature ? Number(temp.to(spec.temperature).toFixed(1)) : ''}"></label>`;
      html += '<div class="note">NOT CHECKED: pressure drop of this manifold. The CFD was run on the square section and not again with the roof.</div>';
    }
    return html;
  }
  C.collector = { collectorEdit, collectorHtml, versionOf };
})(CAE);
