# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Heatmaps tab: pictures of the last Engine-tab run (gas flow, whole engine, wall cross-section, 3-D wall, CFD gallery)."""
from __future__ import annotations

import base64
import multiprocessing as mp

from nicegui import app as ng_app
from nicegui import ui

from bsep_sim.ui import heatmaps as hm
from bsep_sim.ui import wallcell
from bsep_sim.ui.theme import NOTE
from bsep_sim.ui.common import Status, hand_check_panel, kpi, plot, run_task, short_error

INVISCID_NOTE = ("Inviscid solver: it gives the gas core and the shock diamonds; wall heat flux and boundary layers are outside it.")
NEED_RUN = "Run the Engine tab first (Analyse); the pictures here are made from its last result."
NEED_COOLING = "This run has no cooling result: add a cooling circuit on the Engine tab and analyse again."

_manager = None


def _progress_store():
    """A dict proxy a worker process can write to (the solver reports progress from the process pool)."""
    global _manager
    if _manager is None:
        _manager = mp.Manager()
        ng_app.on_shutdown(_manager.shutdown)
    return _manager.dict(frac=0.0, msg="starting")


class Progress:
    def __init__(self, store):
        self.store = store

    def __call__(self, frac=None, msg=""):
        if frac is not None:
            self.store["frac"] = float(frac)
        if msg:
            self.store["msg"] = str(msg)


def _solve_flow(res, plume, quality, store):
    import warnings
    warnings.filterwarnings("ignore")
    return hm.solve_flow(res, plume, quality, Progress(store))


def _solve_wall(res, x_mm, n):
    return wallcell.solve_station(res, x_mm, n)


def png_download(name, png):
    ui.download.content(png, name, "image/png")


def heatmaps_tab(shared):
    st = dict(flow={}, grid={}, res=None, wall_busy=False, wall_pending=False)
    banner = ui.label(NEED_RUN).classes("text-sm text-gray-600")
    with ui.tabs().props("dense no-caps align=left active-color=primary indicator-color=primary").classes("w-full") as sub:
        names = ("Gas flow", "Whole engine", "Wall section", "3-D wall", "CFD gallery")
        t = {n: ui.tab(n) for n in names}
    redraw = []

    with ui.tab_panels(sub, value=t["Gas flow"]).classes("w-full"):
        with ui.tab_panel(t["Gas flow"]):
            flow_panel(st, redraw)
        with ui.tab_panel(t["Whole engine"]):
            engine_panel(st, redraw)
        with ui.tab_panel(t["Wall section"]):
            wall_panel(st, redraw)
        with ui.tab_panel(t["3-D wall"]):
            surface_panel(st, redraw)
        with ui.tab_panel(t["CFD gallery"]):
            gallery_panel()

    def on_result(res):
        st["res"], st["flow"], st["grid"] = res, {}, {}
        banner.text = f"Showing the last Engine-tab run: {res.config.name}, heat load: {getattr(res, 'gas_side_label', 'Bartz as published')}."
        for fn in redraw:
            fn()

    shared["on_result"].append(on_result)
    if shared["engine"].get("res") is not None:
        on_result(shared["engine"]["res"])


# --- a. gas flow ---------------------------------------------------------------------------------------------------
def flow_panel(st, redraw):
    ui.label("Axisymmetric gas flow of the last run from the 2-D Euler solver, mirrored about the axis. " + INVISCID_NOTE) \
        .classes("text-sm text-gray-600")
    with ui.row().classes("items-center gap-4"):
        qsel = ui.toggle({k: v[0] for k, v in hm.QUANTITIES.items()}, value="mach").props("dense no-caps")
        plume = ui.switch("Include the exhaust plume")
        quality = ui.toggle({"fast": "Fast", "fine": "Fine (slower)"}, value="fast").props("dense no-caps")
        go = ui.button("Solve", icon="play_arrow")
    prog = ui.linear_progress(value=0, show_value=False).classes("w-full")
    prog.set_visibility(False)
    status = Status()
    box = ui.column().classes("w-full")

    def key():
        return hm.flow_key(st["res"], plume.value, quality.value)

    def draw(*_):
        box.clear()
        res = st["res"]
        if res is None:
            status.ok(NEED_RUN)
            return
        field = st["flow"].get(key())
        if field is None:
            status.ok("Press Solve for these switches (solutions are kept, so switching back is instant).")
            return
        gk = (key(), qsel.value)
        try:
            if gk not in st["grid"]:
                st["grid"][gk] = hm.flow_grid(field, qsel.value)
            fig = hm.flow_figure(st["grid"][gk], res.contour)
        except Exception as ex:
            status.error(short_error(ex))
            return
        with box:
            with ui.row().classes("gap-2 flex-wrap"):
                for lab, val, unit, col, hint in hm.flow_kpis(field, res):
                    kpi(lab, val, unit, col, hint)
            plot(fig, name=f"gas_flow_{qsel.value}", layout=False)
            for f_ in field.flags:
                ui.label(str(f_)).classes("text-xs text-gray-600")
            hand_check_panel("flow_field", field, res)

    qsel.on_value_change(draw)
    plume.on_value_change(draw)
    quality.on_value_change(draw)
    redraw.append(draw)

    async def solve():
        res = st["res"]
        if res is None:
            status.error(NEED_RUN)
            return
        k = key()
        store = _progress_store()
        prog.set_visibility(True)
        prog.value = 0

        def tick():
            prog.value = float(store.get("frac", 0.0))
            status.busy(f"solving: {store.get('msg', '')}")
        timer = ui.timer(0.3, tick)

        def done(field):
            st["flow"][k] = field
            draw()
        try:
            await run_task(status, [go], "solving the gas flow...", _solve_flow, res, plume.value, quality.value, store,
                           then=done)
        finally:
            timer.cancel()
            prog.set_visibility(False)
        if k in st["flow"]:
            status.ok(f"done in {st['flow'][k].summary.get('seconds', 0):.1f} s of solver time")

    go.on_click(solve)


# --- b. whole engine -----------------------------------------------------------------------------------------------
def engine_panel(st, redraw):
    ui.label("Half-section of the whole engine in one picture: gas core, liner from the hot-face to the coolant-face "
             "temperature, coolant channel at the coolant bulk temperature, closeout in grey. Layers are true scale "
             "unless exaggerated.").classes("text-sm text-gray-600")
    with ui.row().classes("items-center gap-4"):
        ex = ui.toggle({1: "True scale", 5: "Wall x5", 10: "Wall x10", 20: "Wall x20"}, value=10).props("dense no-caps")
        gas = ui.switch("Show gas core", value=True)
    status = Status()
    box = ui.column().classes("w-full")

    def draw(*_):
        box.clear()
        res = st["res"]
        if res is None:
            status.ok(NEED_RUN)
            return
        try:
            g = hm.engine_section(res, exaggerate=ex.value, show_gas=gas.value)
            fig = hm.section_figure(g)
        except Exception as e:
            status.error(short_error(e))
            return
        status.ok("")
        with box:
            plot(fig, name="engine_temperature", layout=False)
            note = ("Gas core is the 1-D isentropic static temperature on the throat-area-ratio line; the liner is a "
                    "linear profile between the 1-D march's hot-face and coolant-face temperatures; the channel is at the "
                    "coolant bulk temperature (ribs not drawn). The closeout is grey because the steady march has no closeout "
                    "temperature (see the Wall section tab for the 2-D field)"
                    + (f"; its {g['closeout_mm']:.1f} mm thickness is the Wall-section assumption and is absent from the config."
                       if g["closeout_assumed"] else "."))
            ui.label(note).classes("text-xs text-gray-600")
            ui.label("Grey: closeout. Light grey: wall outside the cooled span.").classes("text-xs text-gray-600")

    ex.on_value_change(draw)
    gas.on_value_change(draw)
    redraw.append(draw)


# --- c. wall cross-section ----------------------------------------------------------------------------------------------
def wall_panel(st, redraw):
    ui.label("2-D finite-element temperature and stress of one repeated channel cell at a station (the solvers of "
             "tools/verify_wall2d.py and tools/verify_wall_fea.py). Move the slider, the solve runs when you stop.") \
        .classes("text-sm text-gray-600")
    with ui.row().classes("items-center gap-4 w-full"):
        sl = ui.slider(min=-100, max=100, step=0.5, value=0).props("label-always").classes("w-[420px]")
        ui.label("station, x from throat (mm)").classes("text-xs text-gray-500")
        nsel = ui.toggle({3: "3 channels", 4: "4 channels"}, value=3).props("dense no-caps")
        b_peak = ui.button("Peak heat flux", icon="local_fire_department").props("flat dense")
        b_ch = ui.button("Chamber end", icon="first_page").props("flat dense")
        b_ex = ui.button("Exit end", icon="last_page").props("flat dense")
    status = Status()
    box = ui.column().classes("w-full")

    def setup():
        res = st["res"]
        if res is None or res.regen is None:
            return False
        a = res.regen.arrays()
        sl.props(f"min={a['x'].min() * 1e3:.3f} max={a['x'].max() * 1e3:.3f}")
        return True

    def initial(*_):
        box.clear()
        res = st["res"]
        if res is None:
            status.ok(NEED_RUN)
            return
        if not setup():
            status.error(NEED_COOLING)
            return
        a = res.regen.arrays()
        sl.value = round(float(a["x"][a["q"].argmax()]) * 1e3, 1)
        st["wall_pending"] = True

    def jump(which):
        res = st["res"]
        if res is None or res.regen is None:
            status.error(NEED_RUN)
            return
        a = res.regen.arrays()
        v = {"peak": a["x"][a["q"].argmax()], "min": a["x"].min(), "max": a["x"].max()}[which]
        sl.value = round(float(v) * 1e3, 1)
        st["wall_pending"] = True

    b_peak.on_click(lambda: jump("peak"))
    b_ch.on_click(lambda: jump("min"))
    b_ex.on_click(lambda: jump("max"))
    sl.on_value_change(lambda _: st.update(wall_pending=True))
    nsel.on_value_change(lambda _: st.update(wall_pending=True))

    def show(d):
        box.clear()
        res = st["res"]
        cool = res.config.cooling[0]
        with box:
            f = d["fe"]
            with ui.row().classes("gap-2 flex-wrap"):
                kpi("Station", f"{d['x_mm']:.1f}", "mm from throat")
                kpi("Hot-wall max, 2-D", f"{f['T_wg_max']:.0f}", "K", hint=f"1-D march {d['march_T_wg']:.0f} K")
                kpi("Hot wall over channel / over rib", f"{f['T_wg_at_channel']:.0f} / {f['T_wg_at_rib']:.0f}", "K")
                kpi("Channel", f"{d['w'] * 1e3:.2f} x {d['h'] * 1e3:.2f}", "mm", hint=f"rib {d['b'] * 1e3:.2f}, liner {d['t'] * 1e3:.2f}")
                kpi("Coolant", f"{d['T_b']:.0f}", "K", hint=f"{d['p_cool'] / 1e5:.0f} bar")
            src = "data:image/png;base64," + base64.b64encode(d["png"]).decode()
            ui.element("img").props(f'src="{src}"').classes("w-full max-w-[1100px]")
            ui.button("Download PNG", icon="download",
                      on_click=lambda: png_download(f"wall_section_{d['x_mm']:.0f}mm.png", d["png"])).props("flat dense")
            rows = [dict(point=p["point"], T=f"{p['T']:.0f}", hoop=f"{p.get('hoop', float('nan')):.0f}",
                         vm=f"{p.get('vm', float('nan')):.0f}", sf=("beyond data" if p.get("beyond") else "" if p.get("sf") is None else f"{p['sf']:.2f}"))
                    for p in d["points"]]
            cols = [{"name": c, "label": l, "field": c, "align": "left"} for c, l in
                    (("point", "Point"), ("T", "Temperature (K)"), ("hoop", "Hoop stress (MPa)"),
                     ("vm", "von Mises (MPa)"), ("sf", "Yield safety factor"))]
            if d["stress"] is None:
                cols = cols[:2]
                ui.label(d.get("stress_note") or "Stress not solved for this liner.").classes("text-sm")
            ui.table(columns=cols, rows=rows).props("dense").classes("w-full max-w-[900px]")
            notes = ["Planar half pitch cut normal to the channel, mirrored and repeated; liner curvature is not represented.",
                     "Closeout "
                     + (f"{d['closeout'] * 1e3:.1f} mm is assumed (structures.closeout_thickness not set)." if d["closeout_assumed"]
                        else f"{d['closeout'] * 1e3:.1f} mm from the config.")
                     + " Rib tip modelled as a cooled closeout, outer face adiabatic."]
            if wallcell.printed_differs(cool):
                notes.append("Dashed white line: the true printed channel shape (teardrop roof "
                             f"{cool.roof_gable_deg:g} deg, corner radius {cool.corner_fillet * 1e3:g} mm). The fields are solved "
                             "for the plain rectangle of the same width and height: the wall solvers keep the rectangle.")
            if d["stress"] is not None:
                s = d["stress"]
                notes.append(f"Stress: elastic, generalized plane strain; {s['tensile']} strength, {s['modulus']} modulus, "
                             f"{s['expansion']} expansion; coolant minus gas pressure {s['dp_bar']:.0f} bar. First-yield screen "
                             "only (no life result); corner values are singular and read a quarter liner thickness away.")
            if d["stress"] is not None and any(p.get("beyond") for p in d["points"]):
                notes.append(f"Points hotter than {d['stress']['T_end']:.0f} K are beyond the strength data: their stress "
                             "is an extrapolation and no safety factor is given.")
            for n in notes:
                ui.label(n).classes("text-xs text-gray-600")

    async def tick():
        if not st["wall_pending"] or st["wall_busy"] or st["res"] is None or st["res"].regen is None:
            return
        st["wall_pending"] = False
        st["wall_busy"] = True
        try:
            await run_task(status, [b_peak, b_ch, b_ex], "solving the 2-D wall cell...", _solve_wall, st["res"],
                           float(sl.value), int(nsel.value), then=show)
        finally:
            st["wall_busy"] = False

    ui.timer(0.5, tick)
    redraw.append(initial)


# --- d. 3-D wall -----------------------------------------------------------------------------------------------
def surface_panel(st, redraw):
    ui.label("The hot-wall surface coloured by the 1-D march result, with the helical coolant channels traced on it. "
             "Drag to rotate, scroll to zoom. The colour does not vary around the circumference (the march is axisymmetric).") \
        .classes("text-sm text-gray-600")
    q = ui.toggle({k: v[0] for k, v in hm.SURF.items()}, value="T_wg").props("dense no-caps")
    status = Status()
    box = ui.column().classes("w-full")

    def draw(*_):
        box.clear()
        res = st["res"]
        if res is None:
            status.ok(NEED_RUN)
            return
        try:
            fig = hm.surface_figure(res, q.value)
        except Exception as ex:
            status.error(short_error(ex))
            return
        status.ok("")
        with box:
            plot(fig, name=f"wall_3d_{q.value}", layout=False)

    q.on_value_change(draw)
    redraw.append(draw)


# --- e. gallery --------------------------------------------------------------------------------------------------
def gallery_panel():
    groups = hm.gallery()
    ui.label("Real OpenFOAM results from the verification pages, as produced (not BSEP-Sim's fast solver). "
             "Click a picture to open it full size.").classes("text-sm text-gray-600")
    if not groups:
        ui.label("No pictures found in docs/verification/img.").classes("text-sm text-negative")
    for title, page, items, withdrawn in groups:
        ui.label(title).classes("text-base font-semibold mt-3")
        ui.label(f"Documentation: docs/verification/{page}. Each picture is a full CFD result.").classes(NOTE)
        if withdrawn:
            ui.label(f"{hm.WITHDRAWN_TAG}: {withdrawn}").classes("text-sm text-negative")
        with ui.row().classes("gap-3 items-start"):
            for url, cap in items:
                with ui.card().classes("p-2 w-[calc(50%-0.75rem)] min-w-[420px]").props("flat bordered"):
                    if withdrawn:
                        ui.badge(hm.WITHDRAWN_TAG, color="negative")
                    with ui.link(target=url, new_tab=True):
                        ui.element("img").props(f'src="{url}" loading=lazy').classes("w-full")
                    ui.label(cap).classes("text-xs")
