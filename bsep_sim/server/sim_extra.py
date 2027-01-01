# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks for the added simulation features: engine mass and volumes (docs/models/mass-volumes.md), thermocouple placement
(docs/models/thermocouple.md) and the user-drawn transient profile (docs/models/engine-sequence-api.md). Additive: no solver
number changes. Registered with one line in tier3.py."""
from __future__ import annotations

import copy

from bsep_sim.engine import analysis as an
from bsep_sim.server import compute, inputs


def _res(cfg, ctx, msg="cooling march"):
    if cfg.cooling is None:
        raise ValueError("this task needs a cooling circuit in the config")
    ctx.progress(0.02, msg)
    res, _, _ = compute.analyse_cooled(cfg)
    r = copy.copy(res)
    r.summary, r.flags, r.config = dict(res.summary), [], cfg       # keep structures (plate, closeout) and transient blocks
    return r


def _num(p, key, lo=None, hi=None, default=None, required=False):
    v = p.get(key, default)
    if v is None:
        if required:
            raise inputs.InputError([dict(path=key, message="required")])
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
        raise inputs.InputError([dict(path=key, message="a number")])
    if (lo is not None and v <= lo) or (hi is not None and v > hi):
        raise inputs.InputError([dict(path=key, message=f"must be > {lo}" + (f" and <= {hi}" if hi is not None else ""))])
    return float(v)


def mass(cfg, p, ctx):
    """Dry mass, metal and coolant volumes, trapped coolant, jacket fill and (with `purge`) N2 purge time.
    params: purge {mdot_kg_s, p_bar, T_K?, n_volumes?}, materials {liner, rib, closeout, injector_plate}, closeout_mm,
    extras [{name, volume_cm3 | mass_kg, material?}]."""
    from bsep_sim.engine import mass as ms
    res = _res(cfg, ctx)
    purge = None
    if p.get("purge"):
        q = p["purge"]
        if not isinstance(q, dict):
            raise inputs.InputError([dict(path="purge", message="an object {mdot_kg_s, p_bar, T_K, n_volumes}")])
        purge = dict(mdot=_num(q, "mdot_kg_s", 0, required=True), p=_num(q, "p_bar", 0, required=True) * 1e5,
                     T=_num(q, "T_K", 0, default=293.15), n_volumes=_num(q, "n_volumes", 0, default=1.0))
    extras = []
    for i, e in enumerate(p.get("extras") or []):
        if not isinstance(e, dict) or not isinstance(e.get("name"), str):
            raise inputs.InputError([dict(path=f"extras[{i}]", message="an object with a name and volume_cm3 or mass_kg")])
        d = dict(name=e["name"])
        if e.get("material"):
            d["material"] = str(e["material"])
        if "volume_cm3" in e:
            d["volume_m3"] = _num(e, "volume_cm3", 0, required=True) * 1e-6
        elif "mass_kg" in e:
            d["mass_kg"] = _num(e, "mass_kg", 0, required=True)
        else:
            raise inputs.InputError([dict(path=f"extras[{i}]", message="needs volume_cm3 or mass_kg")])
        extras.append(d)
    mats = p.get("materials") or None
    if mats is not None and not (isinstance(mats, dict) and all(isinstance(v, str) for v in mats.values())):
        raise inputs.InputError([dict(path="materials", message="an object of part -> material condition name")])
    clo = _num(p, "closeout_mm", 0)
    ctx.progress(0.3, "mass and volumes")
    rep = ms.mass_report(res, materials=mats, closeout=clo * 1e-3 if clo else None, purge=purge, extras=extras)
    checks = []
    try:
        from bsep_sim.validation import handcalc as H
        hc = ms.hand_checks(res)
        if purge:
            hc.append(ms.purge_hand_check(rep["summary"]["jacket_volume_mL"] * 1e-6, purge["mdot"], purge["p"], purge["T"], rep["purge"]))
        checks = H.to_rows(hc)
    except Exception as e:                                           # the hand calc must not hide the result
        rep["flags"].append(f"hand calc not run: {e}")
    return dict(task="mass", summary=rep["summary"], parts=rep["parts"], circuits=rep["circuits"], purge=rep.get("purge"),
                flags=rep["flags"], handcalc=checks)


def tc(cfg, p, ctx):
    """Thermocouple placement at one station, or at several (x_mm a list: `stations` holds one readings list per station, `readings`
    is the first station's). params: x_mm, depth_mm (number or list), angle_deg?, model? (auto|2d|1d),
    bases? (list of {id, label, gas_side?: {scale, ratio_table, model}, deposit?}: each re-runs the march on the config with that heat-load
    basis and returns the readings at every station and depth under `bands`),
    gas_scale?, reading_K? (single-TC inversion at depth_mm[0]), pair {d1_mm, T1_K, d2_mm, T2_K}? (liner pair inversion),
    tau_s? (junction lag: runs the config's transient, or the chosen profile (columns, or profile ramp / ael), and returns the lagged reading history)."""
    from bsep_sim.engine import profile as pf
    from bsep_sim.heat import thermocouple as T
    res = _res(cfg, ctx)
    xs = p.get("x_mm")
    if isinstance(xs, list):
        if not 1 <= len(xs) <= 6 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in xs):
            raise inputs.InputError([dict(path="x_mm", message="a number, or a list of 1 to 6 numbers")])
        xs = [float(v) for v in xs]
    else:
        xs = [_num(p, "x_mm", required=True)]
    x = xs[0]
    depths = p.get("depth_mm", [])
    depths = [depths] if isinstance(depths, (int, float)) else list(depths)
    if not all(isinstance(d, (int, float)) and not isinstance(d, bool) and d >= 0 for d in depths):
        raise inputs.InputError([dict(path="depth_mm", message="a number >= 0 or a list of them")])
    if len(depths) > 12:
        raise inputs.InputError([dict(path="depth_mm", message="at most 12 depths")])
    ang = _num(p, "angle_deg")
    model = p.get("model", "auto")
    if model not in ("auto", "2d", "1d"):
        raise inputs.InputError([dict(path="model", message="auto, 2d or 1d")])
    f = _num(p, "gas_scale", 0, default=1.0)
    out = dict(task="tc", readings=[], flags=[])
    n_all = max(len(depths) * len(xs), 1)
    for k, xk in enumerate(xs):
        rk = []
        for i, d in enumerate(depths):
            ctx.progress(0.1 + 0.4 * (k * len(depths) + i) / n_all, f"reading at {d:g} mm, x {xk:g} mm")
            r = T.forward(res, xk, float(d), ang, f, model)
            out["flags"] += [fl for fl in r.pop("flags") if fl not in out["flags"]]
            rk.append(r)
        if k == 0:
            out["readings"] = rk
        if len(xs) > 1:
            out.setdefault("stations", []).append(dict(x_mm=xk, readings=rk))
    bases = p.get("bases")
    if bases:
        if not isinstance(bases, list) or len(bases) > 6 or not all(isinstance(b, dict) for b in bases):
            raise inputs.InputError([dict(path="bases", message="a list of at most 6 objects {id, label, gas_side?, deposit?}")])
        out["bands"] = []
        for j, b in enumerate(bases):
            d = cfg.model_dump(mode="json")
            d["gas_side"] = dict(d.get("gas_side") or {}, **(b.get("gas_side") or {}))
            if "deposit" in b:
                d["deposit"] = b["deposit"]
            cfg2, errs = inputs.validate(d)
            if errs:
                raise inputs.InputError([dict(e, path="bases[%d].%s" % (j, e.get("path", ""))) for e in errs])
            res2 = _res(cfg2, ctx, f"cooling march, {b.get('label') or b.get('id') or j}")
            st = []
            for xk in xs:
                rr = []
                for d_ in depths:
                    r = T.forward(res2, xk, float(d_), ang, f, model)
                    rr.append(dict(depth_mm=r["depth_mm"], reading_K=r["reading_K"], T_wg_K=r["T_wg_K"], q_W_m2=r["q_W_m2"]))
                st.append(dict(x_mm=xk, readings=rr))
            out["bands"].append(dict(id=b.get("id"), label=b.get("label"), stations=st))
    if p.get("reading_K") is not None:
        if not depths:
            raise inputs.InputError([dict(path="depth_mm", message="needed to invert a reading")])
        ctx.progress(0.55, "inverting the reading")
        inv = T.infer_single(res, x, float(depths[0]), _num(p, "reading_K", 0), ang, model)
        out["flags"] += [fl for fl in inv.pop("flags") if fl not in out["flags"]]
        out["inverse_single"] = inv
    if p.get("pair"):
        q = p["pair"]
        if not isinstance(q, dict):
            raise inputs.InputError([dict(path="pair", message="an object {d1_mm, T1_K, d2_mm, T2_K}")])
        inv = T.infer_pair(res, x, _num(q, "d1_mm", required=True), _num(q, "T1_K", 0, required=True),
                           _num(q, "d2_mm", required=True), _num(q, "T2_K", 0, required=True))
        out["flags"] += [fl for fl in inv.pop("flags") if fl not in out["flags"]]
        out["inverse_pair"] = inv
    if p.get("tau_s") is not None:
        from bsep_sim.engine.config import Transient
        tau = _num(p, "tau_s", 0)
        if isinstance(p.get("columns"), dict) or p.get("profile") in ("ramp", "ael"):
            cols = pf.check_columns(p["columns"]) if isinstance(p.get("columns"), dict) else None
            tcfg = _profile_transient(cfg, p, cols)
        else:
            tcfg = cfg.transient or Transient()
        if tcfg.closeout_thickness is None and cfg.structures is not None and cfg.structures.closeout_thickness:
            tcfg = tcfg.model_copy(update=dict(closeout_thickness=cfg.structures.closeout_thickness))
        ctx.progress(0.6, "transient")
        run = an.transient(res, tcfg, keep_nodes=True)
        d0 = float(depths[0]) if depths else 0.0
        resp = T.response(run, x, d0, tau, "closeout" if p.get("component") == "closeout" else "liner")
        step = max(1, len(resp["t"]) // 400)
        out["response"] = dict({k: v for k, v in resp.items() if k not in ("t", "T_local", "T_junction")}, profile=tcfg.profile,
                               t=resp["t"][::step], T_local=resp["T_local"][::step], T_junction=resp["T_junction"][::step],
                               transient_summary=run.summary, transient_flags=run.flags)
    return out


def _profile_transient(cfg, p, columns=None):
    """The Transient block for a run on a chosen profile: `columns` (parsed table) or p["profile"] ramp / ael, on the config's other
    transient settings; n_stations, t_after and p_hold_bar from p."""
    from bsep_sim.engine.config import Transient
    prof = p.get("profile")
    base = cfg.transient.model_dump() if cfg.transient else {}
    if columns is not None:
        for k in ("profile", "table", "table_file", "ael_file", "burn"):
            base.pop(k, None)
        upd = dict(profile="table", table=columns)
    elif prof == "ael":
        if not base.get("ael_file"):
            raise ValueError("this design has no AEL file in its transient block (transient.ael_file), so the measured profile "
                             "cannot be run")
        for k in ("table", "table_file"):
            base.pop(k, None)
        upd = dict(profile="ael")
    elif prof == "ramp":
        for k in ("table", "table_file", "ael_file"):
            base.pop(k, None)
        upd = dict(profile="ramp")
    else:
        raise inputs.InputError([dict(path="profile", message="run needs a table, or profile ramp or ael")])
    upd["n_stations"] = int(_num(p, "n_stations", 9, 400, default=base.get("n_stations", 40)))
    if p.get("t_after") is not None:
        upd["t_after"] = _num(p, "t_after", 0)
    if p.get("p_hold_bar") is not None:
        upd["p_hold"] = _num(p, "p_hold_bar", 0) * 1e5
    return Transient(**{**base, **upd})


def _recorded(cfg, p):
    """(columns, what to tell) of a recorded fire: {path, channels: {pc, fuel, ox}} for a stand file, {path, map} for any logger's file, p_amb?, window?."""
    from bsep_sim.data import daq, recorded
    from bsep_sim.server import testdata_tasks as td
    r = p["recorded"]
    if not isinstance(r, dict):
        raise inputs.InputError([dict(path="recorded", message="an object with the path of the file")])
    amb = None if r.get("p_amb") is None else _num(r, "p_amb", 0)
    try:
        if str(r.get("path") or "").lower().endswith((".h5", ".hdf5")):
            f = td.file_in_data(r, (".h5", ".hdf5"))
            ch = r.get("channels") or {}
            if not isinstance(ch, dict) or not all(isinstance(v, str) for v in ch.values()):
                raise ValueError("channels: name the channel of pc, fuel and ox")
            rec = recorded.stand_file(f, ch, amb)
        else:
            rec = daq.load(td.file_in_data(r), td.channel_map(r), amb)
        d = recorded.profile(rec, r.get("window"))
    except ValueError as e:
        raise td._bad("recorded", e) from e
    return d["columns"], dict(file=rec.file, sha256=rec.sha256, ignition=d["ignition"], shutdown=d["shutdown"], window=d["window"], how=d["how"], means=d["means"], flags=[recorded.note(rec, d, cfg)] + d["flags"])


def transient_profile(cfg, p, ctx):
    """Parse a user-drawn profile table and (with run: true) run the transient on it.
    params: csv (text with a header row) or columns {t: [...], pc: [...], fuel?: [...], ox?: [...]}; run?: bool, n_stations?,
    t_after?, p_hold_bar?, stress?: bool (also the start-up stress screen). Always returns the parsed columns and the grid the
    transient will use. With run: true and no table, profile: "ramp" or "ael" runs that profile on the config's other transient
    settings (ael needs the config's ael_file). recorded: {path, channels | map, p_amb?, window?} takes the profile from a recorded fire (data/recorded.py)."""
    from bsep_sim.engine import profile as pf
    said = None
    if p.get("recorded") is not None:
        cols, said = _recorded(cfg, p)
        p = dict({k: v for k, v in p.items() if k not in ("csv", "profile")}, columns=cols)
    prof = p.get("profile")
    if prof not in (None, "ramp", "ael", "table"):
        raise inputs.InputError([dict(path="profile", message="ramp, ael or table")])
    has_table = isinstance(p.get("csv"), str) or isinstance(p.get("columns"), dict)
    if not has_table and prof in (None, "table"):
        raise inputs.InputError([dict(path="csv", message="give csv text or columns")])
    out = dict(task="transient_profile", profile="table" if has_table else (prof or "table"))
    if has_table or prof == "table":
        if isinstance(p.get("csv"), str):
            if len(p["csv"]) > 200_000:
                raise inputs.InputError([dict(path="csv", message="over 200 kB")])
            cols = pf.read_csv(p["csv"] if "\n" in p["csv"] else p["csv"] + "\n")
        elif isinstance(p.get("columns"), dict):
            cols = pf.check_columns(p["columns"])
        else:
            raise inputs.InputError([dict(path="csv", message="give csv text or columns")])
        out.update(columns=cols, rows=len(cols["t"]), t_start=cols["t"][0], t_end=cols["t"][-1])
        if said:
            step = max(1, len(cols["t"]) // 600)
            out.update(profile="recorded", recorded=said, columns={k: v[::step] for k, v in cols.items()})              # to draw. The run takes every row
    if p.get("run"):
        if cfg.cooling is None:
            raise ValueError("this task needs a cooling circuit in the config")
        cfg2 = cfg.model_copy(update=dict(transient=_profile_transient(cfg, p, cols if has_table or prof == "table" else None)))
        from bsep_sim.server import tier3
        out["run"] = tier3.transient(cfg2, {"stress": bool(p.get("stress"))}, ctx)
        if said:
            out["run"]["flags"] = said["flags"] + out["run"]["flags"]
    return out


def gas_products(cfg, p, ctx):
    """Combustion products at chamber, throat and exit, finite-area combustor and freeze-point table. params: freeze_eps [area ratios, 1 = throat] (up to 8),
    along [area ratios, negative upstream of the throat] (up to 200) for the gas along the engine."""
    from bsep_sim.thermochem import expansion
    fz = p.get("freeze_eps", [1.0, 1.5, 2.0, 3.0])
    if not isinstance(fz, list) or len(fz) > 8 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 1.0 <= v < 1000.0 for v in fz):
        raise inputs.InputError([dict(path="freeze_eps", message="a list of up to 8 area ratios from 1 (the throat)")])
    xs = p.get("along", [])
    if not isinstance(xs, list) or len(xs) > 200 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 1.0 <= abs(v) < 1000.0 for v in xs):
        raise inputs.InputError([dict(path="along", message="a list of up to 200 area ratios of size 1 or more, negative upstream of the throat")])
    ctx.progress(0.2, "combustion products")
    out = dict(task="gas_products", **expansion.products(cfg))
    out["freeze"] = expansion.freeze_table(cfg, fz)
    if xs:
        out["along"] = expansion.along(cfg, xs)
    return out


TASKS = dict(mass=mass, tc=tc, transient_profile=transient_profile, gas_products=gas_products)
DESCRIPTIONS = dict(mass="dry mass, metal and coolant volumes, trapped coolant, fill and purge time",
                    gas_products="combustion products at chamber, throat and exit, chamber Mach number and freeze point",
                    tc="thermocouple reading at a depth and angle, inversion and junction lag",
                    transient_profile="user-drawn Pc and flow time table for the transient")


def propellant_compare(cfg, p, ctx):
    """Propellant pairs side by side at the config's Pc, area ratio and ambient pressure. params: pairs ["LOX/IPA", ...] (up to 10, default six),
    basis isp_amb | isp_vac | cstar, of (one O/F for all), curve (O/F points per pair, up to 40)."""
    from bsep_sim.optimise import propellants as pr
    pairs = p.get("pairs") or list(pr.DEFAULT_PAIRS)
    if not isinstance(pairs, list) or len(pairs) > 10 or not all(isinstance(v, str) for v in pairs):
        raise inputs.InputError([dict(path="pairs", message="a list of up to 10 pairs such as LOX/IPA")])
    n = p.get("curve", 0)
    if isinstance(n, bool) or not isinstance(n, int) or not (n == 0 or 2 <= n <= 40):
        raise inputs.InputError([dict(path="curve", message="0, or 2 to 40 points")])
    o = cfg.operating
    # own: the design's own pair at its own inlet temperatures. Without it every pair is taken at the same standard ones
    own = dict(fuel_T=o.fuel_T, n2o_T=o.ox_T or pr.N2O_T) if p.get("own") else {}
    ctx.progress(0.1, "propellant pairs")
    try:
        r = pr.compare(pairs, pc=o.pc, eps=cfg.chamber.eps, p_amb=o.p_amb, frozen=o.frozen, basis=p.get("basis", "isp_amb"), of=_num(p, "of", 0), sweep=n, users=pr.user_pairs(cfg), **own)
    except ValueError as e:
        raise inputs.InputError([dict(path="pairs", message=str(e))]) from e
    return dict(task="propellant_compare", columns=[dict(key=k, unit=u) for k, u in pr.COLUMNS], **r)


TASKS["propellant_compare"] = propellant_compare
DESCRIPTIONS["propellant_compare"] = "propellant pairs side by side at their best O/F"
