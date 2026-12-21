// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
(function () {
  var h = location.hash, g = function (k) { var m = new RegExp(k + '=([\\w-]+)').exec(h); return m ? m[1] : null }, d = document.documentElement, ls = {};
  try { ls = localStorage } catch (e) {}
  d.dataset.scheme = g('scheme') || ls.bsepScheme || 'own';
  d.dataset.density = (g('density') || ls.bsepDensity) === 'compact' ? 'compact' : 'comfortable';
})();
