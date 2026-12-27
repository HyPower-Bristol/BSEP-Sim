# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Browser UI (NiceGUI) over the same schemas and functions used by the API and CLI.

Tabs:
  Engine       - schema-driven form for EngineConfig (all blocks, any number of coolant circuits), presets, YAML load/save,
                 heat-load selector, analysis with KPI cards, colour-coded flags, plots, hand check, "Save run".
  Heatmaps     - gas-flow maps (bsep_sim.cfd.euler2d), whole-engine temperature, 2-D wall cross-section, 3-D wall, CFD gallery.
  Compare      - kept Engine-tab runs in a table with overlaid wall-temperature curves.
  Report       - the full design report of the Engine-tab config (same as `bsep report`), shown in place.
  Transient    - start-up / firing / shutdown of the last engine run's cooling circuit 0 (ramp profile inputs).
  Sweep        - vary any numeric engine input over a range and plot any summary output against it.
  Study results- explore the result CSVs in runs/.
  Flight       - FlightConfig form, "take engine from last engine run", trajectory to apogee with plots.
  Verification - the registry of cross-checks (bsep_sim.validation.registry), status colour per row.
Nothing here computes physics: it only calls the engine, flight, cfd and validation modules.
"""
from __future__ import annotations

import copy
import math
from pathlib import Path

import yaml
from nicegui import run as ng_run
from nicegui import ui

from bsep_sim.engine.config import EngineConfig
from bsep_sim.flight.config import FlightConfig
from bsep_sim.ui.common import (C1, C2, C3, C4, INK, MUTED, UI_CSS, Status, flag_list, hand_check_panel,
                                hand_checks, kpi, plot, run_task, severity, short_error)  # noqa: F401  (severity is used by tests via ui.app)
from bsep_sim.ui.form import SchemaForm, fmt, label_for
from bsep_sim.ui import options as opt
from bsep_sim.textio import EXAMPLES, WORK
from bsep_sim.ui.theme import QUASAR, STATUS_COLOUR, TABLE_WRAP
from bsep_sim.ui.options import T_MELT, T_STRENGTH_END, temp_colour, wall_limits

ROOT = Path(__file__).resolve().parents[2]
CONFIGS = EXAMPLES
STUDY = WORK / "runs"
DEFAULT_ENGINE = "demo_3kN_40bar"
MAX_KEPT = 12

# AEL J1 ICD AEDN-1665 Iss 8 p4; injector dP/Pc 0.20
FEED_TEMPLATE = dict(p_fuel_delivery=80e5 + 101325.0, p_ox_delivery=95e5 + 101325.0, dp_inj_over_pc_fuel=0.2,
                     dp_inj_over_pc_ox=0.2, dp_lines_fuel=0.0, dp_lines_ox=0.0, mdot_fuel_max=1.3, mdot_ox_max=7.0)
CIRCUIT_TEMPLATE = dict(coolant="IPA", n_channels=48, layout="single", x_from="injector", x_to="exit",
                        width=dict(chamber=4e-3, throat=2e-3, exit=3e-3), height=dict(chamber=2e-3, throat=2e-3, exit=2e-3),
                        wall=dict(chamber=0.8e-3, throat=0.8e-3, exit=0.8e-3), helix_deg=0.0, roughness=0.0,
                        direction="counter", p_in=None, T_in=293.15, flow_fraction=1.0, correlation="dittus_boelter",
                        n_stations=80)
ENGINE_OPTIONAL = {"cooling": lambda: [copy.deepcopy(CIRCUIT_TEMPLATE)], "feed": lambda: dict(FEED_TEMPLATE),
                   "structures": lambda: {}, "film": lambda: dict(fraction=0.1, state="liquid"),
                   "transient": lambda: {}, "injector": lambda: dict(n_elements=None, t_post=None)}
DEPOSIT_UM = 30.0       # the 30 um silica layer case


# --- worker functions (run in a process pool; return picklable data only) ------------------------------------------
def _engine(data):
    from bsep_sim import quiet
    quiet.known()
    from bsep_sim.engine.analysis import analyze
    return analyze(EngineConfig.model_validate(data))


def _engine_summary(data):
    r = _engine(data)
    return dict(r.summary), list(r.flags)


def _flight(data):
    from bsep_sim import quiet
    quiet.known()
    import numpy as np
    from bsep_sim.flight.config import fly
    cfg = FlightConfig.model_validate(data)
    flown = fly(cfg)
    tr, dg, out, flags = flown
    arr = dict(t=tr.t.tolist(), x=tr.pos[:, 0].tolist(), y=tr.pos[:, 1].tolist(), z=tr.pos[:, 2].tolist(),
               mach=list(map(float, dg["mach"])), q=list(map(float, dg["q"])), mass=list(map(float, dg["mass"])),
               thrust=list(map(float, dg["thrust"])))
    checks, msg = hand_checks("flight", cfg, flown)
    return ({k: float(v) if isinstance(v, (float, np.floating)) else v for k, v in out.items()}, flags, arr,
            (checks, msg))


def _transient(res, tdata):
    from bsep_sim import quiet
    quiet.known()
    from bsep_sim.engine import analysis
    if not hasattr(analysis, "transient"):
        raise RuntimeError("engine API analysis.transient is not available in this build")
    return analysis.transient(res, transient_config(tdata, res.config.transient))


# --- helpers --------------------------------------------------------------------------------------------------------
def presets(model):
    out = {}
    for p in sorted(CONFIGS.glob("*.yaml")):
        if p.name.startswith("._"):
            continue
        try:
            model.model_validate(yaml.safe_load(p.read_text(encoding="utf-8")))
            out[p.stem] = p
        except Exception:
            continue
    return out


def legs(res):
    """(label, station arrays) per circuit leg, so lines are not joined across legs."""
    from bsep_sim.engine.analysis import stations
    a = stations(res)
    for i, c in enumerate(res.circuits):
        for j, _ in enumerate(c["legs"]):
            sel = (a["circuit"] == i) & (a["leg"] == j)
            yield f"c{i}" + (f" leg {j}" if len(c["legs"]) > 1 else ""), {k: v[sel] for k, v in a.items()}


def normalise(model, data):
    """Fill defaults through the schema so every field is visible; leave invalid data as given (errors show on run)."""
    try:
        return model.model_validate(data).model_dump(mode="json")
    except Exception:
        return data


def config_bar(model, state, on_load, label, initial=None):
    """Preset select, YAML upload, YAML download."""
    pre = presets(model)
    with ui.row().classes("items-center w-full gap-2"):
        sel = ui.select(list(pre), label=f"{label} preset", value=None).props("dense").classes("min-w-[180px]")
        sel.on_value_change(lambda e: on_load(yaml.safe_load(pre[e.value].read_text(encoding="utf-8"))) if e.value else None)
        if initial in pre:
            sel.value = initial

        async def up(e):
            on_load(yaml.safe_load(await e.file.text()))
        ui.upload(label="load YAML", on_upload=up, auto_upload=True) \
            .props("dense flat bordered hide-upload-btn color=grey-2 text-color=grey-9") \
            .classes("w-40")

        def down():
            ui.download.content(yaml.safe_dump(state["data"], sort_keys=False),
                                f"{state['data'].get('name', 'config')}.yaml")
        ui.button("save YAML", icon="download", on_click=down).props("flat dense")


# --- engine tab -----------------------------------------------------------------------------------------------------
def heat_load_box(state):
    """Heat-load selector and silica-deposit switch at the top of the Engine tab; they edit state['data'] in place.
    Returns sync(), to call after the data are replaced."""
    options = opt.heat_load_options()
    ok = opt.supports_gas_side()
    with ui.card().classes("w-full p-2").props("flat bordered"):
        ui.label("Heat load").classes("text-sm font-bold")
        sel = ui.select(list(options), label="Gas-side heat load", value=None).props("dense").classes("w-full")
        sel.tooltip("Multiplies or reshapes the Bartz hot-gas heat-transfer coefficient (config block gas_side).")
        ui.label("The CFD tables are from clean burnt gas and are carried to this engine by x / throat radius.") \
            .classes("text-xs text-gray-500")
        with ui.row().classes("items-center gap-2 no-wrap"):
            dep = ui.switch("Silica deposit")
            dep.tooltip("PDMS fuel additive: a silica layer on the hot wall, a series thermal resistance (config block deposit).")
            thick = ui.number("thickness (um)", value=DEPOSIT_UM, min=1, max=1000, format="%.0f").props("dense") \
                .classes("w-32")
    if not ok:
        sel.disable()
        sel.tooltip("This build's engine config has no gas_side block.")

    def pick(e):
        if e.value is not None and ok:
            state["data"]["gas_side"] = copy.deepcopy(options[e.value])

    def deposit(_=None):
        if dep.value:
            if thick.value is None or thick.value <= 0:
                state["data"]["deposit"] = None
            else:
                d = state["data"].get("deposit") or {}
                state["data"]["deposit"] = {**d, "thickness": float(thick.value) * 1e-6}
        else:
            state["data"]["deposit"] = None
        thick.set_enabled(bool(dep.value))

    sel.on_value_change(pick)
    dep.on_value_change(deposit)
    thick.on_value_change(deposit)

    def sync():
        block = state["data"].get("gas_side")
        label = opt.heat_load_label(block, options)
        if label not in options:
            options[label] = copy.deepcopy(block)
            sel.set_options(list(options))
        sel.value = label if ok else None
        d = state["data"].get("deposit")
        dep.value = d is not None
        if d is not None:
            thick.value = round(float(d["thickness"]) * 1e6, 3)
        thick.set_enabled(d is not None)
    return sync, options


def kept_name(shared, res):
    base = f"{res.config.name} | {getattr(res, 'gas_side_label', '')}".rstrip(" |")
    names = {k["row"]["name"] for k in shared["kept"]}
    name, n = base, 1
    while name in names:
        n += 1
        name = f"{base} #{n}"
    return name


def engine_tab(shared):
    state = shared["engine"]
    with ui.row().classes("w-full no-wrap items-start gap-4"):
        with ui.column().classes("w-[34%] min-w-[340px]"):
            bar = ui.column().classes("w-full")
            heat_box = ui.column().classes("w-full")
            form_box = ui.column().classes("w-full")
            with ui.row():
                go = ui.button("Analyse", icon="play_arrow")
                save = ui.button("Save run", icon="save").props("outline")
            status = Status()
        out = ui.column().classes("w-[66%]")
    with heat_box:
        sync_heat, _ = heat_load_box(state)

    def load(data):
        state["data"] = normalise(EngineConfig, data)
        form_box.clear()
        with form_box:
            state["form"] = SchemaForm(EngineConfig, state["data"], optional_blocks=ENGINE_OPTIONAL,
                                       list_templates={"cooling": lambda: copy.deepcopy(CIRCUIT_TEMPLATE)},
                                       hidden=("gas_side", "deposit"))
        sync_heat()

    with bar:
        config_bar(EngineConfig, state, load, "engine", initial=DEFAULT_ENGINE)
    load(state["data"])

    def done(res):
        state["res"] = res
        shared["kept"].append(opt.kept_run(res, kept_name(shared, res), getattr(res, "gas_side_label", "")))
        del shared["kept"][:-MAX_KEPT]
        show(res)
        for cb in shared["on_result"]:
            cb(res)

    async def analyse():
        await run_task(status, [go, save], "running: CEA, contour, coolant march, structures (10-60 s per circuit)...",
                       _engine, copy.deepcopy(state["data"]), then=done)

    def show(res):
        import plotly.graph_objects as go_
        s = res.summary
        out.clear()
        with out:
            with ui.row().classes("gap-2 flex-wrap"):
                kpi("Sea-level thrust", f"{s['thrust_sl']:.0f}", "N")
                kpi("Isp, sea level (1-D, with c* efficiency)", f"{s['isp_sl']:.1f}", "s")
                if "isp_sl_div" in s:
                    kpi("Isp, sea level, with divergence", f"{s['isp_sl_div']:.1f}", "s")
                kpi("Throat diameter", f"{s['d_t_mm']:.2f}", "mm")
                kpi("Mass flow", f"{s['mdot']:.3f}", "kg/s")
                if "T_wg_max" in s:
                    lim = wall_limits(res)
                    T_hot = max(s["T_wg_max"], s.get("wall_judged_T_max", 0.0))          # with the heat that spreads sideways in the wall, where the section was solved
                    text, col = opt.wall_verdict(T_hot, lim)
                    kpi("Peak hot-wall temperature" + (", 2-D section" if T_hot > s["T_wg_max"] else ""), f"{T_hot:.0f}", "K", col, text)
                    for lab, T in lim:
                        kpi(lab.capitalize(), f"{T:.0f}", "K")
                    kpi("Peak heat flux", f"{s['q_max']/1e6:.1f}", "MW/m2")
                    kpi("Heat load used", getattr(res, "gas_side_label", "Bartz as published"))
                for p, nm in (("fuel", "Fuel"), ("ox", "Oxidiser")):
                    if f"{p}_p_margin" in s:
                        m = s[f"{p}_p_margin"] / 1e5
                        kpi(f"{nm} feed pressure margin", f"{m:.1f}", "bar" + (", NOT CHECKED" if m >= 0 and s.get(f"{p}_p_not_included") else ""), "negative" if m < 0 else None)
                if "min_sf_yield" in s:
                    kpi("Lowest yield safety factor", f"{s['min_sf_yield']:.2f}", "")
                if s.get("structures_ok") == 0.0:
                    kpi("Structures", "outside tables", "", "negative")
                if "manifold_min_over_mean" in s:
                    kpi("Manifold min / mean flow", f"{s['manifold_min_over_mean']:.3f}")
                    kpi("Manifold max / mean flow", f"{s['manifold_max_over_mean']:.3f}")
                    kpi("Manifold pressure drop, entry to exit", f"{s['manifold_dp_entry_exit_bar']:.2f}", "bar")
                    kpi("Manifold hot-wall spread", f"{s['manifold_dT_wg_K']:.1f}", "K")
            ui.label("Flags").classes("font-bold mt-2")
            flag_list(res.flags)
            con = res.contour
            f = go_.Figure(go_.Scatter(x=con.x * 1e3, y=con.r * 1e3, name="hot wall", line=dict(color=INK, width=2)))
            for i, c in enumerate(getattr(res, "circuits", []) or []):
                x0, x1 = c["x_range"]
                f.add_vrect(x0=x0 * 1e3, x1=x1 * 1e3, opacity=0.08, line_width=0,
                            annotation_text=f"circuit {i}: {c['cfg'].coolant} {c['cfg'].layout}", annotation_position="top left")
            f.update_layout(title="Contour", xaxis_title="x from throat (mm)", yaxis_title="radius (mm)",
                            yaxis_scaleanchor="x")
            plot(f, 280, "contour")
            if res.regen is not None:
                lg = list(legs(res))
                multi = len(lg) > 1
                f2 = go_.Figure()
                for name, a in lg:
                    x = a["x"] * 1e3
                    for k, col, lab in (("T_wg", C2, "Hot face"), ("T_wc", C4, "Coolant face"),
                                        ("T_b", C3, "Coolant bulk")):
                        f2.add_trace(go_.Scatter(x=x, y=a[k], name=f"{lab} {name}" if multi else lab, mode="lines",
                                                 line=dict(color=col, width=2)))
                for (lab, T), dash in zip(wall_limits(res), ("dash", "dot")):
                    f2.add_hline(y=T, line_dash=dash, line_color=MUTED, line_width=1,
                                 annotation_text=f"{lab} {T:.0f} K", annotation_position="top left",
                                 annotation_font=dict(size=10, color=MUTED))
                f2.update_layout(title="Wall and coolant temperature", xaxis_title="x from throat (mm)",
                                 yaxis_title="K")
                plot(f2, 340, "wall_temperature")
                f3 = go_.Figure()
                for name, a in lg:
                    f3.add_trace(go_.Scatter(x=a["x"] * 1e3, y=a["q"] / 1e6, name="Heat flux" + (f" {name}" if multi else ""),
                                             mode="lines", line=dict(color=C2, width=2)))
                f3.update_layout(title="Heat flux into the wall", xaxis_title="x from throat (mm)", yaxis_title="MW/m2")
                plot(f3, 280, "heat_flux")
                f3b = go_.Figure()
                for name, a in lg:
                    f3b.add_trace(go_.Scatter(x=a["x"] * 1e3, y=a["p"] / 1e5, name="Coolant pressure" + (f" {name}" if multi else ""),
                                              mode="lines", line=dict(color=C1, width=2)))
                f3b.update_layout(title="Coolant pressure", xaxis_title="x from throat (mm)", yaxis_title="bar absolute")
                plot(f3b, 280, "coolant_pressure")
                rows = getattr(res, "structures", None)
                if rows:
                    rows = sorted(rows, key=lambda r: r.x)
                    f4 = go_.Figure()
                    f4.add_trace(go_.Scatter(x=[r.x * 1e3 for r in rows], y=[r.sf_yield for r in rows],
                                             name="Yield safety factor", mode="lines", line=dict(color=C1, width=2)))
                    f4.add_hline(y=1.0, line_dash="dot", line_color=C2, line_width=1)
                    f4.update_layout(title="Yield safety factor (UNVALIDATED for IN718 chambers)",
                                     xaxis_title="x from throat (mm)", yaxis_title="safety factor")
                    plot(f4, 280, "yield_sf")
                    life = [r.life_cycles for r in rows]
                    if any(v == v for v in life):
                        f5 = go_.Figure(go_.Scatter(x=[r.x * 1e3 for r in rows], y=life, name="Fatigue life", mode="lines",
                                                    line=dict(color=C4, width=2)))
                        f5.update_layout(title="Low-cycle fatigue life", xaxis_title="x from throat (mm)",
                                         yaxis_title="cycles", yaxis_type="log")
                        plot(f5, 280, "fatigue_life")
            hand_check_panel("engine", res)
            with ui.expansion("All summary values").classes("w-full"):
                ui.table(columns=[{"name": "k", "label": "quantity", "field": "k", "align": "left"},
                                  {"name": "v", "label": "value", "field": "v"}],
                         rows=[{"k": k, "v": fmt(v) if not isinstance(v, float) else f"{v:.6g}"} for k, v in s.items()],
                         pagination=50).props("dense").classes("w-full")

    def save_run():
        from bsep_sim.engine import io
        if state.get("res") is None:
            status.error("nothing to save: analyse first")
            return
        try:
            p = io.write_run(state["res"], WORK / "runs" / state["res"].config.name)
            status.ok(f"saved to {p}")
        except Exception as ex:
            status.error(short_error(ex))

    go.on_click(analyse)
    save.on_click(save_run)


# --- compare tab ----------------------------------------------------------------------------------------------------
def compare_tab(shared):
    ui.label("Every successful Engine-tab analysis is kept here (this browser session, newest last, "
             f"up to {MAX_KEPT}). Change the heat load or any input on the Engine tab and analyse again to compare.") \
        .classes("text-sm text-gray-600")
    with ui.row().classes("items-center gap-2"):
        clear = ui.button("Clear all", icon="delete").props("outline")
        drop = ui.button("Remove last", icon="undo").props("flat")
    cols = [{"name": c, "label": l, "field": c, "align": "left"} for c, l in
            (("name", "Run"), ("thrust", "Thrust (N)"), ("isp", "Isp SL (s)"), ("mdot", "Mass flow (kg/s)"),
             ("T_wg", "Peak hot wall (K)"), ("q", "Peak heat flux (MW/m2)"), ("dp", "Jacket pressure drop (bar)"),
             ("margin", "Feed margin (bar)"), ("sf", "Lowest yield SF"))]
    table = ui.table(columns=cols, rows=[], row_key="id").props("dense").classes("w-full")
    box = ui.column().classes("w-full")

    def draw(*_):
        import plotly.graph_objects as go_
        table.rows = opt.compare_table(shared["kept"])
        table.update()
        box.clear()
        curves = opt.compare_curves(shared["kept"])
        if not curves:
            return
        f = go_.Figure()
        colours = [C2, C1, C3, C4, MUTED]
        for i, (name, x, T) in enumerate(curves):
            f.add_trace(go_.Scatter(x=x, y=T, name=name, mode="lines",
                                    line=dict(color=colours[i % len(colours)], width=2,
                                              dash=("solid", "dash", "dot", "dashdot")[(i // len(colours)) % 4])))
        f.update_layout(title="Hot-wall temperature along the engine", xaxis_title="x from throat (mm)",
                        yaxis_title="K")
        with box:
            plot(f, 380, "compare_wall_temperature")

    clear.on_click(lambda: (shared["kept"].clear(), draw()))
    drop.on_click(lambda: (shared["kept"].pop() if shared["kept"] else None, draw()))
    shared["on_result"].append(draw)
    draw()


# --- transient tab --------------------------------------------------------------------------------------------------
TRANSIENT_INPUTS = ("ox_lead", "pc_ramp", "burn", "shutdown_ramp", "fuel_lag", "p_hold", "t_after", "n_stations")
TRANSIENT_LABELS = {"ox_lead": "Oxidiser lead before chamber-pressure rise (s)", "pc_ramp": "Pressure rise time (s)",
                    "burn": "Time the pressure starts to fall (s)", "shutdown_ramp": "Shutdown ramp (s)",
                    "fuel_lag": "Coolant flow held after shutdown (s)", "p_hold": "Jacket outlet pressure floor (Pa abs)",
                    "t_after": "Time simulated after cut-off (s), empty: until the coolant cannot get hotter", "n_stations": "Stations along the engine"}
TRANSIENT_KEYS = ("t_Twg95_s", "Twg_peak_K", "Twg_steady_K", "Twg_overshoot_K", "t_Tout95_s", "Tout_steady_K",
                  "closeout_mismatch_peak_K", "closeout_mismatch_steady_K", "superheat_time_s", "bulk_boiling_t_s",
                  "post_cutoff_Twc_max_K", "post_cutoff_Tb_max_K")


def transient_config(values, base=None):
    """Ramp-profile Transient from the tab's inputs; closeout_thickness, n_liner and re_turb carry over from `base`."""
    from bsep_sim.engine.config import Transient
    d = {k: values[k] for k in TRANSIENT_INPUTS if k != "p_hold" or k in values}   # p_hold optional (default 1 atm)
    d["n_stations"] = int(d["n_stations"])
    if base is not None:
        d.update({k: getattr(base, k) for k in ("closeout_thickness", "n_liner", "re_turb")})
    return Transient.model_validate(d)


def transient_traces(run):
    """Arrays to plot from a TransientRun: wall, closeout and outlet temperatures, Pc_n and mdot against t."""
    r, i = run.result, run.inputs
    return dict(t=r.t, T_wg_max=r.T_wg.max(axis=1), T_wc_max=r.T_wc.max(axis=1), T_closeout_min=r.T_closeout.min(axis=1),
                T_closeout_max=r.T_closeout.max(axis=1), T_b_out=r.T_b[:, -1], pc_n=i["pc_n"], mdot=i["mdot"])


def transient_figures(run):
    import plotly.graph_objects as go_
    a = transient_traces(run)
    f1 = go_.Figure()
    names = {"T_wg_max": "Hot face, peak", "T_wc_max": "Coolant face, peak", "T_closeout_min": "Closeout, coldest",
             "T_closeout_max": "Closeout, hottest", "T_b_out": "Coolant outlet"}
    for k, col, dash in (("T_wg_max", C2, None), ("T_wc_max", C4, None), ("T_closeout_min", C1, "dot"),
                         ("T_closeout_max", C1, "dash"), ("T_b_out", C3, None)):
        f1.add_trace(go_.Scatter(x=a["t"], y=a[k], name=names[k], mode="lines", line=dict(color=col, width=2, dash=dash)))
    boil = getattr(run.result, "boiling", None)
    boil = boil.any(axis=1) if boil is not None else None
    if boil is not None and boil.any():
        f1.add_vrect(x0=float(a["t"][boil.argmax()]), x1=float(a["t"][-1]), fillcolor=C2, opacity=0.08, line_width=0,
                     annotation_text="bulk boiling: results invalid", annotation_position="top left")
    f1.update_layout(title="Wall, closeout and coolant outlet temperature", xaxis_title="t (s)", yaxis_title="K")
    f2 = go_.Figure(go_.Scatter(x=a["t"], y=a["pc_n"], name="Chamber pressure / nominal", mode="lines", line=dict(color=INK)))
    f2.update_layout(title="Chamber pressure, as a fraction of nominal", xaxis_title="t (s)", yaxis_title="fraction")
    f3 = go_.Figure(go_.Scatter(x=a["t"], y=a["mdot"], name="Coolant flow", mode="lines", line=dict(color=C3)))
    f3.update_layout(title="Coolant flow", xaxis_title="t (s)", yaxis_title="kg/s")
    return f1, f2, f3


def transient_tab(shared):
    from bsep_sim.engine.config import Transient
    d0 = Transient().model_dump()
    d0["burn"] = d0["burn"] if d0["burn"] is not None else 5.0     # config default None means 5 s for the ramp profile
    ui.label("Start-up, firing and shutdown of cooling circuit 0 of the last Engine-tab run (ramp profile). "
             "UNVALIDATED against measured start-up temperatures.").classes("text-sm text-gray-600")
    with ui.row().classes("w-full no-wrap items-start gap-4"):
        with ui.column().classes("w-[26%] min-w-[260px]"):
            w = {k: ui.number(TRANSIENT_LABELS[k], value=d0[k], format="%.6g").props("dense").classes("w-full")
                 for k in TRANSIENT_INPUTS}
            go = ui.button("Run transient", icon="play_arrow")
            status = Status()
        out = ui.column().classes("w-[74%]")

    async def run():
        res = shared["engine"].get("res")
        if res is None:
            status.error("run the Engine tab first (Analyse)")
            return
        try:
            tdata = {k: w[k].value for k in TRANSIENT_INPUTS}
            if any(v is None for v in tdata.values()):
                raise ValueError("all transient inputs are required")
            transient_config(tdata, res.config.transient)
        except Exception as ex:
            status.error(short_error(ex))
            return
        def draw(tr):
            out.clear()
            with out:
                with ui.row().classes("gap-2 flex-wrap"):
                    kpi("Hot-wall peak", f"{tr.summary['Twg_peak_K']:.0f}", "K", temp_colour(tr.summary["Twg_peak_K"]))
                    kpi("Hot-wall steady", f"{tr.summary['Twg_steady_K']:.0f}", "K")
                    kpi("Hot wall 95 % of steady after", fmt(tr.summary["t_Twg95_s"]), "s")
                    kpi("Coolant outlet 95 % after", fmt(tr.summary["t_Tout95_s"]), "s")
                ui.label("Flags").classes("font-bold mt-2")
                flag_list(tr.flags)
                for f in transient_figures(tr):
                    plot(f, 320)
                ui.table(columns=[{"name": "k", "label": "summary", "field": "k", "align": "left"},
                                  {"name": "v", "label": "value", "field": "v"}],
                         rows=[{"k": k, "v": f"{tr.summary[k]:.6g}"} for k in TRANSIENT_KEYS if k in tr.summary]) \
                    .props("dense").classes("w-full")
                hand_check_panel("transient", res, tr)

        await run_task(status, [go], "running the transient (a minute or more)...", _transient, res, tdata, then=draw)

    go.on_click(run)


# --- report tab ---------------------------------------------------------------------------------------------------
RUNS = WORK / "runs"


def _report(data, band, transient):
    """Worker: the same bsep_sim.report.build + document.write as `bsep report`; returns the report folder name."""
    from bsep_sim import quiet
    quiet.known()
    from bsep_sim.report import build
    from bsep_sim.report.document import write
    cfg = EngineConfig.model_validate(data)
    d = build(cfg, config_path="UI Engine tab", band=band, transient=transient)
    out = RUNS / f"{cfg.name}_report"
    write(d, out)
    return out.name, d.timings.get("total_s", 0.0)


def report_tab(shared):
    ui.label("The full design report of the current Engine-tab config: the same as `bsep report`. It runs the "
             "analysis, the residual band, the start-up/shutdown transient, start-up stress, injector sizing and the "
             "verification registry, then writes runs/<name>_report/ (HTML, Markdown, CSV).") \
        .classes("text-sm text-gray-600")
    with ui.row().classes("items-center gap-4"):
        band = ui.switch("residual band", value=True)
        trans = ui.switch("transient", value=True)
        go = ui.button("Build report", icon="description")
        status = Status()
    links = ui.row().classes("items-center gap-4")
    frame = ui.element("div").classes("w-full")

    def show(name):
        links.clear()
        with links:
            ui.link("open in a new tab", f"/runs/{name}/report.html", new_tab=True).classes("text-sm")
            ui.link("Markdown", f"/runs/{name}/report.md", new_tab=True).classes("text-sm")
            ui.link("data folder", f"/runs/{name}/data/summary.json", new_tab=True).classes("text-sm")
        frame.clear()
        with frame:
            ui.element("iframe").props(f'src="/runs/{name}/report.html?v={id(object())}"') \
                .classes("w-full border report-frame").style("height: 80vh")

    async def run():
        data = copy.deepcopy(shared["engine"]["data"])
        try:
            EngineConfig.model_validate(data)
        except Exception as ex:
            status.error("fix the Engine-tab config first: " + short_error(ex))
            return
        r = await run_task(status, [go], "building the report (about a minute with band and transient)...", _report,
                           data, band.value, trans.value)
        if r is not None:
            name, t = r
            status.ok(f"done in {t:.0f} s: runs/{name}/")
            show(name)

    go.on_click(run)
    name = shared["engine"]["data"].get("name")
    if name and (RUNS / f"{name}_report" / "report.html").exists():
        status.ok(f"last report on disk: runs/{name}_report/ (build again to refresh)")
        show(f"{name}_report")


# --- verification tab -----------------------------------------------------------------------------------------------
def verification_rows():
    """Registry rows for the table: id, title, kind, status, headline, colour (details dropped)."""
    from bsep_sim.validation.registry import run_all
    return [dict(id=r["id"], title=r["title"], kind=r["kind"], status=r["status"], headline=r["headline"],
                 colour=STATUS_COLOUR[r["status"]], doc=doc_page(r)) for r in run_all()]


# registry id -> docs/verification page, for checks whose own sources name no page
DOC_PAGES = {"wall_fe_matlab": "wall-2d-conduction.md", "rpa": "tca-rpa-crosscheck.md", "manifold_tests": "manifold-distribution.md",
             "manifold_cfd": "manifold-cfd-results.md", "coolant_cht": "coolant-cht.md", "gas_side_cfd": "gas-side-cfd.md",
             "abaqus": "abaqus-wall-cell.md", "abaqus_3d": "abaqus-3d-sector.md", "swirl_cd": "injector-cfd.md",
             "swirl_angle": "injector-cfd.md", "injector_cfd": "injector-cfd.md"}


def doc_page(row):
    """docs page named by the check's own sources, else the table above, else nozzle-cfd for the nozzle cases."""
    for s in row.get("sources", "").split("; "):
        if s.startswith("docs/") and s.endswith(".md"):
            return s
    if row["id"] in DOC_PAGES:
        return "docs/verification/" + DOC_PAGES[row["id"]]
    return "docs/verification/nozzle-cfd.md" if row["id"].startswith("nozzle_cfd") else ""


def verification_tab():
    ui.label("Every cross-check, with its status read from the data and test files (bsep verify). Headlines are "
             "residuals as the data give them. No uncertainties are stated.").classes("text-sm text-gray-600")
    refresh = ui.button("Refresh", icon="refresh")
    status = Status()
    cols = [{"name": c, "label": l, "field": c, "align": "left",
             **({"style": TABLE_WRAP, "classes": "wrap"} if c in ("title", "headline") else {})} for c, l in
            (("id", "Check"), ("title", "What it checks"), ("kind", "Kind"), ("status", "Status"),
             ("headline", "Headline result"), ("doc", "Documentation page"))]
    table = ui.table(columns=cols, rows=[], row_key="id", pagination=30).props("dense").classes("w-full")
    table.add_slot("body-cell-doc", '<q-td :props="props"><span class="text-xs text-gray-600">{{ props.value }}</span></q-td>')
    table.add_slot("body-cell-status", '<q-td :props="props"><q-badge :color="props.row.colour">{{ props.value }}'
                                       '</q-badge></q-td>')

    def load():
        try:
            table.rows = verification_rows()
            status.ok(f"{len(table.rows)} checks")
        except Exception as ex:
            status.error(short_error(ex))
        table.update()

    refresh.on_click(load)
    load()


# --- sweep tab ------------------------------------------------------------------------------------------------------
def numeric_paths(d, prefix=()):
    for k, v in d.items():
        if isinstance(v, dict):
            yield from numeric_paths(v, prefix + (k,))
        elif isinstance(v, list):
            for i, item in enumerate(v):
                if isinstance(item, dict):
                    yield from numeric_paths(item, prefix + (k, i))
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            yield prefix + (k,)


def sweep_tab(shared):
    state = {"rows": []}
    ui.label("Varies one numeric input of the current Engine-tab config and plots results against it. "
             "Each point is a full engine analysis (10-60 s).").classes("text-sm text-gray-600")
    with ui.row().classes("items-end gap-2 flex-wrap"):
        par = ui.select({}, label="Input to vary").classes("min-w-[260px]")
        lo = ui.number("from", value=30e5, format="%.6g")
        hi = ui.number("to", value=60e5, format="%.6g")
        n = ui.number("number of points", value=4, min=2, max=40, step=1).classes("w-32")
        ys = ui.select([], label="Results to plot", multiple=True, value=[]).classes("min-w-[260px]").props("use-chips")
        go = ui.button("Run sweep", icon="play_arrow")
        dl = ui.button("CSV", icon="download").props("flat")
    prog = ui.linear_progress(value=0, show_value=False).classes("w-full")
    status = Status()
    box = ui.column().classes("w-full")

    def refresh_params():
        paths = [".".join(map(str, p)) for p in numeric_paths(shared["engine"]["data"])]
        par.options = {p: f"{label_for(tuple(int(k) if k.isdigit() else k for k in p.split('.')))} [{p}]" for p in paths}
        if par.value is None and "operating.pc" in paths:
            par.value = "operating.pc"
        par.update()

    refresh_params()
    ui.timer(3.0, refresh_params)

    def set_path(d, path, v):
        keys = [int(k) if k.isdigit() else k for k in path.split(".")]
        for k in keys[:-1]:
            d = d[k]
        d[keys[-1]] = v

    def draw():
        import plotly.graph_objects as go_
        box.clear()
        rows = state["rows"]
        if not rows:
            return
        keys = sorted({k for r in rows for k in r["summary"]})
        ys.options = {k: opt.summary_label(k) for k in keys}
        if not ys.value:
            ys.value = [k for k in ("isp_sl", "T_wg_max") if k in keys]
        ys.update()
        with box:
            bad = [r for r in rows if not r["summary"]]
            for k in ys.value:
                f = go_.Figure(go_.Scatter(x=[r["x"] for r in rows], y=[r["summary"].get(k) for r in rows],
                                           mode="lines+markers", name=k))
                for r in bad:
                    f.add_vline(x=r["x"], line_dash="dot", line_color="red")
                f.update_layout(title=opt.summary_label(k) + (" (red dotted = failed point)" if bad else ""),
                                xaxis_title=par.options.get(par.value, par.value))
                plot(f, 260)
            for r in bad:
                ui.label(f"{par.value} = {r['x']:.6g}").classes("font-bold text-negative")
                flag_list(r["flags"])
            ui.label("Flags at the last successful point").classes("font-bold")
            good = [r for r in rows if r["summary"]]
            if good:
                flag_list(good[-1]["flags"])

    ys.on_value_change(lambda _: draw())

    async def run():
        import numpy as np
        if not par.value:
            status.error("choose the input to vary first")
            return
        if lo.value is None or hi.value is None or n.value is None:
            status.error("from, to and points are all required")
            return
        go.disable()
        state["rows"] = []
        xs = np.linspace(float(lo.value), float(hi.value), int(n.value))
        try:
            for i, x in enumerate(xs):
                d = copy.deepcopy(shared["engine"]["data"])
                set_path(d, par.value, float(x))
                status.busy(f"point {i+1}/{len(xs)}: {par.value} = {x:.6g}")
                try:
                    s, fl = await ng_run.cpu_bound(_engine_summary, d)
                    state["rows"].append(dict(x=float(x), summary=s, flags=fl))
                except Exception as ex:
                    state["rows"].append(dict(x=float(x), summary={}, flags=[f"FAILED: {short_error(ex)}"]))
                prog.value = (i + 1) / len(xs)
                draw()
            status.ok("done" if all(r["summary"] for r in state["rows"]) else "done. Failed points are listed below")
        except Exception as ex:
            status.error(short_error(ex))
        finally:
            go.enable()

    def csv():
        import pandas as pd
        if state["rows"]:
            df = pd.DataFrame([{par.value: r["x"], **r["summary"]} for r in state["rows"]])
            ui.download.content(df.to_csv(index=False), "sweep.csv")

    go.on_click(run)
    dl.on_click(csv)


# --- results tab ----------------------------------------------------------------------------------------------------
def results_tab():
    import pandas as pd
    files = sorted(p for p in STUDY.glob("*.csv") if not p.name.startswith("._")) if STUDY.exists() else []
    if not files:
        ui.label("No result CSVs in runs/ yet.")
        return
    state = {}
    with ui.row().classes("items-end gap-2 flex-wrap"):
        fsel = ui.select({str(p): p.name for p in files}, label="study file", value=str(files[-1])) \
            .classes("min-w-[260px]")
        xsel = ui.select([], label="x").classes("min-w-[160px]")
        ysel = ui.select([], label="y").classes("min-w-[160px]")
        csel = ui.select([], label="colour by").classes("min-w-[160px]")
    box = ui.column().classes("w-full")

    def load():
        df = pd.read_csv(fsel.value)
        state["df"] = df
        cols = list(df.columns)
        num = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
        xsel.options, ysel.options, csel.options = num, num, [None] + cols
        xsel.value = "pc_bar" if "pc_bar" in num else num[0]
        ysel.value = "T_wg_max" if "T_wg_max" in num else num[min(1, len(num) - 1)]
        csel.value = "layout" if "layout" in cols else None
        for s in (xsel, ysel, csel):
            s.update()
        draw()

    def draw():
        import plotly.express as px
        df = state.get("df")
        if df is None or not xsel.value or not ysel.value:
            return
        box.clear()
        with box:
            f = px.scatter(df, x=xsel.value, y=ysel.value, color=csel.value,
                           hover_data=[c for c in ("case", "error") if c in df])
            if ysel.value in ("T_wg_max", "T_wc_max"):
                for T_, dash in ((T_STRENGTH_END, "dash"), (T_MELT, "dot")):
                    f.add_hline(y=T_, line_dash=dash, line_color="red")
            plot(f, 420)
            show = [c for c in df.columns if df[c].dtype != object or c in ("case", "layout", "error")][:25]
            ui.table(columns=[{"name": c, "label": c, "field": c} for c in show],
                     rows=df[show].round(4).astype(object).where(df[show].notna(), None).to_dict("records"),
                     pagination=15).props("dense").classes("w-full")

    fsel.on_value_change(lambda _: load())
    for s in (xsel, ysel, csel):
        s.on_value_change(lambda _: draw())
    load()


# --- flight tab -----------------------------------------------------------------------------------------------------
def flight_tab(shared):
    state = shared["flight"]
    with ui.row().classes("w-full no-wrap items-start gap-4"):
        with ui.column().classes("w-[34%] min-w-[320px]"):
            bar = ui.column().classes("w-full")
            take = ui.button("take engine from last engine run", icon="input").props("flat dense")
            form_box = ui.column().classes("w-full")
            go = ui.button("Fly", icon="rocket_launch")
            status = Status()
        out = ui.column().classes("w-[66%]")

    def load(data):
        state["data"] = normalise(FlightConfig, data)
        form_box.clear()
        with form_box:
            SchemaForm(FlightConfig, state["data"])

    with bar:
        config_bar(FlightConfig, state, load, "flight")
    load(state["data"])

    def take_engine():
        res = shared["engine"].get("res")
        if res is None:
            status.error("run the Engine tab first (Analyse)")
            return
        e = state["data"]["engine"]
        s = res.summary
        e.update(thrust_sl=float(s["thrust_sl"]), mdot=float(s["mdot"]), of=float(res.config.operating.of),
                 exit_area=float(math.pi * (s["r_e_mm"] / 1e3) ** 2))
        load(state["data"])
        status.ok("engine block filled from the last engine run (burn time and stations unchanged)")

    async def fly():
        import plotly.graph_objects as go_
        def draw(r):
            summary, flags, a, (checks, msg) = r
            out.clear()
            with out:
                with ui.row().classes("gap-2 flex-wrap"):
                    kpi("Apogee", f"{summary['apogee_m']:.0f}", "m")
                    kpi("Time to apogee", f"{summary['t_apogee']:.1f}", "s")
                    kpi("Maximum Mach", f"{summary['max_mach']:.2f}")
                    kpi("Maximum dynamic pressure", f"{summary['max_q_pa']/1e3:.0f}", "kPa")
                    kpi("Lift-off mass", f"{summary['liftoff_mass']:.1f}", "kg")
                    if "rail_exit_speed" in summary:
                        kpi("Speed leaving the rail", f"{summary['rail_exit_speed']:.1f}", "m/s")
                    kpi("Static margin at lift-off", f"{summary['static_margin_0']:.2f}", "cal")
                flag_list(flags)
                down = [math.hypot(x, y) for x, y in zip(a["x"], a["y"])]
                f = go_.Figure(go_.Scatter(x=down, y=a["z"], name="trajectory"))
                f.update_layout(title="Altitude against downrange", xaxis_title="downrange (m)", yaxis_title="altitude (m)")
                plot(f)
                f2 = go_.Figure(go_.Scatter(x=a["t"], y=a["mach"], name="Mach", line=dict(color=C1, width=2)))
                f2.update_layout(title="Mach number", xaxis_title="t (s)", yaxis_title="Mach")
                plot(f2, 260, "flight_mach")
                f3 = go_.Figure(go_.Scatter(x=a["t"], y=[q / 1e3 for q in a["q"]], name="Dynamic pressure",
                                            line=dict(color=C2, width=2)))
                f3.update_layout(title="Dynamic pressure", xaxis_title="t (s)", yaxis_title="kPa")
                plot(f3, 260, "flight_q")
                hand_check_panel("flight", checks=checks, message=msg)


        await run_task(status, [go], "flying...", _flight, copy.deepcopy(state["data"]), then=draw)

    take.on_click(take_engine)
    go.on_click(fly)


# --- page -----------------------------------------------------------------------------------------------------------
def _initial(model, name):
    p = CONFIGS / f"{name}.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else {}


TAB_NAMES = ("Engine", "Heatmaps", "Compare", "Report", "Transient", "Sweep", "Study results", "Flight", "Verification")


def build():
    from bsep_sim.ui.heatmaps_tab import heatmaps_tab
    shared = {"engine": {"data": _initial(EngineConfig, DEFAULT_ENGINE)},
              "flight": {"data": _initial(FlightConfig, "flight_example")}, "kept": [], "on_result": []}
    ui.add_css(UI_CSS)
    ui.colors(**QUASAR)
    with ui.header().classes("items-baseline gap-3 py-2"):
        ui.label("BSEP-Sim").classes("text-lg font-semibold tracking-tight")
        ui.label("liquid rocket engine design and analysis").classes("text-xs opacity-70")
    with ui.tabs().classes("w-full").props("align=left dense no-caps active-color=primary indicator-color=primary") \
            as tabs:
        t = {n: ui.tab(n) for n in TAB_NAMES}
    shared["tabs"], shared["tab"] = tabs, t
    with ui.tab_panels(tabs, value=t["Engine"]).classes("w-full"):
        for name, fn in (("Engine", lambda: engine_tab(shared)), ("Heatmaps", lambda: heatmaps_tab(shared)),
                         ("Compare", lambda: compare_tab(shared)), ("Report", lambda: report_tab(shared)),
                         ("Transient", lambda: transient_tab(shared)), ("Sweep", lambda: sweep_tab(shared)),
                         ("Study results", results_tab), ("Flight", lambda: flight_tab(shared)),
                         ("Verification", verification_tab)):
            with ui.tab_panel(t[name]):
                fn()
    ui.label("Every number traces to a cited model page (mkdocs wiki). Flags: red = constraint violated or no data. "
             "Amber = UNVALIDATED / extrapolated / not modelled.").classes("text-xs text-gray-500 mt-4")


def run(port=8080):
    from nicegui import app as ng_app
    RUNS.mkdir(exist_ok=True)
    ng_app.add_static_files("/runs", str(RUNS))
    ng_app.add_static_files("/cfdimg", str(ROOT / "docs" / "verification" / "img"))

    @ui.page("/")
    def index():
        build()
    ui.run(port=port, title="BSEP-Sim", reload=False, show=False)
