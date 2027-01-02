# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks behind the BSEP-Sim/CAE Studies tab (additive: nothing existing changes).

  st_materials  the same design with each liner material, one cooling march each (hot wall, its limit, melting, margins)
  st_opmap      the fixed hardware at a grid of chamber pressure and O/F (the "Cooling limits O/F and p_c" coupling)
  st_range      one input over the span of its Range chip
  st_nozzle     the gas side of the nozzle for a list of changed designs: a sweep of one input, an altitude, or other contours side by side

All reuse compute.analyse_cooled (cached by the server) and the optimiser metrics, so a number here is the number the live results show.
"""
from __future__ import annotations

import copy
import itertools
import math
import re

from bsep_sim.engine import analysis as an
from bsep_sim.materials import library, registry
from bsep_sim.server import compute, inputs

METRICS = ("T_wg_max_K", "T_wc_max_K", "pressure_margin_bar", "jacket_dp_bar", "T_coolant_out_K", "q_max_MW_m2", "isp_ideal_s", "thrust_N")


def _metrics(res):
    from bsep_sim.optimise import metrics as mt
    out = {}
    for n in METRICS:
        try:
            out[n] = mt.compute([n], res, {})[n]
        except Exception:  # noqa: BLE001 - a metric the design cannot give is left out of the row
            out[n] = None
    s = res.summary
    from bsep_sim.heat import boiling
    b = boiling.burnout(s)
    out.update(coolant_Re_min=s.get("coolant_Re_min"), coolant_not_checked=bool(s.get("coolant_not_checked_stations")),
               fuel_dp_add_max_bar=None if s.get("fuel_jacket_dp_add_max") is None else s["fuel_jacket_dp_add_max"] / 1e5, jacket_dp_low=(an.jacket_dp_notes(res) or [None])[0],
               burnout=None if b is None else b["status"], burnout_text=None if b is None else b["text"])
    return out


def _coolant_note(rows):
    low = [r for r in rows if r.get("coolant_not_checked")]
    dry, open_ = ([r for r in rows if r.get("burnout") in s] for s in (("FAIL",), ("NOT CHECKED", "REVIEW")))
    more = (f" The coolant dries out at the wall in {len(dry)} of {len(rows)} rows." if dry else "") + (f" Critical heat flux not a clear pass in {len(open_)} of {len(rows)} rows: {open_[0]['burnout_text']}." if open_ else "")
    return more.strip() or None if not low else (f"Coolant side NOT CHECKED in {len(low)} of {len(rows)} rows: the Reynolds number falls to {min(r['coolant_Re_min'] for r in low):.0f}, below the range of the "
                                 "coolant correlation, so meeting the wall limit there is not a pass." + more)


def _jacket_note(rows):
    """What the rows whose jacket pressure drop reads low have in common, or None."""
    low = [r for r in rows if r.get("jacket_dp_low")]
    for r in rows:
        m, a = r.get("pressure_margin_bar"), r.get("fuel_dp_add_max_bar")
        if a is not None:
            r["margin_close"] = bool(m is not None and 0 <= m < a)
    n = sum(bool(r.get("margin_close")) for r in rows)
    if not low:
        return None if not n else f"The jacket pressure drop can read low, and in {n} of {len(rows)} rows the worst of the printed channels with this roughness would use up the spare fuel pressure."
    n = sum(r["margin_close"] for r in low)
    return low[0]["jacket_dp_low"].split(". Circuit ")[0] + f". This holds for {len(low)} of {len(rows)} rows." + (
        f" In {n} of them the worst ratio would use up the spare fuel pressure." if n else "")


def _judge(res, cfg, limit):
    """Columns of one row for its hot wall against `limit`, with the heat that spreads sideways: the hottest known, whether it holds and whether that is open."""
    j = compute.judge_wall(res, cfg, limit, n=12)
    return dict(wall_T_K=None, wall_ok=None, wall_close=False) if j is None else dict(wall_T_K=j.T_wall, wall_ok=j.ok, wall_close=j.open, wall_solved=j.solved, wall_only_2d=j.state == "above in the section", wall_note=j.text())


def _wall_note(rows, cfg):
    from bsep_sim.heat.wall_section import ONE_D_LOW
    rows = [r for r in rows if r.get("wall_ok") is not None]
    if not rows:
        return None
    n, over, open_ = (sum(bool(f(r)) for r in rows) for f in (lambda r: r["wall_solved"], lambda r: r["wall_only_2d"], lambda r: r["wall_close"]))
    return ((f"{an.SOOT_TEXT}. " if an.soot_layer(cfg) else "") + f"Hot wall: the run leaves out the heat that spreads sideways in the wall. Each row is judged with an estimate for it, at least {ONE_D_LOW:.0f} K hotter, and with the 2-D wall "
            f"section at the stations that come near the limit, or at the hottest ones where the run alone is above it: {n} of {len(rows)} rows. A row above the limit is refused at the first such stations, so its hottest temperature is an ESTIMATE." + (f" {over} of them are above the limit in the section only." if over else "")
            + (f" {open_} could not be solved in 2-D and are not a clear pass." if open_ else ""))


def _variant(cfg, patch):
    """EngineConfig with the dotted-path patch applied, or (None, message)."""
    d = cfg.model_dump(mode="json")
    for p, v in patch.items():
        inputs.set_path(d, p, v)
    c2, errs = inputs.validate(d)
    return (c2, None) if c2 is not None else (None, (errs[0]["message"] if errs else "invalid")[:160])


def _stress(cfg, res):
    """Yield and shakedown screen of one liner on its own cooling march. stress_state says NOT CHECKED, with the reason, when it did not run."""
    out = dict(min_sf_yield=None, max_shakedown_ratio=None, stress_ok=None, stress_state="NOT CHECKED: no structures block", stress_flags=[])
    if cfg.structures is None:
        return out
    r = copy.copy(res)
    r.summary, r.flags, r.config = dict(res.summary), [], cfg
    try:
        an._structures(r)
    except Exception as e:  # noqa: BLE001 - one liner outside its data must not hide the others
        return dict(out, stress_state=f"NOT CHECKED: {e}"[:200])
    if not r.summary.get("structures_ok"):
        why = "no data for " + ", ".join(r.structures_missing) if getattr(r, "structures_missing", None) else next(iter(r.flags), "outside the material data")
        return dict(out, stress_state=f"NOT CHECKED: {why}"[:200])
    sf, sh = r.summary["min_sf_yield"], r.summary["max_shakedown_ratio"]
    m = registry.structural(cfg.liner)
    beyond = sorted(p for p, n in m.extrap.items() if n) if m is not None else []
    ext = [p for p in beyond if p != "nu"]                  # Poisson's ratio of one temperature moves the result by a few percent only
    if not (math.isfinite(sf) and math.isfinite(sh)):
        return dict(out, stress_state="NOT CHECKED: the screen gave no number")
    need = cfg.structures.required_sf_yield or 1.0
    if sf >= need and ext:
        return dict(out, min_sf_yield=float(sf), max_shakedown_ratio=float(sh), stress_state="NOT CHECKED: beyond the held data of " + ", ".join(library.short(p) for p in ext),
                    stress_flags=[f for f in r.flags if "held data" in f or "borrowed" in f])
    state = "yields" if sf < need else "below yield"
    if sf < need:
        state += ", shakes down" if sh <= 1.0 else ", no shakedown"
    if ext:
        state += ", beyond the held data of " + ", ".join(library.short(p) for p in ext)
    return dict(out, min_sf_yield=float(sf), max_shakedown_ratio=float(sh), stress_ok=bool(sf >= need), stress_state=state,
                stress_flags=[f for f in r.flags if "held data" in f or "borrowed" in f])


def st_materials(cfg, p, ctx):
    if cfg.cooling is None:
        raise inputs.InputError([dict(path="cooling", message="a liner comparison needs a cooling circuit")])
    from bsep_sim.engine import supply
    names = p.get("liners")
    if not isinstance(names, list) or not 1 <= len(names) <= 40 or not all(isinstance(x, str) for x in names):
        raise inputs.InputError([dict(path="liners", message="1 to 40 liner names")])
    ctx.own_progress()
    rows = []
    for i, nm in enumerate(names):
        ctx.check()
        ctx.progress(i / len(names), f"liner {i + 1} of {len(names)}: {nm}")
        c2, err = _variant(cfg, {"liner": nm})
        row = dict(liner=nm)
        if c2 is None:
            rows.append(dict(row, error=err))
            continue
        try:
            res, _, note = compute.analyse_cooled(c2)
        except Exception as e:  # noqa: BLE001 - a liner whose data are missing fails alone
            rows.append(dict(row, error=str(e)[:160]))
            continue
        lim = compute.merged_limits(None, c2)
        se, md = compute.strength_end(nm), compute.melting_data(nm)
        m = _metrics(res)
        tw = m["T_wg_max_K"]
        row.update(m, strength_limit_K=se[0] if se else None, strength_basis=se[1] if se else None, melt_K=md[0] if md else None, melt_basis=md[1] if md else None,
                   fuel_margin_ok=None if m["pressure_margin_bar"] is None else m["pressure_margin_bar"] >= 0, fuel_not_included=supply.missing(c2, "fuel"), note=note,
                   limit_K=(lim.get("T_wg_max") or {}).get("max"))
        row.update(_judge(res, c2, row["limit_K"]))
        if row["limit_K"] is None and md is not None:
            tw = compute.judge_wall(res, c2, md[0], n=12).T_wall
        elif row["wall_T_K"] is not None:
            tw = row["wall_T_K"]
        row["wall_margin_K"] = None if tw is None or row["limit_K"] is None else row["limit_K"] - tw
        row["melt_margin_K"] = None if tw is None or md is None else md[0] - tw
        wall = row["wall_ok"]
        row["wall_state"] = "NOT CHECKED: no limit held" if wall is None else "above the limit" if not wall else "NOT CHECKED: part of the wall could not be solved in 2-D" if row["wall_close"] else "within the limit"
        both = (wall, row["fuel_margin_ok"], row["burnout"] != "FAIL")
        row["feasible"] = False if False in both else None if None in both else True
        row.update(_stress(c2, res))
        row.update(_wall_screen(c2, ctx))
        rows.append(row)
    return dict(task="st_materials", rows=rows, current=cfg.liner,
                coolant_note=_coolant_note(rows), jacket_dp_note=_jacket_note(rows), wall_1d_note=_wall_note(rows, cfg),
                basis="Each row is a full cooling march of this design with only the liner material changed. Limits come from the registry entry of that material. "
                      "The yield screen adds the stress of the closeout restraint and the wall gradient at the hot face.")


def _wall_screen(cfg, ctx):
    """Yield factor and life of the wall for one liner, with the words of the screen where it has no value. None is filled in."""
    if cfg.structures is None:
        return dict(sf_yield=None, life=None, stress_note="The design has no structures block.")
    from bsep_sim.server import tier3
    try:
        r = tier3.stress(cfg, {}, _Quiet(ctx))
    except Exception as e:  # noqa: BLE001 - the thermal row stands without the screen
        return dict(sf_yield=None, life=None, stress_note=str(e)[:200])
    s, ok = r["summary"], r["summary"].get("structures_ok") != 0.0
    num = lambda v: None if v is None or v != v else float(v)  # noqa: E731
    life = next((f.split(":", 1)[-1].strip() for f in r["flags"] if "life not assessed" in f or "life needs" in f), None)
    return dict(sf_yield=num(s.get("min_sf_yield")) if ok else None, life=num(s.get("min_life")) if ok else None, stress_note=None if ok else _screen_reason(r["flags"]), life_note=life)


def _burnout(s):
    """The critical heat flux check of a cooling run, as the columns of a result. Both are None when nothing boils."""
    from bsep_sim.heat import boiling
    b = boiling.burnout(s)
    return dict(burnout=b and b["status"], burnout_text=b and b["text"])


def _wall_T(res, cfg, limit):
    """Hottest wall known, with the heat that spreads sideways where a limit is held to judge it against, and whether part of it could not be solved in 2-D."""
    j = compute.judge_wall(res, cfg, limit, n=12)
    return (float(res.summary["T_wg_max"]), False) if j is None else (float(j.T_wall), bool(j.open))


def _holds(s, T, limit, open_, side="fuel"):
    """Whether a jacket keeps its limits: its hottest wall T, the spare pressure of the side that cools, and a coolant that does not dry out at the wall. A wall
    that is not checked (open_) does not."""
    spare = s.get(f"{side}_p_margin")
    return bool((limit is None or T <= limit) and not open_ and (spare is None or spare >= 0) and _burnout(s)["burnout"] != "FAIL")


def jacket_start(cfg, p, ctx):
    """A cooling jacket to start from on an engine that has none: straight channels fed by the fuel, sized for this throat. A few depths and widths are
    tried and the coolest wall that keeps the limits is taken, or the coolest that has a solution. It is a first guess to work on."""
    from bsep_sim.engine.config import Cooling
    if cfg.cooling is not None:
        raise inputs.InputError([dict(path="cooling", message="the engine has a cooling jacket already")])
    fuel = cfg.operating.fuel
    if getattr(cfg.operating, "fuel_water", None):
        raise inputs.InputError([dict(path="operating.fuel_water", message="the fuel holds water, and no properties of that blend as a coolant are held")])
    if fuel not in COOLANT_T:
        raise inputs.InputError([dict(path="operating.fuel", message="no coolant properties are held for this fuel, so it cannot cool a jacket")])
    ctx.own_progress()
    liner, d_t, wall, rib = cfg.liner or "IN718_wrought_Haynes", compute.tier1(cfg)["geometry"]["d_t"], 0.8e-3, 1.0e-3
    tried, why = [], ""
    sizes = [(w, h) for w in (1.0e-3, 1.4e-3) for h in (1.0e-3, 1.5e-3, 2.2e-3)]
    for i, (w, h) in enumerate(sizes):
        ctx.check()
        ctx.progress(i / len(sizes), f"size {i + 1} of {len(sizes)}")
        n = max(6, 2 * int(3.14159 * (d_t + 2 * wall) / (w + rib) / 2))
        circuit = dict(coolant=fuel, n_channels=n, width=dict(chamber=1.4 * w, throat=w, exit=1.4 * w), height=dict(chamber=1.4 * h, throat=h, exit=1.4 * h), wall=dict(chamber=wall, throat=wall, exit=wall),
                       T_in=COOLANT_T[fuel], ra=1.0e-5, n_stations=120)
        if cfg.feed is None:          # the march needs a pressure at one end
            circuit["p_in"] = 1.6 * cfg.operating.pc
        Cooling(**circuit)
        patch = dict(cooling=[circuit], liner=liner)
        c2, err = _variant(cfg, dict(cooling=[dict(circuit, n_stations=60)], liner=liner))
        if c2 is None:
            why = why or err
            continue
        try:
            res = compute.analyse_cooled(c2)[0]
        except Exception as e:  # noqa: BLE001 - a size without a solution is left out
            why = why or str(e)[:200]
            continue
        lims = compute.merged_limits(None, c2)
        limit, melt = ((lims.get(k) or {}).get("max") for k in ("T_wg_max", "T_wg_melt"))
        melt = melt or (compute.melting_data(c2.liner) or [None])[0]
        s, (T, open_) = res.summary, _wall_T(res, c2, limit)
        tried.append(dict(patch=patch, melt_K=melt, melts=melt is not None and T > melt, T_wg_max_K=T, wall_open=open_, ok=_holds(s, T, limit, open_), limit_K=limit, **_burnout(s)))
    if not tried:
        raise inputs.InputError([dict(path="cooling", message=f"no start size of a jacket has a solution on this engine: {why}")])
    best = min(tried, key=lambda t: (not t["ok"], t["T_wg_max_K"]))
    return dict(task="jacket_start", liner=liner, liner_set=cfg.liner is None, tried=len(sizes), **best)


def jacket_check(cfg, p, ctx):
    """Whether the jacket of a new engine keeps its limits. When it does not, the sizes of jacket_start are tried in its place. With p["start"] they are
    tried first, so that the engine gets the coolest of them and the wall that the dialog named for a lower O/F is the wall it has."""
    if cfg.cooling is None:
        return dict(task="jacket_check", ok=True, patch=None)
    ctx.own_progress()
    now, why = None, ""
    if p.get("start"):
        try:
            d = jacket_start(cfg.model_copy(update=dict(cooling=None)), p, ctx)
            if d["ok"]:
                return dict(d, task="jacket_check", before=None, why="")
        except inputs.InputError:
            pass
    try:
        c2 = cfg.model_copy(update=dict(cooling=[k.model_copy(update=dict(n_stations=min(k.n_stations, 60))) for k in cfg.cooling]))
        res, lims = compute.analyse_cooled(c2)[0], compute.merged_limits(None, c2)
        limit, spare = (lims.get("T_wg_max") or {}).get("max"), res.summary.get("fuel_p_margin")
        s, (T, open_) = res.summary, _wall_T(res, c2, limit)
        now = dict(T_wg_max_K=T, limit_K=limit, spare_bar=None if spare is None else float(spare) / 1e5,
                   wall_open=open_, ok=_holds(s, T, limit, open_), **_burnout(s))
        if now["ok"]:
            return dict(task="jacket_check", patch=None, before=now, **now)
    except Exception as e:  # noqa: BLE001 - a jacket without a solution is replaced
        why = str(e)[:200]
    bare = cfg.model_copy(update=dict(cooling=None))
    try:
        d = jacket_start(bare, p, ctx)
    except inputs.InputError as e:
        return dict(task="jacket_check", ok=False, patch=None, before=now, error=str(e)[:240] or why)
    out = dict(d, task="jacket_check", before=now, why=why)
    if not d["ok"]:          # the highest O/F below the one asked for at which one of the sizes holds
        for step in (0.9, 0.8, 0.7, 0.6):
            ctx.check()
            of = round(cfg.operating.of * step, 2)
            c2 = _variant(bare, {"operating.of": of})[0]
            try:
                low = jacket_start(c2, p, ctx) if c2 is not None else None
            except inputs.InputError:
                continue
            if low and low["ok"]:
                return dict(out, of_ok=of, of_T_K=low["T_wg_max_K"])
    return out


# what a screen of the cooling run adds to its summary
_SCREENS = ("wall2d_T_wg_max", "axial_T_peak_1d", "axial_T_peak_screen", "ipa_decomp_conv_bulk", "ipa_decomp_conv_wall_film", "tbc_T_surface_max", "tbc_T_bond_max", "gas_rough_F_max")


def st_variants(cfg, p, ctx):
    """The design as it is and with each patch of p["variants"] ([{label, patch}], at most 8), one cooling march each."""
    vs = p.get("variants")
    if not isinstance(vs, list) or not 1 <= len(vs) <= 8 or not all(isinstance(v, dict) and isinstance(v.get("patch"), dict) and isinstance(v.get("label"), str) for v in vs):
        raise inputs.InputError([dict(path="variants", message="1 to 8 entries with a label and a patch")])
    if cfg.cooling is None:
        raise inputs.InputError([dict(path="cooling", message="this comparison needs a cooling circuit")])
    ctx.own_progress()
    rows = []
    for i, v in enumerate([dict(label="This design", patch={})] + vs):
        ctx.check()
        ctx.progress(i / (len(vs) + 1), v["label"][:80])
        c2, err = _variant(cfg, v["patch"])
        row = dict(label=v["label"][:80])
        if c2 is None:
            rows.append(dict(row, error=err))
            continue
        try:
            res = compute.analyse_cooled(c2)[0]
        except Exception as e:  # noqa: BLE001 - a variant that has no solution is shown as such
            rows.append(dict(row, error=str(e)[:200]))
            continue
        if c2.screens is not None and c2.screens.wall_section:          # the server solves the section after the march
            row["wall2d_T_wg_max"] = compute.tier2(c2)["summary"].get("wall2d_T_wg_max")
        limit = (compute.merged_limits(None, c2).get("T_wg_max") or {}).get("max")
        rows.append(dict(row, **_metrics(res), **_judge(res, c2, limit), limit_K=limit,
                         **{k: float(res.summary[k]) for k in _SCREENS if res.summary.get(k) is not None}))
    return dict(task="st_variants", rows=rows)


def pair_patch(cfg, fuel, ox):
    """What a change of propellants needs besides their names, so that the design still works out: the temperature of each liquid, and a circuit
    cooled by a propellant that is no longer there takes the fuel. Returns the patch and what it did, in words."""
    from bsep_sim.optimise.propellants import N2O_T
    o, say = cfg.operating, []
    patch = {"operating.fuel": fuel, "operating.oxidizer": ox}
    fT = COOLANT_T[fuel]
    if fuel != o.fuel:
        patch["operating.fuel_T"] = fT
    if ox != o.oxidizer:
        patch["operating.ox_T"] = N2O_T if ox == "N2O" else None
        if ox == "N2O":
            say.append(f"N2O at {N2O_T:.0f} K")
    for i, k in enumerate(cfg.cooling or []):
        gone = k.coolant == o.fuel and fuel != o.fuel or k.coolant in ("LOX", "IPA", "ETHANOL", "METHANE", "RP1") and k.coolant not in (fuel, ox)
        if gone:
            patch.update({f"cooling.{i}.coolant": fuel, f"cooling.{i}.T_in": fT})
            say.append(f"{fuel} cools the jacket from {fT:.0f} K")
    if cfg.injector is not None and (ox != "LOX" or fuel not in ("IPA", "ETHANOL")):          # the swirl model is coded for LOX with IPA or ethanol
        n = 4 * cfg.injector.n_elements
        patch.update({"injector": None, "orifice_injector": dict(n_holes_ox=n, n_holes_fuel=n, cd_ox=0.66, cd_fuel=0.66, cd_source="Dyer 2007, sharp-edged holes")})
        say.append(f"{n} plain holes a side in place of the swirl elements")
    return patch, say


# shares of the best O/F tried in turn, until the jacket keeps the wall under its limit
_OF_STEPS = (1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.42, 0.35)


def _pair_at(cfg, patch, ox):
    """One propellant patch: specific impulse, hot wall, spare pressure of the side that cools, and ok when no limit is passed."""
    c2, err = _variant(cfg, patch)
    out = dict(patch=patch, of=patch["operating.of"], ok=False)
    if c2 is None:
        return dict(out, error=err)
    try:
        out["isp"] = float(compute.tier1(c2)["perf"]["isp_sl"])
        if c2.cooling is None:
            return dict(out, ok=True)
        c2 = c2.model_copy(update=dict(cooling=[k.model_copy(update=dict(n_stations=min(k.n_stations, 60))) for k in c2.cooling]))
        res = compute.analyse_cooled(c2)[0]
    except Exception as e:  # noqa: BLE001 - a point the jacket cannot work at is shown as such
        return dict(out, error=str(e)[:240])
    s, limit = res.summary, (compute.merged_limits(None, c2).get("T_wg_max") or {}).get("max")
    T, open_ = _wall_T(res, c2, limit)
    side = "ox" if c2.cooling[0].coolant == ox else "fuel"
    spare = s.get(f"{side}_p_margin")
    return dict(out, T_wg_max_K=T, spare_bar=None if spare is None else float(spare) / 1e5, limit_K=limit,
                wall_open=open_, ok=_holds(s, T, limit, open_, side), **_burnout(s))


def st_pairs(cfg, p, ctx):
    """The design with each propellant pair of p["pairs"] ([[ "LOX/IPA", O/F], ...]), one cooling march each: what a click on Use would give."""
    pairs = p.get("pairs")
    if not isinstance(pairs, list) or not 1 <= len(pairs) <= 10 or not all(isinstance(x, list) and len(x) == 2 and str(x[0]).count("/") == 1 and isinstance(x[1], (int, float)) and x[1] > 0 for x in pairs):
        raise inputs.InputError([dict(path="pairs", message="1 to 10 pairs with an O/F each")])
    from bsep_sim.thermochem import cea
    ctx.own_progress()
    rows = []
    for i, (pair, of) in enumerate(pairs):
        ctx.check()
        ctx.progress(i / len(pairs), f"pair {i + 1} of {len(pairs)}: {pair}")
        ox, fuel = pair.split("/")
        if ox not in cea.OXIDIZERS or fuel not in cea.FUELS:
            raise inputs.InputError([dict(path="pairs", message=f"{pair}: not a held pair")])
        patch, say = pair_patch(cfg, fuel, ox)
        row = dict(pair=pair, changes=say, patch=dict(patch, **{"operating.of": round(float(of), 3)}))
        for step in _OF_STEPS if cfg.cooling is not None else (1.0,):
            ctx.check()
            got = _pair_at(cfg, dict(patch, **{"operating.of": round(float(of) * step, 3)}), ox)
            if step == 1.0 or got.get("ok"):
                row = dict(row, error=None)
                row.update(got)
            if got.get("ok"):
                break
        if row.get("ok") and cfg.cooling is not None and cfg.structures is not None:          # what the Structure stage would then say
            c2 = _variant(cfg, row["patch"])[0]
            row["structure"] = _wall_screen(c2, ctx)["stress_note"] if c2 is not None else None
        rows.append(row)
    return dict(task="st_pairs", rows=rows, cooled=cfg.cooling is not None)


# inlet temperature a coolant that is not a propellant of the design is taken at, K: room temperature, or near the boiling point at 1 atm
COOLANT_T = dict(IPA=293.15, ETHANOL=293.15, WATER=293.15, RP1=293.15, METHANE=111.0, LOX=90.17)          # methane below its boiling point at 1 atm, 111.67 K


def st_coolants(cfg, p, ctx):
    """The jacket of the design with each coolant, one cooling march each. A propellant keeps its own flow. Any other coolant gets the flow and the inlet pressure
    of the present one, which makes the rows comparable and needs a supply of its own."""
    if cfg.cooling is None:
        raise inputs.InputError([dict(path="cooling", message="a coolant comparison needs a cooling circuit")])
    from bsep_sim.thermochem import cea
    ctx.own_progress()
    now, o = cfg.cooling[0].coolant, cfg.operating
    base = compute.analyse_cooled(cfg)[0]
    s = base.summary
    mdot, p_in = float(s[f"c0_{now}_mdot"]), float(s[f"c0_{now}_p_in"])
    rows = []
    for i, nm in enumerate(COOLANT_T):
        ctx.check()
        ctx.progress(i / len(COOLANT_T), f"coolant {i + 1} of {len(COOLANT_T)}: {nm}")
        prop = nm == o.fuel or nm == o.oxidizer
        patch = {"cooling.0.coolant": nm}
        if nm != now:
            patch.update({"cooling.0.T_in": float((o.fuel_T if nm == o.fuel else o.ox_T if nm == o.oxidizer else None) or COOLANT_T[nm]),
                          "cooling.0.mdot": None if prop else mdot, "cooling.0.p_in": None if prop else p_in})
            held = cfg.cooling[0].correlation          # Dittus-Boelter reads oxygen far too cold, Spencer-Rousar is for oxygen only, and no boiling limit is held for LOx, methane and RP-1
            if nm == "LOX" or held == "spencer_rousar" or held == "liu_winterton" and nm in ("METHANE", "RP1"):
                patch["cooling.0.correlation"] = "spencer_rousar" if nm == "LOX" else "dittus_boelter"
        c2, err = _variant(cfg, patch) if prop or nm == "WATER" else (None, "Cools the jacket only when it is the fuel")
        row = dict(coolant=nm, supply="fuel" if nm == o.fuel else "oxidiser" if nm == o.oxidizer else "own", T_in_K=c2.cooling[0].T_in if c2 else None, patch=patch)
        if c2 is None:
            rows.append(dict(row, error=err))
            continue
        try:
            res = compute.analyse_cooled(c2)[0]
        except Exception as e:  # noqa: BLE001 - a coolant that has no solution is shown as such
            rows.append(dict(row, error=str(e)[:200]))
            continue
        row.update(_metrics(res), limit_K=(compute.merged_limits(None, c2).get("T_wg_max") or {}).get("max"))
        row.update(_judge(res, c2, row["limit_K"]))
        if nm == o.oxidizer:          # the spare pressure of the side that feeds the jacket
            row["pressure_margin_bar"] = None if res.summary.get("ox_p_margin") is None else float(res.summary["ox_p_margin"]) / 1e5
        elif not prop:
            row["pressure_margin_bar"] = None
        rows.append(row)
    return dict(task="st_coolants", rows=rows, current=now, mdot=mdot, p_in=p_in, coolant_note=_coolant_note(rows), wall_1d_note=_wall_note(rows, cfg),
                not_held=[f for f in cea.OXIDIZERS if f not in COOLANT_T])


def st_opmap(cfg, p, ctx):
    if cfg.cooling is None:
        raise inputs.InputError([dict(path="cooling", message="the operating map needs a cooling circuit")])
    pcs, ofs = p.get("pc_bar"), p.get("of")
    for k, v in (("pc_bar", pcs), ("of", ofs)):
        if not isinstance(v, list) or not 1 <= len(v) <= 12 or not all(isinstance(x, (int, float)) and x > 0 for x in v):
            raise inputs.InputError([dict(path=k, message="1 to 12 positive numbers")])
    if len(pcs) * len(ofs) > 80:
        raise inputs.InputError([dict(path="pc_bar", message="at most 80 points (chamber pressures times O/F values)")])
    ctx.own_progress()
    pts, n = [], len(pcs) * len(ofs)
    lim = compute.merged_limits(None, cfg)
    for i, (pc, of) in enumerate(itertools.product(pcs, ofs)):
        ctx.check()
        ctx.progress(i / n, f"point {i + 1} of {n}: p_c {pc:g} bar, O/F {of:g}")
        c2, err = _variant(cfg, {"operating.pc": float(pc) * 1e5, "operating.of": float(of)})
        pt = dict(pc_bar=float(pc), of=float(of))
        if c2 is None:
            pts.append(dict(pt, error=err))
            continue
        try:
            res, _, _ = compute.analyse_cooled(c2)
        except Exception as e:  # noqa: BLE001 - one unsolvable point must not hide the rest
            pts.append(dict(pt, error=str(e)[:160]))
            continue
        pts.append(dict(pt, **_metrics(res), **_judge(res, c2, (lim.get("T_wg_max") or {}).get("max"))))
    return dict(task="st_opmap", points=pts, limit_K=(lim.get("T_wg_max") or {}).get("max"), limit_source=(lim.get("T_wg_max") or {}).get("source"),
                coolant_note=_coolant_note(pts), jacket_dp_note=_jacket_note(pts), wall_1d_note=_wall_note(pts, cfg),
                basis="Each point is a full cooling march at that chamber pressure and O/F. The throat is sized again to keep the thrust, and the channels stay as they are.")


# what a Range lists on each stage: key, label, unit kind of the app ("" = no unit), decimals (None = the kind's own)
_COOL = [("T_wg", "Hot wall", "T", None), ("jacket_dp", "Jacket pressure drop", "P", None), ("fuel_spare", "Spare fuel pressure", "P", None)]
_SIZE = [("isp", "Sea-level Isp, 1-D", "s", 1), ("d_t", "Throat diameter", "Lmm", 2), ("mdot", "Total flow", "M", 3)]
RANGE_COLUMNS = dict(
    combustion=_SIZE + _COOL,
    nozzle=_SIZE[:2] + [("length", "Length", "Lmm", 1), ("d_e", "Exit diameter", "Lmm", 1), ("sep", "Exit p / separation p", "", 2), ("cd", "Throat Cd", "", 4)] + _COOL,
    material=_COOL + [("sf_yield", "Yield factor", "", 3)],
    cooling=_COOL + [("T_out", "Coolant outlet", "T", None)],
    structure=_COOL[:1] + [("sf_yield", "Yield factor", "", 3), ("melan", "Melan ratio, hot face", "", 2), ("ms_proof", "Proof margin", "", 2),
               ("ms_burst", "Burst margin", "", 2), ("creep", "Creep fraction, worst", "", 4)],
    injector=[("bore_ox", "Oxidiser bore", "Lmm", 3), ("film_ox", "Oxidiser film", "Lmm", 3), ("dp_ox", "Oxidiser pressure drop, with friction", "P", None),
              ("bore_fuel", "Fuel bore", "Lmm", 3), ("film_fuel", "Fuel film", "Lmm", 3), ("dp_fuel", "Fuel pressure drop, with friction", "P", None),
              ("hole_ox", "Oxidiser hole", "Lmm", 3), ("hole_fuel", "Fuel hole", "Lmm", 3),
              ("recess_no", "Recess number", "", 2), ("post_gap", "Fuel air core to the post", "Lmm", 3), ("of_low", "Lowest O/F at the tolerance", "", 3), ("of_high", "Highest O/F at the tolerance", "", 3),
              ("plate_cover", "Plate beyond the chamber bore", "Lmm", 2),
              ("body_d", "Element body diameter", "Lmm", 2), ("hole_len_ox", "Oxidiser hole length", "Lmm", 2), ("hole_len_fuel", "Fuel hole length", "Lmm", 2), ("annulus_len", "Annulus length", "Lmm", 2),
              ("jet_ox", "Oxidiser velocity", "m/s", 1), ("jet_fuel", "Fuel velocity", "m/s", 1), ("spray", "Spray half angle", "deg", 1), ("port_w", "Pintle port width", "Lmm", 3), ("skip_d", "Skip distance over pintle diameter", "", 3),
              ("pintle_bore", "Pintle bore", "Lmm", 2), ("web", "Smallest gap on the face", "Lmm", 2), ("hole_spare", "Smallest passage over its limit", "Lmm", 3), ("recess_d", "Recess over bore", "", 3), ("T_wall_gas", "Hottest gas at the wall", "T", 0),
              ("hf_share", "Highest share of the response to grow", "", 3), ("cav_damp", "Cavity damping, first tangential", "1/s", 3), ("baffle_hz", "Mode between baffle blades", "Hz", 0), ("baffle_len", "Baffle length over chamber radius", "", 3)],
    feed=[("fuel_spare", "Spare fuel pressure", "P", None), ("ox_spare", "Spare oxidiser pressure", "P", None),
          ("fuel_flow_spare", "Fuel flow below its limit", "M", 3), ("ox_flow_spare", "Oxidiser flow below its limit", "M", 3)],
    make=[("roof", "Shallowest roof", "deg", 1), ("rib", "Thinnest rib", "Lmm", 3), ("rib_tip", "Rib at the roof tip", "Lmm", 3)] + _COOL,
)


def _injector_row(r):
    """What the inputs of the element types, the face layout and the high-frequency screen move."""
    mm = lambda v: None if v is None else 1e-3 * v      # noqa: E731
    el, jets, f, hf = r["geometry"]["element"], r.get("jets") or {}, r.get("face") or {}, r.get("high_frequency") or {}
    ox, fu = el.get("ox") or {}, el.get("fuel") or {}
    pt = (jets.get("mixing") or {}).get("pintle") or {}
    port = ox if "port_width_mm" in ox else fu
    gaps = [c["value"] for c in f.get("checks", []) if c["unit"] == "mm" and c["limit"] > 0]
    modes, baffle = hf.get("modes") or [], hf.get("baffle") or {}
    first_t = next((m for m in modes if str(m.get("mode", m.get("name", ""))).startswith("1T")), None)
    circ = jets.get("circuits") or [{}, {}]
    tol, wall = r.get("tolerance") or {}, (r.get("wall_gas") or {}).get("wall") or []
    out = {} if r.get("coax") else dict(of_low=tol.get("of_low"), of_high=tol.get("of_high"))      # the coaxial swirl element has these in its own block
    return dict(out, body_d=mm(None if f.get("body_radius_mm") is None else 2 * f["body_radius_mm"]), hole_len_ox=mm(ox.get("hole_length_mm")), hole_len_fuel=mm(fu.get("hole_length_mm")),
                annulus_len=mm(fu.get("length_mm") if "gap_mm" in fu else ox.get("length_mm") if "gap_mm" in ox else None), jet_ox=circ[0].get("velocity"), jet_fuel=circ[-1].get("velocity"),
                spray=next((jets[k] for k in ("combined_half_angle_deg", "resultant_angle_deg") if jets.get(k) is not None), None), port_w=mm(port.get("port_width_mm")), skip_d=pt.get("skip_over_diameter"), pintle_bore=mm(el.get("pintle_bore_d_mm")),
                web=mm(min(gaps, default=None)), hole_spare=mm(min((c["value"] - c["limit"] for c in f.get("checks", []) if "hole diameter" in c["name"]), default=None)),
                recess_d=((jets.get("mixing") or {}).get("coaxial") or {}).get("recess_over_bore"), T_wall_gas=max((float(w["T_gas_K"]) for w in wall if w.get("T_gas_K")), default=None), hf_share=max((m["injector_response"]["share_to_grow"] for m in modes if (m.get("injector_response") or {}).get("share_to_grow") is not None), default=None),
                cav_damp=((first_t or {}).get("cavity") or {}).get("damping_per_s"), baffle_hz=baffle.get("compartment_mode_hz"),
                baffle_len=next((c["value"] for c in baffle.get("checks", [])), None))


def _range_row(cfg, stage, ctx):
    """The RANGE_COLUMNS values of one design, in SI (deg for angles). None where the design cannot give one."""
    t1 = compute.tier1(cfg)
    perf, geo, fd = t1["perf"], t1["geometry"], t1.get("feed") or {}
    row = dict(notes=_missing(cfg, stage), isp=perf["isp_sl"], d_t=geo["d_t"], mdot=perf["mdot"], length=geo["length"], d_e=geo["d_e"], sep=perf["pe_over_psep"], cd=perf["cd_throat"])
    for k, name in (("fuel", "fuel_flow_spare"), ("ox", "ox_flow_spare")):
        f = fd.get(k) or {}
        row[name] = None if f.get("mdot_max") is None else f["mdot_max"] - f["mdot"]
    row["ox_spare"] = (fd.get("ox") or {}).get("available_for_jacket")
    if t1["circuits"]:
        pr = t1["circuits"][0]["printability"]
        row.update(roof=pr.get("min_roof_deg"), rib=pr.get("min_rib"), rib_tip=pr.get("min_rib_tip"))
    if cfg.cooling is not None:
        res = compute.analyse_cooled(cfg)[0]
        m = _metrics(res)
        row.update(_res=res, T_wg=m["T_wg_max_K"], T_out=m["T_coolant_out_K"], **{a: None if m[b] is None else m[b] * 1e5
                                                                         for a, b in (("jacket_dp", "jacket_dp_bar"), ("fuel_spare", "pressure_margin_bar"))})
    if stage in ("structure", "material") and cfg.structures is not None and cfg.cooling is not None:
        from bsep_sim.server import tier3
        scr = tier3.stress(cfg, {}, ctx)
        sm = scr["summary"]
        row.update(sf_yield=sm.get("min_sf_yield"), melan=sm.get("max_melan_hot"))
        if sm.get("structures_ok") == 0.0:
            row["notes"].append(_screen_reason(scr["flags"]))          # the survival checks need the screen, so they have nothing to add
        elif stage == "structure" and cfg.structures.closeout_thickness is None:
            row["notes"].append("The survival checks did not run: the closeout thickness is not set.")
        elif stage == "structure":
            from bsep_sim.server import st_tasks
            sv = st_tasks.survival(cfg, {}, ctx)
            if not sv["assessed"]:
                row["notes"].append("The survival checks did not run: " + str(sv["why"]).removeprefix("SURVIVAL:").strip().rstrip(".") + ".")
            else:
                row.update(ms_proof=sv["min_MS_proof"], ms_burst=sv["min_MS_burst"], creep=sv["creep"]["liner_screen"]["fraction"])
    if stage == "injector" and (cfg.injector or cfg.orifice_injector) is not None:
        from bsep_sim.server import tier3
        r = tier3.injector(cfg, {}, ctx)
        if r.get("coax"):
            row.update(recess_no=r["coax"]["sheets"]["recess_number"], of_low=r["coax"]["tolerance"]["of_low"], of_high=r["coax"]["tolerance"]["of_high"])
        if r.get("face"):
            f = r["face"]
            row.update(post_gap=None if f.get("post_clearance_mm") is None else 1e-3 * f["post_clearance_mm"],
                       plate_cover=None if f.get("plate_outer_d_mm") is None else 5e-4 * (f["plate_outer_d_mm"] - f["chamber_bore_d_mm"]))
        if cfg.injector is not None:
            row.update(_injector_row(r))
        for e, k in zip(r["elements"], ("ox", "fuel")):
            if e.get("d_hole_mm") is not None:
                row[f"hole_{k}"] = 1e-3 * e["d_hole_mm"]
            elif "R_n_mm" in e:
                row.update({f"bore_{k}": 2e-3 * e["R_n_mm"], f"film_{k}": 1e-3 * e["film_mm"], f"dp_{k}": 1e5 * e["dp_friction_bar"]})
    return row


class _Quiet:
    """The caller reports progress per point, so the tasks used inside a point report none."""

    def __init__(self, ctx):
        self.check, self.cancelled = ctx.check, ctx.cancelled

    def progress(self, frac=None, msg=""):
        pass

    own_progress = progress


def _wall_state(cfg, T_wg, res=None):
    """The hot-wall limit and the melting point of one design, and which of the two its wall is above ("melting", "limit" or None). They come from
    compute.study_limit_defaults, so a design with no limit of its own is held to the strength data of its liner, as in the studies."""
    d = compute.study_limit_defaults(cfg, compute.merged_limits(None, cfg))
    limit = next((x["limit"] for x in d["limits"] if x["kind"] == "wall"), None)
    melt = (d["melting"] or {}).get("limit")
    over = None if T_wg is None else "melting" if melt is not None and T_wg > melt else "limit" if limit is not None and T_wg > limit else None
    note = None if T_wg is None or not d["wall_note"] else d["wall_note"].split(":")[0].rstrip(".") + ", so this wall is not checked."
    notes = [note] if note else []
    if res is not None and over is None:          # under both for the run alone: with the heat that spreads sideways
        for name, lim in (("melting", melt), ("limit", limit)):
            j = compute.judge_wall(res, cfg, lim, n=12)
            if j is not None and over is None and (not j.ok or j.open):
                over = None if j.open else name
                notes.append("Hot wall: " + j.text() + ".")
    return dict(limit_K=limit, melt_K=melt, wall=over), notes


def _missing(cfg, stage):
    """Why a stage has no result at all for this design, in words, or an empty list."""
    out = []
    if stage in ("cooling", "structure", "material", "make") and cfg.cooling is None:
        out.append("The design has no cooling circuit.")
    elif stage in ("structure", "material") and cfg.structures is None:
        out.append("The wall screen did not run: the design has no structures block.")
    if stage == "injector" and cfg.injector is None and cfg.orifice_injector is None:
        out.append("The design has no injector.")
    if stage == "feed" and cfg.feed is None:
        out.append("The design has no feed pressures.")
    return out


def _screen_reason(flags):
    """The engine's own words for a wall screen that could not run. Other STRUCTURES flags, such as the source of the material properties, can come before it."""
    text = next((f for f in flags if f.startswith("STRUCTURES: no allowable data") or f.startswith("STRUCTURES: no data for") and "structures not assessed" in f),
                "the wall is outside the material tables")
    text = re.sub(r"station x = [-\d.]+ mm: ", "", text.split(":", 1)[-1])      # the station moves with the design, the reason does not
    return "The wall screen did not run: " + text.strip().rstrip(".") + "."


def st_range(cfg, p, ctx):
    """One input moved over a span (the Range chip), everything else as the open design. p: paths (written together), values, stage."""
    paths, values, stage = p.get("paths"), p.get("values"), p.get("stage", "combustion")
    if not isinstance(paths, list) or not 1 <= len(paths) <= 4 or not all(isinstance(x, str) and 0 < len(x) <= 80 for x in paths):
        raise inputs.InputError([dict(path="paths", message="1 to 4 input paths")])
    if not isinstance(values, list) or not 1 <= len(values) <= 25 or not all(isinstance(x, (int, float, str)) and not isinstance(x, bool) for x in values):
        raise inputs.InputError([dict(path="values", message="1 to 25 numbers or choices")])
    if stage not in RANGE_COLUMNS:
        raise inputs.InputError([dict(path="stage", message="one of " + ", ".join(RANGE_COLUMNS))])
    ctx.own_progress()
    keys, rows = [c[0] for c in RANGE_COLUMNS[stage]], []
    for i, x in enumerate(values):
        ctx.check()
        ctx.progress(i / len(values), f"point {i + 1} of {len(values)}")
        patch = {path: x for path in paths}
        if "operating.fuel" in paths or "operating.oxidizer" in paths:          # the temperatures and the coolant go with the propellants
            patch.update(pair_patch(cfg, *((x, cfg.operating.oxidizer) if "operating.fuel" in paths else (cfg.operating.fuel, x)))[0])
        if "chamber.divergent" in paths:
            patch = shape_patch(cfg, x)
        c2, err = _variant(cfg, patch)
        if c2 is None:
            rows.append(dict(x=x, error=err))
            continue
        try:
            got = _range_row(c2, stage, _Quiet(ctx))
        except Exception as e:  # noqa: BLE001 - a point that has no solution is shown as such, the others still run
            rows.append(dict(x=x, error=str(e) if len(str(e)) <= 500 else str(e)[:500].rsplit(" ", 1)[0] + " ..."))
            continue
        wall, unchecked = _wall_state(c2, got.get("T_wg"), got.get("_res"))
        rows.append(dict(x=x, notes=got["notes"] + unchecked, **wall, **{k: got.get(k) for k in keys}))
    cols = [dict(key=k, label=lab, kind=kind, dp=dp) for k, lab, kind, dp in RANGE_COLUMNS[stage] if any(r.get(k) is not None for r in rows)]
    walls = {r.get("limit_K") for r in rows if "error" not in r}
    return dict(task="st_range", stage=stage, paths=paths, columns=cols, rows=rows, limit_K=walls.pop() if len(walls) == 1 else None,      # one line on the chart when every row has the same limit
                throat_held=cfg.chamber.r_t is not None)


_SHAPE = ("chamber.eps", "chamber.l_frac", "chamber.theta_n_deg", "chamber.theta_e_deg", "chamber.r2_over_rt", "chamber.divergent", "chamber.alpha_deg")


def shape_patch(cfg, shape):
    """What a nozzle shape needs besides its name, where the design does not hold it: a 15 degree cone, a bell of 80 % length, angles from Rao's
    chart when only one is held, and throat radii the method of characteristics can start from."""
    c, out = cfg.chamber, {"chamber.divergent": shape}
    if shape == "cone":
        if c.alpha_deg is None:
            out["chamber.alpha_deg"] = 15.0
        return out
    if c.l_frac is None:
        out["chamber.l_frac"] = 0.8
    if shape == "parabola" and (c.theta_n_deg is None) != (c.theta_e_deg is None):
        out.update({"chamber.theta_n_deg": None, "chamber.theta_e_deg": None})
    if shape in ("tic", "toc"):
        if not c.r2_over_rt > 0:
            out["chamber.r2_over_rt"] = 0.382
        if c.r1_over_rt < 0.6:
            out["chamber.r1_over_rt"] = 1.5
    return out


def _nozzle_row(cfg, march, contour):
    """Gas-side results of one design in SI (angles in deg, residence time in s), from the first tier, so a number here is the one the pages show."""
    import math

    from bsep_sim.nozzle import performance
    from bsep_sim.stability.chug import gas_residence_time_gamma
    t1 = compute.tier1(cfg.model_copy(update=dict(cooling=None, feed=None)))
    p, g, c = t1["perf"], t1["geometry"], cfg.chamber
    lam, isp_div = p["lambda_div"], p["isp_sl_div"]
    if p["separated"]:
        isp_div = None      # the divergence loss is worked out for a nozzle that flows full
    x, r = g["contour_x_mm"], g["contour_r_mm"]
    area = 2 * math.pi * sum(0.5 * (r[i] + r[i + 1]) * math.hypot(x[i + 1] - x[i], r[i + 1] - r[i]) for i in range(len(x) - 1)) * 1e-6
    psep = p["pe_over_psep"]
    row = dict(isp=p["isp_sl"], isp_div=isp_div, isp_vac=p["isp_vac_ideal"] * p["eta_cstar"], cf=p["cf_amb"], cf_vac=p["cf_vac"], pe=p["pe"], pe_over_pa=p["pe_over_pamb"],
               sep=psep if psep is not None and math.isfinite(psep) else None, separated=p["separated"], lam=lam, cd=p["cd_throat"], eps=p["eps"], thrust=p["thrust"], mdot=p["mdot"],
               d_t=g["d_t"], d_e=g["d_e"], d_c=g["d_c"], length=g["length"], l_chamber=-g["x_injector"], l_div=g["x_exit"], v_chamber=g["v_chamber"], area=area,
               t_res=gas_residence_time_gamma(g["l_star"], p["cstar"], p["gamma"]), theta_n=p["bell_theta_n_deg"] or p["moc_theta_arc_deg"], theta_e=p["bell_theta_e_deg"] or p["moc_theta_exit_deg"])
    if march and cfg.cooling is not None:
        m = _metrics(compute.analyse_cooled(cfg)[0])
        row.update(T_wg=m["T_wg_max_K"], q=None if m["q_max_MW_m2"] is None else 1e6 * m["q_max_MW_m2"])
    if contour:
        k = max(1, len(x) // 240)
        i = sorted(set(range(0, len(x), k)) | {len(x) - 1, min(range(len(r)), key=lambda j: r[j])})
        row["contour"] = dict(x_mm=[float(x[j]) for j in i], r_mm=[float(r[j]) for j in i])
    return row


def st_nozzle(cfg, p, ctx):
    """The nozzle of the open design with a few inputs changed, one row for each item. p: items = [{x, patch}] with paths of the operating and
    chamber blocks, or {x, alt} for an altitude in m on the throat of the design; march (hot wall too); contour (the wall of each)."""
    items = p.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= 40 or not all(isinstance(i, dict) for i in items):
        raise inputs.InputError([dict(path="items", message="1 to 40 designs")])
    ctx.own_progress()
    rows, r_t = [], None
    for n, it in enumerate(items):
        ctx.check()
        ctx.progress(n / len(items), f"point {n + 1} of {len(items)}")
        x, patch, alt = it.get("x"), dict(it.get("patch") or {}), it.get("alt")
        if not all(isinstance(k, str) and k.startswith(("chamber.", "operating.")) for k in patch):
            raise inputs.InputError([dict(path="items", message="only inputs of the operating point and the chamber")])
        if "chamber.divergent" in patch:
            patch = {**shape_patch(cfg, patch["chamber.divergent"]), **patch}
        if cfg.chamber.lambda_div is not None and any(k in _SHAPE for k in patch):
            patch.setdefault("chamber.lambda_div", None)      # it was given for the bell of the design
        try:
            if alt is not None:
                from bsep_sim.flight import atmosphere
                if r_t is None:
                    r_t = compute.tier1(cfg.model_copy(update=dict(cooling=None, feed=None)))["geometry"]["r_t"]
                patch.update({"chamber.thrust": None, "chamber.r_t": r_t, "operating.p_amb": atmosphere.pressure(float(alt))})
            c2, err = _variant(cfg, patch)
            rows.append(dict(x=x, error=err) if c2 is None else dict(x=x, **_nozzle_row(c2, bool(p.get("march")), bool(p.get("contour")))))
        except Exception as e:  # noqa: BLE001 - a point that has no solution is shown as such, the others still run
            rows.append(dict(x=x, error=str(e)[:300]))
    return dict(task="st_nozzle", rows=rows, throat_held=cfg.chamber.r_t is not None)


TASKS = dict(st_materials=st_materials, st_coolants=st_coolants, st_variants=st_variants, st_pairs=st_pairs, jacket_start=jacket_start, jacket_check=jacket_check, st_opmap=st_opmap, st_range=st_range, st_nozzle=st_nozzle)
DESCRIPTIONS = dict(jacket_start="a cooling jacket to start from on an engine that has none", jacket_check="whether the jacket of a new engine keeps its limits, or a start size that does", st_pairs="the design with each propellant pair and its cooling", st_variants="the design beside variants of it: hot wall, outlet, pressure drop", st_materials="the design with each liner material: hot wall, its limit, margins, yield factor and life", st_coolants="the jacket with each coolant: hot wall, outlet, pressure drop", st_opmap="fixed hardware over a grid of chamber pressure and O/F",
                    st_range="one input over its Range: the results of its stage at each value", st_nozzle="the nozzle with a few inputs changed: size, thrust coefficient, exit pressure, separation, contour")
