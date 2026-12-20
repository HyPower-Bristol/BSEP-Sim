# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared UI pieces: plot style, KPI cards, flag list, status line with spinner, and the guarded worker call.

Plot constants match the report figures (bsep_sim/report/figures.py). Charts: sequential data one perceptually uniform
ramp, categorical lines C1..C4.
"""
from __future__ import annotations

import time

from nicegui import run as ng_run
from nicegui import ui

from bsep_sim.ui.theme import (C1, C2, C3, C4, FONT, GRID, HAND_COLOUR, HEADING, INK, KPI_CARD, KPI_HINT, KPI_LABEL,  # noqa: F401
                               KPI_VALUE, LEAD, MUTED, NOTE, PLOT_LAYOUT, PLOT_MARGIN, TABLE_WRAP, UI_CSS)


def short_error(ex):
    """The model's own message without the process-pool traceback."""
    m, kind = str(ex), type(ex).__name__
    if "Message:" in m:
        if "Type:" in m:
            kind = m.split("Type:", 1)[1].split()[0]
        m = m.split("Message:", 1)[1].split("Traceback", 1)[0]
    m = m.split("For further information visit")[0]
    return f"{kind}: {m.strip()}"


def severity(flag):
    f = flag.upper()
    if flag.startswith(("FEED", "STRUCTURES", "NOZZLE", "BULK BOILING")) or "SATURATED" in f or "NO ALLOWABLE" in f:
        return "negative"
    if "UNVALIDATED" in f or "EXTRAPOLAT" in f or "NOT MODELLED" in f or "NOT COMPUTED" in f or "SUPERHEAT" in f:
        return "warning"
    return "grey-7"


def flag_list(flags):
    order = {"negative": 0, "warning": 1, "grey-7": 2}
    for f in sorted(flags, key=lambda s: order[severity(s)]):
        c = severity(f)
        icon = {"negative": "error", "warning": "warning", "grey-7": "info"}[c]
        with ui.row().classes("items-start no-wrap gap-2"):
            ui.icon(icon, color=c).classes("mt-1")
            ui.label(f).classes("text-sm")


def kpi(label, value, unit="", color=None, hint=None):
    with ui.card().classes(KPI_CARD).props("flat bordered") as card:
        ui.label(label).classes(KPI_LABEL)
        lab = ui.label(f"{value} {unit}".strip()).classes(KPI_VALUE)
        if color:
            lab.classes(f"text-{color}")
        if hint:
            ui.label(hint).classes(KPI_HINT)
    return card


def plot(fig, h=300, name="bsep_plot", layout=True):
    """Render a plotly figure with the house style; the toolbar camera icon downloads a PNG."""
    if layout:
        fig.update_layout(**PLOT_LAYOUT)
        fig.update_layout(height=h, margin=PLOT_MARGIN)
        if "yaxis2" in fig.layout and fig.layout.yaxis2.overlaying:
            fig.update_layout(yaxis2=dict(showgrid=False, linecolor="#8c959f", ticks="outside"))
    d = fig.to_plotly_json()
    d["config"] = dict(displaylogo=False, toImageButtonOptions=dict(format="png", filename=name, scale=2))
    return ui.plotly(d).classes("w-full")


class Status:
    """One line: spinner while busy, plain text when done, red text with an icon on error."""

    def __init__(self):
        with ui.row().classes("items-center gap-2 no-wrap") as self.row:
            self.spin = ui.spinner(size="sm")
            self.icon = ui.icon("error", color="negative")
            self.label = ui.label("").classes("text-sm")
        self.ok("")

    def _set(self, text, busy=False, err=False):
        self.spin.set_visibility(busy)
        self.icon.set_visibility(err)
        self.label.text = text
        self.label.classes(remove="text-negative text-gray-700")
        self.label.classes("text-negative" if err else "text-gray-700")

    def busy(self, text):
        self._set(text, busy=True)

    def ok(self, text):
        self._set(text)

    def error(self, text):
        self._set(text, err=True)


async def run_task(status, buttons, text, fn, *args, then=None):
    """Run fn(*args) in the process pool with the buttons disabled and a spinner; on any error (also in `then`, which
    draws the result) show the message and re-enable the buttons. Returns the result or None."""
    for b in buttons:
        b.disable()
    status.busy(text)
    t0 = time.time()
    try:
        r = await ng_run.cpu_bound(fn, *args)
        if then is not None:
            then(r)
        status.ok(f"done in {time.time() - t0:.0f} s")
        return r
    except Exception as ex:
        status.error(short_error(ex))
        return None
    finally:
        for b in buttons:
            b.enable()


HAND_TEXT = "Hand check: the same quantity from a closed-form calculation, set against the simulation value."


def hand_rows(checks):
    """Table rows from handcalc.HandCheck objects (attribute access, so extra fields are ignored). Mismatches kept."""
    def g(c, k, d=""):
        return getattr(c, k, d)

    def num(v):
        return f"{v:.5g}" if isinstance(v, (int, float)) else str(v)
    rows = []
    for i, c in enumerate(checks):
        try:
            ratio = f"{c.ratio:.3f}"
        except Exception:
            ratio = ""
        rows.append(dict(id=i, quantity=g(c, "quantity"), formula=g(c, "formula"), hand=f"{num(g(c, 'hand'))} {g(c, 'unit')}",
                         sim=f"{num(g(c, 'sim_value'))} {g(c, 'unit')}", ratio=ratio, status=g(c, "status"),
                         colour=HAND_COLOUR.get(g(c, "status"), "grey"), sim_name=g(c, "sim"),
                         inputs="; ".join(f"{k} = {v}" for k, v in dict(g(c, "inputs", {}) or {}).items()),
                         expected=g(c, "expected"), note=g(c, "note")))
    return rows


def hand_checks(kind, *args):
    """(checks, message): handcalc.<kind>_checks(*args), or (None, why) when the module or function is missing or fails."""
    try:
        from bsep_sim.validation import handcalc
    except ImportError:
        return None, "Hand checks are not available in this build (bsep_sim/validation/handcalc.py not found)."
    fn = getattr(handcalc, f"{kind}_checks", None)
    if fn is None:
        return None, f"Hand checks for '{kind}' are not available in this build (handcalc.{kind}_checks missing)."
    try:
        return list(fn(*args)), None
    except Exception as ex:
        return None, f"Hand check failed: {short_error(ex)}"


def hand_check_panel(kind, *args, checks=None, message=None):
    """Draw the Hand check table in the current container; `checks` (and `message` when they failed) may be supplied
    from a worker, else they are computed here with handcalc.<kind>_checks(*args)."""
    ui.label("Hand check").classes(HEADING)
    if checks is None and message is None:
        checks, message = hand_checks(kind, *args)
    msg = message
    if checks is None:
        ui.label(msg).classes("text-sm text-negative")
        return
    n = {s: sum(getattr(k, "status", "") == s for k in checks) for s in HAND_COLOUR}
    ui.label(HAND_TEXT + " " + ", ".join(f"{v} {s}" for s, v in n.items()) + ".").classes(NOTE)
    cols = [{"name": c, "label": l, "field": c, "align": "left",
             **({"style": TABLE_WRAP} if c in ("quantity", "formula") else {})} for c, l in
            (("quantity", "Quantity"), ("formula", "Formula"), ("hand", "Hand value"), ("sim", "Simulation"),
             ("ratio", "Hand / simulation"), ("status", "Status"))]
    t = ui.table(columns=cols, rows=hand_rows(checks), row_key="id").props("dense flat").classes("w-full")
    t.add_slot("header", '<q-tr :props="props"><q-th auto-width /><q-th v-for="col in props.cols" :key="col.name" '
                         ':props="props">{{ col.label }}</q-th></q-tr>')
    t.add_slot("body", '''
<q-tr :props="props">
  <q-td auto-width><q-btn size="sm" flat round dense :icon="props.expand ? 'remove' : 'add'"
        @click="props.expand = !props.expand" /></q-td>
  <q-td v-for="col in props.cols" :key="col.name" :props="props">
    <q-badge v-if="col.name === 'status'" :color="props.row.colour">{{ col.value }}</q-badge>
    <span v-else>{{ col.value }}</span>
  </q-td>
</q-tr>
<q-tr v-show="props.expand" :props="props">
  <q-td colspan="100%"><div class="text-xs" style="white-space: normal">
    <div><b>Inputs:</b> {{ props.row.inputs }}</div>
    <div v-if="props.row.expected"><b>Expected:</b> {{ props.row.expected }}</div>
    <div><b>Note:</b> {{ props.row.note }}</div></div></q-td>
</q-tr>''')
