# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""All visual style of the UI in one place: colours, fonts, CSS, plot theme, colour ramps, card/table classes.
Change the look here; nothing else in bsep_sim/ui hard-codes a colour, font or spacing class for the shared widgets
(plot constants match the report figures, bsep_sim/report/figures.py)."""
from __future__ import annotations

INK, MUTED, GRID = "#1f2328", "#6e7781", "#e3e8ee"
C1, C2, C3, C4 = "#0b4f8a", "#b3261e", "#2e7d32", "#8a5a00"       # categorical lines
QUASAR = dict(primary=C1, negative=C2, warning="#9a6700", positive="#1a7f37")
FONT = "-apple-system, Helvetica Neue, Arial, sans-serif"
AXIS = dict(showgrid=True, gridcolor=GRID, zeroline=False, linecolor="#8c959f", ticks="outside", tickcolor="#8c959f",
            title_font=dict(size=12), tickfont=dict(size=11, color=MUTED))
PLOT_LAYOUT = dict(template="simple_white", font=dict(family=FONT, size=12, color=INK),
                   colorway=[C2, C4, C3, C1, MUTED], xaxis=AXIS, yaxis=AXIS,
                   title=dict(font=dict(size=13, color=INK), x=0, xanchor="left"),
                   legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=11)),
                   hovermode="x unified")
PLOT_MARGIN = dict(l=60, r=60, t=64, b=48)
MAP_FONT = dict(family=FONT, size=12, color=INK)          # heat-map figures use their own layout (equal aspect)
MAP_MARGIN = dict(l=60, r=20, t=50, b=48)

# sequential ramps (one perceptually uniform ramp per picture) and picture colours
RAMP_TEMPERATURE, RAMP_FLOW, RAMP_SURFACE = "Inferno", "Viridis", "Inferno"
MAP_DARK = "#0e1116"              # plot background of the gas-flow map
MAP_WALL_LINE = "#e6edf3"
MAP_CLOSEOUT, MAP_UNCOOLED = "#8c959f", "#c9d1d9"
MPL_TEMPERATURE, MPL_STRESS = "inferno", "viridis"       # wall cross-section (matplotlib)
STATUS_COLOUR = {"VERIFIED": "positive", "VALIDATED-WITH-RESIDUAL": "blue", "CROSS-CHECKED": "teal",
                 "PENDING": "grey", "BLOCKED": "negative", "FAILED": "negative"}
HAND_COLOUR = {"lines up": "positive", "explained difference": "warning", "does not line up": "negative"}

UI_CSS = """
body{font-family:-apple-system,BlinkMacSystemFont,"Helvetica Neue",Helvetica,Arial,sans-serif;color:#1f2328;
font-feature-settings:"tnum"}
.q-header{background:#1f2328 !important}
.q-tab{text-transform:none;letter-spacing:0;font-weight:500}
.q-card--bordered{border-color:#d0d7de}
.q-field__label{white-space:normal}
.report-frame{border-color:#d0d7de}
"""
# Tailwind/Quasar classes of the shared widgets
KPI_CARD = "p-2 min-w-[120px]"
KPI_LABEL, KPI_VALUE, KPI_HINT = "text-xs text-gray-500", "text-lg font-semibold", "text-xs text-gray-500"
NOTE = "text-xs text-gray-600"          # small explanatory text
LEAD = "text-sm text-gray-600"          # one-line description under a tab title
HEADING = "font-bold mt-2"
TABLE_WRAP = "white-space: normal; min-width: 220px; max-width: 460px"       # long text cells (verification headline)
