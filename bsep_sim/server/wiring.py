# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Server side of the wiring round: materials, propellant state, sensitivity, presets, datasheet, contour and as-built files.

Everything here calls an existing backend function and reshapes its output for the app; no physics is added. Tasks follow the
tier3 convention `fn(cfg, params, ctx) -> dict`; routes are added by `add_routes`."""
from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path

from fastapi import Request

from bsep_sim.engine import analysis as an
from bsep_sim.server import inputs

UPLOAD_KINDS = {"contour": (".csv", ".dxf"), "hardware": (".yaml",), "stl": (".stl",)}
KIND_MAX = {"stl": 400}                 # MB, 20 for the others
HW_SUFFIX = ".hardware.yaml"
ROOM_ONLY_NOTE = ("Conductivity for this condition is held at room temperature only (Wiedemann-Franz, or a single measured value): "
                  "it is used at every wall temperature, so hot-wall results for this alloy are screening values.")
ALSI_NOTE = ("AlSi10Mg: strength falls steeply with temperature (stress-relieved UTS 280 MPa at room temperature, 34 MPa at 450 C, "
             "Materials 2022) and no held table covers the wall temperatures of a regenerative jacket. Treat any result as a screen.")
AL_OXYGEN = ("Aluminium alloys burn in gaseous oxygen. A LOx-wetted aluminium part is an ignition hazard. This app does not offer "
             "titanium for the same reason.")


def _data():
    return inputs.DATA


# --- materials ----------------------------------------------------------------------------------------------------------
def materials():
    from bsep_sim.materials import registry as rg
    out = []
    for n in rg.NAMES:
        m = rg.get(n)
        miss_s, miss_t = m.missing(rg.STRUCTURAL_REQUIRED), m.missing(rg.TRANSIENT_REQUIRED)
        k = m.props.get("k")
        spans = []
        for p, pr in m.props.items():
            lo, hi = pr.span
            spans.append(dict(prop=p, unit=pr.unit, T_lo=lo, T_hi=hi, n=len(pr.T), how=pr.how, condition=pr.condition, source=pr.source,
                              borrowed=pr.borrowed or ""))
        out.append(dict(
            name=n, description=m.description, legacy=bool(m.legacy),
            thermal_complete=not m.missing(("k", "rho", "cp")), thermal_missing=m.missing(("k", "rho", "cp")),
            structural_complete=not miss_s, structural_missing=miss_s, transient_missing=miss_t,
            borrowed=m.borrowed(), T_wg_limit=m.T_wg_limit, T_wg_limit_basis=m.T_wg_limit_basis, T_wg_caution=m.T_wg_caution,
            T_melt=m.T_melt, T_melt_kind=m.T_melt_kind, oxygen_note=m.oxygen_note,
            k_room_only=bool(k is not None and k.span[1] - k.span[0] < 50.0),
            aluminium=n.startswith("AlSi10Mg"), props=spans))
    return dict(materials=out, room_only_note=ROOM_ONLY_NOTE, alsi_note=ALSI_NOTE, aluminium_oxygen=AL_OXYGEN, titanium="not offered: ignition hazard in oxygen")


# --- N2O state ----------------------------------------------------------------------------------------------------------
def n2o_state(T):
    from bsep_sim.props import n2o
    if not 182.4 < T < 309.52:
        raise inputs.InputError([dict(path="T", message="N2O liquid: 182.4 K (triple point) < T < 309.52 K (critical)")])
    ps = n2o.psat(T)
    return dict(T=T, p_sat=ps, rho_liquid=n2o.liquid(T, ps).rho, T_reduced=T / n2o.T_CRIT, T_crit=n2o.T_CRIT)


# --- sensitivity --------------------------------------------------------------------------------------------------------
def sensitivity_meta():
    from bsep_sim.optimise import metrics as mt
    from bsep_sim.optimise import sensitivity as sv
    outs = []
    for n in sv.DEFAULT_OUTPUTS:
        try:
            m = mt.get(n)
            outs.append(dict(name=n, label=m.label, unit=m.unit))
        except Exception:  # noqa: BLE001  a default that this build does not know is left out
            continue
    return dict(inputs=[dict(name=i.name, label=i.label, unit=i.unit, note=i.note, integer=i.integer, absolute_step=i.absolute_step, can_state_error=not i.integer and i.name != "gas_scale") for i in sv.INPUTS.values()],
                default_inputs=list(sv.DEFAULT_INPUTS), default_outputs=[o["name"] for o in outs], outputs=outs, label=sv.LABEL)


def sensitivity(cfg, p, ctx):
    from bsep_sim.optimise import sensitivity as sv
    ins = p.get("inputs") or list(sv.DEFAULT_INPUTS)
    if not isinstance(ins, list) or not 1 <= len(ins) <= len(sv.INPUTS) or not all(isinstance(x, str) for x in ins):
        raise inputs.InputError([dict(path="inputs", message="a list of 1 or more input names, optionally name=step")])
    outs = p.get("outputs") or None
    if outs is not None and (not isinstance(outs, list) or not 1 <= len(outs) <= 12):
        raise inputs.InputError([dict(path="outputs", message="1 to 12 output names")])
    step = p.get("step", 0.05)
    if p.get("stations") is not None and not (isinstance(p["stations"], int) and inputs.STATIONS[0] <= p["stations"] <= inputs.STATIONS[1]):
        raise inputs.InputError([dict(path="stations", message=f"a whole number from {inputs.STATIONS[0]} to {inputs.STATIONS[1]}")])
    n_jobs = 1 + 2 * len(ins)
    ctx.own_progress()
    ctx.progress(0.02, f"at least {n_jobs} analyses, one input at a time")

    def prog(done, total):
        ctx.check()
        ctx.progress(0.03 + 0.95 * done / total, f"analysis {done} of {total}")

    try:
        r = sv.sensitivity(cfg, inputs=ins, step=step, outputs=outs, ipa_table=bool(p.get("ipa_table", False)), workers=1, progress=prog, ranges=bool(p.get("ranges", False)), stations=p.get("stations"))
    except ValueError as e:
        raise inputs.InputError([dict(path="inputs", message=str(e))]) from e
    d = r.to_dict()
    d["task"] = "sensitivity"
    d["tornado"] = {o: [x["input"] for x in r.tornado(o)] for o in r.outputs}
    d["stated"] = {o: [x["input"] for x in r.tornado(o, True)] for o in r.outputs}
    if r.ranges is not None:
        from bsep_sim.optimise import uncertainty
        d["uncertainty"] = uncertainty.combine(r)
    return d


def _names(p, k, most):
    v = p.get(k) or None
    if v is not None and (not isinstance(v, list) or not 1 <= len(v) <= most or not all(isinstance(x, str) for x in v)):
        raise inputs.InputError([dict(path=k, message=f"1 to {most} names")])
    return v


def _whole(p, k, lo, hi, default=None):
    v = p.get(k, default)
    if v is not None and (isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi):
        raise inputs.InputError([dict(path=k, message=f"a whole number from {lo} to {hi}")])
    return v


def _steps(ctx):
    ctx.own_progress()

    def prog(done, total):
        ctx.check()
        ctx.progress(0.02 + 0.96 * done / total, f"analysis {done} of {total}")
    return prog


def global_sensitivity(cfg, p, ctx):
    from bsep_sim.optimise import global_sens as gs
    try:
        if p.get("list"):                                    # the inputs that a run would move, without running it
            sel, held = gs.spans(cfg)
            return dict(task="global_sensitivity", held=held, inputs=[dict(name=s["inp"].name, label=s["inp"].label, unit=s["inp"].unit, lo=s["range"].lo, hi=s["range"].hi,
                                                                          source=s["range"].source, note=s["range"].note) for s in sel])
        r = gs.analyse(cfg, p.get("method", "morris"), n=_whole(p, "n", 2, 256), inputs=_names(p, "inputs", gs.MAX_CORNERS), outputs=_names(p, "outputs", 8), workers=1,
                       stations=_whole(p, "stations", *inputs.STATIONS, default=40), progress=_steps(ctx))
    except ValueError as e:
        raise inputs.InputError([dict(path="inputs", message=str(e))]) from e
    d = r.to_dict()
    for x in d["rows"]:
        x.update({k: None for k, v in x.items() if isinstance(v, float) and v != v})
    return dict(task="global_sensitivity", order={o: [x["input"] for x in r.of(o)] for o in r.outputs}, **d)


def surrogate(cfg, p, ctx):
    """Without `model`: make a surface over `ranges` {input: [low, high]}. With `model` (what this task gave before) and `at`: read it."""
    from bsep_sim.optimise import surrogate as su
    from bsep_sim.server.compute import merged_limits
    top = (merged_limits(None, cfg).get("T_wg_max") or {}).get("max")
    try:
        if p.get("model"):
            s = p["model"]
            su.check(s, cfg)
            return dict(task="surrogate", answer=su.ask(s, {k: float(v) for k, v in (p.get("at") or {}).items()}, top))
        rg = p.get("ranges")
        if not isinstance(rg, dict) or not all(isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) for x in v) for v in rg.values()):
            raise ValueError("give a low and a high value for each input")
        s = su.build(cfg, {k: (float(a), float(b)) for k, (a, b) in rg.items()}, n=_whole(p, "n", 5, 200), holdout=_whole(p, "holdout", 5, 100, 40), stations=_whole(p, "stations", *inputs.STATIONS),
                     workers=1, progress=_steps(ctx))
    except (ValueError, KeyError, TypeError) as e:
        raise inputs.InputError([dict(path="ranges", message=str(e) if isinstance(e, ValueError) else "the surface cannot be read. Make it again")]) from e
    return dict(task="surrogate", model=s, answer=su.ask(s, {i["name"]: min(max(i["x0"], i["lo"]), i["hi"]) for i in s["inputs"]}, top))


# --- presets ------------------------------------------------------------------------------------------------------------
def resize(cfg, p, ctx):
    from bsep_sim.engine import presets as ps
    th, pc = p.get("thrust"), p.get("pc")
    for k, v in (("thrust", th), ("pc", pc)):
        if v is not None and not (isinstance(v, (int, float)) and v > 0):
            raise inputs.InputError([dict(path=k, message="a number above zero")])
    ctx.progress(0.1, "solving the sizing chain for the new thrust and chamber pressure")
    try:
        r = ps.resize_only(cfg, thrust=th, pc=pc, channel_rule=p.get("channel_rule", "geometric"), name=p.get("name") or None)
    except ValueError as e:
        raise inputs.InputError([dict(path="channel_rule", message=str(e))]) from e
    return dict(task="resize", rule=r.rule, rules=ps.RULES, factor=r.factor, d_t_old=r.d_t_old, d_t_new=r.d_t_new, thrust_old=r.thrust_old, thrust_new=r.thrust_new,
                pc_old=r.pc_old, pc_new=r.pc_new, mdot_old=r.mdot_old, mdot_new=r.mdot_new,
                rows=[dict(field=a, old=b, new=c, rule=d) for a, b, c, d in r.rows], kept=list(ps.KEPT), held=list(ps.HELD_ABSOLUTE),
                config=json.loads(r.config.model_dump_json(exclude_none=True)))


def reuse_injector(cfg, p, ctx):
    from pydantic import ValidationError
    from bsep_sim.engine import offdesign as od
    from bsep_sim.engine import presets as ps
    try:
        S = od.FireSetting.model_validate(p.get("setting") or {})
    except ValidationError as e:
        raise inputs.InputError([dict(path=".".join(str(a) for a in x["loc"]) or "setting", message=x["msg"].removeprefix("Value error, ")) for x in e.errors()]) from e
    into = None
    if p.get("into"):
        from bsep_sim.engine.config import EngineConfig
        into = EngineConfig.model_validate(p["into"])
    ctx.progress(0.1, "holding the injector flow area and predicting the fire")
    try:
        pred, hw, notes = ps.reuse_injector(cfg, S, into=into, fast=bool(p.get("fast", False)))
    except ValueError as e:
        raise inputs.InputError([dict(path="setting", message=str(e))]) from e
    ef, eo = hw.effective_cda("fuel"), hw.effective_cda("ox")
    return dict(task="fire", hardware=hw.name, reuse=dict(notes=notes, cda_fuel=ef[0], cda_fuel_note=ef[1], cda_ox=eo[0], cda_ox_note=eo[1]), **pred.to_dict())


# --- datasheet ----------------------------------------------------------------------------------------------------------
def datasheet(cfg, p, ctx):
    from bsep_sim.report import datasheet as ds
    ctx.own_progress()
    ctx.progress(0.05, "analysis")
    res = an.analyze(cfg)
    bare = None
    if cfg.deposit is not None and cfg.cooling is not None:
        ctx.progress(0.35, "bare-wall analysis (no silica layer)")
        ctx.check()
        bare = ds._bare_job(cfg)
    ctx.progress(0.55, "hand calculations and checks")
    ctx.check()
    d = ds.build(cfg, res=res, bare=bare, progress=lambda s: ctx.check())
    ctx.progress(0.8, "drawings")
    svgs = ds.svg_figures(d)
    name = re.sub(r"[^A-Za-z0-9._-]", "_", cfg.name)[:60]
    stem = inputs.RUNS / f"{name}_datasheet"
    files = {}
    if p.get("write", True):
        ctx.progress(0.9, "writing PDF and HTML")
        paths = ds.write(d, stem)
        files = {k: str(Path(v).relative_to(inputs.RUNS)) for k, v in paths.items()}
    return dict(task="datasheet", name=cfg.name, created=d.created, rows=[dict(group=r.group, quantity=r.quantity, value=r.value, status=r.status, limit=r.limit,
                check=r.check, source=r.source, rank=r.rank, engine=r.engine) for r in d.rows], notes=ds.caveats(d), legend=ds.LEGEND, figures=svgs, files=files,
                status_class=ds.STATUS_CLASS, check_class=ds.CHECK_CLASS)


def safety_case(cfg, p, ctx):
    """The design checks sorted by what is open (report/safety_case.py), as rows and as files."""
    from bsep_sim.report import safety_case as sc
    ctx.own_progress()
    s = sc.build(cfg, quick=not p.get("full", False), workers=1, progress=lambda t: (ctx.check(), ctx.progress(None, t)))
    out = inputs.RUNS / (re.sub(r"[^A-Za-z0-9._-]", "_", cfg.name)[:60] + "_safety_case")
    paths = sc.write(s, out)
    return dict(sc.to_dict(s), task="safety_case", full=bool(p.get("full", False)), files={k: str(Path(v).relative_to(inputs.RUNS)) for k, v in paths.items()})


# --- contour and as-built hardware --------------------------------------------------------------------------------------
def _upload_dir(kind):
    d = _data() / "uploads" / kind
    return d


def upload_path(kind, name):
    """A file under data/uploads/<kind>/ from its bare file name."""
    if kind not in UPLOAD_KINDS:
        raise inputs.InputError([dict(path="kind", message=f"one of {sorted(UPLOAD_KINDS)}")])
    base = Path(str(name or "")).name
    d = _upload_dir(kind)
    f = (d / base).resolve()
    if d.resolve() not in f.parents or not f.is_file():
        raise inputs.InputError([dict(path="file", message=f"no uploaded {kind} file {name!r}")])
    return f


def save_upload_kind(kind, name, data):
    if kind not in UPLOAD_KINDS:
        raise inputs.InputError([dict(path="kind", message=f"one of {sorted(UPLOAD_KINDS)}")])
    base = re.sub(r"[^A-Za-z0-9._-]", "_", str(name or "").replace("\\", "/").split("/")[-1]).lstrip(".")
    if not base or not base.lower().endswith(UPLOAD_KINDS[kind]):
        raise inputs.InputError([dict(path="name", message="a " + " or ".join(UPLOAD_KINDS[kind]) + " file")])
    if not data:
        raise inputs.InputError([dict(path="body", message="the file is empty")])
    if len(data) > KIND_MAX.get(kind, 20) * 2 ** 20:
        raise inputs.InputError([dict(path="body", message=f"larger than {KIND_MAX.get(kind, 20)} MB")])
    d = _upload_dir(kind)
    d.mkdir(parents=True, exist_ok=True)
    p = (d / base).resolve()
    if d.resolve() not in p.parents:
        raise inputs.InputError([dict(path="name", message="path outside the allowed folder")])
    i = 1
    while p.exists():
        stem, ext = base.rsplit(".", 1)
        p = d / f"{stem}_{i}.{ext}"
        i += 1
    p.write_bytes(data)
    return dict(kind=kind, name=p.name, bytes=len(data), path=str(p.relative_to(_data().parent)).replace("\\", "/"))


def list_uploads(kind):
    d = _upload_dir(kind)
    return dict(kind=kind, files=sorted(f.name for f in d.glob("*") if f.is_file() and not f.name.startswith(".")) if d.is_dir() else [])


def trash_upload(kind, name):
    """Move an uploaded file to data/uploads/.trash (never erased)."""
    import time
    f = upload_path(kind, name)
    t = _data() / "uploads" / ".trash"
    t.mkdir(parents=True, exist_ok=True)
    dst = t / f"{kind}.{f.name}"
    if dst.exists():
        dst = t / f"{kind}.{int(time.time() * 1000)}.{f.name}"
    f.rename(dst)
    return dict(kind=kind, name=f.name, trashed=True, token=dst.name)


def contour_import(cfg, p, ctx):
    from bsep_sim.engine.hardware import import_contour, read_contour_file
    f = upload_path("contour", p.get("file"))
    unit = p.get("unit", "mm" if f.suffix.lower() == ".csv" else "auto")
    if unit not in ("m", "mm", "in", "auto"):
        raise inputs.InputError([dict(path="unit", message="one of m, mm, in, auto")])
    kw = {}
    if f.suffix.lower() == ".dxf":
        if p.get("layer"):
            kw["layer"] = str(p["layer"])
        if p.get("axis") in ("x", "y"):
            kw["axis"] = p["axis"]
    try:
        xr = read_contour_file(f, unit, **kw)
        ch = import_contour(cfg, f, unit, **kw).chamber
    except ValueError as e:
        raise inputs.InputError([dict(path="file", message=str(e).replace(str(f), f.name))]) from e
    step = max(1, len(xr) // 400)
    return dict(task="contour_import", file=f.name, unit=unit, n=len(xr), x_mm=[float(a) * 1e3 for a in xr[::step, 0]], r_mm=[float(a) * 1e3 for a in xr[::step, 1]],
                r_t=ch.r_t, eps=ch.eps, contraction=ch.contraction, l_star=ch.l_star, length=float(xr[-1, 0] - xr[0, 0]),
                chamber=ch.model_dump(mode="json", exclude_none=True),
                note="The imported contour replaces the designed one for this hardware. The throat, area ratio, contraction and L* shown are read from the table.")


def _hw_file(name, must=True):
    inputs.safe_name(name)
    f = _upload_dir("hardware") / (name + HW_SUFFIX)
    if must and not f.is_file():
        raise inputs.InputError([dict(path="name", message=f"no saved hardware file {name!r}")])
    return f


def hardware_names():
    d = _upload_dir("hardware")
    return [("upload:" + f.name[:-len(HW_SUFFIX)]) for f in sorted(d.glob("*" + HW_SUFFIX)) if not f.name.startswith(".")] if d.is_dir() else []


def hardware_path(name):
    """A hardware file named 'upload:<name>' (made in the app) as a path, or None for a name from configs/hardware."""
    if str(name).startswith("upload:"):
        return _hw_file(str(name)[7:])
    return None


def hardware_get(cfg, p, ctx):
    from bsep_sim.engine import hardware as hw
    name = str(p.get("name") or "")
    f = _hw_file(name[7:] if name.startswith("upload:") else name) if name.startswith("upload:") else inputs.safe_child(inputs.CONFIGS / "hardware", name, suffix=HW_SUFFIX)
    if not f.is_file():
        raise inputs.InputError([dict(path="name", message=f"no hardware file {name!r}")])
    h = hw.Hardware.load(f)
    return dict(task="hardware_get", name=name, hardware=h.name, as_built=json.loads(h.as_built.model_dump_json()), frozen_from=h.frozen_from, notes=h.notes,
                throat_basis=h.throat_basis, r_t=h.r_t, flags=h.old_n2o_area(), has_contour=h.config.chamber.contour_xr is not None)


def _opt(v, scale=1.0):
    if v is None or v == "":
        return None
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
        raise inputs.InputError([dict(path="as_built", message=f"{v!r} is not a number")])
    return float(v) * scale


def hardware_save(cfg, p, ctx):
    """Freeze the design (or a design with an imported contour) as hardware, set its as-built block from the form, save it under
    data/uploads/hardware/<name>.hardware.yaml. p.as_built is in SI (m, m2). Re-saving a name replaces the as-built block of the
    stored file when p.update is set, so the design is not frozen again."""
    from pydantic import ValidationError
    from bsep_sim.engine import hardware as hw
    name = str(p.get("name") or "")
    inputs.safe_name(name)
    ab = p.get("as_built") or {}
    if not isinstance(ab, dict):
        raise inputs.InputError([dict(path="as_built", message="an object")])
    kw = {}
    try:
        for k in ("throat_diameter", "wall_thickness", "channel_width", "channel_height", "roughness_ra"):
            if ab.get(k) not in (None, ""):
                kw[k] = [(_opt(x), _opt(v)) for x, v in ab[k]] if isinstance(ab[k], list) and k != "throat_diameter" else _opt(ab[k])
        for k in ("throat_source", "channel_source", "notes"):
            if ab.get(k):
                kw[k] = str(ab[k])[:300]
        for side in ("fuel", "ox"):
            v = ab.get(f"cda_{side}")
            if v not in (None, ""):
                kw[f"cda_{side}"] = hw.CdAValue(value=_opt(v), kind="measured", fluid=str(ab.get(f"cda_{side}_fluid") or "WATER").upper(),
                                                T=_opt(ab.get(f"cda_{side}_T")), source=str(ab.get(f"cda_{side}_source") or "entered in the app")[:300])
        if ab.get("cda_water_to_propellant") not in (None, ""):
            kw["cda_water_to_propellant"] = _opt(ab["cda_water_to_propellant"])
        built = hw.AsBuilt(**kw)
    except (ValidationError, ValueError) as e:
        msg = "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()) if hasattr(e, "errors") else str(e)
        raise inputs.InputError([dict(path="as_built", message=msg)]) from e
    f = _hw_file(name, must=False)
    if p.get("update") and f.is_file():
        ctx.progress(0.3, "updating the as-built block of the saved file")
        h = hw.Hardware.load(f).model_copy(update=dict(as_built=built))
    else:
        if f.is_file() and not p.get("overwrite"):
            raise inputs.InputError([dict(path="name", message=f"a hardware file called {name} already exists. Pick another name or update it")])
        ctx.progress(0.1, "freezing the design as hardware (one analysis)")
        cs = p.get("contour")
        cpath = upload_path("contour", cs["file"]) if isinstance(cs, dict) and cs.get("file") else None
        h = hw.freeze(cfg, name=name, contour_csv=cpath, contour_unit=(cs or {}).get("unit", "mm" if cpath and cpath.suffix.lower() == ".csv" else "auto") if cpath else "m",
                      as_built=built, notes=str(p.get("notes") or "")[:300])
        if cpath is not None:
            h = h.model_copy(update=dict(frozen_from=f"{h.frozen_from}; contour from {cpath.name}"))
    ctx.progress(0.95, "writing the file")
    f.parent.mkdir(parents=True, exist_ok=True)
    h.save(f)
    return dict(task="hardware_save", name="upload:" + name, path=str(f.relative_to(_data().parent)).replace("\\", "/"), throat_basis=h.throat_basis, flags=h.old_n2o_area(),
                notes=[h.effective_cda("fuel")[1], h.effective_cda("ox")[1]], has_contour=h.config.chamber.contour_xr is not None)


def print_fit(cfg, p, ctx):
    from bsep_sim.engine import print_limits as pl
    if not cfg.cooling:
        raise inputs.InputError([dict(path="cooling", message="the design has no cooling channels")])
    if not p.get("fit"):
        return dict(task="print_fit", check=pl.check(cfg))
    r = pl.fit(cfg)
    return dict(task="print_fit", check=r["before"], after=r["after"], ok=r["ok"], note=r["note"], changes=[dict(c, text=pl.say(c)) for c in r["changes"]])


def size_fit(cfg, p, ctx):
    from bsep_sim.engine import size_limits as sl
    r = sl.fit(cfg)
    if not r["rows"]:
        raise inputs.InputError([dict(path="limits", message="enter a throat, exit or length limit first")])
    return dict(task="size_fit", advice=sl.advice(r), **r)


def side_load(cfg, p, ctx):
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.nozzle import sideload
    res = analyze(cfg.model_copy(update=dict(cooling=None, losses=None, structures=None, transient=None, injector=None, injector_face=None)), run_regen=False)
    try:
        return dict(task="side_load", **sideload.start_ramp(res.contour, cfg.operating.pc, cfg.operating.p_amb, res.perf.gamma_chamber))
    except ValueError as e:
        raise inputs.InputError([dict(path="operating.pc", message=str(e))]) from e


def exhaust(cfg, p, ctx):
    from bsep_sim.nozzle import exhaust as ex
    num = lambda k: None if p.get(k) in (None, "") else float(p[k])
    try:
        plate = {k: num(k) for k in ("thickness", "k", "rho", "cp", "T_limit")}
        given = [v is not None for v in plate.values()]
        if any(given) and not all(given):
            raise ValueError("give all five plate values, or none")
        if num("distance") is None or num("angle_deg") is None:
            raise ValueError("give the distance and the angle of the plate")
        r = ex.analyse(cfg, distance=num("distance"), angle_deg=num("angle_deg"), shape=p.get("shape", "plate"), plate=plate if all(given) else None, target=num("target"))
    except (ValueError, TypeError) as e:
        raise inputs.InputError([dict(path="exhaust", message=str(e))]) from e
    return dict(task="exhaust", **r)


TASKS = dict(global_sensitivity=global_sensitivity, surrogate=surrogate, print_fit=print_fit, exhaust=exhaust, side_load=side_load, size_fit=size_fit, sensitivity=sensitivity, resize=resize, reuse_injector=reuse_injector, datasheet=datasheet, safety_case=safety_case, contour_import=contour_import,
             hardware_get=hardware_get, hardware_save=hardware_save)
DESCRIPTIONS = dict(sensitivity="what-if sensitivity: each input moved by a stated step, outputs read back", resize="resize only: new thrust or Pc, shape ratios kept",
                    reuse_injector="hold the injector flow area and predict a fire", datasheet="one-page datasheet with PDF and HTML", safety_case="the design checks sorted by what failed and what is open",
                    exhaust="exhaust on a deflector and plume radiation",
                    side_load="nozzle side load over a start, screen and ceiling",
                    global_sensitivity="Morris or Sobol sensitivity and the worst case over the ranges that have a source",
                    surrogate="fast what-if: a surface fitted to the cooling march, with its held-out error",
                    print_fit="cooling channels against the print limits of the design, and the change that meets them",
                    size_fit="thrust, area ratio and chamber pressure that meet the throat, exit and length limits",
                    contour_import="read an uploaded contour file (CSV or DXF)", hardware_get="as-built block of a saved hardware file",
                    hardware_save="freeze the design as hardware with as-built measurements and save it")


def add_routes(app, JSON, body):
    @app.get("/api/materials")
    async def get_materials():
        return JSON(materials())

    @app.get("/api/n2o")
    async def get_n2o(T: float):
        return JSON(n2o_state(T))

    @app.get("/api/studies/limits")
    async def get_study_limits():
        from bsep_sim.server.tier3 import STUDY_LIMITS
        return JSON(STUDY_LIMITS)

    @app.get("/api/sensitivity/meta")
    async def get_sens_meta():
        return JSON(sensitivity_meta())

    @app.post("/api/design-diff")
    async def design_diff(request: Request):
        """{a: config, b: config} -> the inputs that differ (report/diff.py)."""
        from bsep_sim.report import diff
        d, got = await body(request), []
        for k in ("a", "b"):
            cfg, errs = inputs.validate(d.get(k) or {})
            if cfg is None:
                raise inputs.InputError([dict(e, path=f"{k}.{e['path']}") for e in errs])
            got.append(cfg)
        return JSON(dict(rows=diff.changed(*got), n=len(diff.inputs(*got))))

    @app.post("/api/upload/{kind}")
    async def upload_kind(kind: str, request: Request, name: str = ""):
        return JSON(save_upload_kind(kind, name, await request.body()))

    @app.get("/api/uploads/{kind}")
    async def uploads(kind: str):
        return JSON(list_uploads(kind))

    @app.delete("/api/uploads/{kind}/{name}")
    async def uploads_trash(kind: str, name: str):
        return JSON(trash_upload(kind, name))
