# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Lay out a ReportData as a list of blocks, then render the blocks to HTML (self-contained, inline SVG) and Markdown
(figures as files). Every number shown is read from the analysis objects or the files written beside the report; the
only judgements made here are comparisons against limits the config or a model states, and each says which."""
from __future__ import annotations

import csv
import re
import html
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml

from bsep_sim import ranks
from bsep_sim.engine.analysis import delivered_losses
from bsep_sim.engine.wall_limit import bare_text, bare_wall, design_limits, double_wall, wall_limit
from bsep_sim.plain import plain
from bsep_sim.report import figures as fg
from bsep_sim.textio import dump_json

STATUS_CLASS = {"PASS": "ok", "FAIL": "bad", "NO DATA": "bad", "NOT CHECKED": "warn", "REVIEW": "warn", "ASSUMED": "warn", "RELIES ON LAYER": "warn", "RELIES ON RESIDUAL": "warn",
                "INFO": "info", "NOT RUN": "info", "CHANGED": "warn"}
REG_CLASS = {"VERIFIED": "ok", "VALIDATED-WITH-RESIDUAL": "ok", "CROSS-CHECKED": "ok", "PENDING": "warn",
             "BLOCKED": "bad", "FAILED": "bad"}


def severity(flag):
    """'bad' constraint violated or no data; 'warn' UNVALIDATED / extrapolated / not modelled; 'info' otherwise."""
    f = flag.upper()
    if f.startswith("SURVIVAL: NEGATIVE"):
        return "bad"
    if flag.startswith(("FEED", "STRUCTURES", "NOZZLE", "BULK BOILING", "CHUG", "MANIFOLD", "GAS SIDE SCALED")) \
            or "SATURATED" in f or "NO ALLOWABLE" in f or re.search(r"\bFAIL\b", flag) or (flag.startswith("HOT WALL") and "above the limit" in flag):
        return "bad"
    if "UNVALIDATED" in f or "EXTRAPOLAT" in f or "NOT MODELLED" in f or "NOT COMPUTED" in f or "SUPERHEAT" in f \
            or "OUTSIDE" in f or "NOT ASSESSED" in f or "NOT APPLICABLE" in f or "NOT EVALUATED" in f or "NOT APPLIED" in f or "NOT USED" in f or "NOT CHECKED" in f or "NO CLEAR PASS" in f:
        return "warn"
    return "info"


def num(v, sig=4):
    if v is None:
        return "-"
    if isinstance(v, (bool, np.bool_)):
        return "yes" if v else "no"
    if isinstance(v, (int, np.integer)):
        return f"{int(v):d}"
    if isinstance(v, (float, np.floating)):
        v = float(v)
        if not math.isfinite(v):
            return "-"
        if v == 0:
            return "0"
        a = abs(v)
        if 1e-3 <= a < 1e6:
            d = max(sig - 1 - int(math.floor(math.log10(a))), 0)
            t = f"{v:.{d}f}"
            return t.rstrip("0").rstrip(".") if "." in t else t
        return f"{v:.{sig - 1}e}"
    return str(v)


class Doc:
    def __init__(self):
        self.blocks = []
        self.n = 0

    def h(self, text, anchor):
        self.n += 1
        self.blocks.append(("h2", f"{self.n}. {text}", anchor))

    def h3(self, text):
        self.blocks.append(("h3", text))

    def p(self, text):
        self.blocks.append(("p", text))

    def table(self, cols, rows, status_col=None, cls=None, num_cols=None, topic=None):
        """topic: the wiki topic of every row, or one per row. It adds the validation rank of the results as the last column, a dash in a row that says it was not checked."""
        if topic is not None:
            tt = [topic] * len(rows) if isinstance(topic, str) else topic
            if len(tt) != len(rows):
                raise ValueError("one topic per row")
            cols, rows = [*cols, "rank"], [[*r, "-" if ranks.unchecked(r) else ranks.text(t)] for r, t in zip(rows, tt)]
        self.blocks.append(("table", cols, rows, status_col, cls, num_cols))

    def fig(self, name, svg, caption, topic):
        if svg:
            self.blocks.append(("fig", name, svg, f"{caption} Rank: {ranks.text(topic)}."))

    def flags(self, flags):
        if flags:
            self.blocks.append(("flags", list(flags)))

    def pre(self, text):
        self.blocks.append(("pre", text))


# --- checks --------------------------------------------------------------------------------------------------------
def threshold_text(b):
    """(residual, sentence) for the residual at which peak T_wg reaches the tensile-data edge; the start-up
    figure when the transient was run, else the steady one. None without a threshold."""
    t0 = getattr(b, "threshold", None)
    if not t0:
        return None
    ts = getattr(b, "threshold_startup", None)
    if t0.get("note") and t0["pred_over_meas"] != t0["pred_over_meas"]:
        return float("nan"), t0["note"]
    if t0["pred_over_meas"] == 1.0:
        return 1.0, f"steady T_wg max inside the {t0['T_limit']:.0f} K tensile-data edge as built"
    if ts is not None and ts["pred_over_meas"] == ts["pred_over_meas"]:
        return ts["pred_over_meas"], (f"needs {ts['pred_over_meas']:.2f}x for peak T_wg <= {t0['T_limit']:.0f} K "
                                      f"(steady {t0['pred_over_meas']:.2f}x plus start-up overshoot "
                                      f"{ts['overshoot_K']:.0f} K)")
    return t0["pred_over_meas"], (f"needs {t0['pred_over_meas']:.2f}x for steady T_wg <= {t0['T_limit']:.0f} K "
                                  "(start-up overshoot not evaluated)")


def layer_basis(cfg):
    """Where the silica layer comes from. The config holds a thickness and a conductivity and has no field for a test."""
    return (f"config input (deposit block, k {cfg.deposit.conductivity:g} W/(m K)) with no test of this engine behind it. The hot-wall "
            "result above depends on it, and the bare wall is not in this report")


def heat_load_basis(cfg):
    """Where the gas-side heat load comes from, read from the gas_side block. The config has no field for a heat load
    measured on the engine it describes, so the text always ends by saying that none is held."""
    g = cfg.gas_side
    parts = ["integral boundary-layer model" if g is not None and g.model == "integral" else "Bartz correlation"]
    if g is not None:
        if g.ratio_table:
            parts.append(f"ratio table {Path(g.ratio_table).name} carried to this engine by x/r_t")
        if g.scale != 1.0:
            parts.append(f"assumed factor {g.scale:g} from the config")
        if g.roughness is not None:
            parts.append("rough-wall factor")
        if g.radiation:
            parts.append("gas radiation added")
    return ", ".join(parts) + ". The config holds no heat load measured on this engine"


def wall_criterion(w, T):
    """Text of the limit a peak hot-wall temperature is held against (engine/wall_limit.py)."""
    if w.limit is None:
        if w.judge(T) == "FAIL":
            return f"below {w.ceiling:.0f} K ({w.ceiling_source})"
        return (f"{w.note}" if w.unused else f"no strength limit is held for {w.liner}") + (f", under {w.ceiling:.0f} K ({w.ceiling_source})" if w.ceiling is not None else "")
    what = f"{w.source} ({w.limit:.0f} K)" if w.source.startswith("the ") else f"the end of the strength data ({w.limit:.0f} K)" if "end of" in w.source \
        else f"{w.limit:.0f} K ({w.source})"
    text = f"below {what}. Life is a separate check"
    if w.ceiling is not None and T > w.ceiling:
        text += f". The wall is also above {w.ceiling:.0f} K ({w.ceiling_source})"
    return text + (f". {w.note[0].upper()}{w.note[1:]}" if w.unused else "")


def fault_row(res, cfg):
    """The wall of the channel-fault what-if (engine/screens.py) against the hot-wall limit. A case without a steady solution, or with a flow below the
    range of the coolant correlation, shows nothing about the wall."""
    from bsep_sim.engine.analysis import RE_RANGE
    rows = res.fault_rows[1:]
    w, lim = wall_limit(cfg, tensile_table=True), RE_RANGE[cfg.cooling[cfg.channel_fault.circuit].correlation]
    walls = lambda r: [q["wall"] for q in (r["faulty"], r["others"]) if q["wall"] is not None]                 # noqa: E731
    top = lambda r: max([r["faulty"]["T_wg_max"], r["others"]["T_wg_max"], *(v["T"] for v in walls(r))])       # noqa: E731
    lost = [r for r in rows if any(q["T_wg_max"] != q["T_wg_max"] for q in (r["faulty"], r["others"]))]
    ok = [r for r in rows if not any(r is q for q in lost)]
    slow = [r for r in ok if min(r["faulty"]["Re_min"], r["others"]["Re_min"]) < lim]
    name = lambda r: r["case"].split(" (")[0]                                                               # noqa: E731
    value, st, why = "no steady solution", "NOT CHECKED", []
    if ok:
        worst = max(ok, key=top)
        value, st = f"hot wall {num(top(worst))} K, {name(worst)}", w.judge(top(worst))
        near = [r for r in ok if any(v["state"] == "check" for v in walls(r))]
        if st == "PASS" and near:
            st = "REVIEW"
            why.append("part of the wall comes close to the limit and could not be solved in 2-D with " + ", ".join(name(r) for r in near))
        elif st == "PASS" and (cfg.deposit is not None or cfg.coating is not None):
            st = "RELIES ON LAYER"
    if lost:
        why.append("no steady solution with " + ", ".join(name(r) for r in lost))
    if slow:
        why.append(f"the Reynolds number falls to {min(min(r['faulty']['Re_min'], r['others']['Re_min']) for r in slow):.0f} with {', '.join(name(r) for r in slow)}, below the {lim:g} that the coolant correlation is for")
    if (lost or slow) and st != "FAIL":
        st = "NOT CHECKED"
    return ["Faulty channel", value, "; ".join([wall_criterion(w, top(max(ok, key=top)) if ok else float("nan")), *why]), st, "Cooling"]


def part_rows(res):
    """Rows of the fatigue verdict and of every pressure-part check (structures/checks.py). Where the checks could not run it is one NOT CHECKED row with the reason."""
    from bsep_sim.structures import checks as parts
    lcf, out = parts.fatigue_row(res), []
    for r in [dict(lcf, name="Wall LCF life")] + [r for r in parts.of(res)["rows"] if r["name"] not in (parts.FATIGUE, "Wall outside the cooling jacket")]:
        v = "-" if r["value"] is None else num(r["value"], 3) + (" cycles" if r["name"] == "Wall LCF life" else "")
        out.append([r["name"], v, ". ".join(q for q in (r["limit"], r["why"]) if q) or "-", r["status"], "Structures"])
    return out


def _config_name(d) -> str:
    """The config file as a report names it: without its folder, since a report is passed on."""
    return Path(d.config_path).name if d.config_path else "the design open in the app"


def _open(note):
    """Status of a check with no result: NOT RUN when the user left it out, NOT CHECKED when it could not run."""
    from bsep_sim.report.collect import LEFT_OUT
    return "NOT CHECKED" if note not in ("", LEFT_OUT) else "NOT RUN"


def chf_row(res):
    """The burnout row of a cooled engine. Without a margin it says why: no model for the coolant, or nothing boils."""
    from bsep_sim.heat import boiling
    sm, flags, b = res.summary, res.flags, boiling.burnout(res.summary)
    crit = f"> {boiling.LIMIT:g}, and {boiling.CAUTION:g} for the +/-20 % in-sample scatter of Meyer 1998"
    row = lambda v, c, st: ["Coolant CHF margin", v, c, st, "Cooling"]                                       # noqa: E731
    v = "-" if b is None else b["text"] if b["margin"] is None or b["status"] != "PASS" else num(b["margin"], 3)
    if any(f.startswith("bulk IPA saturated") for f in flags):
        return row(v, "the coolant reaches saturation in the jacket, and two-phase flow is not modelled", "FAIL")
    if b is not None and b["status"] == "FAIL":
        return row(v, crit, "FAIL")
    none = {k["cfg"].coolant for k in res.circuits if k["cfg"].coolant != "IPA" and getattr(k["cfg"], "correlation", "") != "liu_winterton"}          # the boiling option brings its own limit
    if none:
        return row(v, f"boiling and burnout are not modelled for {', '.join(sorted(none))}", "NOT CHECKED")
    if any("boiling screen not computed" in f for f in flags):
        return row(v, "part of the jacket is too close to critical saturation for the boiling screen", "NOT CHECKED")
    if b is None:
        return row("-", "no boiling: the coolant is above its critical pressure or the wall is below saturation", "INFO")
    if b["status"] == "PASS" and any("Meyer extrapolated" in f for f in flags):
        return row(v, crit + ", used outside its data", "REVIEW")
    return row(v, crit, b["status"])


SHOWN = {"m": (1e3, "mm")}


RESULT_LIMITS = dict(T_wg_melt=("T_wg_max", "Peak hot-wall temperature (melting)", "K"))          # a pressure to spare is held by the feed rows


def result_limit_rows(res):
    """The design file's own limits on a result of the run, by the comparison of the app."""
    from bsep_sim.server.compute import evaluate_limits
    rows = []
    for k, (key, label, unit) in RESULT_LIMITS.items():
        v = (res.config.limits or {}).get(k)
        if v is None:
            continue
        v = v if isinstance(v, dict) else {}
        T = res.summary.get(v.get("metric") or key)
        lim = {"label": label, "source": "the design file", **{a: b for a, b in v.items() if a in ("min", "max", "label", "source") and b is not None}, "unit": unit}
        if lim.get("min") is None and lim.get("max") is None:
            rows.append([f"Design limit {k}", "-", "the entry holds no min or max", "NOT CHECKED", "Design limits"])
        elif T is None or not math.isfinite(T):
            rows.append([lim["label"], "-", "the design asks for it and this run has no result", "NOT CHECKED", "Design limits"])
        else:
            rows.append(_limit_row(evaluate_limits({k: T}, {k: lim})[0]))
    return rows


def _limit_row(c):
    if c["name"] == "roof_min":      # held from horizontal, read as overhang from vertical, as on every page of the app
        c = dict(c, label="Channel roof overhang from vertical, as printed", value=90.0 - c["value"], min=None, max=None if c["min"] is None else 90.0 - c["min"])
    f, u = SHOWN.get(c["unit"], (1.0, c["unit"]))
    crit = " and ".join(f"{s} {num(c[b] * f, 4)} {u}" for s, b in ((">=", "min"), ("<=", "max")) if c[b] is not None)
    return [c["label"], f"{num(c['value'] * f, 4)} {u}", f"{crit} ({c['source']})", "PASS" if c["ok"] else "FAIL", "Design limits"]


DECIDE = ("REVIEW", "RELIES ON LAYER", "RELIES ON RESIDUAL")          # a value close to its limit, without a rule, or held up by an assumption


def sort_checks(rows) -> dict:
    """The rows of `checks` by what they ask for: failed, open, decide (needs a person), left_out (by --no-regen) and not_run (parts a command never runs).
    The registry is about the program and has its own command, so its decisions do not count here."""
    left = [r for r in rows if r[3] == "NOT RUN" and r[4] in ("Cooling", "Structures")]
    return dict(failed=[r for r in rows if r[3] == "FAIL"], open=[r for r in rows if r[3] in ("NOT CHECKED", "NO DATA")],
                decide=[r for r in rows if r[3] in DECIDE and r[4] != "Verification"], left_out=left, not_run=[r for r in rows if r[3] == "NOT RUN" and r not in left])


def least_margin(cfg, prop):
    """(least spare supply pressure in Pa, where it comes from): limits.fuel_p_margin or ox_p_margin of the design, else 0."""
    own = design_limits(cfg).get(f"{prop}_p_margin")
    need = own.get("min") if isinstance(own, dict) else None
    return (0.0, "") if need is None else (max(0.0, float(need)), own.get("source") or "the design file")          # a pass below 0 is no spare pressure


def is_short(margin, need, supply) -> bool:
    """Whether a spare pressure is below what is asked for. A difference of 1e-9 of the supply pressure is round-off, as in evaluate_limits."""
    return margin < need - 1e-9 * max(1.0, supply)


def design_limit_rows(cfg):
    """One row for every limit of the design on its drawing, from its file or its named profile (minimum rib, liner, channel, roof angle, L*), evaluated by the same code as in the app."""
    from bsep_sim.server import compute
    own = {k: v for k, v in design_limits(cfg).items() if k not in ("T_wg_max", "T_wg_melt", "fuel_p_margin", "ox_p_margin")}
    if not own:
        return []
    t, got = compute.tier1(cfg), {}
    for c in [c for circ in t["circuits"] for c in circ["printability"]["checks"]] + t["limits"]:
        if c["name"] not in got or not c["ok"]:
            got[c["name"]] = c
    rows = []
    for k, v in own.items():
        c = got.get(k)
        if c is None or (c["min"] is None and c["max"] is None):
            rows.append([f"Design limit {k}", "-", "the entry holds no min or max" if c is not None or not isinstance(v, dict) else
                         "nothing in this design is checked against this name", "NOT CHECKED", "Design limits"])
            continue
        rows.append(_limit_row(c))
    return rows


def checks(d):
    res, cfg, sm = d.res, d.cfg, d.res.summary
    rows = []

    def add(check, value, criterion, status, where):
        rows.append([check, value, criterion, status, where])

    if "nozzle_separated" in sm:
        add("Nozzle flow at sea level", f"p_e/p_sep {num(sm.get('pe_over_psep'), 3)}", "attached (Schmucker)",
            "FAIL" if sm["nozzle_separated"] else "PASS", "Performance")
    else:
        why = next((f.split("not applicable: ", 1)[1] for f in res.flags if f.startswith("nozzle separation check not applicable")), "no result")
        add("Nozzle flow at sea level", "-", f"attached (Schmucker): {why}", "NOT CHECKED", "Performance")
    if res.regen is not None:
        lo, hi = res.liner.T_range
        add("Hot-wall conductivity data", f"T_wg max {num(sm['T_wg_max'])} K", f"inside {res.liner.name} conductivity data "
            f"({hi:.0f} K); says nothing about strength", "INFO" if sm["T_wg_max"] <= hi else "NO DATA", "Cooling")
        from bsep_sim.heat.wall_section import judge
        w = wall_limit(cfg, tensile_table=True)
        hold = w.limit if w.limit is not None else w.ceiling
        j = None if hold is None else judge(res, hold)
        two = max((t for t in (None if j is None else j.T_section, sm.get("wall2d_T_wg_max")) if t is not None), default=None)
        top = max(sm["T_wg_max"], two or 0.0)
        st = w.judge(top)
        if st == "PASS":
            st = "REVIEW" if j.open else "RELIES ON LAYER" if cfg.deposit is not None or cfg.coating is not None else "PASS"
        side = "" if j is None or two is not None else f". With the heat that spreads sideways it stays under {num(j.reach)} K" if not j.open and j.ok else f", NOT CHECKED in 2-D: {j.why}" if j.why else ""
        add("Hot-wall temperature", f"T_wg max {num(sm['T_wg_max'])} K" + (" under the jacket, the wall outside it has no result" if bare_wall(cfg, res.contour) else "") + (f", one-dimensional{side}" if two is None else f", 2-D section {num(two)} K" + (f", solved at {j.solved} station{'s' * (j.solved != 1)}" if j is not None and j.solved else "") + (f", part of the wall NOT CHECKED in 2-D: {j.why}" if j is not None and j.open else "")),
            wall_criterion(w, top), st, "Cooling")
        from bsep_sim.engine.analysis import soot_layer, soot_text
        if soot_layer(cfg):
            add(f"Soot layer on {cfg.operating.oxidizer}/RP-1", f"q max {num(sm['q_max'] / 1e6)} MW/m2, T_wg max {num(sm['T_wg_max'])} K", soot_text(cfg), "REVIEW", "Cooling")
        if "coolant_Re_min" in sm:
            from bsep_sim.report.datasheet import coolant_range
            v, crit, why = coolant_range(res)
            add("Coolant side", f"lowest Reynolds number {v}" + (f", {why[12:]}" if why else ""), f"{crit}, the range of the correlation", "NOT CHECKED" if why else "INFO", "Cooling")
        if cfg.deposit is not None:
            add("Silica layer", f"{cfg.deposit.thickness * 1e6:.0f} um assumed", layer_basis(cfg), "ASSUMED", "Cooling")
        if cfg.coating is not None:
            add("Coating", f"{cfg.coating.thickness * 1e6:.0f} um", "given in the design. No model of the coating cracking or coming off", "ASSUMED", "Cooling")
            for nm, key, lim in (("bond line", "tbc_T_bond_max", cfg.coating.bond_T_limit), ("surface", "tbc_T_surface_max", cfg.coating.surface_T_limit)):
                if lim is not None:
                    add(f"Coating {nm} temperature", f"{num(sm[key])} K", f"<= {lim:g} K (coating block of the design)", "PASS" if sm[key] <= lim else "FAIL", "Cooling")
        g = cfg.gas_side                                 # a heat load set by hand below the correlation makes every wall result better: a decision, not a detail
        add("Heat load", getattr(res, "gas_side_label", "Bartz as published"), heat_load_basis(cfg), "REVIEW" if g is not None and (g.scale < 1 or g.ratio_table) else "ASSUMED", "Cooling")
        rows.append(chf_row(res))
        if getattr(res, "fault_rows", None):
            rows.append(fault_row(res, cfg))
        from bsep_sim.props.fluids import FUEL_COOLANTS
        for prop, flow, names in (("fuel", res.mdot_fuel, FUEL_COOLANTS), ("oxidiser", res.mdot_ox, ("LOX",))):
            ms = [float(c["mdot"]) for c in res.circuits if c["cfg"].coolant in names]
            if sum(ms) > flow * (1 + 1e-6):
                one = max(ms) > flow * (1 + 1e-6)
                add("Coolant flow", f"{num(sum(ms), 3)} kg/s of {prop} in the cooling circuits", f"<= {num(flow, 3)} kg/s, the {prop} flow of the engine" + (
                    "" if one else ". Each circuit is worked out with its own inlet, and circuits in series are not modelled"), "FAIL" if one else "NOT CHECKED", "Cooling")
    else:
        w = wall_limit(cfg)
        why, st = ("the cooling march was left out", "NOT RUN") if cfg.cooling is not None else ("no wall temperature is worked out for a design without cooling", "NOT CHECKED")
        add("Hot-wall temperature", "-", why + (f". The limit is {w.limit:.0f} K ({w.source})" if w.limit is not None else ""), st, "Cooling")
    bare = bare_wall(cfg, res.contour)
    if bare:
        add("Wall outside the cooling jacket", bare_text(bare), "a cooling circuit over the whole wall: temperature, strength and life have no result where there is none", "NOT CHECKED", "Cooling")
    twice = double_wall(cfg, res.contour)
    if twice:
        add("Circuits over the same wall", bare_text(twice), "one circuit at each place: each is worked out as if it had the wall to itself, and nothing checks that the channels of both fit", "NOT CHECKED", "Cooling")
    if cfg.structures is None or res.regen is None:
        why, st = ("the design has no structures block", "NOT CHECKED") if cfg.structures is None else ("it needs the cooling march", "NOT RUN" if cfg.cooling is not None else "NOT CHECKED")
        add("Wall strength", "-", f"{why}: yield, life, proof, burst and buckling have no result", st, "Structures")
        if cfg.cooling is None and cfg.structures is not None:                       # the injector plate and dome need no jacket
            rows.extend(part_rows(res)[2:])
    if cfg.structures is not None and res.regen is not None:
        s = cfg.structures
        if sm.get("structures_ok") == 1.0:
            sf = sm["min_sf_yield"]
            if s.required_sf_yield is not None:
                st, crit = ("PASS" if sf >= s.required_sf_yield else "FAIL"), f">= {s.required_sf_yield:g} (config)"
            else:
                st, crit = ("REVIEW" if sf < 1 else "INFO"), "no required SF set (structures.required_sf_yield)"
            if st == "PASS" and sm.get("structures_beyond_data"):
                st, crit = "NO DATA", crit + ", with properties used outside their data"
            add("Wall yield, steady", f"min SF {num(sf, 3)}", crit, st, "Structures")
        else:
            add("Wall yield, steady", "outside the material tables", "tables cover the wall temperature", "NO DATA",
                "Structures")
        rows.extend(part_rows(res))
    rows.extend(result_limit_rows(res) + design_limit_rows(cfg))
    if cfg.feed is None:
        add("Fuel and oxidiser feed pressure", "-", "the design has no feed block, so nothing compares the pressure it needs with the supply", "NOT CHECKED", "Feed")
    else:
        from bsep_sim.engine import supply
        from bsep_sim.engine.analysis import jacket_dp_short
        why = {p: (supply.missing_flag(p, supply.missing(cfg, p)) or "").removeprefix("NOT CHECKED: ") for p in ("fuel", "ox")}
        low = {p: jacket_dp_short(sm, p) for p in ("fuel", "ox")}
        for prop in ("fuel", "ox"):
            m, name = sm.get(f"{prop}_p_margin"), f"{'Fuel' if prop == 'fuel' else 'Oxidiser'} feed pressure"
            if m is None:
                add(name, "-", "it needs the pressure drop of the jacket, and the cooling march was left out", "NOT CHECKED", "Feed")
            else:
                need, whose = least_margin(cfg, prop)
                add(name, f"margin {num(m / 1e5, 3)} bar", f">= {num(need / 1e5, 3) if whose else '0'}{' bar' if whose else ''} at the delivery limit (feed block{', ' + whose if whose else ''})" + (f": {why[prop]}" if why[prop] else "") + (f". The jacket drop can read low, {low[prop]}" if low[prop] else ""),
                    "FAIL" if is_short(m, need, cfg.feed.p_fuel_delivery if prop == "fuel" else cfg.feed.p_ox_delivery) else "NOT CHECKED" if sm.get(f"{prop}_p_not_included") else "REVIEW" if low[prop] and m - need < sm[f"{prop}_jacket_dp_add_max"] else "PASS", "Feed")
        for prop, mdot, mmax in (("fuel", res.mdot_fuel, cfg.feed.mdot_fuel_max), ("ox", res.mdot_ox,
                                                                                   cfg.feed.mdot_ox_max)):
            if mmax is not None:
                add(f"{'Fuel' if prop == 'fuel' else 'Oxidiser'} flow limit", f"{num(mdot, 3)} kg/s", f"<= {mmax:g} kg/s (feed block)",
                    "PASS" if mdot <= mmax else "FAIL", "Feed")
    b = d.band
    if b is not None and b.applicable:
        ks = [r["pred_over_meas"] for r in b.rows]
        held = f"held {min(ks):.2f}-{max(ks):.2f}x"
        th = threshold_text(b)
        nd = b.needed or {}
        if th is not None:
            k, text = th
            add("Cooling relies on the model's over-prediction", text, held,
                "PASS" if k == 1.0 else ("NO DATA" if k != k else "RELIES ON RESIDUAL"), "Residual band")
        elif "pred_over_meas_from" in nd:
            add("Cooling relies on the model's over-prediction", f"needs {nd['pred_over_meas_from']:.2f}-"
                f"{nd['pred_over_meas_to']:.2f}x for structures data", held, "RELIES ON RESIDUAL", "Residual band")
        elif nd:
            add("Cooling relies on the model's over-prediction", nd["note"], held,
                "PASS" if "no residual needed" in nd["note"] else "NO DATA", "Residual band")
    elif cfg.cooling is not None:
        from bsep_sim.report.collect import BAND_LEFT_OUT
        note = getattr(d, "band_note", "") or BAND_LEFT_OUT
        add("Cooling relies on the model's over-prediction", "-", note, "NOT RUN" if note == BAND_LEFT_OUT else "NOT CHECKED", "Residual band")
    if d.run is not None:
        s, b = d.run.summary, d.run.boiling_check
        add("Transient: coolant bulk boiling", f"from t = {b['t_boil_s']:.2f} s" if b["status"] == "FAIL" else "none" if b["status"] == "PASS" else "not decided",
            f"no bulk boiling until the coolant left in the jacket cannot get hotter. {b['text']}" + (f". Note that {b['hold']}" if b["hold"] else ""), b["status"], "Transient")
        add("Transient: wall superheat", f"{s['superheat_time_s']:.2f} s", "total time with the wall above boiling (onset of nucleate boiling), reported",
            "INFO" if s["superheat_time_s"] == 0 else "REVIEW", "Transient")
    note = lambda part: getattr(d, part + "_note", "")                                                       # noqa: E731
    left = note("transient")
    if d.run is None and cfg.cooling is not None:
        add("Transient: coolant bulk boiling", "-", left or "the transient was not run for this report", _open(left), "Transient")
    if not d.stress and cfg.cooling is not None and cfg.structures is not None:
        left = note("stress") or left
        add("Start-up wall yield", "-", left or "the transient was not run for this report", _open(left), "Transient")
    if d.stress:
        ok = [r for r in d.stress if r["status"] == "ok"]
        out = len(d.stress) - len(ok)
        v = f"min SF {num(min(r['min_sf_yield'] for r in ok), 3)}" if ok else "-"
        add("Start-up wall yield", v + (f", {out}/{len(d.stress)} times outside tables" if out else ""),
            "tables cover every snapshot", "NO DATA" if out else ("REVIEW" if ok and min(
                r["min_sf_yield"] for r in ok) < 1 else "INFO"), "Transient")
    if d.injector is None and cfg.injector is not None:
        add("Injector", "-", note("injector") or "the injector was not sized for this report", _open(note("injector")), "Injector")
    if d.injector is not None:
        for r in d.injector["residuals"]:
            if "fuel_margin_bar" in r and r["residual"].startswith("Ahn & Lee max"):
                add("Fuel margin if the printed swirler Cd is low", f"{num(r['fuel_margin_bar'], 3)} bar",
                    f">= 0 at held Cd residual {r['cd_over_pct']:+.0f} %", "FAIL" if r["fuel_margin_bar"] < 0
                    else "NOT CHECKED" if sm.get("fuel_p_not_included") else "PASS", "Injector")
        if d.injector.get("source") and d.injector.get("fuel_margin_bar") is not None:
            v = d.injector["fuel_margin_bar"]
            add("Fuel margin with the finished injector", f"{num(v, 3)} bar", ">= 0 at its pressure drop", "FAIL" if v < 0 else "NOT CHECKED" if sm.get("fuel_p_not_included") else "PASS",
                "Injector")
        for b in (d.injector.get("boiling") or {}).values():
            add(f"Boiling at the injector, {b['fluid']}", "-" if b["p_vap"] is None else f"vapour pressure {num(b['p_vap'] / 1e5, 3)} bar", f"below the chamber pressure, {num(b['pc'] / 1e5, 3)} bar",
                "PASS" if b["state"] == "liquid" else "INFO" if b["ok"] else "NOT CHECKED", "Injector")
        g = d.injector.get("geometry") or {}
        if g.get("checks"):
            bad = [c for c in g["checks"] if not c["ok"]]
            said = "; ".join(f"{c['name']} {num(c['value'], 3)} {c['unit']}, needs {num(c['limit'], 3)}" for c in bad)
            left = ". Not given: " + ", ".join(g["incomplete"]) if g.get("incomplete") else ""
            add("Injector face can be built", (said or f"{len(g['checks'])} checks pass") + left, "every layout check that has its inputs", "FAIL" if bad else "PASS", "Injector")
        else:
            add("Injector face can be built", "no layout is held for this injector", "every layout check that has its inputs", "NOT CHECKED", "Injector")
        ch = d.injector["chug"]
        add("Chug (Wenzel-Szuch)", f"gain sum {num(ch['gain_sum'], 3)}", "< 1, stable for every delay",
            "PASS" if ch["unconditionally_stable"] else "REVIEW", "Injector")
    if d.registry:
        add("Verification registry", *registry_summary(d.registry), "Verification")
    else:
        add("Verification registry", "-", note("registry") or "the registry was not read for this report", _open(note("registry")), "Verification")
    return rows


def registry_summary(rows):
    """(result, criterion, status) of the registry line in the checks table."""
    from collections import Counter
    c = Counter(r["status"] for r in rows)
    open_ = any(c.get(k) for k in ("FAILED", "BLOCKED", "PENDING"))
    return ", ".join(f"{v} {k}" for k, v in c.items()), "no FAILED, BLOCKED or PENDING entries", "REVIEW" if open_ else "PASS"


# --- layout --------------------------------------------------------------------------------------------------------
def _other_injector(doc, inj):
    """Injector section for the element types of injector/types.py (every type but coax_swirl)."""
    from bsep_sim.injector import drawing
    fl = inj["fluids"]
    if inj.get("source"):
        doc.p(f"A finished injector is used in place of the sized one. Source: {inj['source']}.")
    doc.p(f"{inj['n_elements']} x {inj['name']} at the design point: oxidiser {fl['T_ox']:.1f} K, {fl['rho_ox']:.0f} kg/m³; fuel "
          f"{fl['T_fuel']:.1f} K ({fl['T_fuel_source']}), {fl['rho_fuel']:.0f} kg/m³.")
    doc.table(["circuit", "passage", "area mm²", "Cd", "dP bar", "flow kg/s", "velocity m/s", "momentum rate N per element", "full cone deg"],
              [[r["circuit"], r["passage"], num(r["A_total_mm2"], 4), num(r["Cd"], 3), num(r["dp_bar"], 4), num(r["mdot"], 4),
                num(j["velocity"], 4), num(j["momentum_rate_N"], 4), num(j["full_cone_deg"], 3)] for r, j in zip(inj["elements"], inj["jets"]["circuits"])],
              num_cols=list(range(2, 9)), topic="injector-types")
    bad = [c for c in inj["geometry"]["checks"] if not c["ok"]]
    doc.p("Face layout: " + ("the checks held pass." if not bad else "cannot be built: " + "; ".join(
        f"{c['name']} {c['value']:.2f} against {c['limit']:.2f} {c['unit']}" for c in bad) + "."))
    doc.fig("injector", drawing.sheet(inj["geometry"]), "Element section and injector face, drawn from the geometry block.", "injector-types")
    ch = inj["chug"]
    doc.p(f"Chug (Wenzel-Szuch): gain sum {ch['gain_sum']:.3f}. Unconditionally stable: "
          f"{'yes' if ch['unconditionally_stable'] else 'no'}.")
    doc.flags(inj["flags"])


SENS_OUT = ("T_wg_max_K", "isp_delivered_s", "isp_ideal_s", "pressure_margin_bar")


def sensitivity_section(doc, d):
    """Derivatives of the main results by each input, and a tornado over the ranges that have a source."""
    r = d.sens
    if r is None:
        doc.p(d.sens_note or "Not run for this report.")
        return
    doc.p("A what-if, with no uncertainty stated: one input is moved at a time and the others are held. The derivatives come from a small step. "
          "The bars use only ranges with a source, listed below. An input without one is held.")
    for n in r.notes:
        doc.p(n)
    outs = [o for o in SENS_OUT if o in r.outputs]
    doc.table(["input", "value", "unit", *[f"d({r.outputs[o]['label'].split(',')[0].split(' (')[0]})/d(input), {r.outputs[o]['unit']} per unit" for o in outs]],
              [[i["label"].split(" (")[0], num(i["x0"]), i["unit"], *[num(next(x["dydx"] for x in r.rows if x["input"] == i["name"] and x["output"] == o), 3) for o in outs]] for i in r.inputs],
              num_cols=[1, *range(3, 3 + len(outs))], cls="small", topic="sens-table")
    if not r.ranges:
        doc.p("No input of this design has a stated range, so no bars are drawn.")
    for o in outs if r.ranges else []:
        if any(x["r_swing"] > 1e-3 * abs(r.base[o]) for x in r.tornado(o, True)):          # a chart of changes below 0.1 % shows nothing
            doc.fig(f"tornado_{o}", fg.tornado(r, o, True), f"{r.outputs[o]['label']}: each input over its stated range, the others held. A what-if. No uncertainty is stated.", "sens-tornado")
    if r.ranges:
        doc.table(["input", "from", "to", "unit", "source"], [[x["label"].split(" (")[0], num(x["lo"]), num(x["hi"]), x["unit"], x["source"] + (f" ({x['note']})" if x["note"] else "")] for x in r.ranges],
                  num_cols=[1, 2], cls="small", topic="stated-ranges")
    if r.held:
        label = {i["name"]: i["label"].split(" (")[0] for i in r.inputs}
        doc.p("Held: " + "; ".join(f"{label.get(n, n)} ({why})" for n, why in r.held) + ".")
    for i in r.inputs:
        for w in i["failed"]:
            doc.p(f"{i['label'].split(' (')[0]}: {w}")
    from bsep_sim.optimise import uncertainty as un
    c = un.combine(r)
    doc.h3("Known uncertainty")
    doc.p("Stated measurement errors and held residuals carried to each result (docs/models/uncertainty.md). " + ("" if c["known"] or c["unrun"] else un.NONE))
    if c["known"] or c["unrun"]:
        doc.table(["result", "value", "unit", "known part"], [[o["label"].split(" (")[0], num(o["value"]), o["unit"], o["text"]] for o in c["outputs"].values()], num_cols=[1], cls="small", topic="uncertainty")
        seen = {t["input"]: t for o in c["outputs"].values() for t in o["terms"]}
        if seen:
            doc.p("Terms: " + "; ".join(f"{t['label'].split(' (')[0]}, {t['source']}" + (f" ({t['note']})" if t["note"] else "") for t in seen.values()) + ".")


# Rows about something that the design file states. A study may leave out the structures or the transient, and that is no fault of its designs
STATED = ("Wall outside the cooling jacket", "Circuits over the same wall", "Coolant flow", "Faulty channel", "Maximum expected pressure covers the running jacket",
          "Maximum expected pressure covers the supply", "Proof and burst factors", "Jacket and closeout at proof pressure", "Jacket and closeout at burst pressure",
          "Liner buckling between the ribs", "Liner buckling as a ring held by the ribs")


def stated_open(cfg, res) -> dict:
    """{row: reason} of the STATED rows of the design checks that are not a pass, for the verdict of a study on one of its designs."""
    from bsep_sim.report.collect import ReportData
    heads = ("Inlet manifold at proof and burst", "Outlet manifold at proof and burst")
    given = STATED + (heads if cfg.structures is not None and cfg.structures.header_wall is not None else ())
    word = {"FAIL": "fails", "REVIEW": "needs a decision", "RELIES ON LAYER": "relies on a layer"}
    return {r[0]: f"{r[0]} {word.get(r[3], 'NOT CHECKED')}: {r[1]}. {r[2]}" for r in checks(ReportData(cfg, res)) if r[0] in given and r[3] not in ("PASS", "INFO", "NOT RUN")}


def layout(d) -> Doc:
    res, cfg, sm = d.res, d.cfg, d.res.summary
    o, c = cfg.operating, cfg.chamber
    doc = Doc()

    doc.h("Design checks", "checks")
    doc.p("The rank column gives how well each result has been checked: "
          + ", ".join(f"{r} {n[0].lower() + n[1:]}" for r, n in sorted(ranks.NAMES.items(), reverse=True) if r > 1)
          + ". Input marks a value that was entered or taken from a source. A dash marks a result that was not checked, with the reason in its row."
          + ("" if ranks.features() else f" The table of the ranks is not in this installation, so results read {ranks.NOT_SHOWN}."))
    doc.p("Each row compares a result with a limit stated by the config or by the model that produced it. The "
          "rightmost column names the section with the detail. PASS means inside that limit under the model as "
          "built (no validation implied). RELIES ON RESIDUAL means the design only works if the model over-predicts as much as "
          "it did on engines that fired (section 5). RELIES ON LAYER means the wall is inside its limit only if the assumed silica layer forms or the coating stays on. "
          "NOT CHECKED means that nothing shows whether the limit is met, and the criterion says why. NOT RUN marks a part left out of this report. "
          "ASSUMED marks an input taken from the config or a model with no measurement on this engine behind it.")
    rows = checks(d)
    topics = {"Performance": "separation", "Cooling": "wall-temp", "Residual band": "wall-temp", "Structures": "stress", "Feed": "feed", "Transient": "transient",
              "Injector": "injector", "Verification": "registry", "Design limits": "limit-defs"}
    doc.table(["check", "result", "criterion", "status", "section"], rows, status_col=3,
              topic=["limit-defs" if r[3] == "ASSUMED" else "stability" if r[0].startswith("Chug") else "injector-boiling" if r[0].startswith("Boiling at the injector") else "injector-layout" if r[0] == "Injector face can be built" else "feed" if r[0].startswith("Fuel margin") else topics[r[4]] for r in rows])

    doc.h("Performance", "performance")
    perf_t = ["limit-defs"] * 3 + (["delivered"] * 2 if "isp_sl_delivered" in sm else []) + ["perf"] * 2
    perf = [["chamber pressure Pc", num(o.pc / 1e5), "bar"], ["O/F", num(o.of), "-"],
            ["c* efficiency (input)", num(o.eta_cstar), "-"], *([["thrust, sea level, delivered", num(sm["isp_sl_delivered"] * res.mdot * 9.80665), "N"],
               [f"Isp, sea level, delivered ({delivered_losses(sm)})", num(sm["isp_sl_delivered"]), "s"]] if "isp_sl_delivered" in sm else []),
            ["thrust, sea level, ideal (the size it was drawn for)", num(sm["thrust_sl"]), "N"],
            ["Isp, sea level, ideal (CEA 1-D x c* efficiency)", num(sm["isp_sl"]), "s"]]
    for k, lab, u in (("isp_sl_div", "Isp, sea level with divergence loss", "s"), ("cstar", "c* delivered", "m/s"),
                      ("cf_amb", "Cf ambient", "-"), ("tc_ideal", "Tc ideal", "K"), ("mdot", "total mass flow", "kg/s"),
                      ("mdot_fuel", "fuel flow", "kg/s"), ("mdot_ox", "oxidiser flow", "kg/s"),
                      ("pe_over_psep", "p_e / p_sep (Schmucker)", "-"), ("cd_inviscid", "throat Cd (inviscid)", "-")):
        if k in sm:
            perf.append([lab, num(sm[k]), u])
            perf_t.append(ranks.topic_of_key(k))
    doc.table(["quantity", "value", "unit"], perf, num_cols=[1], cls="kv", topic=perf_t)

    doc.h("Geometry", "geometry")
    doc.fig("contour", fg.contour(res), "Chamber and nozzle contour (axisymmetric, x = 0 at the throat).", "contour")
    geo = [["throat radius", num(sm["r_t_mm"]), "mm"], ["chamber radius", num(sm["r_c_mm"]), "mm"],
           ["exit radius", num(sm["r_e_mm"]), "mm"], ["injector face to exit", num(sm["length_mm"]), "mm"],
           ["L*", num(sm["l_star_m"]), "m"], ["expansion ratio", num(c.eps), "-"],
           ["contraction ratio", num(c.contraction), "-"], ["divergent", c.divergent, ""]]
    doc.table(["quantity", "value", "unit"], geo, num_cols=[1], cls="kv",
              topic=["contour"] * 5 + ["limit-defs"] * 3)

    doc.h("Cooling", "cooling")
    if res.regen is None:
        doc.p("No cooling block: the chamber is not cooled in this analysis.")
    else:
        rows = []
        for i, ci in enumerate(res.circuits):
            k = ci["cfg"]
            rows.append([str(i), k.coolant, str(k.n_channels), k.layout, k.direction, num(ci["mdot"], 3),
                         num(ci["p_in"] / 1e5), num(ci["p_out"] / 1e5), num((ci["p_in"] - ci["p_out"]) / 1e5, 3),
                         num(k.T_in), num(ci["T_out"]), num(ci["Q"] / 1e3)])
        doc.table(["circuit", "coolant", "channels", "layout", "direction", "mdot kg/s", "p in bar", "p out bar",
                   "dp bar", "T in K", "T out K", "Q kW"], rows, num_cols=list(range(5, 12)), topic="wall-temp")
        doc.flags([x for x in res.flags if x.startswith("JACKET PRESSURE DROP")])
        lim = wall_limit(cfg, tensile_table=True).limit
        doc.fig("wall_temperatures", fg.wall_temperatures(res, d.band, lim),
                "Wall and coolant temperatures along the wall (model as built). The shaded band is the hot-wall "
                "temperature at the held R2S 2026 residuals (section 5): what the model implies if it over-predicts "
                "this engine as it did engines that fired.", "wall-temp")
        doc.fig("flux_pressure", fg.flux_pressure(res), "Gas-side heat flux and coolant pressure along the wall.", "heat-load")
        kk = [["q max", num(sm["q_max"] / 1e6), "MW/m²"], ["T_wg max", num(sm["T_wg_max"]), "K"],
              ["T_wc max", num(sm["T_wc_max"]), "K"], ["heat into the jacket", num(sm["Q_jacket"] / 1e3), "kW"],
              ["coolant velocity max", num(sm["u_max"]), "m/s"], ["Bartz driving T0", num(sm["T0_gas"]), "K"]]
        kk_t = ["heat-flux"] + ["wall-temp"] * (len(kk) - 1)
        for k, lab, u, f in (("manifold_min_over_mean", "manifold channel flow min/mean", "-", 1),
                             ("manifold_dp_entry_exit_bar", "manifold entry/exit dp", "bar", 1),
                             ("chf_margin_min", "CHF margin min", "-", 1), ("boil_chf_margin_min", "CHF margin min, boiling floor", "-", 1),
                             ("boil_not_checked_stations", "stations with boiling not checked", "-", 1)):
            if k in sm:
                kk.append([lab, num(sm[k] * f), u])
                kk_t.append(ranks.topic_of_key(k))
        doc.table(["quantity", "value", "unit"], kk, num_cols=[1], cls="kv", topic=kk_t)

    doc.h("Residual band", "band")
    b = d.band
    if b is None or not b.applicable:
        doc.p("Not evaluated: " + (d.band_note or "no band") + ".")
    else:
        doc.p("The regen march has been run blind on engines that fired at R2S 2026. It over-predicted their coolant "
              "temperature rise on every fire with a measurement (registry entry r2s26_steady: " + html.escape(b.source)
              + "). Here the gas side is scaled until this engine's predicted coolant rise falls by each held "
              "residual, and the wall is read at that scale. This shows what the held data imply. It applies "
              "no correction. An engine that needs it to survive has no support from the unmodified model.")
        rows = [[r["residual"], num(r["pred_over_meas"], 3), num(r.get("scale"), 3), num(r.get("dT_coolant")),
                 num(r.get("T_wg_max")), num(r.get("T_wc_max")), num(r.get("min_sf_yield"), 3),
                 r.get("structures", r.get("note", ""))] for r in b.rows]
        doc.table(["held residual", "pred/meas", "gas scale", "coolant rise K", "T_wg max K", "T_wc max K",
                   "min yield SF", "structures"], rows, num_cols=[1, 2, 3, 4, 5, 6], topic="wall-temp")
        th = threshold_text(b)
        if th is not None:
            t0 = b.threshold
            msg = ("Threshold: " + th[1] + ". The gas scale is interpolated between the two computed grid points "
                   f"that bracket the {t0['T_limit']:.0f} K edge of the {d.cfg.structures.tensile_condition} tensile "
                   "data (the structures screen has no allowable above it), and the coolant rise is read at that "
                   "scale.")
            ts = b.threshold_startup
            if ts is not None:
                tr = ts["transient"]
                msg += (f" The start-up overshoot is the firing peak minus steady T_wg of a transient run at the "
                        f"steady-threshold scale s = {tr['scale']:.3f} ({tr['Twg_peak_K']:.0f} K peak, "
                        f"{tr['Twg_steady_K']:.0f} K steady, profile: {ts['profile']}).")
            doc.p(msg)
        elif b.needed:
            nd = b.needed
            doc.p(nd["note"] + (f": between {nd['pred_over_meas_from']:.2f}x and {nd['pred_over_meas_to']:.2f}x "
                                f"(gas scale {nd['scale_from']:g}-{nd['scale_to']:g})."
                                if "pred_over_meas_from" in nd else "."))
        doc.fig("band", fg.band_curve(b), "Hot-wall temperature against the coolant-rise over-prediction it would "
                                          "take, with the ranges held per team.", "wall-temp")
        doc.flags(b.flags)

    doc.h("Structures", "structures")
    if cfg.structures is None or res.regen is None:
        doc.p("Not assessed: " + ("no structures block." if cfg.structures is None else "no cooling block."))
    else:
        s = cfg.structures
        doc.p(f"Station screen (structures/station.py) on every leg: tensile {s.tensile_condition}, modulus "
              f"{s.modulus_condition}, expansion {s.expansion_condition}. Cycle from a uniform {s.T_start:.1f} K "
              "start to steady firing. UNVALIDATED for this chamber.")
        if sm.get("structures_ok") == 1.0:
            from bsep_sim.structures import checks as parts
            rows = [[lab, num(sm.get(k), 3), u] for k, lab, u in (
                ("min_sf_yield", "min yield SF (hot face)", "-"), ("min_sf_yield_tube", "min yield SF (tube)", "-"),
                ("min_sf_rib", "min rib SF", "-"), ("max_melan_hot", "hot-face Melan ratio max", "-"),
                ("max_shakedown_ratio", "shakedown ratio max", "-"), ("min_life", "LCF life min, " + parts.fatigue_row(res)["status"], "cycles"))
                if k in sm]
            doc.table(["quantity", "value", "unit"], rows, num_cols=[1], cls="kv", topic=["life" if r[0].startswith("LCF") else "stress" for r in rows])
            doc.fig("structures", fg.structures(res), "Yield safety factor and shakedown ratio along the wall.", "stress")
        else:
            doc.p("The wall temperature is outside the material tables, so there is no margin to report "
                  "(see the STRUCTURES flag below). Section 5 shows the residual it would take to bring it inside.")
        doc.flags([f for f in res.flags if f.upper().startswith("STRUCTURES")])

    doc.h("Feed budget", "feed")
    if cfg.feed is None:
        doc.p("No feed block.")
    else:
        f = cfg.feed
        rows = []
        for prop, deliv, dpi in (("fuel", f.p_fuel_delivery, f.dp_inj_over_pc_fuel),
                                 ("oxidiser", f.p_ox_delivery, f.dp_inj_over_pc_ox)):
            key = "fuel" if prop == "fuel" else "ox"
            if f"{key}_p_required" in sm:
                rows.append([prop, num(deliv / 1e5), num(dpi), num(sm[f"{key}_p_required"] / 1e5),
                             num(sm[f"{key}_p_margin"] / 1e5, 3),
                             "SHORT" if sm[f"{key}_p_margin"] < 0 else "NOT CHECKED" if sm.get(f"{key}_p_not_included") else "in reach"])
        doc.p("Required interface pressure: chamber, injector, jacket and the losses entered in the feed block. A loss with no "
              "input is listed as not included. The real pressure is then higher, and the margin reads NOT CHECKED.")
        doc.table(["propellant", "delivery limit bar abs", "dP_inj/Pc", "required bar abs", "margin bar", "state"], rows,
                  num_cols=[1, 2, 3, 4], topic="feed")
        for key, b in (getattr(res, "feed_budget", None) or {}).items():
            doc.table([f"{'fuel' if key == 'fuel' else 'oxidiser'} pressure budget", "bar", "from"],
                      [[r["label"], num(r["dp"] / 1e5, 3) if r["included"] else "-", r["note"] or r["source"]] for r in b["rows"]]
                      + [["Supply pressure needed", num(b["p_required"] / 1e5, 4), {"not checked": "NOT CHECKED", "short": "SHORT"}.get(b["state"], "")]], num_cols=[1], topic="supply-losses")
        doc.flags([x for x in res.flags if x.startswith(("FEED", "JACKET PRESSURE DROP"))])

    doc.h("Injector", "injector")
    if d.injector is None:
        doc.p("Not sized: " + d.injector_note + ".")
    elif d.injector.get("kind"):
        _other_injector(doc, d.injector)
    else:
        inj = d.injector
        fl = inj["fluids"]
        doc.p(f"{inj['n_elements']} ox-centred bi-swirl coaxial elements at the design point: LOx {fl['T_ox']:.1f} K, "
              f"{fl['rho_ox']:.0f} kg/m³; fuel {fl['T_fuel']:.1f} K ({fl['T_fuel_source']}), {fl['rho_fuel']:.0f} "
              f"kg/m³; design dP {fl['dp_ox']/1e5:.2f} bar LOx, {fl['dp_fuel']/1e5:.2f} bar fuel.")
        cols = ["swirler", "R_n mm", "r_in mm", "inlets", "A", "Cd inviscid", "Cd friction", "dP friction bar",
                "full cone deg", "film mm"]
        def er(r):
            return [r["circuit"], num(r["R_n_mm"], 4), num(r["r_in_mm"], 4), str(r["n_inlets"]), num(r["A"], 3),
                    num(r["Cd_inviscid"], 3), num(r["Cd_friction"], 3), num(r["dp_friction_bar"], 3),
                    num(r["full_cone_deg"], 3), num(r["film_mm"], 3)]
        if inj.get("source"):
            doc.p(f"A finished injector is used in place of the sized one. Source: {inj['source']}. Every injector result "
                  "below, the sized table excepted, is for the finished injector.")
        doc.h3("Sized (inviscid)")
        doc.table(cols, [er(r) for r in inj["elements"]], num_cols=list(range(1, 10)), topic="injector-friction")
        if inj.get("source"):
            doc.h3("Finished injector")
            doc.table(cols[:6] + ["Cd", "dP bar", "full cone deg", "film mm", "Cd measured", "cone measured"],
                      [er(r) + ["yes" if r["cd_measured"] else "no", "yes" if "measured_cone_deg" in r else "no"]
                       for r in inj["resized"]], num_cols=list(range(1, 10)), topic="injector-friction")
        elif inj["resized"]:
            doc.h3("Re-sized so the friction model gives the design dP")
            doc.table(cols + ["scale"], [er(r) + [num(r["scale"], 4)] for r in inj["resized"]],
                      num_cols=list(range(1, 11)), topic="injector-friction")
        if inj["residuals"]:
            doc.h3("If the printed swirlers' Cd is below the model by a held residual")
            doc.table(["held residual", "Cd over-predicted by %", "dP LOx bar", "dP fuel bar", "fuel feed margin bar"],
                      [[r["residual"], num(r["cd_over_pct"], 3), num(r["dp_ox_bar"], 4), num(r["dp_fuel_bar"], 4),
                        num(r.get("fuel_margin_bar"), 3)] for r in inj["residuals"]], num_cols=[1, 2, 3, 4], topic="injector-friction")
        ch = inj["chug"]
        doc.p(f"Chug (Wenzel-Szuch): d ln c*/d ln O/F = {ch['nu_dlncstar_dlnOF']:.3f}, gains A_o {ch['A_o']:.3f}, "
              f"B_f {ch['B_f']:.3f}. Unconditionally stable: {'yes' if ch['unconditionally_stable'] else 'no'}. Rank: {ranks.text('stability')}.")
        doc.flags(inj["flags"])

    doc.h("Transient: start-up and shutdown", "transient")
    if d.run is None:
        doc.p("Not run: " + d.transient_note.removeprefix("not run: ") + ".")
    else:
        from bsep_sim.engine.analysis import T_AFTER_MIN as an_min
        doc.p("Circuit 0 from the cold wall through start-up, firing and shutdown (analysis.transient). Profile: "
              + d.transient_note + ".")
        doc.fig("transient", fg.transient(d.run), "Normalised chamber pressure and coolant flow (top); wall, "
                                                   "closeout and coolant outlet temperatures (bottom).", "transient")
        s = d.run.summary
        lab = {"t_Twg95_s": ("hot wall reaches 95 % of steady", "s"), "Twg_peak_K": ("T_wg peak", "K"),
               "Twg_steady_K": ("T_wg steady (march)", "K"), "Twg_overshoot_K": ("T_wg overshoot", "K"),
               "t_Tout95_s": ("coolant outlet reaches 95 % of steady", "s"), "Tout_steady_K": ("T_out steady", "K"),
               "closeout_mismatch_peak_K": ("liner-closeout mismatch peak", "K"),
               "closeout_mismatch_steady_K": ("liner-closeout mismatch steady", "K"),
               "superheat_time_s": ("total time with the wall above boiling", "s"), "bulk_boiling_t_s": ("bulk boiling from", "s"),
               "post_cutoff_Twc_max_K": ("T_wc max after cut-off", "K"),
               "post_cutoff_Tb_max_K": ("coolant T max after cut-off", "K")}
        doc.table(["quantity", "value", "unit"], [[lab.get(k, (k, ""))[0], num(v), lab.get(k, (k, ""))[1]]
                                                  for k, v in s.items()], num_cols=[1], cls="kv",
                  topic=[ranks.topic_of_key(k) or "transient" for k in s])
        b = d.run.boiling_check
        if b["after_cutoff_s"] is not None:
            doc.p(f"Window: the run ends {b['after_cutoff_s']:{'.1f' if b['after_cutoff_s'] >= 0.1 else '.2g'}} s after cut-off" + (", as set in the config." if b["t_after_typed_s"] is not None else
                  f". It goes on until the coolant left in the jacket cannot get hotter or has boiled, at least {an_min:.0f} s and at most {b['longest_s']:.0f} s.")
                  + f" Boiling: {b['status']}. {b['text']}." + (f" Note that {b['hold']}." if b["hold"] else ""))
        doc.flags(d.run.flags)
        doc.h3("Start-up stress")
        if d.stress is None:
            doc.p("Not run: " + d.stress_note.removeprefix("not run: ") + ".")
        else:
            ok = [r for r in d.stress if r["status"] == "ok"]
            doc.p(f"The steady station screen applied at each output time with Pc above 30 % of nominal "
                  f"({len(d.stress)} snapshots, {len(ok)} inside the material tables), using the transient's own "
                  "closeout temperature. Full table: startup_stress.csv.")
            doc.fig("startup_stress", fg.startup_stress(d.stress), "Minimum yield SF and hot-face Melan ratio "
                                                                   "through start-up (snapshots inside the tables).", "stress")
            if ok:
                w = min(ok, key=lambda r: r["min_sf_yield"])
                doc.p(f"Lowest yield SF inside the tables: {w['min_sf_yield']:.3f} at t = {w['t']:.2f} s, "
                      f"x = {w['x_min_sf_mm']:.1f} mm. Max Melan ratio {max(r['max_melan_hot'] for r in ok):.3f}. Rank: {ranks.text('stress')}.")
            if len(ok) < len(d.stress):
                first = next(r for r in d.stress if r["status"] != "ok")
                doc.p(f"From t = {first['t']:.2f} s the wall is outside the material tables "
                      f"({first['status'].removeprefix('outside material tables: ')}).")

    doc.h("What-if sensitivity", "sensitivity")
    sensitivity_section(doc, d)

    doc.h("Verification status", "verification")
    if not d.registry:
        doc.p(d.registry_note or "Registry not run.")
    else:
        doc.p("Every model cross-check and validation held, read from its data files at report time "
              "(bsep verify). Residuals are reported as the data give them. None sets an uncertainty here.")
        doc.table(["id", "title", "kind", "status", "headline", "page"],
                  [[r["id"], r["title"], r["kind"], r["status"], r["headline"], r["doc"]] for r in d.registry], status_col=3,
                  cls="small")

    doc.h("All flags", "flags")
    doc.p("Every flag the analysis raised, most severe first: red = a constraint violated or no data, amber = "
          "unvalidated, extrapolated or not modelled.")
    doc.flags(sorted(res.flags, key=lambda f: {"bad": 0, "warn": 1, "info": 2}[severity(f)]))

    doc.h("Inputs and provenance", "inputs")
    m = res.manifest
    doc.p(f"Config: {_config_name(d)}. Python {m['python']}. Revision {m['git']}. Analysed "
          f"{m['created']}. Run time {d.timings.get('total_s', 0):.0f} s.")
    code, dat = m["code"], m["data"]
    doc.table(["item", "value"], [
        ["BSEP-Sim version", code["version"]],
        ["code revision", m["git"] + (" with local changes to code or data" if code["changed"] else "")],
        ["config hash (SHA-256)", m["config_sha256"]],
        [f"data tables hash (SHA-256, {dat['files']} files)", dat["sha256"]],
        *[[f"input file {k}: {v['name']}", v["sha256"] or "not found"] for k, v in m["input_files"].items()],
        ["packages", ", ".join(f"{k} {v}" for k, v in m["packages"].items())]], cls="small")
    doc.pre(yaml.safe_dump(m["config"], sort_keys=False))
    return doc


# --- renderers -----------------------------------------------------------------------------------------------------
CSS = """
:root{--ink:#1f2328;--muted:#59636e;--rule:#d0d7de;--bg:#fff;--ok:#1a7f37;--bad:#b3261e;--warn:#9a6700;--info:#59636e}
*{box-sizing:border-box}
body{margin:0;background:#f6f8fa;color:var(--ink);font:14px/1.5 -apple-system,BlinkMacSystemFont,"Helvetica Neue",
Helvetica,Arial,sans-serif;font-feature-settings:"tnum"}
main{max-width:960px;margin:0 auto;background:var(--bg);padding:40px 56px 64px;border-left:1px solid var(--rule);
border-right:1px solid var(--rule)}
header{border-bottom:2px solid var(--ink);padding-bottom:14px;margin-bottom:8px}
header .kicker{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
header h1{font-size:26px;margin:4px 0 6px;font-weight:600;letter-spacing:-.01em}
header .meta{font-size:12px;color:var(--muted)}
nav{font-size:12.5px;color:var(--muted);margin:14px 0 6px;columns:3}
nav a{color:var(--ink);text-decoration:none;display:block;padding:1px 0}
nav a:hover{text-decoration:underline}
h2{font-size:17px;font-weight:600;margin:38px 0 10px;padding-top:10px;border-top:1px solid var(--rule)}
h3{font-size:13.5px;font-weight:600;margin:20px 0 6px;color:var(--ink)}
p{margin:8px 0;max-width:78ch}
table{border-collapse:collapse;width:100%;margin:10px 0 14px;font-size:12.5px}
table.kv{width:auto;min-width:55%}
th{text-align:left;font-weight:600;color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.04em;
border-bottom:1px solid var(--ink);padding:5px 8px 4px}
td{border-bottom:1px solid var(--rule);padding:4px 8px;vertical-align:top}
td.n{text-align:right;white-space:nowrap}
table.small td{font-size:11.5px}
.st{font-weight:600;font-size:11px;letter-spacing:.03em;white-space:nowrap}
.st.ok{color:var(--ok)}.st.bad{color:var(--bad)}.st.warn{color:var(--warn)}.st.info{color:var(--info)}
figure{margin:14px 0 18px}
figure svg{width:100%;height:auto;display:block}
figcaption{font-size:12px;color:var(--muted);margin-top:4px;max-width:80ch}
ul.flags{list-style:none;padding:0;margin:8px 0;font-size:12.5px}
ul.flags li{padding:3px 0 3px 12px;border-left:3px solid var(--rule);margin:3px 0}
ul.flags li.bad{border-color:var(--bad)}ul.flags li.warn{border-color:#d4a72c}
pre{background:#f6f8fa;border:1px solid var(--rule);padding:12px;font-size:11.5px;overflow:auto}
footer{margin-top:40px;font-size:11.5px;color:var(--muted);border-top:1px solid var(--rule);padding-top:10px}
@media print{body{background:#fff}main{border:0;padding:0}h2{break-after:avoid}figure,table{break-inside:avoid}}
"""


def _cell(v, i, status_col, num_cols):
    e = html.escape(str(v))
    if status_col is not None and i == status_col:
        k = STATUS_CLASS.get(str(v), REG_CLASS.get(str(v), "info"))
        return f'<td><span class="st {k}">{e}</span></td>'
    if num_cols and i in num_cols:
        return f'<td class="n">{e}</td>'
    return f"<td>{e}</td>"


FOOTER = ("Every number traces to a model page in the BSEP-Sim wiki and to the CSV files beside this report. Results\n"
          "are UNVALIDATED for this engine unless the verification table says otherwise.")


def to_html(doc, d, title="design report", footer=FOOTER, meta=None) -> str:
    out, toc = [], []
    for b in doc.blocks:
        k = b[0]
        if k == "h2":
            toc.append(f'<a href="#{b[2]}">{html.escape(b[1])}</a>')
            out.append(f'<h2 id="{b[2]}">{html.escape(b[1])}</h2>')
        elif k == "h3":
            out.append(f"<h3>{html.escape(b[1])}</h3>")
        elif k == "p":
            out.append(f"<p>{html.escape(b[1])}</p>")
        elif k == "table":
            _, cols, rows, sc, cls, nc = b
            head = "".join(f"<th>{html.escape(c)}</th>" for c in cols)
            body = "".join("<tr>" + "".join(_cell(v, i, sc, nc) for i, v in enumerate(r)) + "</tr>" for r in rows)
            out.append(f'<table class="{cls or ""}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>')
        elif k == "fig":
            out.append(f'<figure id="fig-{b[1]}">{b[2]}<figcaption>{html.escape(b[3])}</figcaption></figure>')
        elif k == "flags":
            out.append('<ul class="flags">' + "".join(f'<li class="{severity(f)}">{html.escape(plain(f))}</li>'
                                                      for f in b[1]) + "</ul>")
        elif k == "pre":
            out.append(f"<pre>{html.escape(b[1])}</pre>")
    lead = next((i for i, b in enumerate(doc.blocks) if b[0] == "h2"), 0)             # text before the first section stands above the contents
    name = html.escape(d.cfg.name)
    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    o = d.cfg.operating
    sub = (f"{o.oxidizer}/{o.fuel} &middot; Pc {o.pc/1e5:.0f} bar &middot; O/F {o.of:g} &middot; "
           f"{d.res.summary['thrust_sl']:.0f} N sea level &middot; liner {html.escape(d.cfg.liner)}")
    sub = sub if meta is None else html.escape(meta)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{name}: BSEP-Sim {title}</title><style>{CSS}</style></head>
<body><main>
<header><div class="kicker">BSEP-Sim {title}</div><h1>{name}</h1>
<div class="meta">{sub}</div><div class="meta">Generated {when} from {html.escape(_config_name(d))}</div>
</header>
{''.join(out[:lead])}<nav>{''.join(toc)}</nav>
{''.join(out[lead:])}
<footer>{footer}</footer>
</main></body></html>
"""


def _md_escape(v):
    return str(v).replace("|", "\\|").replace("\n", " ")


def to_markdown(doc, d, title="design report", meta=None) -> str:
    o = d.cfg.operating
    out = [f"# {d.cfg.name}: BSEP-Sim {title}", "",
           (f"{meta}. " if meta else f"{o.oxidizer}/{o.fuel}, Pc {o.pc/1e5:.0f} bar, O/F {o.of:g}, {d.res.summary['thrust_sl']:.0f} N sea level, liner {d.cfg.liner}. ") +
           f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} from "
           f"`{_config_name(d)}`.", ""]
    for b in doc.blocks:
        k = b[0]
        if k == "h2":
            out += [f"## {b[1]}", ""]
        elif k == "h3":
            out += [f"### {b[1]}", ""]
        elif k == "p":
            out += [b[1], ""]
        elif k == "table":
            _, cols, rows, sc, cls, nc = b
            out.append("| " + " | ".join(cols) + " |")
            out.append("|" + "|".join("---:" if nc and i in nc else "---" for i in range(len(cols))) + "|")
            for r in rows:
                out.append("| " + " | ".join(("**" + _md_escape(v) + "**") if i == sc else _md_escape(v)
                                             for i, v in enumerate(r)) + " |")
            out.append("")
        elif k == "fig":
            out += [f"![{b[3]}](figures/{b[1]}.svg)", "", f"*{b[3]}*", ""]
        elif k == "flags":
            mark = {"bad": "**[!]**", "warn": "[~]", "info": "[i]"}
            out += [f"- {mark[severity(f)]} {plain(f)}" for f in b[1]] + [""]
        elif k == "pre":
            out += ["```yaml", b[1].rstrip(), "```", ""]
    return "\n".join(out)


def _csv(path, rows):
    from bsep_sim.textio import csv_row
    rows = list(rows)
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r if not isinstance(r[k], (list, dict))))
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(csv_row({k: (float(v) if isinstance(v, np.floating) else v) for k, v in r.items()}) for r in rows)


def _json_default(v):
    if isinstance(v, (np.floating, np.integer)):
        return v.item()
    if isinstance(v, np.bool_):
        return bool(v)
    if isinstance(v, np.ndarray):
        return v.tolist()
    raise TypeError(type(v))


DATA_FILES = ("band_grid.csv", "band.csv", "startup_stress.csv", "injector.json", "verification.csv")
FIGURES = ("injector", "contour", "wall_temperatures", "flux_pressure", "band", "structures", "transient", "startup_stress")


def fuller(out_dir, d):
    """The parts (start-up and shutdown, residual band) that a report already in out_dir holds and this one does not."""
    fig = Path(out_dir) / "figures"
    return [name for name, file, mine in (("start-up and shutdown", "transient.svg", d.run), ("the residual band", "band.svg", d.band if d.band is not None and d.band.applicable else None))
            if mine is None and (fig / file).is_file()]


def write(d, out_dir, formats=("html", "md"), progress=None) -> dict:
    """Write the report and its data files (formats: html, md, pdf). progress(str) gets one line per stage. Returns {kind: path}."""
    say = progress or (lambda s: None)
    from bsep_sim.engine import io
    out = Path(out_dir)
    (out / "figures").mkdir(parents=True, exist_ok=True)
    data = out / "data"
    io.clear(out, ("report.html", "report.md", "report.pdf", "datasheet.html", "datasheet.pdf", "config.yaml"))          # a report in this folder from an earlier run
    io.clear(out / "figures", [f"{n}.{x}" for n in FIGURES for x in ("svg", "png", "csv")])
    io.clear(data, DATA_FILES + io.TRANSIENT_FILES)
    io.write_run(d.res, data)
    if d.run is not None:
        io.write_transient(d.run, data, d.res.manifest)
    if d.band is not None:
        _csv(data / "band_grid.csv", d.band.points)
        _csv(data / "band.csv", d.band.rows)
    if d.stress:
        _csv(data / "startup_stress.csv", d.stress)
    if d.injector is not None:
        (data / "injector.json").write_text(dump_json(d.injector, indent=2, default=_json_default), encoding="utf-8")
    if d.registry:
        _csv(data / "verification.csv", [{k: v for k, v in r.items() if k != "details"} for r in d.registry])
    (out / "config.yaml").write_text(yaml.safe_dump(d.res.manifest["config"], sort_keys=False), encoding="utf-8")
    say("drawing the figures")
    fg.KEEP_FIG = True
    try:
        doc = layout(d)
    finally:
        fg.KEEP_FIG = False
    for b in doc.blocks:
        if b[0] == "fig":
            (out / "figures" / f"{b[1]}.svg").write_text(b[2], encoding="utf-8")
            fg.export(b[2], out / "figures" / b[1])
    paths = {"dir": out, "data": data}
    import matplotlib.pyplot as plt
    if "pdf" in formats:
        say("laying out the PDF pages")
        from bsep_sim.report.pdf import report_pdf
        paths["pdf"] = report_pdf(doc, d, out / "report.pdf", severity, STATUS_CLASS, REG_CLASS)
    plt.close("all")
    if "html" in formats:
        p = out / "report.html"
        p.write_text(to_html(doc, d), encoding="utf-8")
        paths["html"] = p
    if "md" in formats:
        p = out / "report.md"
        p.write_text(to_markdown(doc, d), encoding="utf-8")
        paths["md"] = p
    return paths
