// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* The one JS place for look settings: colour scheme list, heat ramp stops, chart geometry, series styles (CSS class names), canvas fonts.
   Colours themselves are CSS variables in css/; canvas code reads them through readColors() in core.js. */
const THEME = {
  defaultScheme: 'own',
  schemes: [['own', 'Studio (follows system)'], ['own-light', 'Studio light'], ['own-dark', 'Studio dark'], ['deck-dark', 'BSEP slide deck'], ['deck-light', 'BSEP deck, light'],
    ['red-white', 'Red and white'], ['red-white-black', 'Red, white and black'], ['black-red', 'Black and red'], ['navy-white', 'Navy and white']],
  cssVars: ['bg', 'card', 'track', 'ink', 'ink2', 'line', 'stn', 'tip', 'accent', 'fill', 's1', 's2', 's3', 'cA', 'cB', 'ok', 'warn', 'bad', 'allow-fill', 'allow-line', 'warn-band', 'bad-band', 'seg'],
  ramp: ['#000004', '#160b39', '#420a68', '#6a176e', '#932667', '#bc3754', '#dd513a', '#f37819', '#fca50a', '#f6d746', '#fcffa4'],
  chart: { ml: 64, mr: 18, mt: 30, aspect: .4, minH: 290, maxH: 460, ticksX: 7, ticksY: 6, stripMin: 56, stripShare: .18, dotR: 4.5 },
  series: { /* class names defined in css/charts.css */ wg: ['s1', ''], wc: ['s2', ''], b: ['s3', 'd1'] },
  palette: ['s1', 's2', 's3', 'cA', 'cB'],          // line classes cycled for groups of curves
  dashes: ['', 'd1', 'd2', 'd3'],
  fontCanvas: '13px -apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif',
  nCols: 256
};
